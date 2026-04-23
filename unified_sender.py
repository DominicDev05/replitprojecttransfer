#!/usr/bin/env python3
"""
Unified Telegram Signal Service - Single Source of Truth

This module provides the ONLY path for sending telegram signals to prevent duplicates.
All other modules must route through this service instead of sending directly.
"""

import asyncio
import json
import os
import time
import logging
import fcntl
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, Literal, Tuple
from pathlib import Path
from utils.debug_trace import debug_trace
from hourly_metrics_db import HourlyMetricsDB
from models import db, app, SignalHistory, ExitSignal, TokenPerformance
from datetime import datetime as dt
import psycopg2
from sqlalchemy import exc as sqlalchemy_exc

logger = logging.getLogger(__name__)


def sanitize_for_db(value):
    """
    🔥 FIX Jan 4, 2026: Sanitize numpy types to native Python types for database insertion.
    
    Root cause: numpy.float64 values were being serialized as literal 'np.float64(...)' 
    strings in SQL INSERT statements, causing "schema 'np' does not exist" errors.
    """
    if value is None:
        return None
    
    type_name = type(value).__name__
    module_name = type(value).__module__
    
    if module_name == 'numpy' or type_name.startswith('float') or type_name.startswith('int'):
        if hasattr(value, 'item'):
            try:
                return value.item()
            except (ValueError, AttributeError):
                pass
    
    if type_name in ('float64', 'float32', 'float16', 'float_'):
        return float(value)
    if type_name in ('int64', 'int32', 'int16', 'int8', 'int_', 'uint64', 'uint32', 'uint16', 'uint8'):
        return int(value)
    if type_name in ('bool_', 'bool8'):
        return bool(value)
    
    if isinstance(value, (int, float, bool, str)):
        return value
    
    try:
        if hasattr(value, '__float__'):
            return float(value)
    except (TypeError, ValueError):
        pass
    
    return value


def sanitize_list_for_db(data: list) -> list:
    """Recursively sanitize all values in a list for database insertion."""
    if data is None:
        return []
    result = []
    for value in data:
        if isinstance(value, dict):
            result.append(sanitize_dict_for_db(value))
        elif isinstance(value, (list, tuple)):
            result.append(sanitize_list_for_db(list(value)))
        else:
            result.append(sanitize_for_db(value))
    return result


def sanitize_dict_for_db(data: dict) -> dict:
    """Recursively sanitize all values in a dictionary for database insertion."""
    if data is None:
        return {}
    result = {}
    for key, value in data.items():
        if isinstance(value, dict):
            result[key] = sanitize_dict_for_db(value)
        elif isinstance(value, (list, tuple)):
            result[key] = sanitize_list_for_db(list(value))
        else:
            result[key] = sanitize_for_db(value)
    return result

def _db_retry_with_engine_refresh(operation_func, operation_name: str, max_retries: int = 3, base_delay: float = 0.5):
    """
    🔥 CENTRALIZED DATABASE RETRY HELPER (FIXED Nov 29, 2025)
    Centralized retry helper that properly handles stale database connections.
    
    **CRITICAL FIX Nov 29**: Removed db.engine.dispose() and db.session.remove() from hot path!
    These were causing Neon serverless to lose committed transactions.
    Now only disposes engine on ACTUAL connection failures, not preemptively.
    
    **CRITICAL FIX Nov 29 #2**: Added StatementError and DBAPIError to exception list!
    These were NOT being caught, causing SELL signals to fail without retry.
    
    Args:
        operation_func: Function to retry (should accept no arguments)
        operation_name: Name for logging
        max_retries: Number of retry attempts (default: 3 for reads, use 5 for writes)
        base_delay: Base delay in seconds for exponential backoff (default: 0.5s)
    
    Returns:
        Result from operation_func, or raises exception on failure
    """
    from sqlalchemy.exc import InterfaceError, OperationalError, InvalidRequestError, StatementError, DBAPIError
    
    last_error = None
    
    for attempt in range(max_retries):
        try:
            # On retry attempts, ONLY do minimal cleanup - NO engine.dispose() on hot path!
            if attempt > 0:
                logger.info(f"🔄 [DATABASE RETRY] Attempt {attempt + 1}/{max_retries} for {operation_name}")
                try:
                    # 🔥 FIX Nov 29: Only rollback, don't dispose engine or remove session!
                    # dispose() was killing connections before Neon could persist commits
                    db.session.rollback()
                    logger.info(f"✅ [DATABASE REFRESH] Session rolled back for retry")
                except Exception as refresh_error:
                    logger.warning(f"⚠️ Session rollback error: {refresh_error}")
            
            # Execute the operation
            return operation_func()
            
        except (InterfaceError, OperationalError, psycopg2.InterfaceError, InvalidRequestError, StatementError, DBAPIError) as db_error:
            last_error = db_error
            # 🔥 FIX Nov 29 #2: Log the UNDERLYING error for StatementError (f405)
            underlying_error = getattr(db_error, 'orig', None)
            if underlying_error:
                logger.error(f"❌ Database error in {operation_name} (attempt {attempt + 1}/{max_retries}): {db_error}")
                logger.error(f"❌ UNDERLYING ERROR (.orig): {underlying_error}")
                logger.error(f"❌ UNDERLYING ERROR TYPE: {type(underlying_error).__name__}")
            else:
                logger.error(f"❌ Database error in {operation_name} (attempt {attempt + 1}/{max_retries}): {db_error}", exc_info=True)
            
            # 🔥 FIX Nov 29: NOW we dispose engine - only on actual connection failure
            try:
                db.session.rollback()
                db.session.remove()
                db.engine.dispose()
                logger.info(f"✅ [DATABASE RECOVERY] Engine disposed after connection failure")
            except Exception as dispose_error:
                logger.warning(f"⚠️ Engine dispose error: {dispose_error}")
            
            # If not the last attempt, wait with exponential backoff
            if attempt < max_retries - 1:
                delay = base_delay * (2 ** attempt)  # Exponential: 0.5s, 1s, 2s, 4s...
                logger.info(f"⏳ Waiting {delay:.1f}s before retry...")
                time.sleep(delay)
            else:
                # Last attempt failed - re-raise
                logger.error(f"🚨 All {max_retries} retries exhausted for {operation_name}")
                raise
    
    # Should never reach here due to raise above, but for safety
    raise last_error

# DEPRECATED: Removed _db_operation_with_retry - Use _db_retry_with_engine_refresh instead
# The old version had bugs (_refresh_db_session undefined) and didn't dispose engine properly
# All code now uses _db_retry_with_engine_refresh which properly handles connection failures

def format_smart_number(value: float) -> str:
    """Format numbers intelligently - use M for millions, K for thousands"""
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    elif value >= 1_000:
        return f"{value / 1_000:.0f}K"
    else:
        return f"{value:.0f}"

def format_hours_clean(hours: float) -> str:
    """Format hours with proper rounding - no decimal places for clean display"""
    if hours < 1.0:
        minutes = int(hours * 60)
        return f"{minutes} minutes ago"
    else:
        # Round to nearest hour for clean display
        rounded_hours = round(hours)
        if rounded_hours == 1:
            return "1 hour ago"
        else:
            return f"{rounded_hours} hours ago"

def _record_signal_to_database(token_data: Dict, signal_type: str, monitoring_session_id: Optional[str] = None, 
                              super_ai_result: Optional[Dict] = None, monitoring_active: bool = False) -> bool:
    """
    🔥 DATABASE PERSISTENCE: Record signal to PostgreSQL for durability and AI learning.
    This ensures signals survive restarts and are available for AI training.
    Now also saves entry chart patterns for pattern learning.
    
    🔥 BUG FIX: monitoring_active is now a parameter, NOT hardcoded.
    Caller must explicitly pass monitoring_active=True AFTER monitoring actually starts.
    This prevents "zombie" database states where monitoring_active=True but no monitoring session exists.
    
    🔥 FIX: Now uses retry wrapper to handle connection timeouts.
    """
    token_name = token_data.get('name', 'Unknown')
    token_address = token_data.get('address', '')
    
    # 🔥 ENHANCED LOGGING: Log attempt with full details
    logger.info(f"💾 [DATABASE WRITE ATTEMPT] Token: {token_name}, Type: {signal_type}, Session: {monitoring_session_id[:8] if monitoring_session_id else 'N/A'}...")
    logger.info(f"💾 [DATABASE WRITE DATA] Address: {token_address}, MC: ${token_data.get('market_cap', 0):,.0f}, Monitoring: {monitoring_active}")
    
    # 🔥 WRAP WITH RETRY: Define inner function to be retried
    def _do_signal_write():
        with app.app_context():
            try:
                # Log database connection info
                db_engine = db.engine
                db_url_masked = str(db_engine.url).split('@')[1] if '@' in str(db_engine.url) else 'unknown'
                logger.info(f"💾 [DATABASE CONNECTION] Writing to: {db_url_masked}")
                
                # 🔥 FIX (Nov 29, 2025): Extract conviction_score and ai_confidence from super_ai_result
                # These were nested inside super_ai_result and never promoted to token_data
                conviction_score = token_data.get('conviction_score')
                ai_confidence = token_data.get('ai_confidence')
                if super_ai_result and not conviction_score:
                    conviction_score = super_ai_result.get('conviction_score')
                if super_ai_result and not ai_confidence:
                    ai_confidence = super_ai_result.get('confidence')
                
                # 🔥 FIX (Nov 29, 2025): Handle field name mismatch (price_usd vs price, market_cap_usd vs market_cap)
                # Try all possible field names and coerce to float
                price_at_signal = float(token_data.get('price_usd') or token_data.get('price') or token_data.get('priceUsd') or 0.0)
                market_cap_at_signal = float(token_data.get('market_cap_usd') or token_data.get('market_cap') or token_data.get('marketCap') or token_data.get('fdv') or 0.0)
                
                # 🔥 VALIDATION: Reject writes when price/market_cap is still 0 (data corruption prevention)
                if price_at_signal <= 0 or market_cap_at_signal <= 0:
                    logger.warning(f"⚠️ [DATA VALIDATION] Zero or missing price/market_cap for {token_name}!")
                    logger.warning(f"   price_at_signal={price_at_signal}, market_cap_at_signal={market_cap_at_signal}")
                    logger.warning(f"   Token data keys: {list(token_data.keys())[:10]}...")
                    # Try one more extraction attempt from nested structures
                    if 'pair' in token_data:
                        pair = token_data.get('pair', {})
                        if price_at_signal <= 0:
                            price_at_signal = float(pair.get('priceUsd') or pair.get('price') or 0.0)
                        if market_cap_at_signal <= 0:
                            market_cap_at_signal = float(pair.get('marketCap') or pair.get('fdv') or 0.0)
                    
                    # 🔥 FIX: If STILL zero after all extraction attempts, REJECT the write
                    if price_at_signal <= 0 or market_cap_at_signal <= 0:
                        logger.error(f"❌ [DATA INTEGRITY] REJECTING signal for {token_name} - cannot persist with zero price/market_cap")
                        logger.error(f"   Final values: price={price_at_signal}, market_cap={market_cap_at_signal}")
                        logger.error(f"   Token data sample: {str(token_data)[:500]}...")
                        raise ValueError(f"Cannot persist signal with zero price ({price_at_signal}) or market_cap ({market_cap_at_signal})")
                
                # 🆕 Dec 6, 2025: Extract similarity matching data from super_ai_result
                pattern_match_count = None
                historical_win_rate = None
                similarity_score = None
                similarity_category_matches = None
                similarity_breakdown = None  # 🆕 Dec 7, 2025: Full 5-category breakdown
                conviction_breakdown = None  # 🆕 Dec 7, 2025: Conviction factor breakdown
                
                # 🔍 DEBUG Dec 9, 2025: Log super_ai_result to diagnose NULL fields
                logger.info(f"🔍 [DEBUG] super_ai_result received: {super_ai_result is not None}")
                if super_ai_result:
                    logger.info(f"🔍 [DEBUG] super_ai_result keys: {list(super_ai_result.keys())}")
                    logger.info(f"🔍 [DEBUG] pattern_match_count in result: {super_ai_result.get('pattern_match_count')}")
                    logger.info(f"🔍 [DEBUG] similarity_breakdown in result: {type(super_ai_result.get('similarity_breakdown'))}")
                else:
                    logger.warning(f"⚠️ [DEBUG] super_ai_result is None! AI learning fields will be NULL")
                
                if super_ai_result:
                    pattern_match_count = super_ai_result.get('pattern_match_count')
                    historical_win_rate = super_ai_result.get('historical_win_rate')
                    
                    # 🔥 FIX Dec 8, 2025: Prefer avg_similarity_score, but calculate from breakdown if missing
                    # The avg_similarity_score is the average total_score across all similar tokens (~50)
                    similarity_score = super_ai_result.get('avg_similarity_score')
                    
                    # Fallback: Calculate composite from breakdown if avg_similarity_score is missing/zero
                    raw_breakdown = super_ai_result.get('similarity_breakdown', {})
                    if (not similarity_score or similarity_score < 1) and isinstance(raw_breakdown, dict):
                        # Sum the category scores from breakdown (market + technical + social + lifecycle + security)
                        category_scores = ['market', 'technical', 'social', 'lifecycle', 'security']
                        composite_score = sum(raw_breakdown.get(cat, 0) for cat in category_scores if isinstance(raw_breakdown.get(cat), (int, float)))
                        if composite_score > 0:
                            similarity_score = composite_score
                            logger.info(f"📊 [SIMILARITY FIX] Calculated composite score from breakdown: {similarity_score:.1f}")
                    
                    similarity_category_matches = super_ai_result.get('similarity_category_matches')
                    # 🔍 DEBUG Dec 9, 2025: Log similarity_category_matches for diagnosis
                    logger.info(f"🔍 [DEBUG] similarity_category_matches value: {similarity_category_matches} (type: {type(similarity_category_matches).__name__})")
                    
                    # 🆕 Dec 7, 2025: Extract detailed breakdowns for AI learning
                    # 🔥 FIX Dec 8, 2025: Save even empty breakdowns (dict check, not truthy check)
                    import json
                    raw_breakdown = super_ai_result.get('similarity_breakdown')
                    if isinstance(raw_breakdown, dict):  # Save even empty dict, not "if raw_breakdown"
                        similarity_breakdown = json.dumps(raw_breakdown)
                        if raw_breakdown:  # Only log if non-empty
                            logger.info(f"📊 [AI LEARNING] Saving similarity breakdown: {list(raw_breakdown.keys())}")
                    
                    raw_conviction = super_ai_result.get('conviction_breakdown')
                    if isinstance(raw_conviction, dict):  # Save even empty dict
                        conviction_breakdown = json.dumps(raw_conviction)
                        if raw_conviction:  # Only log if non-empty
                            logger.info(f"📊 [AI LEARNING] Saving conviction breakdown: {list(raw_conviction.keys())}")
                
                # 🆕 v1.6 (Apr 22, 2026): Extract per-setup classification fields
                # for /admin/setup_performance. Falls back across super_ai_result
                # and token_data so we don't lose data if upstream wraps the AI
                # response inconsistently.
                def _v16_get(field, default=None):
                    if super_ai_result is not None and super_ai_result.get(field) is not None:
                        return super_ai_result.get(field)
                    return token_data.get(field, default)

                v16_setup_type = _v16_get('setup_type')
                v16_lifecycle_phase = _v16_get('lifecycle_phase')
                v16_tp_mode = _v16_get('tp_mode')
                v16_conviction = _v16_get('position_size') or _v16_get('conviction')
                v16_entry_planned = _v16_get('entry_price')
                v16_stop_planned = _v16_get('stop_price')
                v16_confluence_raw = _v16_get('confluence_signals')
                v16_confluence_json = None
                if isinstance(v16_confluence_raw, list):
                    try:
                        import json as _json_v16
                        v16_confluence_json = _json_v16.dumps(v16_confluence_raw)
                    except Exception:
                        v16_confluence_json = None
                logger.info(
                    f"📐 [V16 SETUP] type={v16_setup_type} phase={v16_lifecycle_phase} "
                    f"tp_mode={v16_tp_mode} conviction={v16_conviction} "
                    f"entry={v16_entry_planned} stop={v16_stop_planned} "
                    f"confluence={v16_confluence_raw}"
                )

                # 🆕 Dec 8, 2025: Extract entry metrics for AI learning chain
                # These are captured at entry time and passed through to ExitSignal → TokenPerformance
                entry_liquidity = float(token_data.get('liquidity') or token_data.get('liquidity_usd') or 0.0)
                entry_social_score = float(token_data.get('social_score') or 50.0)
                entry_tweet_count = int(token_data.get('tweet_count') or token_data.get('tweets') or 0)
                entry_unique_users = int(token_data.get('unique_users') or token_data.get('twitter_users') or 0)
                entry_volume_24h = float(token_data.get('volume_24h') or token_data.get('volume') or 0.0)
                entry_age_hours = float(token_data.get('age_hours') or token_data.get('token_age_hours') or 12.0)
                
                logger.info(f"📊 [ENTRY METRICS] Capturing for AI learning: liq=${entry_liquidity:,.0f}, social={entry_social_score:.0f}, tweets={entry_tweet_count}, users={entry_unique_users}, vol=${entry_volume_24h:,.0f}, age={entry_age_hours:.1f}h")
                
                signal_record = SignalHistory(
                    token_address=token_address,
                    token_name=token_name,
                    token_symbol=token_data.get('symbol', 'UNK'),
                    signal_type=signal_type,
                    roi_at_signal=token_data.get('current_roi', 0.0),
                    price_at_signal=price_at_signal,
                    market_cap_at_signal=market_cap_at_signal,
                    monitoring_active=monitoring_active,
                    tp_count=0,
                    monitoring_session_id=monitoring_session_id or f"session_{int(time.time())}",
                    conviction_score=conviction_score,
                    ai_confidence=ai_confidence,
                    lifecycle_stage=token_data.get('lifecycle_stage'),
                    trend_direction=token_data.get('trend_direction'),
                    # 🆕 Nov 28, 2025: Exhaustion metrics at entry for AI learning
                    exhaustion_score=token_data.get('exhaustion_score'),
                    exhaustion_level=token_data.get('exhaustion_level'),
                    # 🆕 Nov 29, 2025: Confidence score for performance evaluation
                    confidence_score=ai_confidence,
                    # 🆕 Dec 6, 2025: Similarity matching data for AI learning
                    pattern_match_count=pattern_match_count,
                    historical_win_rate=historical_win_rate,
                    similarity_score=similarity_score,
                    similarity_category_matches=similarity_category_matches,
                    # 🆕 Dec 7, 2025: Full breakdowns for AI learning
                    similarity_breakdown=similarity_breakdown,
                    conviction_breakdown=conviction_breakdown,
                    # 🆕 Dec 8, 2025: Entry metrics for AI learning chain (→ ExitSignal → TokenPerformance)
                    entry_liquidity=entry_liquidity,
                    entry_social_score=entry_social_score,
                    entry_tweet_count=entry_tweet_count,
                    entry_unique_users=entry_unique_users,
                    entry_volume_24h=entry_volume_24h,
                    entry_age_hours=entry_age_hours,
                    # 🆕 v1.6 (Apr 22, 2026): per-setup classification fields
                    setup_type=v16_setup_type,
                    lifecycle_phase=v16_lifecycle_phase,
                    confluence_signals=v16_confluence_json,
                    tp_mode=v16_tp_mode,
                    conviction=v16_conviction,
                    setup_entry_price=(
                        float(v16_entry_planned)
                        if isinstance(v16_entry_planned, (int, float)) else None
                    ),
                    setup_stop_price=(
                        float(v16_stop_planned)
                        if isinstance(v16_stop_planned, (int, float)) else None
                    ),
                )
                db.session.add(signal_record)
                db.session.flush()  # Get signal_id before commit
                logger.info(f"💾 [DATABASE] Flushed - Record ID: {signal_record.id}")
                
                # Save entry chart patterns if available
                # 🔍 DEBUG: Log super_ai_result to diagnose why chart patterns never save
                # 🔥 FIX (Nov 23, 2025): Safe debug logging that won't crash if chart_pattern_analysis is None
                logger.info(f"🔍 [CHART PATTERN DEBUG] super_ai_result is: {type(super_ai_result)}")
                logger.info(f"🔍 [CHART PATTERN DEBUG] super_ai_result value: {super_ai_result is not None}")
                if super_ai_result:
                    has_chart = 'chart_pattern_analysis' in super_ai_result
                    chart_value = super_ai_result.get('chart_pattern_analysis')
                    logger.info(f"🔍 [CHART PATTERN DEBUG] Has chart_pattern_analysis key: {has_chart}")
                    logger.info(f"🔍 [CHART PATTERN DEBUG] Chart pattern value type: {type(chart_value)}")
                    if has_chart and isinstance(chart_value, dict):
                        logger.info(f"🔍 [CHART PATTERN DEBUG] Chart pattern keys: {list(chart_value.keys())}")
                    elif has_chart:
                        logger.warning(f"⚠️ [CHART PATTERN DEBUG] chart_pattern_analysis exists but is {type(chart_value)} (should be dict)")
                else:
                    logger.warning(f"⚠️ [CHART PATTERN DEBUG] super_ai_result is None! Cannot save chart patterns")
                
                # 🔥 FIX (Nov 23, 2025): Check if chart_pattern_analysis is a dict, not just if key exists
                # Bug was: chart_pattern_analysis key existed but value was None, causing .keys() crash
                chart_data = super_ai_result.get('chart_pattern_analysis') if super_ai_result else None
                if chart_data and isinstance(chart_data, dict):
                    from super_ai_engine import get_super_ai
                    try:
                        # Use getter to access initialized SuperAI singleton
                        ai_engine = get_super_ai()
                        ai_engine.save_entry_pattern_to_database(
                            pattern_analysis=chart_data,
                            token_data=token_data,
                            signal_id=signal_record.id,
                            db_session=db.session
                        )
                        logger.info(f"💾 [DATABASE] Chart patterns saved for signal ID {signal_record.id}")
                    except RuntimeError as init_error:
                        # SuperAI not initialized - CRITICAL error, fail fast
                        logger.critical(f"❌ [CRITICAL] SuperAI not initialized when trying to save pattern: {init_error}")
                        logger.critical(f"❌ [CRITICAL] This indicates bot startup sequence failed - check logs for initialization errors")
                        # Re-raise to prevent silent degradation
                        raise
                    except Exception as pattern_error:
                        # Other errors (database issues, etc.) are non-fatal
                        logger.warning(f"⚠️ [DATABASE] Failed to save entry pattern (non-fatal): {pattern_error}")
                else:
                    logger.warning(f"⚠️ [DATABASE] No valid chart pattern data to save (chart_data is None or not dict)")
                
                db.session.commit()
                logger.info(f"✅ [DATABASE WRITE SUCCESS] {token_name} ({signal_type}) - Record ID: {signal_record.id}")

                # Task #18: Log BUY signals to independent 4-hour outcome tracker
                if signal_type == 'BUY':
                    try:
                        from signal_outcome_tracker import signal_outcome_tracker as _sot
                        _sot.log_buy_signal(token_data)
                    except Exception as _sot_err:
                        logger.debug("[SignalOutcome] hook non-fatal: %s", _sot_err)

                # Production logger call - wrapped to prevent failures
                try:
                    from production_logger import prod_log
                    prod_log.database_write(
                        operation='save_signal',
                        token_address=token_address,
                        success=True,
                        details={
                            'token_name': token_name,
                            'signal_type': signal_type,
                            'monitoring_session_id': monitoring_session_id,
                            'monitoring_active': monitoring_active,
                            'record_id': signal_record.id
                        }
                    )
                except Exception as log_error:
                    # Don't let logging failures break the signal write
                    logger.warning(f"⚠️ Production logger failed (non-fatal): {log_error}")
                
                return True
            except Exception as e:
                logger.error(f"❌ [DATABASE WRITE FAILED] Token: {token_name}, Error: {e}")
                logger.error(f"❌ [DATABASE] Exception type: {type(e).__name__}")
                logger.error(f"❌ [DATABASE] Full error: {str(e)}", exc_info=True)
                
                # Production logger call for failure - wrapped to prevent secondary failures
                try:
                    from production_logger import prod_log
                    prod_log.database_write(
                        operation='save_signal',
                        token_address=token_address,
                        success=False,
                        error=e,
                        details={
                            'token_name': token_name,
                            'signal_type': signal_type,
                            'monitoring_session_id': monitoring_session_id,
                            'error_type': type(e).__name__
                        }
                    )
                except Exception as log_error:
                    logger.warning(f"⚠️ Production logger failed (non-fatal): {log_error}")
                
                try:
                    db.session.rollback()
                    logger.warning(f"⚠️ [DATABASE] Session rolled back after signal recording error")
                except Exception as rollback_error:
                    logger.error(f"🔥 [DATABASE] Rollback failed: {rollback_error}")
                raise  # Re-raise to trigger retry
    
    # 🔥 CRITICAL FIX: Use the NEW retry wrapper with engine disposal
    # This replaces the old deprecated _db_operation_with_retry which could silently fail
    try:
        _db_retry_with_engine_refresh(_do_signal_write, f"entry_signal_write_{token_name}", max_retries=5)
        return True
    except Exception as write_error:
        logger.error(f"🚨 [SIGNAL WRITE] All retries failed for {token_name}: {write_error}")
        return False


def _activate_monitoring_on_signal(token_address: str, monitoring_session_id: str) -> bool:
    """
    🔥 FIX Dec 8, 2025: Update existing SignalHistory record when monitoring activates.
    This prevents duplicate signal records (ID 709 + 710 for same token).
    
    Instead of inserting a NEW record with monitoring_active=True,
    we UPDATE the existing record (monitoring_active=False) to set:
    - monitoring_active = True
    - monitoring_session_id = actual session ID
    
    Args:
        token_address: Token address to update
        monitoring_session_id: Real monitoring session ID
        
    Returns:
        True if updated successfully, False otherwise
    """
    from datetime import datetime, timedelta
    
    def _do_update():
        with app.app_context():
            try:
                two_minutes_ago = datetime.utcnow() - timedelta(minutes=2)
                
                existing_signal = db.session.query(SignalHistory).filter(
                    SignalHistory.token_address == token_address,
                    SignalHistory.signal_timestamp > two_minutes_ago,
                    SignalHistory.monitoring_active == False
                ).order_by(SignalHistory.signal_timestamp.desc()).first()
                
                if existing_signal:
                    old_session = existing_signal.monitoring_session_id
                    existing_signal.monitoring_active = True
                    existing_signal.monitoring_session_id = monitoring_session_id
                    db.session.commit()
                    
                    logger.info(f"✅ [DATABASE UPDATE] Activated monitoring for signal ID {existing_signal.id}")
                    logger.info(f"   Token: {existing_signal.token_name}, Session: {monitoring_session_id[:12]}...")
                    logger.info(f"   Previous session: {old_session}")
                    return True
                else:
                    logger.warning(f"⚠️ [DATABASE UPDATE] No pending signal found for {token_address[:12]}... to activate")
                    return False
                    
            except Exception as e:
                logger.error(f"❌ [DATABASE UPDATE] Failed to activate monitoring: {e}")
                db.session.rollback()
                raise
    
    try:
        return _db_retry_with_engine_refresh(_do_update, f"activate_monitoring_{token_address[:12]}", max_retries=3)
    except Exception as e:
        logger.error(f"🚨 [DATABASE UPDATE] All retries failed for monitoring activation: {e}")
        return False


def _update_token_performance(token_address: str) -> None:
    """
    🔥 AUTO-UPDATE: Update token_performance table with latest exit data.
    Called automatically after every exit signal is saved.
    
    CRITICAL: This function is called from OUTSIDE the exit write transaction
    to avoid nested app.app_context() and session conflicts.
    🔥 CRITICAL FIX: Uses centralized retry helper with engine disposal (max_retries=5 for write).
    🔥 FIX Jan 3, 2026: Added app.app_context() wrapper to ensure database context is available.
    """
    from sqlalchemy import text
    from production_logger import prod_log
    from models import app
    
    def _do_update():
        # 🔥 FIX Dec 10, 2025: Clear any poisoned transaction state BEFORE querying
        # PostgreSQL transactions become "poisoned" after any error - all subsequent
        # queries fail with "current transaction is aborted" until rollback()
        try:
            db.session.rollback()
        except Exception:
            pass  # Ignore if no transaction to rollback
            
        logger.error(f"📊 [TRACE] _update_token_performance CALLED for {token_address}")
        logger.info(f"📊 [TOKEN PERFORMANCE] Starting auto-update for {token_address}")
        
        # Get all exits for this token (including AI learning fields)
        # 🔥 FIX Dec 4, 2025: Added entry_ai_confidence to query for AI learning in token_performance
        exits_query = text("""
            SELECT 
                token_name,
                token_symbol,
                entry_timestamp,
                entry_price,
                entry_market_cap,
                entry_liquidity,
                entry_social_score,
                entry_tweet_count,
                entry_unique_users,
                entry_volume_24h,
                entry_age_hours,
                entry_conviction_score,
                signal_category,
                exit_timestamp,
                exit_price,
                exit_market_cap,
                exit_roi_pct,
                exit_type,
                ai_exit_reasoning,
                percent_to_exit,
                hours_held,
                max_roi_pct,
                entry_ai_confidence
            FROM exit_signals
            WHERE token_address = :addr
                ORDER BY exit_timestamp ASC
            """)
        
        exits = db.session.execute(exits_query, {"addr": token_address}).fetchall()
        
        if not exits:
            logger.warning(f"⚠️ [TOKEN PERFORMANCE] No exits found for {token_address}")
            return
        
        logger.info(f"📊 [TOKEN PERFORMANCE] Found {len(exits)} exit(s) for {token_address}")
        
        # Get token info from first exit (with AI learning fields)
        first_exit = exits[0]
        token_name = first_exit[0]
        token_symbol = first_exit[1]
        entry_timestamp = first_exit[2]
        entry_price = first_exit[3]
        entry_market_cap = first_exit[4]
        entry_liquidity = first_exit[5]
        entry_social_score = first_exit[6]
        entry_tweet_count = first_exit[7]
        entry_unique_users = first_exit[8]
        entry_volume_24h = first_exit[9]
        entry_age_hours = first_exit[10]
        entry_conviction_score = first_exit[11]
        signal_category = first_exit[12]
        # 🔥 FIX Dec 4, 2025: Extract entry_ai_confidence for token_performance AI learning
        entry_ai_confidence = first_exit[22] if len(first_exit) > 22 else None
        
        # 🆕 Dec 8, 2025: Fetch breakdown data from SignalHistory for AI learning persistence
        # 🔥 FIX Dec 8, 2025: Use monitoring_session_id to link exit to correct entry signal
        similarity_breakdown = None
        conviction_breakdown = None
        try:
            import json
            from datetime import timedelta
            
            # STRATEGY 1: Get monitoring_session_id from first exit's linked SignalHistory
            # This is the most reliable method - uses the session ID from the exit record
            first_exit_session_id = None
            exit_signal_query = text("""
                SELECT monitoring_session_id FROM exit_signals 
                WHERE token_address = :addr 
                ORDER BY exit_timestamp ASC LIMIT 1
            """)
            exit_result = db.session.execute(exit_signal_query, {"addr": token_address}).fetchone()
            if exit_result and exit_result[0]:
                first_exit_session_id = exit_result[0]
            
            # 🔍 DEBUG Dec 9: Log session ID lookup result
            logger.error(f"🔍 [AI LINK DEBUG] Token: {token_name}, first_exit_session_id: {first_exit_session_id}")
            
            signal_record = None
            
            # Try to find by monitoring_session_id first (most reliable)
            if first_exit_session_id:
                signal_record = SignalHistory.query.filter_by(
                    token_address=token_address,
                    monitoring_session_id=first_exit_session_id
                ).filter(
                    SignalHistory.signal_type == 'BUY'
                ).first()
                # 🔍 DEBUG Dec 9: Log if signal found via session ID
                logger.error(f"🔍 [AI LINK DEBUG] Signal via session_id: {'FOUND' if signal_record else 'NOT FOUND'}")
            
            # Fallback: Time window match ONLY if we have exactly 1 BUY signal for this token
            # This prevents cross-session contamination for multi-cycle tokens
            if not signal_record:
                # Count how many entry signals exist for this token
                entry_count = SignalHistory.query.filter_by(
                    token_address=token_address
                ).filter(
                    SignalHistory.signal_type == 'BUY'
                ).count()
                
                if entry_count == 1:
                    # Single entry - safe to use time window fallback
                    time_window = timedelta(minutes=10)
                    signal_record = SignalHistory.query.filter_by(
                        token_address=token_address
                    ).filter(
                        SignalHistory.signal_type == 'BUY',
                        SignalHistory.created_at >= entry_timestamp - time_window,
                        SignalHistory.created_at <= entry_timestamp + time_window
                    ).first()
                elif entry_count > 1:
                    # Multiple entry cycles - skip fallback to prevent cross-session contamination
                    logger.warning(f"⚠️ [TOKEN PERFORMANCE] Token {token_address} has {entry_count} entry cycles - skipping fallback to prevent cross-session contamination")
            
            # Final log if no match
            if not signal_record:
                logger.warning(f"⚠️ [TOKEN PERFORMANCE] No matching SignalHistory for {token_address} - breakdowns will be null")
            else:
                # 🔍 DEBUG Dec 9: Log what we found
                logger.error(f"🔍 [AI LINK DEBUG] Found SignalHistory ID={signal_record.id}, has similarity_breakdown: {signal_record.similarity_breakdown is not None}")
            
            if signal_record:
                # Deserialize JSON strings to dicts for downstream use
                if signal_record.similarity_breakdown:
                    try:
                        raw_breakdown = signal_record.similarity_breakdown
                        logger.error(f"🔍 [JSON DEBUG] similarity_breakdown raw type: {type(raw_breakdown).__name__}, len: {len(raw_breakdown) if isinstance(raw_breakdown, str) else 'N/A'}")
                        similarity_breakdown = json.loads(raw_breakdown) if isinstance(raw_breakdown, str) else raw_breakdown
                        logger.error(f"🔍 [JSON DEBUG] After json.loads: type={type(similarity_breakdown).__name__}, keys={list(similarity_breakdown.keys())[:3] if isinstance(similarity_breakdown, dict) else 'not_dict'}")
                    except (json.JSONDecodeError, TypeError) as json_err:
                        logger.error(f"🔍 [JSON DEBUG] json.loads FAILED: {json_err}")
                        similarity_breakdown = None
                if signal_record.conviction_breakdown:
                    try:
                        conviction_breakdown = json.loads(signal_record.conviction_breakdown) if isinstance(signal_record.conviction_breakdown, str) else signal_record.conviction_breakdown
                    except (json.JSONDecodeError, TypeError):
                        conviction_breakdown = None
                        
                # 🆕 Dec 8, 2025: Extract additional AI learning fields from SignalHistory
                entry_signal_type = getattr(signal_record, 'signal_type', None)
                entry_lifecycle_stage = getattr(signal_record, 'lifecycle_stage', None)
                entry_trend_direction = getattr(signal_record, 'trend_direction', None)
                
                # Pattern matching data from SignalHistory
                similarity_score_val = getattr(signal_record, 'similarity_score', None)
                pattern_match_count_val = getattr(signal_record, 'pattern_match_count', None)
                historical_win_rate_val = getattr(signal_record, 'historical_win_rate', None)
                # 🔥 FIX Dec 9, 2025: Add similarity_category_matches for 100% data persistence
                similarity_category_matches_val = getattr(signal_record, 'similarity_category_matches', None)
                
                # 🔥 FIX Dec 9, 2025: Fetch chart pattern data from EntryChartPatterns table
                # These fields are NOT stored in SignalHistory - they're in EntryChartPatterns!
                entry_trend_score = None
                entry_chart_pattern = None
                entry_chart_formation = None
                entry_rsi_signal_val = None
                entry_position_val = None
                entry_primary_signal_val = None
                
                try:
                    from models import EntryChartPatterns
                    # Find the entry chart pattern record for this token around the signal time
                    entry_pattern = EntryChartPatterns.query.filter_by(
                        token_address=token_address
                    ).filter(
                        EntryChartPatterns.signal_type == 'BUY'
                    ).order_by(EntryChartPatterns.signal_timestamp.desc()).first()
                    
                    if entry_pattern:
                        entry_trend_score = getattr(entry_pattern, 'trend_score', None)
                        entry_chart_pattern = getattr(entry_pattern, 'candlestick_pattern', None)
                        entry_chart_formation = getattr(entry_pattern, 'chart_formation', None)
                        entry_rsi_signal_val = getattr(entry_pattern, 'rsi_signal', None)
                        entry_position_val = getattr(entry_pattern, 'entry_position', None)
                        entry_primary_signal_val = getattr(entry_pattern, 'formation_signal', None)
                        logger.info(f"✅ [TOKEN PERFORMANCE] Found EntryChartPatterns data for {token_address}")
                    else:
                        logger.warning(f"⚠️ [TOKEN PERFORMANCE] No EntryChartPatterns found for {token_address}")
                except Exception as ecp_error:
                    logger.warning(f"⚠️ [TOKEN PERFORMANCE] Could not fetch EntryChartPatterns: {ecp_error}")
        except Exception as e:
            logger.warning(f"⚠️ [TOKEN PERFORMANCE] Could not fetch breakdown data: {e}")
        
        # Set defaults for fields not found in SignalHistory
        entry_signal_type = locals().get('entry_signal_type')
        entry_lifecycle_stage = locals().get('entry_lifecycle_stage')
        entry_trend_direction = locals().get('entry_trend_direction')
        entry_trend_score = locals().get('entry_trend_score')
        entry_chart_pattern = locals().get('entry_chart_pattern')
        entry_chart_formation = locals().get('entry_chart_formation')
        entry_rsi_signal_val = locals().get('entry_rsi_signal_val')
        entry_position_val = locals().get('entry_position_val')
        entry_primary_signal_val = locals().get('entry_primary_signal_val')
        similarity_score_val = locals().get('similarity_score_val')
        pattern_match_count_val = locals().get('pattern_match_count_val')
        historical_win_rate_val = locals().get('historical_win_rate_val')
        # 🔥 FIX Dec 9, 2025: Add similarity_category_matches for 100% data persistence
        similarity_category_matches_val = locals().get('similarity_category_matches_val')
        
        # 🔥 VALIDATION LAYER: Validate entry metrics before using them
        from validators.metrics import validate_before_db_write
        
        entry_metrics = {
            'market_cap': entry_market_cap,
            'price': entry_price,
        }
        
        if not validate_before_db_write(entry_metrics, 'token_performance', token_name, allow_placeholders=True):
            logger.error(f"🚫 VALIDATION FAILED - Skipping token_performance update for {token_name}")
            return
        
        # Calculate max ROI across all exits
        max_roi_pct = max((e[21] or e[16] or 0) for e in exits)
        
        # Calculate total time held (entry to last exit)
        last_exit_timestamp = exits[-1][13]
        total_time_held_hours = (last_exit_timestamp - entry_timestamp).total_seconds() / 3600
        
        # Prepare ALL exit data (including final SELL if exists)
        all_exits = []
        for idx, exit_row in enumerate(exits):
            all_exits.append({
                'timestamp': exit_row[13],
                'price': exit_row[14],
                'market_cap': exit_row[15],
                'roi_pct': exit_row[16],
                'type': exit_row[17],
                'reason': exit_row[18],
                'percent_sold': exit_row[19],
                'hours_held': exit_row[20]
            })
            
            # Calculate weighted ROI and $10 investment return
            # 🔥 CRITICAL FIX: percent_to_exit is % of REMAINING position, not original!
            # Example: $10 entry → +80% ROI (position=$18) → sell 50% ($9) → +100% ROI (0.5 position=$10) → sell 70% ($7)
            # NOTE: ROI is always from ENTRY price, not from last sale price!
            total_weighted_roi = 0
            total_weight = 0
            investment_10_return = 0
            remaining_position_fraction = 1.0  # Track what % of original position we still hold (1.0 = 100%)
            
            for ed in all_exits:
                percent_sold = ed.get('percent_sold') or 0
                roi_pct = ed.get('roi_pct') or 0
                
                if percent_sold > 0:
                    # At this ROI, the FULL original $10 position would be worth:
                    full_position_value = 10.0 * (1 + roi_pct / 100.0)
                    
                    # We sell percent_sold% of REMAINING position
                    # Our remaining position is remaining_position_fraction of the full position
                    position_value_we_have = full_position_value * remaining_position_fraction
                    sold_value = position_value_we_have * (percent_sold / 100.0)
                    investment_10_return += sold_value
                    
                    # 🔥 CRITICAL: Calculate what fraction of ORIGINAL position this sale represents
                    # Example: If we sell 70% of remaining 50%, that's 0.70 × 0.50 = 0.35 of original
                    sold_fraction_of_original = remaining_position_fraction * (percent_sold / 100.0)
                    
                    # Update remaining position fraction
                    remaining_position_fraction *= (1 - percent_sold / 100.0)
                    
                    # Weighted ROI calculation (using fraction of ORIGINAL position as weight)
                    total_weighted_roi += roi_pct * sold_fraction_of_original
                    total_weight += sold_fraction_of_original
            
            # Add any remaining position at last known ROI (if we didn't sell 100%)
            # Edge cases:
            # - If final exit was 100%, remaining_position_fraction = 0, skip this
            # - If no exits yet, remaining_position_fraction = 1.0, use 0% ROI (still at entry)
            if remaining_position_fraction > 0.001:  # Small epsilon to handle floating point errors
                if all_exits:
                    # Use last exit's ROI to value remaining position
                    last_roi = all_exits[-1].get('roi_pct', 0)
                else:
                    # No exits yet - still holding at entry price (0% ROI)
                    last_roi = 0
                
                full_position_value = 10.0 * (1 + last_roi / 100.0)
                remaining_value = full_position_value * remaining_position_fraction
                investment_10_return += remaining_value
            
            # Final weighted ROI
            if total_weight > 0:
                total_roi_pct = total_weighted_roi / total_weight
            else:
                # If no percent_sold data, use simple average
                total_roi_pct = sum(ed.get('roi_pct', 0) for ed in all_exits) / len(all_exits)
            
            # For display: use first 3 exits only
            exit_data = all_exits[:3]
            
            # Determine outcome category
            if total_roi_pct < 0:
                outcome_category = 'FAILURE'
            elif total_roi_pct < 60:
                outcome_category = 'LOW_PERFORMER'
            else:
                outcome_category = 'SUCCESSFUL'
            
            # Check if record exists
            existing = TokenPerformance.query.filter_by(token_address=token_address).first()
            
            if existing:
                # Update existing record (including AI learning fields)
                existing.token_name = token_name
                existing.token_symbol = token_symbol
                existing.entry_timestamp = entry_timestamp
                existing.entry_market_cap = entry_market_cap
                existing.entry_price = entry_price
                existing.entry_liquidity = entry_liquidity
                existing.entry_social_score = entry_social_score
                existing.entry_tweet_count = entry_tweet_count
                existing.entry_unique_users = entry_unique_users
                existing.entry_volume_24h = entry_volume_24h
                existing.entry_age_hours = entry_age_hours
                existing.conviction_score = entry_conviction_score
                existing.signal_category = signal_category
                existing.total_time_held_hours = total_time_held_hours
                existing.total_roi_pct = total_roi_pct
                # 🔥 FIX Dec 7, 2025: Removed ai_confidence (doesn't exist in model) - use entry_confidence only
                existing.entry_confidence = entry_ai_confidence
                existing.max_roi_pct = max_roi_pct
                existing.investment_10_return = investment_10_return
                existing.outcome_category = outcome_category
                # 🆕 Dec 8, 2025: Persist AI learning breakdown data (re-serialize dicts to JSON strings)
                if similarity_breakdown is not None:
                    existing.similarity_breakdown = json.dumps(similarity_breakdown) if isinstance(similarity_breakdown, dict) else similarity_breakdown
                if conviction_breakdown is not None:
                    existing.conviction_breakdown = json.dumps(conviction_breakdown) if isinstance(conviction_breakdown, dict) else conviction_breakdown
                
                # 🆕 Dec 8, 2025: Add missing AI learning fields from SignalHistory
                if entry_signal_type:
                    existing.signal_type = entry_signal_type
                if entry_lifecycle_stage:
                    existing.lifecycle_stage_at_entry = entry_lifecycle_stage
                if entry_trend_direction:
                    existing.trend_direction_at_entry = entry_trend_direction
                if entry_trend_score is not None:
                    existing.trend_score_at_entry = entry_trend_score
                if entry_chart_pattern:
                    existing.entry_candlestick_pattern = entry_chart_pattern
                if entry_chart_formation:
                    existing.entry_chart_formation = entry_chart_formation
                if entry_rsi_signal_val:
                    existing.entry_rsi_signal = entry_rsi_signal_val
                if entry_position_val:
                    existing.entry_position = entry_position_val
                if entry_primary_signal_val:
                    existing.entry_primary_signal = entry_primary_signal_val
                if similarity_score_val is not None:
                    existing.similarity_score = similarity_score_val
                if pattern_match_count_val is not None:
                    existing.pattern_match_count = pattern_match_count_val
                if historical_win_rate_val is not None:
                    existing.historical_win_rate = historical_win_rate_val
                
                # Update exits
                for idx, ed in enumerate(exit_data, 1):
                    if idx == 1:
                        existing.exit1_timestamp = ed.get('timestamp')
                        existing.exit1_market_cap = ed.get('market_cap')
                        existing.exit1_price = ed.get('price')
                        existing.exit1_roi_pct = ed.get('roi_pct')
                        existing.exit1_type = ed.get('type')
                        existing.exit1_reason = ed.get('reason')
                        existing.exit1_percent_sold = ed.get('percent_sold')
                    elif idx == 2:
                        existing.exit2_timestamp = ed.get('timestamp')
                        existing.exit2_market_cap = ed.get('market_cap')
                        existing.exit2_price = ed.get('price')
                        existing.exit2_roi_pct = ed.get('roi_pct')
                        existing.exit2_type = ed.get('type')
                        existing.exit2_reason = ed.get('reason')
                        existing.exit2_percent_sold = ed.get('percent_sold')
                    elif idx == 3:
                        existing.exit3_timestamp = ed.get('timestamp')
                        existing.exit3_market_cap = ed.get('market_cap')
                        existing.exit3_price = ed.get('price')
                        existing.exit3_roi_pct = ed.get('roi_pct')
                        existing.exit3_type = ed.get('type')
                        existing.exit3_reason = ed.get('reason')
                        existing.exit3_percent_sold = ed.get('percent_sold')
            else:
                # Create new record (including AI learning fields)
                # 🔥 FIX Dec 7, 2025: Removed ai_confidence (doesn't exist in model) - use entry_confidence only
                # 🔍 DEBUG Dec 9: Log what AI learning data we're about to save
                logger.error(f"🔍 [AI SAVE DEBUG] Creating TokenPerformance for {token_name}")
                logger.error(f"🔍 [AI SAVE DEBUG] similarity_breakdown: {type(similarity_breakdown)}, is_none: {similarity_breakdown is None}")
                logger.error(f"🔍 [AI SAVE DEBUG] pattern_match_count: {pattern_match_count_val}, similarity_score: {similarity_score_val}")
                logger.error(f"🔍 [AI SAVE DEBUG] entry_confidence: {entry_ai_confidence}, conviction: {entry_conviction_score}")
                new_record = TokenPerformance(
                    token_address=token_address,
                    token_name=token_name,
                    token_symbol=token_symbol,
                    entry_timestamp=entry_timestamp,
                    entry_market_cap=entry_market_cap,
                    entry_price=entry_price,
                    entry_liquidity=entry_liquidity,
                    entry_social_score=entry_social_score,
                    entry_tweet_count=entry_tweet_count,
                    entry_unique_users=entry_unique_users,
                    entry_volume_24h=entry_volume_24h,
                    entry_age_hours=entry_age_hours,
                    conviction_score=entry_conviction_score,
                    signal_category=signal_category,
                    total_time_held_hours=total_time_held_hours,
                    total_roi_pct=total_roi_pct,
                    max_roi_pct=max_roi_pct,
                    investment_10_return=investment_10_return,
                    outcome_category=outcome_category,
                    entry_confidence=entry_ai_confidence,
                    # 🆕 Dec 8, 2025: AI learning breakdown data (serialize dicts to JSON strings)
                    similarity_breakdown=json.dumps(similarity_breakdown) if isinstance(similarity_breakdown, dict) else similarity_breakdown,
                    conviction_breakdown=json.dumps(conviction_breakdown) if isinstance(conviction_breakdown, dict) else conviction_breakdown,
                    # 🆕 Dec 8, 2025: Additional AI learning fields from SignalHistory
                    signal_type=entry_signal_type,
                    lifecycle_stage_at_entry=entry_lifecycle_stage,
                    trend_direction_at_entry=entry_trend_direction,
                    trend_score_at_entry=entry_trend_score,
                    entry_candlestick_pattern=entry_chart_pattern,
                    entry_chart_formation=entry_chart_formation,
                    entry_rsi_signal=entry_rsi_signal_val,
                    entry_position=entry_position_val,
                    entry_primary_signal=entry_primary_signal_val,
                    similarity_score=similarity_score_val,
                    pattern_match_count=pattern_match_count_val,
                    historical_win_rate=historical_win_rate_val,
                    # 🔥 FIX Dec 9, 2025: Add similarity_category_matches for 100% data persistence
                    similarity_category_matches=similarity_category_matches_val
                )
                
                # Add exits
                for idx, ed in enumerate(exit_data, 1):
                    if idx == 1:
                        new_record.exit1_timestamp = ed.get('timestamp')
                        new_record.exit1_market_cap = ed.get('market_cap')
                        new_record.exit1_price = ed.get('price')
                        new_record.exit1_roi_pct = ed.get('roi_pct')
                        new_record.exit1_type = ed.get('type')
                        new_record.exit1_reason = ed.get('reason')
                        new_record.exit1_percent_sold = ed.get('percent_sold')
                    elif idx == 2:
                        new_record.exit2_timestamp = ed.get('timestamp')
                        new_record.exit2_market_cap = ed.get('market_cap')
                        new_record.exit2_price = ed.get('price')
                        new_record.exit2_roi_pct = ed.get('roi_pct')
                        new_record.exit2_type = ed.get('type')
                        new_record.exit2_reason = ed.get('reason')
                        new_record.exit2_percent_sold = ed.get('percent_sold')
                    elif idx == 3:
                        new_record.exit3_timestamp = ed.get('timestamp')
                        new_record.exit3_market_cap = ed.get('market_cap')
                        new_record.exit3_price = ed.get('price')
                        new_record.exit3_roi_pct = ed.get('roi_pct')
                        new_record.exit3_type = ed.get('type')
                        new_record.exit3_reason = ed.get('reason')
                        new_record.exit3_percent_sold = ed.get('percent_sold')
                
                db.session.add(new_record)
                logger.error(f"📊 [TRACE] Added new TokenPerformance record for {token_name}")
            
            db.session.commit()
            logger.error(f"✅ [TRACE] db.session.commit() completed for token_performance")
            logger.info(f"✅ [TOKEN PERFORMANCE] Successfully committed performance data for {token_name}")
            
            # Alert production logger on success
            prod_log.info(
                event_type='token_performance_updated',
                message=f"token_performance updated for {token_name}",
                token_address=token_address,
                token_name=token_name,
                details={
                    'total_roi_pct': total_roi_pct,
                    'max_roi_pct': max_roi_pct,
                    'outcome_category': outcome_category,
                    'num_exits': len(exits)
                }
            )
                
    def _run_update_with_context():
        """
        🔥 FIX Jan 3, 2026: Thin context-aware wrapper for _do_update.
        Ensures _do_update always runs inside a Flask app context.
        This fixes "Working outside of application context" errors on first attempt.
        """
        import flask
        if flask.has_app_context():
            logger.debug(f"📊 [TOKEN PERFORMANCE] Already in app context, calling _do_update directly")
            return _do_update()
        else:
            logger.info(f"📊 [TOKEN PERFORMANCE] Opening app context for _do_update")
            with app.app_context():
                return _do_update()
    
    try:
        # Use centralized retry with max_retries=5 (write operation)
        # 🔥 FIX Jan 3, 2026: Use context-aware wrapper instead of _do_update directly
        _db_retry_with_engine_refresh(_run_update_with_context, f"token_performance_update_{token_address[:8]}", max_retries=5)
    except Exception as e:
        # All retries failed - log error but don't crash the program
        logger.error(f"🚨 [TOKEN PERFORMANCE] All retries exhausted for {token_address}: {e}")
        prod_log.error(
            event_type='token_performance_failed',
            message=f"token_performance update failed after retries",
            token_address=token_address,
            details={'error_type': type(e).__name__, 'error': str(e)}
        )
        # Don't raise - log error but allow program to continue
        logger.warning(f"⚠️ [TOKEN PERFORMANCE] Continuing despite failure - data loss for {token_address}")


def _save_exit_sr_feedback(token_data: Dict, exit_signal_id: int, exit_type: str, roi_percent: float) -> bool:
    """
    📊 S/R LEARNING: Save exit decision with resistance/support context to exit_sr_feedback table.
    This enables AI learning from S/R-based exit decisions.
    
    Dec 24, 2025: Created to fix empty exit_sr_feedback table issue.
    """
    try:
        from models import app, db
        import json
        
        token_name = token_data.get('name', 'Unknown')
        token_address = token_data.get('address', '')
        
        # Get resistance decision from token_data (set by ai_exit_decision_engine.py)
        resistance_decision = token_data.get('resistance_decision', {})
        
        # Get resistance level and proximity
        resistance_level = token_data.get('resistance_level', 0)
        resistance_proximity = token_data.get('resistance_proximity', 'unknown')
        resistance_type = token_data.get('resistance_type', 'unknown')
        resistance_score = token_data.get('resistance_score', 0)
        
        # Build decision_taken string
        sr_action = resistance_decision.get('action', 'NONE')
        decision_taken = f"{exit_type}_{sr_action}"  # e.g., "TP_partial_PARTIAL_TP" or "SELL_NONE"
        
        # Build notes JSONB with full context
        notes = {
            'token_address': token_address,
            'token_name': token_name,
            'exit_type': exit_type,
            'roi_at_exit': roi_percent,
            'resistance_decision': resistance_decision,
            'resistance_proximity': resistance_proximity,
            'resistance_type': resistance_type,
            'resistance_score': resistance_score,
            'support_proximity': token_data.get('support_proximity', 'unknown'),
            'support_level': token_data.get('support_level', 0),
            'dump_from_ath_pct': token_data.get('dump_from_ath_pct', 0),
            'trend_direction': token_data.get('trend_direction', 'unknown'),
            'momentum': resistance_decision.get('momentum', 0),
            'volume_profile': token_data.get('volume_profile', 'unknown')
        }
        
        def _do_sr_feedback_write():
            with app.app_context():
                from sqlalchemy import text
                
                insert_sql = text("""
                    INSERT INTO exit_sr_feedback 
                    (exit_signal_id, level_price, decision_taken, notes, created_at)
                    VALUES (:exit_signal_id, :level_price, :decision_taken, :notes, NOW())
                """)
                
                db.session.execute(insert_sql, {
                    'exit_signal_id': exit_signal_id,
                    'level_price': float(resistance_level) if resistance_level else 0,
                    'decision_taken': decision_taken[:30],  # VARCHAR(30) limit
                    'notes': json.dumps(notes)
                })
                db.session.commit()
                
                logger.info(f"📊 [SR FEEDBACK] Saved S/R exit feedback for {token_name}: "
                           f"action={sr_action}, proximity={resistance_proximity}, "
                           f"exit_signal_id={exit_signal_id}")
        
        _db_retry_with_engine_refresh(_do_sr_feedback_write, f"sr_feedback_{exit_signal_id}", max_retries=3)
        return True
        
    except Exception as e:
        logger.error(f"⚠️ [SR FEEDBACK] Failed to save S/R feedback for {token_data.get('name', 'Unknown')}: {e}")
        return False


def _clean_buy_reasoning(ai_reasoning: str, token_data: Dict) -> str:
    """
    Produce a clean, bullish-context reasoning string for BUY signal Telegram messages.

    The conviction system sometimes leaks rejection language into ai_reasoning
    (e.g. "❌ REJECTED (40% confidence - too risky) / Why catcoin failed:...")
    even when the signal is ultimately sent. This helper detects that and rebuilds
    a proper bullish summary from the token's actual indicators instead.

    Mar 2026: Prepends confirmed chart pattern name (from BullishPatternDetector)
    when available, so users see e.g. "Ascending triangle breaking out — ignition 72/100, ..."
    """
    import re

    # ── Build pattern prefix (new Mar 2026) ──────────────────────────────────
    pattern_prefix = ""
    confirmed_pattern = token_data.get('confirmed_pattern')
    pattern_stage = token_data.get('pattern_stage', 'none')
    pattern_confidence = int(token_data.get('pattern_confidence', 0) or 0)

    # Stage 1 reclassification prefix: surface reversal context for BUY signals
    # e.g. "Shakeout reversal confirmed (bounce +12%, vol 2.1x) — Ascending Triangle..."
    _stage_rc_reason = token_data.get('stage_reclassification_reason', '')
    if _stage_rc_reason and not confirmed_pattern:
        _clean_rc = _stage_rc_reason.split(':')[-1].strip() if ':' in _stage_rc_reason else _stage_rc_reason
        pattern_prefix = f"Stage reversal: {_clean_rc} — "

    if confirmed_pattern and pattern_stage not in ('none', 'forming'):
        _stage_labels = {
            'confirmed': 'confirmed',
            'breaking': 'breaking out',
        }
        _stage_txt = _stage_labels.get(pattern_stage, pattern_stage)
        _pat_display = confirmed_pattern.replace('_', ' ').title()
        _conf_txt = f" ({pattern_confidence}% conf)" if pattern_confidence > 0 else ""
        pattern_prefix = f"{_pat_display} {_stage_txt}{_conf_txt} — "
    elif confirmed_pattern and pattern_stage == 'forming':
        _pat_display = confirmed_pattern.replace('_', ' ').title()
        pattern_prefix = f"{_pat_display} forming — "

    # Detect rejection language leaking into buy signals
    rejection_markers = ['rejected', 'too risky', 'why ', ' failed', '❌', 'confidence - too', 'not approved']
    has_rejection = not ai_reasoning or any(m in ai_reasoning.lower() for m in rejection_markers)

    if not has_rejection:
        # Clean up markdown bold markers and cap length for readability
        clean = re.sub(r'\*+', '', ai_reasoning).strip()
        clean = clean[:200] + '...' if len(clean) > 200 else clean
        return pattern_prefix + clean

    # Rebuild from real token indicators
    parts = []

    trendline_active = (
        token_data.get('trendline_active')
        or token_data.get('has_bullish_trendline')
        or (token_data.get('chart_data') or {}).get('has_bullish_trendline', False)
    )
    if trendline_active:
        parts.append("ascending trendline confirmed")

    ignition_score = float(token_data.get('ignition_score', 0) or 0)
    if ignition_score >= 70:
        parts.append(f"strong ignition ({ignition_score:.0f}/100)")
    elif ignition_score >= 50:
        parts.append(f"solid ignition ({ignition_score:.0f}/100)")

    market_cap = float(token_data.get('market_cap', 1) or 1)
    volume_5min = float(token_data.get('volume_5min', 0) or 0)
    if volume_5min > 0 and market_cap > 0:
        vol_mc_pct = (volume_5min / market_cap) * 100
        if vol_mc_pct >= 3:
            parts.append(f"strong 5m volume ({vol_mc_pct:.1f}% of MC)")

    entry_mode = token_data.get('ignition_entry_mode', token_data.get('entry_mode', ''))
    if entry_mode == 'MODE_A':
        parts.append("breakout-ready structure")

    structure_type = str(token_data.get('structure_type', ''))
    if 'ACCUM' in structure_type.upper():
        parts.append("accumulation pattern")

    pressure_score = int(token_data.get('pressure_score', 0) or 0)
    if pressure_score >= 70 and not parts:
        parts.append(f"high pressure score ({pressure_score}/100)")

    if parts:
        return pattern_prefix + "Bullish setup: " + ", ".join(parts) + "."

    age_hours = float(token_data.get('age_hours', 0) or 0)
    return (
        pattern_prefix +
        f"Multi-factor AI consensus approved: {age_hours:.0f}h token with confirmed "
        f"bullish structure at optimal entry point."
    )


def _clean_tp_reason(reason: str) -> str:
    """Strip internal log prefixes from TP reason strings for user-facing Telegram messages."""
    if not reason:
        return "Target achieved"
    import re
    # Strip "AI Partial Exit (X%): " prefix
    reason = re.sub(r'^AI (?:Partial|Full) Exit \([^)]+\):\s*', '', reason)
    # Strip "🎯 LAYERED EXIT: [MODE_X] AUTOPILOT " prefix (with brackets)
    reason = re.sub(r'🎯 LAYERED EXIT:\s*\[MODE_[A-Z]\]\s*AUTOPILOT\s*', '', reason)
    # Strip "🎯 LAYERED EXIT: [MODE_X] " prefix (with brackets, without AUTOPILOT)
    reason = re.sub(r'🎯 LAYERED EXIT:\s*\[MODE_[A-Z]\]\s*', '', reason)
    # Strip "MODE_X WORD SKIM: " prefix (no brackets — e.g. "MODE_C SAFETY SKIM: ...")
    reason = re.sub(r'\bMODE_[A-Z]\s+\w+\s+SKIM:\s*', '', reason)
    # Strip "MODE_X AUTOPILOT: " or "MODE_X SAFETY: " style prefixes
    reason = re.sub(r'\bMODE_[A-Z]\s+\w+:\s*', '', reason)
    # Strip trailing " → TP1" / " → TP2" markers (internal log artifact)
    reason = re.sub(r'\s*→\s*TP\d+\b', '', reason)
    # Strip "(structure dictates rest)" parenthetical
    reason = re.sub(r'\s*\(structure dictates rest\)', '', reason, flags=re.IGNORECASE)
    # Reformat "TP1: ROI +32% >= 30% → DYNAMIC_SKIM (40%)" → "TP1: +32% ROI → 40% exit (dynamic)"
    match = re.match(r'(TP\d):\s*ROI\s*([+-]?\d+\.?\d*)%.*?→\s*DYNAMIC_SKIM\s*\((\d+)%\)', reason)
    if match:
        tp_label, roi_raw, exit_pct = match.groups()
        roi_abs = abs(float(roi_raw))
        return f"{tp_label}: +{roi_abs:.1f}% ROI → {exit_pct}% exit (dynamic)"
    # Reformat "TP1: ROI +32% >= 30% → FULL_EXIT" style
    match = re.match(r'(TP\d):\s*ROI\s*([+-]?\d+\.?\d*)%.*?→\s*FULL_EXIT', reason)
    if match:
        tp_label, roi_raw = match.groups()
        roi_abs = abs(float(roi_raw))
        return f"{tp_label}: +{roi_abs:.1f}% ROI → full exit"
    return reason.strip()


def _record_exit_to_database(token_data: Dict, exit_type: str, roi_percent: float, 
                             entry_signal_type: str = "UNKNOWN", hours_held: Optional[float] = None,
                             max_roi: Optional[float] = None, pattern_analysis: Optional[Dict] = None,
                             ai_reasoning: Optional[str] = None, exit_score_result: Optional[Dict] = None,
                             tp_sequence: Optional[int] = None,
                             stop_mode: Optional[str] = None,
                             structure_type: Optional[str] = None,
                             ignition_score: Optional[int] = None,
                             exit_reason_detail: Optional[str] = None) -> Tuple[bool, Optional[int]]:
    """
    🔥 DATABASE PERSISTENCE: Record exit signal to PostgreSQL for AI learning.
    This data is critical for training the exit strategy AI.
    Now also saves exit chart patterns for pattern learning.
    
    🔥 FIX: Now uses retry wrapper to handle connection timeouts.
    🎯 FIX TP NUMBERING BUG: Accepts tp_sequence (1, 2, or 3) to fix Telegram display bug
    """
    # CRITICAL BUG FIX: Write-time validation to prevent database corruption
    # Ensure exit_type is ALWAYS populated before database write
    if not exit_type or exit_type.strip() == '':
        raise ValueError(f"FATAL: exit_type is required but got '{exit_type}' for token {token_data.get('address', 'UNKNOWN')[:8]}... - This would violate database constraint and corrupt AI learning data!")
    token_name = token_data.get('name', 'Unknown')
    token_address = token_data.get('address', '')
    
    # 🔥 ENHANCED LOGGING: Log attempt with full details
    logger.error(f"🔥 [FUNCTION ENTRY] _record_exit_to_database CALLED for {token_name}, exit_type={exit_type}")
    logger.info(f"💾 [DATABASE EXIT WRITE ATTEMPT] Token: {token_name}, Type: {exit_type}, ROI: {roi_percent:.1f}%")
    
    # 🔥 DEBUG: Log ALL token_data fields to diagnose SELL vs TAKE_PROFIT difference
    logger.error(f"🔍 [SELL DEBUG] token_data fields: {list(token_data.keys())}")
    logger.error(f"🔍 [SELL DEBUG] entry_price={token_data.get('entry_price')}, entry_market_cap={token_data.get('entry_market_cap')}, price={token_data.get('price')}")
    logger.error(f"🔍 [SELL DEBUG] max_roi={max_roi}, hours_held={hours_held}, tp_sequence={tp_sequence}")
    
    # Format optional values safely (can't use ternary in f-string format spec)
    max_roi_display = f"{max_roi:.1f}" if max_roi is not None else "N/A"
    hours_held_display = f"{hours_held:.1f}" if hours_held is not None else "N/A"
    logger.info(f"💾 [DATABASE EXIT DATA] Address: {token_address}, Max ROI: {max_roi_display}%, Hours: {hours_held_display}h")
    logger.info(f"💾 [DATABASE EXIT REASONING] AI Reasoning: {ai_reasoning[:100] if ai_reasoning else 'N/A'}...")
    
    # 🔥🔥🔥 CRITICAL FIX Jan 6, 2026: RESTORED app.app_context() wrapper!
    # The Nov 29 "fix" that removed nested app.app_context() BROKE database writes
    # because callers (TokenMonitoringManager async tasks) don't have Flask context.
    # This caused exit_signals & token_performance to stop updating since Nov 16, 2025.
    def _do_exit_write():
        try:
            # Log database connection info
            db_engine = db.engine
            db_url_masked = str(db_engine.url).split('@')[1] if '@' in str(db_engine.url) else 'unknown'
            logger.info(f"💾 [DATABASE CONNECTION] Writing exit to: {db_url_masked}")
            
            # 🔥 VALIDATION LAYER: Validate metrics before database write
            from validators.metrics import validate_before_db_write
            
            metrics_to_validate = {
                'market_cap': token_data.get('market_cap'),
                'price': token_data.get('price'),
                'entry_market_cap': token_data.get('entry_market_cap'),
                'entry_price': token_data.get('entry_price'),
                'roi_pct': roi_percent,
            }
            
            if not validate_before_db_write(metrics_to_validate, 'exit_signals', token_name, allow_placeholders=True):
                logger.error(f"🚫 VALIDATION FAILED - Blocking exit signal write for {token_name}")
                return False
            
            # Determine outcome category
            if roi_percent >= 30:
                outcome = "WIN"
            elif roi_percent >= -10:
                outcome = "BREAKEVEN"
            else:
                outcome = "LOSS"
            
            # Extract percent_to_exit from exit_score_result
            percent_to_exit = 100.0
            if exit_score_result and isinstance(exit_score_result, dict):
                percent_to_exit = exit_score_result.get('percent_to_exit', 100.0)
                logger.info(f"📊 [PERCENT_TO_EXIT] Extracted from exit_score_result: {percent_to_exit}%")
                if not (0 <= percent_to_exit <= 100):
                    logger.error(f"🚨 [PERCENT_TO_EXIT] Invalid value {percent_to_exit}%, clamping to 0-100 range")
                    percent_to_exit = max(0, min(100, percent_to_exit))
            else:
                logger.warning(f"⚠️ [PERCENT_TO_EXIT] No exit_score_result provided - using 100%")
            
            # 🆕 Dec 8, 2025: Fetch original entry metrics from SignalHistory
            # This ensures AI learning gets accurate entry data, not current values
            entry_signal = None
            monitoring_session_id = token_data.get('monitoring_session_id')
            
            if monitoring_session_id:
                entry_signal = SignalHistory.query.filter_by(
                    token_address=token_address,
                    monitoring_session_id=monitoring_session_id
                ).filter(
                    SignalHistory.signal_type == 'BUY'
                ).first()
            
            # Fallback: Find by token address if session ID not available
            if not entry_signal:
                entry_signal = SignalHistory.query.filter_by(
                    token_address=token_address
                ).filter(
                    SignalHistory.signal_type == 'BUY'
                ).order_by(SignalHistory.created_at.desc()).first()
            
            # Get entry data: prefer SignalHistory (original entry), fallback to token_data
            if entry_signal:
                entry_mcap = entry_signal.market_cap_at_signal or token_data.get('entry_market_cap', 0.0)
                entry_px = entry_signal.price_at_signal or token_data.get('entry_price', 0.0)
                entry_liq = entry_signal.entry_liquidity or token_data.get('entry_liquidity', 0.0)
                entry_social = entry_signal.entry_social_score or token_data.get('social_score', 50)
                entry_tweets = entry_signal.entry_tweet_count or token_data.get('tweet_count', 0)
                entry_users = entry_signal.entry_unique_users or token_data.get('unique_users', 0)
                entry_vol = entry_signal.entry_volume_24h or token_data.get('volume_24h', 0.0)
                entry_age = entry_signal.entry_age_hours or token_data.get('age_hours', 12.0)
                entry_conviction = entry_signal.conviction_score or token_data.get('conviction_score', 0)
                entry_confidence = entry_signal.ai_confidence or token_data.get('ai_confidence', 0.0)
                signal_category = token_data.get('signal_category') or 'UNKNOWN'
                # 🆕 v1.6 (Apr 22, 2026): pull setup classification + planned levels
                v16_setup_type = getattr(entry_signal, 'setup_type', None)
                v16_lifecycle_phase = getattr(entry_signal, 'lifecycle_phase', None)
                v16_confluence_signals = getattr(entry_signal, 'confluence_signals', None)
                v16_tp_mode = getattr(entry_signal, 'tp_mode', None)
                v16_conviction = getattr(entry_signal, 'conviction', None)
                v16_setup_entry_price = getattr(entry_signal, 'setup_entry_price', None)
                v16_setup_stop_price = getattr(entry_signal, 'setup_stop_price', None)
                # 🔥 FIX Dec 9, 2025: Get monitoring_session_id from entry_signal if not in token_data
                if not monitoring_session_id:
                    monitoring_session_id = entry_signal.monitoring_session_id
                logger.info(f"✅ [ENTRY DATA FROM DB] Found SignalHistory - using original entry metrics")
                logger.info(f"📊 [ENTRY METRICS] liq=${entry_liq:,.0f}, social={entry_social:.0f}, tweets={entry_tweets}, users={entry_users}, vol=${entry_vol:,.0f}, age={entry_age:.1f}h")
            else:
                # Fallback to token_data (will likely have defaults)
                entry_mcap = token_data.get('entry_market_cap') or token_data.get('market_cap', 0.0)
                entry_px = token_data.get('entry_price') or token_data.get('price', 0.0)
                entry_liq = token_data.get('entry_liquidity') or token_data.get('liquidity', 0.0)
                entry_social = token_data.get('social_score', 50)
                entry_tweets = token_data.get('tweet_count', 0)
                entry_users = token_data.get('unique_users', 0)
                entry_vol = token_data.get('volume_24h', 0.0)
                entry_age = token_data.get('age_hours', 12.0)
                entry_conviction = token_data.get('conviction_score', 0)
                entry_confidence = token_data.get('ai_confidence', 0.0)
                signal_category = token_data.get('signal_category', 'UNKNOWN')
                # 🆕 v1.6: no SignalHistory → can't reconstruct setup data,
                # leave nulls so this row is excluded from setup_performance.
                v16_setup_type = None
                v16_lifecycle_phase = None
                v16_confluence_signals = None
                v16_tp_mode = None
                v16_conviction = None
                v16_setup_entry_price = None
                v16_setup_stop_price = None
                logger.warning(f"⚠️ [ENTRY DATA FALLBACK] No SignalHistory found - using token_data (may have defaults)")
            
            if entry_mcap > 0:
                logger.info(f"💾 [ENTRY DATA] MCap: ${entry_mcap:,.0f}, Price: ${entry_px:.10f}, Liquidity: ${entry_liq:,.0f}")
            else:
                logger.warning(f"⚠️ [ENTRY DATA MISSING] No market cap found for {token_name}!")
            
            # 🔥 FIX Jan 4, 2026: Sanitize all numeric values to native Python types
            # This fixes "schema 'np' does not exist" error from numpy.float64 serialization
            entry_mcap = sanitize_for_db(entry_mcap)
            entry_px = sanitize_for_db(entry_px)
            entry_liq = sanitize_for_db(entry_liq)
            entry_social = sanitize_for_db(entry_social)
            entry_tweets = sanitize_for_db(entry_tweets)
            entry_users = sanitize_for_db(entry_users)
            entry_vol = sanitize_for_db(entry_vol)
            entry_age = sanitize_for_db(entry_age)
            entry_conviction = sanitize_for_db(entry_conviction)
            entry_confidence = sanitize_for_db(entry_confidence)
            roi_percent = sanitize_for_db(roi_percent)
            max_roi = sanitize_for_db(max_roi)
            hours_held = sanitize_for_db(hours_held)
            percent_to_exit = sanitize_for_db(percent_to_exit)
            # 🐛 FIX Apr 23, 2026: Do NOT reassign `token_data` here. Because
            # `_do_exit_write` is a nested function, any assignment to
            # `token_data` makes Python treat the name as local for the entire
            # nested function, shadowing the outer parameter and raising
            # UnboundLocalError on every prior read. This silently broke every
            # SELL exit DB write (TAKE_PROFITs may have taken a different
            # path). Assign to a fresh local instead.
            token_data_clean = sanitize_dict_for_db(token_data)
            if pattern_analysis:
                pattern_analysis = sanitize_dict_for_db(pattern_analysis)
            if exit_score_result:
                exit_score_result = sanitize_dict_for_db(exit_score_result)
            
            # 🔥 FIX Dec 18, 2025: Extract chart_pattern and trend_direction from pattern_analysis
            # These fields were NULL causing exit learning pipeline to break
            exit_chart_pattern = None
            exit_trend_direction = None
            exit_support_level = None
            exit_resistance_level = None
            
            if pattern_analysis:
                # Extract candlestick pattern - check multiple possible field names
                # 🔥 FIX: detected_patterns dicts use 'candlestick_pattern', NOT 'pattern'
                detected_patterns = pattern_analysis.get('detected_patterns', [])
                if detected_patterns and len(detected_patterns) > 0:
                    primary_pattern = detected_patterns[0]
                    if isinstance(primary_pattern, dict):
                        # Try 'candlestick_pattern' first (actual key used), then 'pattern' as fallback
                        exit_chart_pattern = primary_pattern.get('candlestick_pattern') or primary_pattern.get('pattern')
                
                # Fallback: check top-level pattern fields
                if not exit_chart_pattern:
                    exit_chart_pattern = (
                        pattern_analysis.get('candlestick_pattern') or
                        pattern_analysis.get('primary_pattern') or
                        pattern_analysis.get('chart_formation')
                    )
                
                # Extract trend direction - check multiple possible field names
                exit_trend_direction = (
                    pattern_analysis.get('trend_direction') or 
                    pattern_analysis.get('pattern_signal') or 
                    pattern_analysis.get('formation_signal') or
                    pattern_analysis.get('candlestick_signal') or
                    'neutral'
                )
                
                # Extract support/resistance levels
                exit_support_level = pattern_analysis.get('support_level')
                exit_resistance_level = pattern_analysis.get('resistance_level')
                
                logger.info(f"📊 [CHART PATTERN EXTRACTED] pattern={exit_chart_pattern}, trend={exit_trend_direction}")
            
            # 🔥 Jan 17, 2026: Calculate ignition bucket from score
            ignition_bucket = None
            if ignition_score is not None:
                if ignition_score >= 70:
                    ignition_bucket = "70+ (runner)"
                elif ignition_score >= 55:
                    ignition_bucket = "55-69 (standard)"
                else:
                    ignition_bucket = "<55 (weak)"
            
            # 🆕 v1.6 (Apr 22, 2026): compute realized R-multiple when both
            # planned entry and planned stop are present and the stop is below
            # entry. R = (exit_price - entry) / (entry - stop). This is the
            # signed PnL in units of "1R = single-trade risk", which is the
            # native unit for per-setup performance comparison.
            v16_realized_r = None
            try:
                _exit_px = float(token_data.get('price') or 0.0)
                if (v16_setup_entry_price and v16_setup_stop_price
                        and v16_setup_entry_price > v16_setup_stop_price
                        and _exit_px > 0):
                    risk_per_unit = v16_setup_entry_price - v16_setup_stop_price
                    v16_realized_r = (_exit_px - v16_setup_entry_price) / risk_per_unit
                    logger.info(
                        f"📐 [V16 R-MULTIPLE] entry=${v16_setup_entry_price} "
                        f"stop=${v16_setup_stop_price} exit=${_exit_px} "
                        f"→ {v16_realized_r:+.2f}R"
                    )
            except (TypeError, ValueError, ZeroDivisionError) as _r_err:
                logger.warning(f"⚠️ [V16 R-MULTIPLE] could not compute: {_r_err}")
                v16_realized_r = None

            exit_record = ExitSignal(
                token_address=token_address,
                token_name=token_name,
                token_symbol=token_data.get('symbol', 'UNK'),
                entry_timestamp=dt.utcnow() - timedelta(hours=hours_held or 0),
                entry_price=entry_px,
                entry_market_cap=entry_mcap,
                entry_liquidity=entry_liq,
                entry_social_score=entry_social,
                entry_tweet_count=entry_tweets,
                entry_unique_users=entry_users,
                entry_volume_24h=entry_vol,
                entry_age_hours=entry_age,
                entry_signal_type=entry_signal_type,
                signal_category=signal_category,
                entry_conviction_score=entry_conviction,
                entry_ai_confidence=entry_confidence,
                # 🔥 FIX Dec 9, 2025: Add monitoring_session_id to link exit to entry signal
                monitoring_session_id=monitoring_session_id,
                exit_timestamp=dt.utcnow(),
                exit_price=token_data.get('price', 0.0),
                exit_market_cap=token_data.get('market_cap', 0.0),
                exit_type=exit_type,
                exit_roi_pct=roi_percent,
                max_roi_pct=max_roi or roi_percent,
                hours_held=hours_held,
                percent_to_exit=percent_to_exit,
                tp_sequence=tp_sequence,
                ai_exit_reasoning=ai_reasoning,
                outcome_category=outcome,
                # 🔥 FIX Dec 18, 2025: Populate chart pattern fields for AI learning
                chart_pattern=exit_chart_pattern,
                trend_direction=exit_trend_direction,
                support_level=exit_support_level,
                resistance_level=exit_resistance_level,
                # 🔥 Jan 17, 2026: Trade Outcome Aggregation fields
                stop_mode=stop_mode,
                structure_type=structure_type,
                ignition_score=ignition_score,
                ignition_bucket=ignition_bucket,
                exit_reason_detail=exit_reason_detail[:200] if exit_reason_detail else None,
                # 🆕 v1.6 (Apr 22, 2026): per-setup performance tracking
                setup_type=v16_setup_type,
                lifecycle_phase=v16_lifecycle_phase,
                confluence_signals=v16_confluence_signals,
                tp_mode=v16_tp_mode,
                conviction=v16_conviction,
                setup_entry_price=v16_setup_entry_price,
                setup_stop_price=v16_setup_stop_price,
                realized_r=v16_realized_r,
            )
            db.session.add(exit_record)
            logger.error(f"🔥 [TRACE-1] ABOUT TO FLUSH ExitSignal for {token_name}")
            db.session.flush()
            logger.error(f"🔥 [TRACE-2] FLUSH COMPLETED - Record ID: {exit_record.id}, Outcome: {outcome}")
            
            # Save exit chart patterns if available
            if pattern_analysis:
                logger.error(f"🔥 [TRACE-3] ABOUT TO SAVE PATTERN for {token_name} (has pattern_analysis)")
                from ai_exit_decision_engine import ai_exit_engine
                try:
                    logger.error(f"🔥 [TRACE-4] CALLING save_exit_pattern_to_database...")
                    ai_exit_engine.save_exit_pattern_to_database(
                        pattern_analysis=pattern_analysis,
                        token_data=token_data,
                        exit_signal_id=exit_record.id,
                        exit_type=exit_type,
                        roi_at_exit=roi_percent,
                        db_session=db.session,
                        exit_score_result=exit_score_result
                    )
                    logger.error(f"🔥 [TRACE-5] PATTERN SAVE COMPLETED for exit ID {exit_record.id}")
                except Exception as pattern_error:
                    logger.error(f"🔥 [TRACE-5-ERROR] Pattern save FAILED: {pattern_error}")
                    logger.warning(f"⚠️ [DATABASE] Failed to save exit pattern (non-fatal): {pattern_error}")
            else:
                logger.error(f"🔥 [TRACE-3] NO pattern_analysis - SKIPPING pattern save for {token_name}")
            
            logger.error(f"🔥 [TRACE-6] ABOUT TO COMMIT for {token_name}")
            db.session.commit()
            record_id = exit_record.id
            logger.info(f"✅ [DATABASE EXIT WRITE SUCCESS] {token_name} ({exit_type}, {outcome}) - Record ID: {record_id}")
            
            # 🔥 CRITICAL FIX Nov 29: Verify record persisted in SAME session (no new context!)
            from sqlalchemy import text
            verify_query = text("SELECT id FROM exit_signals WHERE id = :id")
            verify_result = db.session.execute(verify_query, {"id": record_id}).fetchone()
            
            if verify_result:
                logger.info(f"✅ [DATABASE VERIFY] ExitSignal ID {record_id} confirmed in database!")
            else:
                logger.error(f"🚨 [DATABASE VERIFY FAILED] ExitSignal ID {record_id} NOT FOUND after commit!")
                return None  # 🎓 Return None instead of False for exit_signal_id tracking
            
            # Production logger call
            try:
                from production_logger import prod_log
                prod_log.database_write(
                    operation='save_exit_signal',
                    token_address=token_address,
                    success=True,
                    details={
                        'token_name': token_name,
                        'exit_type': exit_type,
                        'roi_pct': roi_percent,
                        'max_roi_pct': max_roi,
                        'outcome': outcome,
                        'record_id': record_id
                    }
                )
            except Exception as log_error:
                logger.warning(f"⚠️ Production logger failed (non-fatal): {log_error}")
            
            # 🎓 Dec 16, 2025: Return record_id for passive learning checkpoint linkage
            return record_id
        except Exception as e:
            logger.error(f"❌ [DATABASE EXIT WRITE FAILED] Token: {token_name}, Error: {e}")
            logger.error(f"❌ [DATABASE] Exception type: {type(e).__name__}")
            logger.error(f"❌ [DATABASE] Full error: {str(e)}", exc_info=True)
            
            try:
                from production_logger import prod_log
                prod_log.database_write(
                    operation='save_exit_signal',
                    token_address=token_address,
                    success=False,
                    error=e,
                    details={
                        'token_name': token_name,
                        'exit_type': exit_type,
                        'roi_pct': roi_percent,
                        'error_type': type(e).__name__
                    }
                )
            except Exception as log_error:
                logger.warning(f"⚠️ Production logger failed (non-fatal): {log_error}")
            
            try:
                db.session.rollback()
                logger.warning(f"⚠️ [DATABASE] Session rolled back after exit signal recording error")
            except Exception as rollback_error:
                logger.error(f"🔥 [DATABASE] Rollback failed: {rollback_error}")
            raise
    
    # 🔥🔥🔥 CRITICAL FIX Jan 6, 2026: Context-aware wrapper for _do_exit_write
    # The Nov 29 "fix" that removed app.app_context() BROKE database writes because
    # callers (TokenMonitoringManager async tasks) don't have an active Flask context.
    # This caused exit_signals & token_performance to stop updating since Nov 16, 2025.
    # Pattern: Open context per retry attempt (not around retry loop) to handle disposal.
    def _run_exit_write_with_context():
        """
        🔥 FIX Jan 6, 2026: Thin context-aware wrapper for _do_exit_write.
        Ensures _do_exit_write always runs inside a Flask app context.
        Opens context per attempt to handle engine disposal during retries.
        """
        import flask
        if flask.has_app_context():
            logger.debug(f"💾 [EXIT WRITE] Already in app context, calling _do_exit_write directly")
            return _do_exit_write()
        else:
            logger.info(f"💾 [EXIT WRITE] Opening app context for _do_exit_write")
            with app.app_context():
                return _do_exit_write()
    
    # 🔥 CRITICAL FIX: Use the NEW retry wrapper with engine disposal
    # This replaces the old deprecated _db_operation_with_retry which could silently fail
    # 🎓 Dec 16, 2025: Now returns record_id (int) instead of True/False for passive learning
    logger.error(f"🔥 [RETRY WRAPPER] ABOUT TO CALL _db_retry_with_engine_refresh for {token_name}, exit_type={exit_type}")
    exit_signal_id = None
    try:
        # 🔥 Jan 6, 2026: Use context-aware wrapper - opens context per attempt
        exit_signal_id = _db_retry_with_engine_refresh(_run_exit_write_with_context, f"exit_signal_write_{token_name}", max_retries=5)
        logger.error(f"🔥 [RETRY WRAPPER] RETURNED from _db_retry_with_engine_refresh: exit_signal_id={exit_signal_id}")
        if exit_signal_id:
            logger.info(f"✅ [EXIT WRITE] Successfully saved exit signal for {token_name} (ID: {exit_signal_id})")
        else:
            logger.error(f"🚨 [EXIT WRITE] Write returned None for {token_name} - validation or session issue!")
    except Exception as write_error:
        exit_signal_id = None
        logger.error(f"🚨 [EXIT WRITE] All retries failed for {token_name}: {write_error}")
        logger.error(f"🚨 [EXIT WRITE] Exception type: {type(write_error).__name__}")
        # 🔥 CRITICAL: Log the underlying error for StatementError/DBAPIError
        underlying = getattr(write_error, 'orig', None)
        if underlying:
            logger.error(f"🚨 [EXIT WRITE] UNDERLYING ERROR: {underlying}")
    
    # 🎓 For backward compatibility, exit_write_success is True if we got a record ID
    exit_write_success = exit_signal_id is not None
    
    # 🔥 CRITICAL FIX: Update token_performance AFTER exit write completes
    # This prevents nested app.app_context() and session conflicts
    logger.error(f"🔍 [TRACE] exit_write_success = {exit_write_success}")
    if exit_write_success:
        try:
            # 🔥 FIX Nov 29, 2025: Add small delay to allow Neon serverless to sync
            # Neon's connection pooling can cause newly committed data to not be immediately visible
            import time
            time.sleep(0.5)  # 500ms delay for Neon to propagate
            logger.error(f"🔥🔥🔥 [CRITICAL TRACE] NOW CALLING _update_token_performance for {token_name}")
            _update_token_performance(token_address)
            logger.error(f"✅✅✅ [CRITICAL TRACE] _update_token_performance COMPLETED for {token_name}")
        except Exception as perf_error:
            # 🔥 CRITICAL: Log full stack trace to diagnose token_performance failures
            logger.error(f"🔥 [TOKEN PERFORMANCE] Auto-update failed: {perf_error}", exc_info=True)
            logger.error(f"🔥 [TOKEN PERFORMANCE] Exception type: {type(perf_error).__name__}")
            logger.error(f"🔥 [TOKEN PERFORMANCE] Token: {token_name}, Address: {token_address}")
            
            # Alert production logger - wrapped to prevent secondary failures
            try:
                from production_logger import prod_log
                prod_log.error(
                    event_type='token_performance_update_failed',
                    message=f"token_performance auto-update failed for {token_name}",
                    token_address=token_address,
                    token_name=token_name,
                    details={'error_type': type(perf_error).__name__, 'error': str(perf_error)}
                )
            except Exception as log_error:
                logger.warning(f"⚠️ Production logger failed (non-fatal): {log_error}")
    
    # 🎓 Dec 16, 2025: Return tuple (success, exit_signal_id) for passive learning
    return exit_write_success, exit_signal_id

def format_enhanced_signal_message(token_data: Dict, signal_type: str, conviction_score: int, ai_reasoning: str) -> str:
    """Create properly formatted signal message with clean numbers and AI confidence"""
    
    # Trace logging - demoted to DEBUG level
    token_name = token_data.get('name', 'Unknown')
    token_address = token_data.get('address', 'Unknown')
    logger.debug(f"[{token_name} | TELEGRAM | FORMATTER | 📝 START]")
    logger.debug(f"   signal_type='{signal_type}', conviction_score={conviction_score}")
    
    # Extract basic data
    symbol = token_data.get('symbol', 'UNK')
    name = token_data.get('name', 'Unknown')
    address = token_data.get('address', 'Unknown')
    market_cap = float(token_data.get('market_cap', 0))
    volume_5min = float(token_data.get('volume_5min', 0))
    liquidity = float(token_data.get('liquidity', 0))
    age_hours = float(token_data.get('age_hours', 0))
    
    # Get AI confidence (not bot confidence)
    ai_confidence = token_data.get('ai_confidence', 50)
    ai_confidence_percentage = token_data.get('ai_confidence_percentage', ai_confidence)
    
    # Use clean hour formatting
    created_time = format_hours_clean(age_hours)
    
    # Use smart number formatting
    market_cap_display = format_smart_number(market_cap)
    volume_display = format_smart_number(volume_5min)
    liquidity_display = format_smart_number(liquidity)
    
    # Calculate targets with clean formatting
    min_target = market_cap * 5.5
    max_target = market_cap * 11.5
    min_target_display = format_smart_number(min_target)
    max_target_display = format_smart_number(max_target)
    
    # Risk level calculation
    risk_level = min(5, max(1, token_data.get('risk_level', 3)))
    risk_display = "🔴" * risk_level + "⚪" * (5 - risk_level)
    
    # 🔥 Jan 17, 2026: Conviction-Based Position Sizing
    # 🔧 Jan 20, 2026: Added SIZE_DOWN support for low ignition scores and expansion timeouts
    ignition_score = token_data.get('ignition_score', 60)
    structure_type = token_data.get('structure_type', 'UNKNOWN')
    # 🔥 Jan 20: Check ignition_entry_mode first for SIZE_DOWN mode
    entry_mode = token_data.get('ignition_entry_mode', token_data.get('entry_mode', 'MODE_B'))
    
    try:
        from entry_gates import calculate_position_size_multiplier
        # 🔥 Jan 20, 2026: Pass token_data for SIZE_DOWN penalty support
        _, position_size_display = calculate_position_size_multiplier(ignition_score, structure_type, entry_mode, token_data)
        # 🔥 Jan 20: Log SIZE_DOWN application for validation
        if entry_mode == 'SIZE_DOWN' or token_data.get('ignition_size_penalty'):
            logger.info(f"   📉 SIZE_DOWN: {token_data.get('name', 'Unknown')} position={position_size_display} (entry_mode={entry_mode}, penalty={token_data.get('ignition_size_penalty', False)})")
    except ImportError:
        position_size_display = "3-7% portfolio"  # Fallback
    
    # 🔥 Jan 8, 2026: LEARNING signals removed - all signals are now BUY quality
    # Legacy LEARNING check removed - go straight to BUY format
    if True:
        # REGULAR BUY SIGNAL FORMAT
        # Create confident AI reasoning if not provided
        if not ai_reasoning or "approved for data collection" in ai_reasoning.lower():
            ai_reasoning = f"Strong bullish indicators detected: {age_hours:.0f}h mature token showing sustained volume momentum ({volume_5min/market_cap*100:.0f}% MC traded), solid community engagement, and optimal market cap positioning for growth."
        
        # 🔥 Jan 26, 2026: DEDE GREEN LIGHTS for deferred token entries
        # Shows which quality signals passed for transparency
        dede_result = token_data.get('dede_result', {})
        green_lights_section = ""
        if dede_result and dede_result.get('decision') == 'DEFER_BUY':
            signals = dede_result.get('signals', {})
            passed = dede_result.get('passed_signals', 0)
            required = dede_result.get('required_signals', 3)
            
            green_lights = []
            green_lights.append(f"{'✅' if signals.get('structure_reclaim') else '❌'} Structure Reclaim")
            green_lights.append(f"{'✅' if signals.get('volume_expansion') else '❌'} Volume Expansion")
            green_lights.append(f"{'✅' if signals.get('compression_expansion') else '❌'} Compression→Breakout")
            green_lights.append(f"{'✅' if signals.get('strength_vs_low') else '❌'} Strength vs Low")
            
            green_lights_section = f"""
🟢 QUALITY SIGNALS ({passed}/4 signals confirmed):
{chr(10).join(green_lights)}
"""
            # Add entry type indicator
            entry_type = "🔄 DEFERRED ENTRY"
            position_multiplier = token_data.get('dede_position_multiplier', 0.6)
            stop_mode = token_data.get('dede_stop_mode', 'MODE_B')
        else:
            entry_type = "🚀 IMMEDIATE ENTRY"
            position_multiplier = 1.0
            stop_mode = token_data.get('entry_mode', 'MODE_B')
        
        # Apply DEDE position sizing if present
        if token_data.get('is_dede_buy'):
            position_size_display = f"1-3% portfolio (60% size - deferred)"
        
        clean_ai_reasoning = _clean_buy_reasoning(ai_reasoning, token_data)

        _pipeline_line = ""
        _ai_q = token_data.get('ai_quality_score')
        _ai_t = token_data.get('ai_timing_score')
        _ai_ps = token_data.get('ai_position_size')
        if _ai_q is not None and _ai_t is not None:
            _ai_qg = token_data.get('ai_quality_grade', '?')
            _ai_tg = token_data.get('ai_timing_grade', '?')
            _size_emoji = {'FULL': '🟢', 'HALF': '🟡', 'QUARTER': '🟠'}.get(_ai_ps, '⚪')
            _rr = token_data.get('ai_risk_reward', '')
            _rr_part = f" | R/R: {_rr}" if _rr else ""
            _tp_mode = token_data.get('ai_tp_mode', '')
            _tp_mode_display = ''
            # 🆕 Apr 17, 2026: Chart-anchored TP display takes priority when present
            _tp_zones = token_data.get('tp_zones')
            if _tp_zones and isinstance(_tp_zones, dict):
                _use_failsafe = bool(_tp_zones.get('use_failsafe'))
                if _use_failsafe:
                    _fs_reason = _tp_zones.get('failsafe_reason') or 'unclear'
                    _tp_mode_display = (
                        f"\n⚠️ Chart unclear ({_fs_reason}) — ROI failsafe"
                        f"\n🎯 TP1: +35% (50% sell) | TP2: +70% (30% sell)"
                        f"\n📉 Trail rest -12% from peak"
                    )
                else:
                    _tp1 = _tp_zones.get('tp1_price')
                    _tp2 = _tp_zones.get('tp2_price')
                    _tp1_t = _tp_zones.get('tp1_touches') or 0
                    _tp1_strength = _tp_zones.get('tp1_strength') or 0
                    _merged = bool(_tp_zones.get('tp1_merged'))
                    _tp1_sell = "70%" if _merged else "50%"
                    _lines = []
                    if _tp1:
                        _lines.append(
                            f"\n🎯 TP1: ${_tp1:.6g} ({_tp1_sell} sell) — "
                            f"{int(_tp1_t)} touch{'es' if _tp1_t != 1 else ''}, strength {int(_tp1_strength)}"
                        )
                    if _tp2 and not _merged:
                        _tp2_strength = _tp_zones.get('tp2_strength') or 0
                        _lines.append(
                            f"\n🎯 TP2: ${_tp2:.6g} (30% sell) — strength {int(_tp2_strength)}"
                        )
                    elif not _merged:
                        _lines.append(f"\n🎯 TP2: trailing from TP1+10% (no clear major above)")
                    _lines.append(f"\n📉 Trail rest -12% from peak")
                    _lines.append(f"\n🛡️ Failsafe: +35% if structure invalidates")
                    _tp_mode_display = ''.join(_lines)
            elif _tp_mode:
                _tp_emoji = {'SCALP': '⚡', 'SWING': '📈', 'RUNNER': '🚀'}.get(_tp_mode, '📊')
                _tp_targets = {'SCALP': '+10/+20/+30%', 'SWING': '+20/+40/+60/+80%', 'RUNNER': '+30/+60/+100/+150/+200%'}.get(_tp_mode, '')
                _tp_stop = {'SCALP': '-12%', 'SWING': '-18%', 'RUNNER': '-15%→BE'}.get(_tp_mode, '')
                _tp_mode_display = f"\n🎯 TP: {_tp_emoji} {_tp_mode} ({_tp_targets}) | Stop: {_tp_stop}"
            _pipeline_line = (
                f"\n📊 Quality: {_ai_q}/100 ({_ai_qg}) | Timing: {_ai_t}/100 ({_ai_tg})"
                f"\n{_size_emoji} Size: {_ai_ps}{_rr_part}{_tp_mode_display}"
            )
        else:
            _p_score  = token_data.get('entry_score')
            _p_tier   = token_data.get('signal_tier', '')
            _p_type   = token_data.get('entry_type', '')
            if _p_score is not None:
                _tier_emoji = (
                    "🔥" if _p_tier == 'STRONG_BUY'
                    else "✅" if _p_tier == 'BUY'
                    else "⚡" if _p_tier == 'SPECULATIVE'
                    else ""
                )
                _type_display = {
                    'SUPPORT': 'Support bounce',
                    'BREAKOUT': 'Breakout',
                    'TREND': 'Trend continuation',
                    'BREAKOUT_ENTRY': 'Breakout',
                    'SUPPORT_ENTRY': 'Support bounce',
                    'MOMENTUM_ENTRY': 'Momentum',
                }.get(str(_p_type), str(_p_type))
                _pipeline_line = (
                    f"\n{_tier_emoji} Score: {_p_score}/100 ({_p_tier}) | Entry: {_type_display}"
                )

        message = f"""🚨 NEW MEMECOIN SIGNAL 🚨

🪙 {name} (${symbol})
📐 {address}

💎 MC: ${market_cap_display} | 🕙 {created_time} | 📈 Vol: ${volume_display} | 💧 Liq: ${liquidity_display}
{green_lights_section}
🧠 AI: {clean_ai_reasoning}{_pipeline_line}

💰 Buy on Raydium"""
    
    # 🔥 Jan 8, 2026: All signals are now BUY format (LEARNING removed)
    logger.debug(f"[{name} | TELEGRAM | FORMATTER | 📝 DONE] Returning BUY signal format")
    return message

class TelegramSignalService:
    """
    Unified telegram signal service with centralized idempotency.
    
    This is the ONLY class that should send telegram signals.
    All other modules route through this service to prevent duplicates.
    """
    
    def __init__(self):
        self.signals_file = Path("data/sent_signals.json")
        self.signals_file.parent.mkdir(exist_ok=True)
        self.lock_file = Path("data/sent_signals.lock")
        
        # Memory-based deduplication as failsafe  
        self._memory_signals = {}
        
        # 🔒 ATOMIC LOCKING: Per-token locks to prevent race conditions
        # Using defaultdict so each token gets its own lock automatically
        self._token_locks = defaultdict(asyncio.Lock)
        logger.info("🔒 Atomic pre-send locking initialized")
        
        # Initialize metrics tracking for hourly reports
        try:
            self.metrics_db = HourlyMetricsDB()
            logger.info("✅ HourlyMetricsDB initialized in UnifiedSender")
        except Exception as e:
            logger.error(f"⚠️ Failed to initialize HourlyMetricsDB: {e}")
            self.metrics_db = None
        
        # Idempotency policies (TTL in seconds)
        self.policies = {
            "buy": 24 * 60 * 60,        # 24 hours - one buy signal per token per day
            "take_profit": 24 * 60 * 60, # 24 hours per level - prevent spam
            "sell": 60 * 60,            # 1 hour - state change only
            "status": 10 * 60           # 10 minutes - status updates
        }
    
    def _acquire_lock(self):
        """Acquire cross-process file lock for atomic operations"""
        try:
            self.lock_fd = open(self.lock_file, 'w')
            fcntl.flock(self.lock_fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except (IOError, OSError) as e:
            logger.warning(f"⚠️ Could not acquire lock: {e}")
            return False
    
    def _release_lock(self):
        """Release cross-process file lock"""
        try:
            if hasattr(self, 'lock_fd'):
                fcntl.flock(self.lock_fd.fileno(), fcntl.LOCK_UN)
                self.lock_fd.close()
                if self.lock_file.exists():
                    self.lock_file.unlink()
        except Exception as e:
            logger.warning(f"⚠️ Error releasing lock: {e}")
    
    def _load_sent_signals(self) -> Dict:
        """Load sent signals with automatic cleanup of expired entries"""
        try:
            if not self.signals_file.exists():
                return {}
            
            with open(self.signals_file, 'r') as f:
                data = json.load(f)
            
            # Clean expired entries
            current_time = time.time()
            cleaned_data = {}
            
            for key, entry in data.items():
                # Handle both old format (float timestamp) and new format (dict with metadata)
                if isinstance(entry, (int, float)):
                    # Old format: just timestamp
                    if current_time - entry < 86400:  # Default 24h TTL
                        # Convert to new format
                        cleaned_data[key] = {
                            'timestamp': entry,
                            'ttl': 86400,
                            'signal_type': 'buy',  # Default
                            'metadata': {}
                        }
                elif isinstance(entry, dict):
                    # New format: dict with metadata
                    if current_time - entry.get('timestamp', 0) < entry.get('ttl', 86400):
                        cleaned_data[key] = entry
            
            # Save cleaned data back if we removed anything
            if len(cleaned_data) < len(data):
                with open(self.signals_file, 'w') as f:
                    json.dump(cleaned_data, f, indent=2)
                logger.info(f"🧹 Cleaned {len(data) - len(cleaned_data)} expired signal entries")
            
            return cleaned_data
        except Exception as e:
            logger.error(f"❌ Error loading sent signals: {e}")
            return {}
    
    def _save_sent_signals(self, data: Dict):
        """Save sent signals atomically"""
        try:
            with open(self.signals_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"❌ Error saving sent signals: {e}")
    

    def _is_duplicate(self, token_data: Dict, signal_type: str, level: Optional[str] = None) -> bool:
        """Check if signal is a duplicate using bulletproof cross-process protection"""
        try:
            from bulletproof_signal_deduplicator import bulletproof_dedup
            
            # Use the bulletproof system for cross-process protection
            full_signal_type = signal_type
            if level is not None:
                full_signal_type += f"_{level}"
            
            return bulletproof_dedup.is_duplicate_signal(token_data, full_signal_type)
            
        except Exception as e:
            logger.error(f"❌ [UnifiedSender] Error checking duplicates: {e}")
            # Fallback to original memory check for safety
            token_address = token_data.get('address', '')
            if not token_address:
                return True  # Block if no address
            
            # Simple fallback check
            current_time = time.time()
            key = f"{token_address}_{signal_type}"
            if level is not None:
                key += f"_{level}"
            
            if key in self._memory_signals:
                time_since = current_time - self._memory_signals[key]
                if time_since < 3600:  # 1 hour fallback protection
                    logger.warning(f"🚫 [UnifiedSender] FALLBACK duplicate blocked: {signal_type} for {token_address[:8]}...")
                    return True
            
            return False
    
    def _is_duplicate_exit_signal(self, token_data: Dict, signal_type: str, level: Optional[str] = None, cooldown_seconds: int = 30) -> bool:
        """Check if exit signal (TP/SELL) is duplicate with SHORT cooldown to prevent spam"""
        token_address = token_data.get('address', '')
        token_name = token_data.get('name', 'Unknown')
        
        if not token_address:
            logger.error(f"❌ No address for {token_name} - blocking signal")
            return True
        
        current_time = time.time()
        
        # 🛡️ FIX: For AI partial exits, ignore the level to deduplicate properly
        # AI partial exits have varying percentages, but we want to block ANY partial exit within cooldown
        if signal_type == "take_profit" and level and ("AI" in level or "Partial" in level or "%" in level):
            # Deduplicate based on token + signal type only, ignore specific percentage
            key = f"{token_address}_{signal_type}_AI_PARTIAL"
            logger.debug(f"🔍 AI partial exit detected - using generic dedup key: {key}")
        else:
            # Normal deduplication with level
            key = f"{token_address}_{signal_type}"
            if level is not None:
                key += f"_{level}"
        
        # Check memory for recent exit signals
        if key in self._memory_signals:
            time_since = current_time - self._memory_signals[key]
            if time_since < cooldown_seconds:
                logger.warning(f"🚫 EXIT DUPLICATE: {signal_type} for {token_name} sent {time_since:.1f}s ago (cooldown: {cooldown_seconds}s)")
                return True
        
        # Not a duplicate - mark as sent
        self._memory_signals[key] = current_time
        return False
    
    def _mark_as_sent(self, token_data: Dict, signal_type: str, level: Optional[str] = None, metadata: Optional[Dict] = None):
        """Mark signal as sent using bulletproof cross-process tracking"""
        token_address = token_data.get('address', '')
        token_name = token_data.get('name', 'Unknown')
        
        current_time = time.time()
        
        # Update local memory for immediate fallback protection
        key = f"{token_address}_{signal_type}"
        if level is not None:
            key += f"_{level}"
        self._memory_signals[key] = current_time
        
        try:
            from bulletproof_signal_deduplicator import bulletproof_dedup
            
            # Use bulletproof system for cross-process tracking
            full_signal_type = signal_type
            if level is not None:
                full_signal_type += f"_{level}"
            
            success = bulletproof_dedup.mark_signal_sent(token_data, full_signal_type, metadata)
            
            if success:
                logger.info(f"✅ [UnifiedSender] BULLETPROOF tracking: {signal_type} for {token_name} marked across all processes")
            else:
                logger.warning(f"⚠️ [UnifiedSender] Bulletproof tracking failed for {token_name} - using memory fallback")
                
        except Exception as e:
            logger.error(f"❌ [UnifiedSender] Error marking signal as sent: {e}")
            logger.warning(f"⚠️ [UnifiedSender] Falling back to memory-only tracking for {token_name}")
        
        # Always try to update the original file system as backup
        try:
            for attempt in range(2):  # Reduced attempts since we have bulletproof system
                if self._acquire_lock():
                    try:
                        sent_signals = self._load_sent_signals()
                        sent_signals[key] = {
                            'timestamp': current_time,
                            'ttl': self.policies.get(signal_type, 86400),
                            'token_address': token_address,
                            'signal_type': signal_type,
                            'level': level,
                            'metadata': metadata or {}
                        }
                        self._save_sent_signals(sent_signals)
                        logger.info(f"✅ [UnifiedSender] BACKUP tracking updated: {signal_type} for {token_address[:8]}...")
                        break
                    finally:
                        self._release_lock()
                else:
                    time.sleep(0.1)
        except Exception as e:
            logger.warning(f"⚠️ [UnifiedSender] Backup tracking failed (non-critical): {e}")
    
    async def send_buy_signal(self, token_data: Dict, signal_type: str, conviction_score: int, ai_reasoning: Optional[str] = None, super_ai_result: Optional[Dict] = None) -> bool:
        """
        Send buy signal with AI confidence and 24h deduplication
        
        🔥 FIX (Nov 22, 2025): Now accepts super_ai_result to enable chart pattern saving
        """
        token_address = token_data.get('address', '')
        token_name = token_data.get('name', 'Unknown')
        
        # 🆕 FIX: Respect retry system before duplicate check (Nov 21, 2025)
        # If retry system authorizes reprocessing (metrics improved), bypass duplicate cache
        # CRITICAL: Don't call should_process_token here - it mutates state (increments attempts)
        # Instead, just check if token is in retry memory without mutating
        try:
            from token_retry_system import TokenRetrySystem
            import os
            import json
            
            # Read retry memory directly without mutating state
            retry_file = "token_retry_memory.json"
            is_retry_candidate = False
            
            if os.path.exists(retry_file):
                try:
                    with open(retry_file, 'r') as f:
                        retry_memory = json.load(f)
                        if token_address in retry_memory:
                            retry_data = retry_memory[token_address]
                            attempts = retry_data.get('attempts', 0)
                            last_attempt = retry_data.get('last_attempt_time', 0)
                            current_time = time.time()
                            
                            # Check if this is a retry candidate (has previous attempts and cooldown passed)
                            if attempts > 0 and (current_time - last_attempt) >= 900:  # 15 min minimum
                                is_retry_candidate = True
                                logger.info(f"🔄 [RETRY CANDIDATE] {token_name}: Found in retry memory (attempt {attempts+1})")
                except Exception as e:
                    logger.debug(f"Error reading retry file: {e}")
            
            # Only skip duplicate check if this is a retry candidate
            if is_retry_candidate:
                logger.info(f"🔄 [RETRY BYPASS] {token_name}: Bypassing duplicate check for retry candidate")
                logger.info(f"   Metrics may have improved since last attempt - allowing fresh evaluation")
                # Skip duplicate check entirely for retry candidates
            elif self._is_duplicate(token_data, "buy"):
                # Normal duplicate check for non-retry tokens
                logger.info(f"⏭️ Duplicate blocked: {token_name} ({token_address[:8]}...)")
                return True  # Already handled
        except Exception as e:
            # Fallback to normal duplicate check on error
            logger.warning(f"⚠️ Retry bypass check failed for {token_name}: {e}")
            if self._is_duplicate(token_data, "buy"):
                logger.info(f"⏭️ Duplicate blocked: {token_name} ({token_address[:8]}...)")
                return True  # Already handled
        
        # 🔥 UNIFIED LOGGING: Entry signal being sent
        logger.info(f"[{token_name} | TELEGRAM | SEND_BUY | 📤 SENDING]")
        logger.info(f"   Signal Type: {signal_type}, Conviction: {conviction_score}")
        
        # 🤝 AI CONSENSUS CHECK - Prevent conflicting Entry/Exit AI signals
        # 🔥 Jan 8, 2026: LEARNING signals removed - all signals use standard consensus flow
        logger.info(f"🤝 [AI CONSENSUS] Checking Entry/Exit AI agreement for {token_name}")
        try:
            from position_manager import position_manager
            
            # Build position context from Entry AI analysis
            entry_ai_result = token_data.get('super_ai_result', {})
            if not entry_ai_result:
                # Fallback to individual fields if super_ai_result not available
                entry_ai_result = {
                    'signal_type': signal_type,
                    'confidence': token_data.get('ai_confidence', 50),
                    'ai_reasoning': ai_reasoning or "No reasoning provided"
                }
            
            position_context = position_manager.build_context(
                token_data=token_data,
                entry_ai_result=entry_ai_result,
                conviction_score=conviction_score
            )
            
            # Evaluate consensus between Entry and Exit AI
            consensus_approved, updated_context = position_manager.evaluate_consensus(
                position_context=position_context,
                token_data=token_data
            )
            
            # Save position context to database (regardless of approval)
            position_manager.save_position_context(updated_context)
            
            if not consensus_approved:
                # AIs disagree - REJECT signal
                logger.warning(f"❌ [CONSENSUS REJECTED] {token_name} - Entry/Exit AIs disagree")
                logger.warning(f"   Entry AI: {updated_context['entry_confidence']:.1f}% confident")
                logger.warning(f"   Exit AI: {updated_context.get('exit_precheck_confidence', 0):.1f}% confident")
                logger.warning(f"   Gap: {updated_context.get('consensus_gap', 0):.1f} points (threshold: 25)")
                
                # Mark as processed to prevent retries
                self._mark_as_sent(token_data, "buy", None, {
                    'blocked_reason': 'consensus_rejected',
                    'consensus_gap': updated_context.get('consensus_gap', 0)
                })
                
                return False  # Don't send signal
            
            # Consensus approved - continue with signal
            logger.info(f"✅ [CONSENSUS APPROVED] {token_name} - Both AIs agree")
            logger.info(f"   Entry AI: {updated_context['entry_confidence']:.1f}% confident")
            logger.info(f"   Exit AI: {updated_context.get('exit_precheck_confidence', 0):.1f}% confident")
            logger.info(f"   Gap: {updated_context.get('consensus_gap', 0):.1f} points ≤ threshold")
            
            # Store position_context_id for later use in monitoring
            token_data['position_context'] = updated_context
            
        except Exception as e:
            logger.error(f"❌ [CONSENSUS ERROR] Failed to check consensus: {e}", exc_info=True)
            logger.error(f"   Defaulting to REJECT for safety")
            return False  # On error, reject to be safe
        
        # 🚨 EMERGENCY SAFETY GATE - PREVENT RUG PULLS 🚨
        safety_check = await self._emergency_safety_verification(token_data)
        if not safety_check['safe']:
            logger.error(f"🚫 [SAFETY_GUARD_BLOCKED] {token_name}: {safety_check['reason']}")
            logger.error(f"🚫 CRITICAL: Blocking potentially dangerous signal to protect users")
            return False  # Block signal completely
        
        # Extract AI confidence data
        ai_confidence = token_data.get('ai_confidence', 50)
        signal_category = token_data.get('signal_category', 'BUY_SIGNAL')
        confidence_analyzer_score = token_data.get('ai_confidence_percentage', ai_confidence)
        
        # 🚨 CRITICAL CONFIDENCE BYPASS PROTECTION 🚨
        # 🔥 Jan 8, 2026: Unified 40% minimum for all signals (no more LEARNING vs BUY distinction)
        final_confidence = token_data.get('ai_confidence', 50)
        MIN_CONFIDENCE = 40  # All signals must meet 40% minimum (unified threshold)
        signal_purpose = "BUY_SIGNAL"
        
        if final_confidence < MIN_CONFIDENCE:
            confidence_reason = f"Confidence {final_confidence:.1f}% below {MIN_CONFIDENCE}% minimum for {signal_purpose}"
            logger.error(f"🚨 [UnifiedSender] CONFIDENCE BYPASS BLOCKED: {token_name} - {confidence_reason}")
            self._mark_as_sent(token_data, "buy", None, {'blocked_reason': confidence_reason})
            return False
        
        confidence_reason = f"Confidence {final_confidence:.1f}% meets {MIN_CONFIDENCE}% minimum for {signal_purpose}"
        logger.info(f"✅ [UnifiedSender] Confidence check passed: {token_name} - {confidence_reason}")
        
        # Create the properly formatted signal message
        try:
            message = format_enhanced_signal_message(token_data, signal_type, conviction_score, ai_reasoning or "")
            
            # Send directly via Telegram Bot API
            success = await self._send_telegram_message(message, conviction=conviction_score)
            
            if success:
                # Mark as sent using bulletproof tracking
                metadata = {
                    'token_name': token_name,
                    'signal_type': signal_type,
                    'conviction_score': conviction_score,
                    'ai_reasoning': ai_reasoning,
                    'ai_confidence': ai_confidence,
                    'signal_category': signal_category
                }
                self._mark_as_sent(token_data, "buy", None, metadata)
                
                # 🔥 REMOVED (Nov 22, 2025): Database persistence moved to start_bot.py BEFORE Telegram send
                # Architect recommendation: Decouple persistence from unified_sender to guarantee execution
                # Pattern saving now happens immediately after SuperAI analysis in start_bot.py
                # This ensures patterns are saved regardless of queue/telegram pathway
                
                # Centralized tracking
                await self._track_signal(token_data, success, "unified_sender")
                
                # Track in hourly metrics for accurate reporting
                # buy_signals and learning_signals are incremented here after successful send
                if self.metrics_db:
                    try:
                        self.metrics_db.increment_counter('total_signals')
                        self.metrics_db.increment_counter('telegram_sent')
                        
                        # 🔥 Jan 8, 2026: All signals are now BUY quality - increment buy counter
                        self.metrics_db.increment_counter('buy_signals')
                        
                        self.metrics_db.add_unique_token(token_data.get('address', ''))
                        logger.info(f"📊 Metrics: Tracked telegram delivery for {token_name} ({signal_type})")
                    except Exception as e:
                        logger.error(f"⚠️ Failed to track metrics for {token_name}: {e}")
                
                logger.info(f"✅ [UnifiedSender] Enhanced buy signal sent: {token_name} ({signal_type}, Score: {conviction_score}, AI: {ai_confidence:.1f}%, Category: {signal_category})")
            else:
                logger.error(f"❌ [UnifiedSender] Failed to send enhanced buy signal: {token_name}")
                # Track failed telegram send
                if self.metrics_db:
                    try:
                        self.metrics_db.increment_counter('telegram_failed')
                    except Exception as e:
                        logger.error(f"⚠️ Failed to track telegram failure: {e}")
            
            return success
            
        except Exception as e:
            logger.error(f"❌ [UnifiedSender] Error sending buy signal for {token_name}: {e}")
            return False
    
    def _escape_markdown(self, text: str) -> str:
        """
        Escape special Markdown characters that break Telegram parsing.
        This fixes API_ERROR_400 caused by unbalanced or special chars in token names.
        """
        if not text:
            return text
        special_chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
        escaped = text
        for char in special_chars:
            escaped = escaped.replace(char, '\\' + char)
        return escaped
    
    def _sanitize_message_for_telegram(self, message: str) -> str:
        """
        Sanitize message to prevent Telegram Markdown parsing errors.
        Strategy: Keep intentional formatting, escape problematic content in dynamic fields.
        
        FIX for API_ERROR_400: Token names with special chars like Open.fun, CRAFT_v2, etc.
        """
        import re
        
        try:
            lines = message.split('\n')
            sanitized_lines = []
            
            for line in lines:
                if '**' in line and ('📈' in line or '📉' in line or '🪙' in line):
                    parts = line.split('**')
                    if len(parts) >= 3:
                        sanitized_parts = []
                        for i, part in enumerate(parts):
                            if i % 2 == 1:
                                safe_part = part.replace('_', ' ').replace('[', '(').replace(']', ')').replace('`', "'")
                                sanitized_parts.append(safe_part)
                            else:
                                sanitized_parts.append(part)
                        line = '**'.join(sanitized_parts)
                
                if '`' in line and 'Contract' in line:
                    line = line.replace('`', '')
                    
                sanitized_lines.append(line)
            
            return '\n'.join(sanitized_lines)
        except Exception as e:
            logger.warning(f"⚠️ Message sanitization failed: {e}, using original")
            return message
    
    async def _send_telegram_message(self, message: str, conviction: Optional[int] = None) -> bool:
        """Send message directly via Telegram Bot API with 3-layer logging"""
        from utils.signal_logger import log_telegram_send
        
        # >>> TRACE LOGGING: Extract token info from message
        token_id = "UNKNOWN"
        decision = "UNKNOWN"
        try:
            if "📐" in message:
                token_id = message.split("📐")[1].split("\n")[0].strip()
            if "🚨 NEW MEMECOIN OPPORTUNITY DETECTED!" in message:
                decision = "BUY_SIGNAL"
            elif "TAKE PROFIT" in message:
                decision = "TAKE_PROFIT"
            elif "FULL EXIT" in message:
                decision = "SELL_SIGNAL"
        except:
            pass
        
        logger.debug(f"[{token_id[:16]} | TELEGRAM | SEND | 📤 {decision}]")
        
        # 🚨 LEGACY PATTERN DETECTION - Block legacy formatters
        if "16.3149646825 hours ago" in message or "Bot Confidence:" in message or "3.5x" in message and "7.0x" in message:
            logger.error("🚨 LEGACY PATTERN BLOCKED: Message contains legacy formatting patterns")
            logger.error(f"🚨 BLOCKED MESSAGE PREVIEW: {message[:200]}...")
            log_telegram_send(token_id, decision, False, message, error="LEGACY_PATTERN_BLOCKED", conviction=conviction)
            return False
        
        # 🔥 FIX Feb 1, 2026: Sanitize message to prevent Markdown parsing errors (API_ERROR_400)
        sanitized_message = self._sanitize_message_for_telegram(message)
            
        try:
            import requests
            
            bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
            channel_id = os.environ.get("TELEGRAM_CHANNEL_ID")
            
            if not bot_token or not channel_id:
                logger.error("❌ [UnifiedSender] Missing Telegram credentials")
                log_telegram_send(token_id, decision, False, message, error="MISSING_CREDENTIALS", conviction=conviction)
                return False
            
            url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
            
            # 🔥 FIX Feb 1, 2026: Try Markdown first, fallback to plain text if it fails
            data = {
                "chat_id": channel_id,
                "text": sanitized_message,
                "parse_mode": "Markdown",
                "disable_web_page_preview": True
            }
            
            debug_trace()
            response = requests.post(url, data=data, timeout=30)
            
            # 🔥 FIX Feb 1, 2026: If Markdown fails, retry without parse_mode
            if response.status_code == 400:
                logger.warning(f"⚠️ [UnifiedSender] Markdown parsing failed, retrying without formatting...")
                plain_message = message.replace('**', '').replace('`', '')
                data_plain = {
                    "chat_id": channel_id,
                    "text": plain_message,
                    "disable_web_page_preview": True
                }
                response = requests.post(url, data=data_plain, timeout=30)
            
            if response.status_code == 200:
                logger.info("✅ [UnifiedSender] Message sent successfully via Telegram API")
                # 3-LAYER LOGGING: Log successful Telegram send
                telegram_response = response.json() if response.text else None
                log_telegram_send(token_id, decision, True, message, telegram_response=telegram_response, conviction=conviction)
                return True
            else:
                logger.error(f"❌ [UnifiedSender] Telegram API error: {response.status_code} - {response.text}")
                log_telegram_send(token_id, decision, False, message, error=f"API_ERROR_{response.status_code}", conviction=conviction)
                return False
                
        except Exception as e:
            logger.error(f"❌ [UnifiedSender] Error sending Telegram message: {e}")
            log_telegram_send(token_id, decision, False, message, error=str(e), conviction=conviction)
            return False
    
    async def send_take_profit(self, token_data: Dict, level: str, roi_percent: float, reason: Optional[str] = None, monitoring_continues: bool = True, from_active_monitoring: bool = False, pattern_analysis: Optional[Dict[str, Any]] = None, exit_score_result: Optional[Dict[str, Any]] = None, tp_number: Optional[int] = None) -> bool:
        """Send take-profit signal with ATOMIC PRE-SEND LOCKING to prevent race conditions
        
        Args:
            tp_number: The TP sequence number (1, 2, or 3) - passed directly from token_monitoring_manager (RELIABLE)
        """
        token_address = token_data.get('address', '')
        token_name = token_data.get('name', 'Unknown')
        
        # 🔥 UNIFIED LOGGING: TP signal being sent
        logger.info(f"[{token_name} | TELEGRAM | SEND_TP | 💰 TP{tp_number}]")
        logger.info(f"   ROI: {roi_percent:+.1f}%, Level: {level}")
        
        # 🔒 ATOMIC LOCKING: Acquire per-token lock to prevent concurrent sends
        token_lock = self._token_locks[token_address]
        dedup_key = f"{token_address}:TP:{level}:{roi_percent:.1f}"
        current_time = time.time()
        
        # 🔥 FIX Jan 2, 2026: Track if this is a duplicate Telegram send (but still need DB write)
        is_duplicate_tp_send = False
        
        async with token_lock:
            # 🚨 CRITICAL: Check duplicates INSIDE lock to prevent race conditions
            if dedup_key in self._memory_signals:
                last_send_time = self._memory_signals[dedup_key]
                if current_time - last_send_time < 30:  # 30 second cooldown
                    time_since = current_time - last_send_time
                    logger.warning(f"🚫 [ATOMIC_DUPLICATE_BLOCKED] TP signal ({level}) for {token_name} at {roi_percent:.1f}% sent {time_since:.1f}s ago (cooldown: 30s)")
                    logger.info(f"📊 [DEDUP_STATS] Dedup key: {dedup_key}, Last send: {last_send_time}, Current: {current_time}")
                    # 🔥 FIX Jan 2, 2026: DON'T return early! Mark as duplicate but continue to ensure DB write happens
                    # Previously this returned True which caused token_performance table to be empty!
                    is_duplicate_tp_send = True
                    logger.warning(f"🔥 [DB_SAFETY] Duplicate TP Telegram blocked but continuing to ensure DB write for {token_name}")
            
            # ✅ PRE-MARK as sent BEFORE sending (prevents race condition)
            if not is_duplicate_tp_send:
                self._memory_signals[dedup_key] = current_time
                logger.debug(f"🔒 [PRE_MARK] TP signal pre-marked for {token_name} at {roi_percent:.1f}% level {level} (dedup_key: {dedup_key})")
        
        # Lock released here - other tokens can proceed while this one sends
        
        # 🚨 CRITICAL USER RULE: NO SAFETY FILTERS FOR ACTIVE POSITIONS 🚨
        # Safety filters apply ONLY to pre-entry screening, NOT to exit signals from active monitoring
        if from_active_monitoring:
            logger.info(f"✅ [ACTIVE_POSITION] Bypassing safety checks for {token_name} - already monitoring")
        else:
            # Only apply safety gate for NEW signals, not for active monitoring positions
            safety_check = await self._emergency_safety_verification(token_data)
            if not safety_check['safe']:
                logger.error(f"🚫 [SAFETY_GUARD_BLOCKED] {token_name} take-profit: {safety_check['reason']}")
                logger.error(f"🚫 CRITICAL: Blocking potentially dangerous take-profit signal to protect users")
                return False  # Block signal completely
        
        try:
            # Use local formatting functions (bypassing blocked reliable_telegram_sender)
            def _format_multiplier(roi_percent):
                multiplier = (100 + roi_percent) / 100
                return f"{multiplier:.1f}x"
            
            def format_market_cap(market_cap):
                if market_cap >= 1_000_000:
                    return f"{market_cap / 1_000_000:.1f}M"
                elif market_cap >= 1_000:
                    return f"{market_cap / 1_000:.0f}K"
                else:
                    return f"{market_cap:.0f}"
            
            # 🎯 FIX TP NUMBERING BUG: Use tp_number passed directly from token_monitoring_manager
            # This is RELIABLE because it's calculated atomically before state increment
            # Old logic (database query) was slow, unreliable, and caused race conditions
            if tp_number is None:
                # Fallback for backward compatibility (shouldn't happen with new code)
                logger.warning(f"⚠️ [TP_NUMBERING] No tp_number passed for {token_name} - defaulting to TP #1")
                tp_number = 1
            else:
                logger.info(f"✅ [TP_NUMBERING] Using passed tp_number={tp_number} for {token_name} (reliable)")
            
            # Format TP position as "1/5", "2/5", etc (5-TP ladder)
            tp_position = f"{tp_number}/5"
            
            # Add monitoring status info with position awareness
            monitoring_status = ""
            if tp_number >= 5:
                # Final TP - position fully closed
                monitoring_status = "\n⚠️ **FINAL TAKE PROFIT (5/5) — position fully closed**"
            elif monitoring_continues:
                monitoring_status = f"\n🔄 **Still monitoring** — TP {tp_position} taken, watching for more"
            else:
                monitoring_status = "\n🛑 **Monitoring stopped** - No further signals for this token"
            
            # Format ROI with correct sign
            roi_sign = "+" if roi_percent >= 0 else ""
            
            # Clean reason string for user-facing display
            clean_reason = _clean_tp_reason(reason)

            # Task #25 (Mar 2026): Compute Action/Remaining lines for trader clarity.
            tp_exit_pct = token_data.get('tp_exit_percent', 0.0) or 0.0
            tp_cumulative_before = token_data.get('tp_cumulative_before', 0.0) or 0.0
            tp_cumulative_after = min(100.0, tp_cumulative_before + tp_exit_pct)
            tp_remaining = max(0.0, 100.0 - tp_cumulative_after)

            if tp_exit_pct > 0:
                action_line = f"\n📤 **Action**: Sell {tp_exit_pct:.0f}% of your position"
                remaining_line = (
                    f"\n📊 **Remaining**: ~{tp_remaining:.0f}% still open"
                    if tp_remaining > 0 else
                    "\n📊 **Remaining**: position fully closed"
                )
            else:
                action_line = ""
                remaining_line = ""

            # Create take-profit message with proper formatting
            message = f"""🎯 **TAKE PROFIT {tp_position}** 🎯

💰 **{token_name}** ({token_data.get('symbol', 'N/A')})
📈 **ROI**: {roi_sign}{roi_percent:.1f}% ({_format_multiplier(roi_percent)}){action_line}{remaining_line}
📤 **Exit**: {clean_reason}{monitoring_status}

🔗 **Contract**: `{token_address}`
📊 **Current MC**: ${format_market_cap(token_data.get('market_cap', 0))}"""
            
            # Send message using internal method (bypassing blocked reliable_telegram_sender)
            # 🔥 FIX Jan 2, 2026: Skip Telegram send for duplicates but still write to DB
            if is_duplicate_tp_send:
                success = True  # Treat as success since Telegram was already sent
                logger.info(f"📨 [DUPLICATE_SKIP] Skipping Telegram send for {token_name} TP (already sent)")
            else:
                success = await self._send_telegram_message(message)
            
            if success:
                # Mark as sent for this level (persistent tracking) - only for non-duplicates
                if not is_duplicate_tp_send:
                    metadata = {
                        'token_name': token_name,
                        'level': level,
                        'roi_percent': roi_percent,
                        'reason': reason,
                        'monitoring_continues': monitoring_continues
                    }
                    self._mark_as_sent(token_data, "take_profit", level, metadata)
                
                # 🔥 DATABASE PERSISTENCE: Record exit to PostgreSQL for AI learning
                # 🔥 FIX Jan 2, 2026: This ALWAYS runs, even for duplicate Telegram sends!
                logger.error(f"🔍 [TRACE] About to call _record_exit_to_database for {token_name}")
                entry_signal_type = token_data.get('entry_signal_type', 'UNKNOWN')
                hours_held = token_data.get('hours_held', None)
                max_roi = token_data.get('max_roi', roi_percent)
                logger.error(f"🔍 [TRACE] Calling _record_exit_to_database(exit_type='TP_{level}', roi={roi_percent:.1f}%, hours={hours_held}, tp_sequence={tp_number})")
                # 🔥 Jan 17, 2026: Pass trade outcome aggregation fields
                db_write_success, exit_signal_id = _record_exit_to_database(
                    token_data, f"TP_{level}", roi_percent, entry_signal_type, hours_held, max_roi, 
                    pattern_analysis, ai_reasoning=reason, exit_score_result=exit_score_result, 
                    tp_sequence=tp_number,
                    stop_mode=token_data.get('stop_mode'),
                    structure_type=token_data.get('structure_type'),
                    ignition_score=token_data.get('ignition_score'),
                    exit_reason_detail=reason
                )
                logger.error(f"🔍 [TRACE] _record_exit_to_database returned: success={db_write_success}, exit_signal_id={exit_signal_id}")
                # 🎓 Dec 16, 2025: Store exit_signal_id in token_data for passive learning
                if exit_signal_id:
                    token_data['exit_signal_id'] = exit_signal_id
                    # 📊 Dec 24, 2025: Save S/R feedback for learning
                    _save_exit_sr_feedback(token_data, exit_signal_id, f"TP_{level}", roi_percent)
                
                # 🔥 FIX: Update tp_count in SignalHistory for accurate TP numbering
                try:
                    from models import app, db, SignalHistory
                    with app.app_context():
                        signal_record = db.session.query(SignalHistory).filter_by(
                            token_address=token_address
                        ).order_by(SignalHistory.signal_timestamp.desc()).first()
                        
                        if signal_record:
                            signal_record.tp_count = tp_number
                            db.session.commit()
                            logger.info(f"✅ [TP_COUNT] Updated SignalHistory tp_count to {tp_number} for {token_name}")
                except Exception as tp_update_error:
                    logger.warning(f"⚠️ [TP_COUNT] Could not update tp_count: {tp_update_error}")
                
                # Track in hourly metrics for accurate reporting - only for non-duplicates
                # 🔥 FIX Jan 2, 2026: Skip metrics for duplicates to avoid inflation
                if self.metrics_db and not is_duplicate_tp_send:
                    try:
                        self.metrics_db.increment_counter('tp_signals')
                        # Note: total_signals only counts BUY signals, not TP
                        self.metrics_db.increment_counter('telegram_sent')
                        self.metrics_db.add_unique_token(token_data.get('address', ''))
                        logger.info(f"📊 Metrics: Tracked TP signal for {token_name}")
                    except Exception as e:
                        logger.error(f"⚠️ Failed to track TP metrics: {e}")
                
                logger.info(f"✅ [UnifiedSender] Take-profit sent: {token_name} at +{roi_percent:.1f}% ({level})")
            else:
                # 🔒 ATOMIC CLEANUP: Remove pre-mark if send failed (allow retry)
                async with token_lock:
                    # Remove from in-memory tracking
                    if dedup_key in self._memory_signals:
                        del self._memory_signals[dedup_key]
                    
                    # Remove from bulletproof deduplicator (cross-process tracking)
                    try:
                        from bulletproof_signal_deduplicator import bulletproof_dedup
                        bulletproof_dedup.unmark_signal_sent(token_data, f"take_profit_{level}")
                        logger.warning(f"🔓 [PRE_MARK_REMOVED] TP signal pre-mark removed for {token_name} (in-memory + bulletproof)")
                    except Exception as unmark_error:
                        logger.error(f"⚠️ Failed to unmark from bulletproof dedup: {unmark_error}")
                
                logger.error(f"❌ [UnifiedSender] Failed to send take-profit: {token_name}")
                # Track failed telegram send
                if self.metrics_db:
                    try:
                        self.metrics_db.increment_counter('telegram_failed')
                    except Exception as e:
                        logger.error(f"⚠️ Failed to track telegram failure: {e}")
            
            return success
            
        except Exception as e:
            # 🔒 ATOMIC CLEANUP: Remove pre-mark on exception (allow retry)
            try:
                async with token_lock:
                    # Remove from in-memory tracking
                    if dedup_key in self._memory_signals:
                        del self._memory_signals[dedup_key]
                    
                    # Remove from bulletproof deduplicator (cross-process tracking)
                    try:
                        from bulletproof_signal_deduplicator import bulletproof_dedup
                        bulletproof_dedup.unmark_signal_sent(token_data, f"take_profit_{level}")
                        logger.warning(f"🔓 [PRE_MARK_REMOVED] TP signal pre-mark removed for {token_name} (in-memory + bulletproof)")
                    except Exception as unmark_error:
                        logger.error(f"⚠️ Failed to unmark from bulletproof dedup: {unmark_error}")
            except Exception as cleanup_error:
                logger.error(f"⚠️ Failed to cleanup pre-mark: {cleanup_error}")
            
            logger.error(f"❌ [UnifiedSender] Error sending take-profit for {token_name}: {e}")
            return False
    
    async def send_full_exit(self, token_data: Dict, roi_percent: float, reason: str, monitoring_hours: Optional[float] = None, from_active_monitoring: bool = False, pattern_analysis: Optional[Dict[str, Any]] = None, exit_score_result: Optional[Dict[str, Any]] = None) -> Tuple[bool, Optional[int]]:
        """Send full exit signal with ATOMIC PRE-SEND LOCKING to prevent race conditions"""
        token_address = token_data.get('address', '')
        token_name = token_data.get('name', 'Unknown')
        
        # 🔥 FIX: Determine signal type based on ROI (TAKE_PROFIT for profit, SELL for loss)
        signal_type = "TAKE_PROFIT" if roi_percent > 0 else "SELL"
        
        # 🔥 UNIFIED LOGGING: Full exit signal being sent
        logger.info(f"[{token_name} | TELEGRAM | SEND_EXIT | 🔴 {signal_type}]")
        logger.info(f"   ROI: {roi_percent:+.1f}%, Reason: {reason}")
        
        # 🔒 ATOMIC LOCKING: Acquire per-token lock to prevent concurrent sends
        token_lock = self._token_locks[token_address]
        dedup_key = f"{token_address}:{signal_type}:{roi_percent:.1f}"
        current_time = time.time()
        
        # 🔥 FIX Jan 2, 2026: Track if this is a duplicate Telegram send (but still need DB write)
        is_duplicate_telegram_send = False
        
        async with token_lock:
            # 🚨 CRITICAL: Check duplicates INSIDE lock to prevent race conditions
            if dedup_key in self._memory_signals:
                last_send_time = self._memory_signals[dedup_key]
                if current_time - last_send_time < 30:  # 30 second cooldown
                    time_since = current_time - last_send_time
                    logger.warning(f"🚫 [ATOMIC_DUPLICATE_BLOCKED] {signal_type} signal for {token_name} at {roi_percent:.1f}% sent {time_since:.1f}s ago (cooldown: 30s)")
                    logger.info(f"📊 [DEDUP_STATS] Dedup key: {dedup_key}, Last send: {last_send_time}, Current: {current_time}")
                    # 🔥 FIX Jan 2, 2026: DON'T return early! Mark as duplicate but continue to ensure DB write happens
                    # Previously this returned (True, None) which caused token_performance table to be empty!
                    is_duplicate_telegram_send = True
                    logger.warning(f"🔥 [DB_SAFETY] Duplicate Telegram blocked but continuing to ensure DB write for {token_name}")
            
            # ✅ PRE-MARK as sent BEFORE sending (prevents race condition)
            if not is_duplicate_telegram_send:
                self._memory_signals[dedup_key] = current_time
                logger.debug(f"🔒 [PRE_MARK] {signal_type} signal pre-marked for {token_name} at {roi_percent:.1f}% (dedup_key: {dedup_key})")
        
        # Lock released here - other tokens can proceed while this one sends
        
        # 🚨 CRITICAL USER RULE: NO SAFETY FILTERS FOR ACTIVE POSITIONS 🚨
        # Safety filters apply ONLY to pre-entry screening, NOT to exit signals from active monitoring
        if from_active_monitoring:
            logger.info(f"✅ [ACTIVE_POSITION] Bypassing safety checks for {token_name} - already monitoring")
        elif reason and "RUG PULL" in reason.upper():
            # SPECIAL CASE: Allow emergency rug exit signals through
            logger.warning(f"⚠️ [SAFETY_GATE] Allowing emergency rug exit for {token_name}")
        else:
            # Only apply safety gate for NEW signals, not for active monitoring positions
            safety_check = await self._emergency_safety_verification(token_data)
            if not safety_check['safe']:
                logger.error(f"🚫 [SAFETY_GUARD_BLOCKED] {token_name} exit: {safety_check['reason']}")
                logger.error(f"🚫 CRITICAL: Blocking potentially dangerous exit signal to protect users")
                return (False, None)  # 🎓 Return tuple: (success, exit_signal_id)
        
        # 🎓 Dec 17, 2025: Initialize exit_signal_id for proper return
        exit_signal_id = None
        
        try:
            # Use local formatting functions (bypassing blocked reliable_telegram_sender)
            def _format_multiplier(roi_percent):
                multiplier = (100 + roi_percent) / 100
                return f"{multiplier:.1f}x"
            
            def format_market_cap(market_cap):
                if market_cap >= 1_000_000:
                    return f"{market_cap / 1_000_000:.1f}M"
                elif market_cap >= 1_000:
                    return f"{market_cap / 1_000:.0f}K"
                else:
                    return f"{market_cap:.0f}"
            
            # Create exit message with proper formatting and monitoring info
            # 🔥 FIX: Use correct signal type in message (TAKE_PROFIT vs SELL)
            if signal_type == "TAKE_PROFIT":
                status_emoji = "💰"
                signal_header = "TAKE PROFIT SIGNAL"
                exit_icon = "📈"
            else:
                status_emoji = "🚨"
                signal_header = "SELL SIGNAL"
                exit_icon = "📉"
            
            roi_display = f"+{roi_percent:.1f}%" if roi_percent >= 0 else f"{roi_percent:.1f}%"
            multiplier_display = _format_multiplier(roi_percent)
            
            # Add monitoring completion info
            monitoring_info = ""
            if monitoring_hours is not None:
                monitoring_info = f"\n⏱️ **Monitored**: {monitoring_hours:.1f} hours"
            
            clean_exit_reason = _clean_tp_reason(reason)

            message = f"""{status_emoji} **{signal_header}** {status_emoji}

{exit_icon} **{token_name}** ({token_data.get('symbol', 'N/A')})
📊 **Final ROI**: {roi_display} ({multiplier_display})
🔻 **Reason**: {clean_exit_reason}{monitoring_info}

🔗 **Contract**: `{token_address}`
📈 **Final MC**: ${format_market_cap(token_data.get('market_cap', 0))}

⚠️ Exit position immediately!
🛑 Monitoring stopped."""
            
            # Send message using internal method (bypassing blocked reliable_telegram_sender)
            # 🔥 FIX Jan 2, 2026: Skip Telegram send for duplicates but still write to DB
            if is_duplicate_telegram_send:
                success = True  # Treat as success since Telegram was already sent
                logger.info(f"📨 [DUPLICATE_SKIP] Skipping Telegram send for {token_name} (already sent)")
            else:
                success = await self._send_telegram_message(message)
            
            if success:
                # Mark as sent (persistent tracking) - only for non-duplicates
                # 🔥 FIX: Use correct signal type for tracking
                if not is_duplicate_telegram_send:
                    metadata = {
                        'token_name': token_name,
                        'roi_percent': roi_percent,
                        'reason': reason,
                        'monitoring_hours': monitoring_hours
                    }
                    self._mark_as_sent(token_data, signal_type.lower(), None, metadata)
                
                # 🔥 DATABASE PERSISTENCE: Record exit to PostgreSQL for AI learning
                # 🔥 FIX Jan 2, 2026: This ALWAYS runs, even for duplicate Telegram sends!
                # 🔥 FIX: Pass correct signal_type to database (TAKE_PROFIT vs SELL)
                logger.error(f"🔍 [TRACE] About to call _record_exit_to_database for {token_name}")
                entry_signal_type = token_data.get('entry_signal_type', 'UNKNOWN')
                max_roi = token_data.get('max_roi', roi_percent)
                logger.error(f"🔍 [TRACE] Calling _record_exit_to_database(exit_type='{signal_type}', roi={roi_percent:.1f}%, hours={monitoring_hours}, tp_sequence=None)")
                # 🔥 Jan 17, 2026: Pass trade outcome aggregation fields
                db_write_success, exit_signal_id = _record_exit_to_database(
                    token_data, signal_type, roi_percent, entry_signal_type, monitoring_hours, max_roi, 
                    pattern_analysis, ai_reasoning=reason, exit_score_result=exit_score_result, 
                    tp_sequence=None,
                    stop_mode=token_data.get('stop_mode'),
                    structure_type=token_data.get('structure_type'),
                    ignition_score=token_data.get('ignition_score'),
                    exit_reason_detail=reason
                )
                logger.error(f"🔍 [TRACE] _record_exit_to_database returned: success={db_write_success}, exit_signal_id={exit_signal_id}")
                # 🎓 Dec 16, 2025: Store exit_signal_id in token_data for passive learning
                if exit_signal_id:
                    token_data['exit_signal_id'] = exit_signal_id
                    # 📊 Dec 24, 2025: Save S/R feedback for learning
                    _save_exit_sr_feedback(token_data, exit_signal_id, signal_type, roi_percent)
                
                # 🔥 CRITICAL: Check if database write failed (returns False on validation/retry failure)
                if not db_write_success:
                    logger.error(f"🚨 [DATABASE] Exit write returned False for {token_name} - DATA LOSS EVENT!")
                    logger.error(f"🚨 [DATABASE] Token will NOT appear in token_performance table!")
                    # Telegram message was sent - don't fail the whole operation
                    # But log prominently for debugging
                
                # Track in hourly metrics for accurate reporting - only for non-duplicates
                # 🔥 FIX Jan 2, 2026: Skip metrics for duplicates to avoid inflation
                if self.metrics_db and not is_duplicate_telegram_send:
                    try:
                        self.metrics_db.increment_counter('sell_signals')
                        # Note: total_signals only counts BUY signals, not exits
                        self.metrics_db.increment_counter('telegram_sent')
                        self.metrics_db.add_unique_token(token_data.get('address', ''))
                        logger.info(f"📊 Metrics: Tracked {signal_type} signal for {token_name}")
                    except Exception as e:
                        logger.error(f"⚠️ Failed to track exit metrics: {e}")
                
                logger.info(f"✅ [UnifiedSender] Full exit sent: {token_name} at {roi_display} ({reason})")
            else:
                # 🔒 ATOMIC CLEANUP: Remove pre-mark if send failed (allow retry)
                async with token_lock:
                    # Remove from in-memory tracking
                    if dedup_key in self._memory_signals:
                        del self._memory_signals[dedup_key]
                    
                    # Remove from bulletproof deduplicator (cross-process tracking)
                    # 🔥 FIX: Use correct signal type for cleanup
                    try:
                        from bulletproof_signal_deduplicator import bulletproof_dedup
                        bulletproof_dedup.unmark_signal_sent(token_data, signal_type.lower())
                        logger.warning(f"🔓 [PRE_MARK_REMOVED] {signal_type} signal pre-mark removed for {token_name} (in-memory + bulletproof)")
                    except Exception as unmark_error:
                        logger.error(f"⚠️ Failed to unmark from bulletproof dedup: {unmark_error}")
                
                logger.error(f"❌ [UnifiedSender] Failed to send exit signal: {token_name}")
                # Track failed telegram send
                if self.metrics_db:
                    try:
                        self.metrics_db.increment_counter('telegram_failed')
                    except Exception as e:
                        logger.error(f"⚠️ Failed to track telegram failure: {e}")
            
            # 🎓 Dec 17, 2025: Return tuple (success, exit_signal_id) for passive learning
            return (success, exit_signal_id if success else None)
            
        except Exception as e:
            # 🔒 ATOMIC CLEANUP: Remove pre-mark on exception (allow retry)
            try:
                async with token_lock:
                    # Remove from in-memory tracking
                    if dedup_key in self._memory_signals:
                        del self._memory_signals[dedup_key]
                    
                    # Remove from bulletproof deduplicator (cross-process tracking)
                    # 🔥 FIX: Use correct signal type for cleanup
                    try:
                        from bulletproof_signal_deduplicator import bulletproof_dedup
                        bulletproof_dedup.unmark_signal_sent(token_data, signal_type.lower())
                        logger.warning(f"🔓 [PRE_MARK_REMOVED] {signal_type} signal pre-mark removed for {token_name} (in-memory + bulletproof)")
                    except Exception as unmark_error:
                        logger.error(f"⚠️ Failed to unmark from bulletproof dedup: {unmark_error}")
            except Exception as cleanup_error:
                logger.error(f"⚠️ Failed to cleanup pre-mark: {cleanup_error}")
            
            logger.error(f"❌ [UnifiedSender] Error sending exit signal for {token_name}: {e}")
            return (False, None)  # 🎓 Return tuple: (success, exit_signal_id)
    
    async def send_status(self, token_data: Dict, message: str) -> bool:
        """Status updates disabled per user request - only buy/take-profit/sell signals"""
        token_name = token_data.get('name', 'Unknown')
        
        # 🚨 EMERGENCY SAFETY GATE - PREVENT RUG PULLS 🚨
        # Even though status is disabled, check safety in case this is enabled later
        safety_check = await self._emergency_safety_verification(token_data)
        if not safety_check['safe']:
            logger.error(f"🚫 [SAFETY_GUARD_BLOCKED] {token_name} status: {safety_check['reason']}")
            logger.error(f"🚫 CRITICAL: Would block potentially dangerous status signal if enabled")
        
        logger.info("📛 [UnifiedSender] Status updates disabled - only sending buy/take-profit/sell signals")
        return True  # Return success to avoid breaking calling code
    
    async def _track_signal(self, token_data: Dict, success: bool, source: str):
        """Centralized tracking - exactly once per confirmed send"""
        if not success:
            return
        
        # Try each tracking system in order
        tracking_systems = [
            ("offline_resistant_tracker", "track_signal_offline_safe"),
            ("bulletproof_signal_tracker", "track_signal"),
            ("centralized_signal_tracker", "track_signal")
        ]
        
        for module_name, func_name in tracking_systems:
            try:
                module = __import__(module_name)
                track_func = getattr(module, func_name)
                
                if module_name == "offline_resistant_tracker":
                    tracking_success = track_func(token_data, success, source)
                else:
                    tracking_success = track_func(token_data, success, source)
                
                if tracking_success:
                    logger.info(f"✅ [UnifiedSender] Signal tracked via {module_name}")
                    return
                    
            except Exception as e:
                logger.warning(f"⚠️ [UnifiedSender] {module_name} tracking failed: {e}")
                continue
        
        logger.error("❌ [UnifiedSender] ALL tracking systems failed")

    async def _emergency_safety_verification(self, token_data: Dict) -> Dict[str, Any]:
        """
        🚨 EMERGENCY SAFETY GATE 🚨
        Final verification before any signal reaches users - prevents rug pulls
        """
        token_name = token_data.get('name', 'Unknown')
        token_address = token_data.get('address', '')
        signal_category = token_data.get('signal_category', 'UNKNOWN')
        
        # 🚨 EMERGENCY RULE 0: BULLETPROOF VOLUME MANIPULATION CHECK (HIGHEST PRIORITY) 🚨
        try:
            from bulletproof_volume_guard import validate_signal_safety
            is_safe, volume_reason = validate_signal_safety(token_data)
            if not is_safe:
                logger.error(f"🚫 [BULLETPROOF_FINAL_BLOCK] {token_name}: {volume_reason}")
                return {'safe': False, 'reason': f'VOLUME MANIPULATION DETECTED: {volume_reason}'}
        except Exception as e:
            logger.error(f"🚫 [BULLETPROOF_ERROR] {token_name}: Volume check failed - {e}")
            return {'safe': False, 'reason': f'Volume safety check error: {str(e)}'}
        
        # 🔥 Jan 8, 2026: UNIFIED SIGNAL SYSTEM - All signals are BUY with 40% minimum
        # EMERGENCY RULE 1: Confidence threshold (unified - no more LEARNING signals)
        ai_confidence = token_data.get('ai_confidence', 0)
        signal_type = token_data.get('signal_type', 'UNKNOWN')
        
        # All signals use unified 40% threshold now
        min_confidence = 40
        if ai_confidence < min_confidence:
            logger.error(f"🚫 [CONFIDENCE_BLOCKED] {token_name}: {ai_confidence:.1f}% confidence below {min_confidence}% minimum")
            return {
                'safe': False,
                'reason': f'Signals require minimum {min_confidence}% AI confidence (got {ai_confidence:.1f}%)'
            }
        logger.info(f"✅ [BUY_APPROVED] {token_name}: {ai_confidence:.1f}% confidence passes {min_confidence}% threshold")
        
        # EMERGENCY RULE 2: Fresh liquidity verification (within 30 seconds)
        try:
            import requests
            import time
            
            # Get fresh DexScreener data
            dex_url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
            response = requests.get(dex_url, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                pairs = data.get('pairs', [])
                
                if not pairs:
                    return {'safe': False, 'reason': 'No trading pairs found - not tradeable'}
                
                # Check main pair liquidity
                main_pair = pairs[0]  # Highest volume pair
                fresh_liquidity = main_pair.get('liquidity', {}).get('usd', 0)
                
                # EMERGENCY RULE 3: Minimum $5K liquidity floor (non-adjustable)
                if fresh_liquidity < 5000:
                    return {
                        'safe': False, 
                        'reason': f'Fresh liquidity ${fresh_liquidity:,.0f} below $5K safety floor'
                    }
                
                logger.info(f"✅ [SAFETY_GATE] Fresh liquidity verified: ${fresh_liquidity:,.0f} for {token_name}")
                
        except Exception as e:
            logger.error(f"❌ [SAFETY_GATE] Failed fresh liquidity check for {token_name}: {e}")
            return {'safe': False, 'reason': 'Fresh liquidity verification failed'}
        
        # EMERGENCY RULE 4: Security verification required
        # Rely on comprehensive GoPlus risk scoring instead of hard liquidity lock requirement
        # This allows early memecoins through while still protecting against rugs via risk scores
        security_verified = token_data.get('security_verified', False)
        
        if not security_verified:
            return {'safe': False, 'reason': 'Security verification not completed'}
        
        # Risk score already validated during security verification (-3 to +7 acceptable)
        # No hard liquidity lock requirement - relies on GoPlus comprehensive analysis
        logger.info(f"✅ [SAFETY_GATE] {token_name} passed all safety checks (security verified, risk score acceptable)")
        
        # All safety checks passed
        return {'safe': True, 'reason': 'All safety checks passed'}

    def _log_comprehensive_signal_data(self, token_data: Dict, signal_type: str, conviction_score: int, telegram_success: bool, delivery_time: float = 0):
        """
        ENHANCEMENT: Comprehensive signal logging for traceability
        Logs: token_symbol, token_address, security_passed, sender_module, score, ai_confidence
        """
        try:
            token_symbol = token_data.get('symbol', 'UNK')
            token_address = token_data.get('address', 'Unknown')
            security_passed = token_data.get('security_verified', False)
            sender_module = "unified_sender"
            score = conviction_score
            ai_confidence = token_data.get('ai_confidence', 50)
            
            # Comprehensive logging entry
            logger.info(f"🔍 SIGNAL_TRACEABILITY: symbol={token_symbol}, address={token_address}, security_passed={security_passed}, sender_module={sender_module}, score={score}, ai_confidence={ai_confidence}%, telegram_success={telegram_success}, delivery_time={delivery_time:.3f}s")
            
            # Also log to file for audit trail
            import json
            from pathlib import Path
            
            audit_entry = {
                'timestamp': time.time(),
                'token_symbol': token_symbol,
                'token_address': token_address,
                'security_passed': security_passed,
                'sender_module': sender_module,
                'conviction_score': score,
                'ai_confidence': ai_confidence,
                'telegram_success': telegram_success,
                'delivery_time': delivery_time,
                'signal_type': signal_type
            }
            
            audit_log_path = Path("data/signal_audit_log.jsonl")
            audit_log_path.parent.mkdir(exist_ok=True)
            
            with open(audit_log_path, "a") as f:
                f.write(json.dumps(audit_entry) + "\n")
                
        except Exception as e:
            logger.error(f"❌ Failed to log comprehensive signal data: {e}")


# Global singleton instance
signal_bus = TelegramSignalService()

# Convenience functions for easy importing
async def send_buy_signal(token_data: Dict, signal_type: str, conviction_score: int, ai_reasoning: Optional[str] = None, super_ai_result: Optional[Dict] = None) -> bool:
    """Send buy signal through unified service - 🔥 FIX: Now passes super_ai_result for pattern saving"""
    return await signal_bus.send_buy_signal(token_data, signal_type, conviction_score, ai_reasoning, super_ai_result)

async def send_take_profit(token_data: Dict, level: str, roi_percent: float, reason: Optional[str] = None, monitoring_continues: bool = True, from_active_monitoring: bool = False, pattern_analysis: Optional[Dict[str, Any]] = None, exit_score_result: Optional[Dict[str, Any]] = None) -> bool:
    """Send take-profit signal through unified service"""
    return await signal_bus.send_take_profit(token_data, level, roi_percent, reason, monitoring_continues, from_active_monitoring, pattern_analysis, exit_score_result)

async def send_full_exit(token_data: Dict, roi_percent: float, reason: str, monitoring_hours: Optional[float] = None, from_active_monitoring: bool = False, pattern_analysis: Optional[Dict[str, Any]] = None, exit_score_result: Optional[Dict[str, Any]] = None) -> Tuple[bool, Optional[int]]:
    """Send full exit signal through unified service. Returns (success, exit_signal_id)."""
    return await signal_bus.send_full_exit(token_data, roi_percent, reason, monitoring_hours, from_active_monitoring, pattern_analysis, exit_score_result)

async def send_status(token_data: Dict, message: str) -> bool:
    """Send status update through unified service"""
    return await signal_bus.send_status(token_data, message)