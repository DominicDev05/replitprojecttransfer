"""
Token Monitoring Manager for Take-Profit and Sell Signals

This module manages continuous monitoring of tokens after buy signals,
coordinating multiple token monitors with rate limiting and intelligent lifecycle management.
"""

import asyncio
import time
import logging
import uuid
from typing import Dict, List, Set, Optional, Tuple, Union, Any
from datetime import datetime, timedelta

from token_tracking_state import TrackingState, TrackingStateManager, MonitoringStatus, StopReason
from chart_analyzer import ChartAnalyzer
from config import ENABLE_MACRO_EXIT_FILTER
from enhanced_volume_analysis import EnhancedVolumeAnalyzer
# LEGACY IMPORT DISABLED: dynamic_signal_generator deleted as part of cleanup
# from dynamic_signal_generator import DynamicSignalGenerator
from dexscreener_data_verifier import DexScreenerDataVerifier
from exit_strategy_ai_learning import exit_strategy_ai
from buy_signal_ai_learning import buy_signal_ai
from market_correlation_detector import market_correlation_detector
from production_logger import prod_log
from tp_scheduler import TPScheduler

logger = logging.getLogger(__name__)

# T006 (Mar 2026): RE-ENTRY COOLDOWN — prevents re-buying a token within 30 minutes of close
# Maps contract_address → close_timestamp (unix float).
# Checked in start_bot.py before allowing a new BUY signal on the same token.
_recently_closed: Dict[str, float] = {}
_REENTRY_COOLDOWN_SECONDS = 1800  # 30 minutes

def _record_position_closed(token_address: str, symbol: str = ""):
    """Record a closed position for re-entry cooldown. Safe to call multiple times."""
    if token_address:
        _recently_closed[token_address] = time.time()
        # Purge entries older than 2 hours to prevent unbounded growth
        cutoff = time.time() - 7200
        expired = [k for k, v in _recently_closed.items() if v < cutoff]
        for k in expired:
            del _recently_closed[k]
        logger.info(f"🔒 [RE-ENTRY COOLDOWN] {symbol or token_address[:8]}: recorded close, cooldown {_REENTRY_COOLDOWN_SECONDS//60}min")

try:
    from logging_utils import log_monitoring_heartbeat, log_hold_decision
    LOGGING_UTILS_AVAILABLE = True
except ImportError:
    LOGGING_UTILS_AVAILABLE = False

# Database imports for monitoring event logging
try:
    from app import db
    from models import TokenMonitoringEvents
    MONITORING_DB_AVAILABLE = True
    logger.info("✅ Database imports successful - Monitoring events will be saved to production database")
except Exception as e:
    logger.warning(f"⚠️ Database imports failed: {e} - Monitoring events will use production logger only")
    MONITORING_DB_AVAILABLE = False

# 🔥 CENTRALIZED DATABASE RETRY HELPER
def _db_retry_with_engine_refresh(operation_func, operation_name: str, max_retries: int = 3, base_delay: float = 0.5):
    """
    Centralized retry helper that properly handles stale database connections.
    
    **KEY FIX**: Disposes of SQLAlchemy engine to clear poisoned connection pool.
    
    Args:
        operation_func: Function to retry (should accept no arguments)
        operation_name: Name for logging
        max_retries: Number of retry attempts (default: 3 for reads, use 5 for writes)
        base_delay: Base delay in seconds for exponential backoff (default: 0.5s)
    
    Returns:
        Result from operation_func, or raises exception on failure
    """
    import psycopg2
    from sqlalchemy.exc import InterfaceError, OperationalError, InvalidRequestError
    from models import db
    
    last_error = None
    
    for attempt in range(max_retries):
        try:
            # On retry attempts, aggressively refresh database state
            if attempt > 0:
                from models import app
                try:
                    logger.info(f"🔄 [DATABASE RETRY] Attempt {attempt + 1}/{max_retries} for {operation_name}")
                    # 🔥 CRITICAL FIX: Wrap in app context for Flask-SQLAlchemy
                    with app.app_context():
                        db.session.rollback()  # Clear any bad transaction state
                        db.session.remove()  # Remove stale session from registry
                        db.engine.dispose()  # 🔥 CRITICAL: Dispose entire connection pool to clear poisoned connections
                    logger.info(f"✅ [DATABASE REFRESH] Engine disposed, pool cleared")
                except Exception as refresh_error:
                    logger.warning(f"⚠️ Session/engine refresh error: {refresh_error}")
            
            # Execute the operation
            return operation_func()
            
        except (InterfaceError, OperationalError, psycopg2.InterfaceError, InvalidRequestError) as db_error:
            last_error = db_error
            logger.error(f"❌ Database error in {operation_name} (attempt {attempt + 1}/{max_retries}): {db_error}", exc_info=True)
            
            # Try to rollback on error
            try:
                db.session.rollback()
            except:
                pass
            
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

# 🔒 DATABASE-BACKED SIGNAL TRACKING (Restart-Proof)
def check_signal_already_sent(token_address: str, signal_type: str, session_id: str = None) -> bool:
    """
    Check if a signal was already sent for this token (survives restarts).
    Returns True if duplicate, False if safe to send.
    
    🔥 CRITICAL FIX: Uses centralized retry helper with engine disposal.
    FAIL-CLOSED: On database errors, returns True (blocks signal) to prevent duplicates.
    SESSION + HISTORICAL AWARE: Checks both current session AND all historical sessions.
    """
    from models import app, db, SignalHistory
    
    def _do_check():
        with app.app_context():
            # Fast path: Check current session first
            if session_id:
                session_signal = SignalHistory.query.filter_by(
                    token_address=token_address,
                    signal_type=signal_type,
                    monitoring_session_id=session_id
                ).first()
                
                if session_signal:
                    time_since = (datetime.utcnow() - session_signal.signal_timestamp).total_seconds()
                    logger.warning(f"🚫 DUPLICATE BLOCKED (CURRENT SESSION): {signal_type} for {token_address[:8]}... sent {time_since:.0f}s ago")
                    return True
            
            # Safety net: Check ALL historical sessions
            any_signal = SignalHistory.query.filter_by(
                token_address=token_address,
                signal_type=signal_type
            ).first()
            
            if any_signal:
                time_since = (datetime.utcnow() - any_signal.signal_timestamp).total_seconds()
                session_info = f" (session: {any_signal.monitoring_session_id[:8]}...)" if any_signal.monitoring_session_id else ""
                logger.warning(f"🚫 DUPLICATE BLOCKED (HISTORICAL): {signal_type} for {token_address[:8]}... sent {time_since:.0f}s ago{session_info}")
                return True
            
            return False
    
    try:
        # Use centralized retry with max_retries=3 (read operation)
        return _db_retry_with_engine_refresh(_do_check, f"check_signal_{signal_type}_{token_address[:8]}", max_retries=3)
    except Exception as e:
        # FAIL-CLOSED: Return True to block signal on any error
        logger.error(f"🚨 FAIL-CLOSED: Blocking {signal_type} for {token_address[:8]} due to error: {e}")
        return True

def check_monitoring_should_stop(token_address: str, session_id: str = None, session_start_time: datetime = None) -> tuple:
    """
    Check database to see if monitoring should be stopped for this token.
    Returns tuple: (should_stop: bool, reason: StopReason)
    
    CRITICAL SAFETY NET: Checks BOTH current session AND all historical sessions.
    This prevents monitoring restart bugs where new sessions lose context of prior exits.
    """
    try:
        from models import app, db, SignalHistory
        with app.app_context():
            # SAFETY NET: Check for ANY historical SELL signal across ALL sessions
            any_sell = SignalHistory.query.filter_by(
                token_address=token_address,
                signal_type='SELL'
            ).first()
            
            if any_sell:
                session_info = f" (session: {any_sell.monitoring_session_id[:8]}...)" if any_sell.monitoring_session_id else ""
                logger.warning(f"🛑 HISTORICAL STOP: {token_address[:8]}... - SELL signal found{session_info}")
                return True, StopReason.SELL_SIGNAL
            
            # SAFETY NET: Check for SELL signal or 100%-sold across ALL sessions
            # T005 (Mar 2026): Stop only when a SELL fires — not on TP count.
            # Unlimited TPs allowed until total position is closed.
            total_tp_count = SignalHistory.query.filter(
                SignalHistory.token_address == token_address,
                SignalHistory.signal_type.in_(['TP_1', 'TP_2', 'TP_3', 'TP_4'])
            ).count()
            
            # Historical hard cap retained at 8 TPs as sanity guard (far above practical max of 4-5)
            if total_tp_count >= 8:
                logger.warning(f"🛑 HISTORICAL STOP: {token_address[:8]}... - {total_tp_count} TP signals found (sanity cap)")
                return True, StopReason.MAX_TAKE_PROFITS
            
            # Current session check (fast path for recent signals)
            if session_id or session_start_time:
                base_filters = [SignalHistory.token_address == token_address]
                
                if session_id:
                    base_filters.append(SignalHistory.monitoring_session_id == session_id)
                elif session_start_time:
                    base_filters.append(SignalHistory.signal_timestamp >= session_start_time)
                
                # Check current session SELL
                session_sell = SignalHistory.query.filter(
                    *base_filters,
                    SignalHistory.signal_type == 'SELL'
                ).first()
                
                if session_sell:
                    logger.info(f"🛑 CURRENT SESSION STOP: {token_address[:8]}... - SELL in this session")
                    return True, StopReason.SELL_SIGNAL
                
                # Check current session TPs
                session_tp_count = SignalHistory.query.filter(
                    *base_filters,
                    SignalHistory.signal_type.in_(['TP_1', 'TP_2', 'TP_3', 'TP_4'])
                ).count()
                
                # T005: No session-level TP count stop — only SELL or sanity cap
                if session_tp_count >= 8:
                    logger.info(f"🛑 CURRENT SESSION STOP: {token_address[:8]}... - {session_tp_count} TPs (sanity cap)")
                    return True, StopReason.MAX_TAKE_PROFITS
            
            return False, None
    except Exception as e:
        logger.error(f"❌ Error checking monitoring status: {e}")
        # FAIL-SAFE: On error, don't stop (allow monitoring to continue with other safety checks)
        return False, None

def record_signal_sent(token_address: str, token_name: str, token_symbol: str, 
                       signal_type: str, roi_pct: float, price: float, market_cap: float,
                       session_id: str = None, session_start: datetime = None):
    """
    Persist signal to database with atomic transaction, verification, and retry logic.
    🔥 CRITICAL FIX: Uses centralized retry helper with engine disposal (max_retries=5 for write).
    FAIL-CLOSED: Raises exception if database write fails after retries.
    3-LAYER LOGGING: Always logs to file even if DB fails.
    """
    from utils.signal_logger import log_signal, log_database_operation
    from models import app, db, SignalHistory
    
    # Payload for file logging (independent of DB)
    payload = {
        "roi_pct": roi_pct,
        "price": price,
        "market_cap": market_cap
    }
    
    def _do_write():
        with app.app_context():
            # SESSION-AWARE TP COUNT: Only count TP signals from current session
            base_filters = [
                SignalHistory.token_address == token_address,
                SignalHistory.signal_type.in_(['TP_1', 'TP_2', 'TP_3', 'TP_4'])
            ]
            
            if session_id:
                base_filters.append(SignalHistory.monitoring_session_id == session_id)
            elif session_start:
                base_filters.append(SignalHistory.monitoring_session_start >= session_start)
            
            tp_count = SignalHistory.query.filter(*base_filters).count()
            
            # Determine if monitoring should stop
            # Feb 26, 2026: Stop at TP4 (4 levels) or on SELL
            is_sell = signal_type == 'SELL'
            is_fourth_tp = signal_type in ['TP_1', 'TP_2', 'TP_3', 'TP_4'] and (tp_count + 1) >= 4
            monitoring_active = not (is_sell or is_fourth_tp)
            
            # Create signal record
            signal = SignalHistory(
                token_address=token_address,
                token_name=token_name,
                token_symbol=token_symbol,
                signal_type=signal_type,
                roi_at_signal=roi_pct,
                price_at_signal=price,
                market_cap_at_signal=market_cap,
                monitoring_active=monitoring_active,
                tp_count=tp_count + 1 if signal_type in ['TP_1', 'TP_2', 'TP_3', 'TP_4'] else 0,
                monitoring_session_id=session_id,
                monitoring_session_start=session_start
            )
            
            db.session.add(signal)
            db.session.commit()
            
            log_database_operation(token_address, signal_type, "COMMIT", True)
            
            # VERIFY write succeeded
            verify = SignalHistory.query.filter_by(
                token_address=token_address,
                signal_type=signal_type,
                monitoring_session_id=session_id
            ).first()
            
            if not verify:
                raise RuntimeError(f"DB write verification failed for {signal_type}")
            
            log_database_operation(token_address, signal_type, "VERIFY", True, verification_passed=True)
            
            # Log to file (3-layer logging)
            log_signal(token_address, signal_type, session_id, payload, token_name, token_symbol)
            
            status = "🛑 STOP" if not monitoring_active else "✅ CONTINUE"
            session_info = f" [Session: {session_id[:8]}...]" if session_id else ""
            logger.info(f"💾 Signal recorded: {token_name} - {signal_type} ({status} monitoring){session_info}")
            
            return True  # Success
    
    try:
        # Use centralized retry with max_retries=5 (write operation)
        return _db_retry_with_engine_refresh(_do_write, f"record_signal_{signal_type}_{token_address[:8]}", max_retries=5)
    except Exception as e:
        # All retries failed - log to file and raise
        log_signal(token_address, signal_type, session_id, {**payload, "db_error": str(e)}, token_name, token_symbol)
        log_database_operation(token_address, signal_type, "FINAL_FAILURE", False, error=str(e))
        
        error_msg = f"CRITICAL DB WRITE FAILURE for {token_address[:8]}... {signal_type}: {e}"
        logger.critical(error_msg)
        
        # TODO: Send admin alert here
        # alert_admin(error_msg)
        
        raise RuntimeError(error_msg)

def build_enriched_token_data(state: TrackingState) -> dict:
    """Build enriched token data for AI learning with all context"""
    return {
        "address": state.address,
        "symbol": state.symbol,
        "name": state.name,
        "entry_market_cap": state.entry_market_cap,
        "market_cap": state.current_market_cap,  # 🔥 FIX Nov 28: Add as 'market_cap' for exit signal fallback
        "current_market_cap": state.current_market_cap,
        "entry_price": state.entry_price,  # 🔥 FIX Nov 28: Add entry price for AI learning
        "price": state.current_price,  # 🔥 FIX Nov 28: Add current price
        "entry_liquidity": getattr(state, 'entry_liquidity', 0),
        "liquidity": getattr(state, 'current_liquidity', 0),
        "chart_momentum": getattr(state, 'chart_momentum', 'neutral'),
        "social_strength": getattr(state, 'social_strength', 50),
        "conviction_score": getattr(state, 'conviction_score', 8),
        "ai_confidence": getattr(state, 'ai_confidence', 0.0),  # 🔥 FIX Nov 28: Add AI confidence for learning
        "signal_category": getattr(state, 'signal_category', 'UNKNOWN'),  # 🔥 FIX Dec 2: Add signal_category for AI learning
        "signal_type": getattr(state, 'signal_type', 'UNKNOWN'),  # 🔥 FIX Dec 2: Add signal_type for consistency
        "max_roi_pct": state.max_roi_pct,  # 🔥 FIX Nov 28: CRITICAL - Track high-water mark for AI learning!
        "max_roi": state.max_roi_pct,  # 🔥 FIX Nov 28: Also add as 'max_roi' for _record_exit_to_database compatibility
        "worst_drawdown_pct": state.worst_drawdown_pct,
        "monitoring_session_id": state.monitoring_session_id
    }

class TokenMonitor:
    """Individual token monitor with adaptive polling"""
    
    def __init__(self, state: TrackingState, manager: 'TokenMonitoringManager'):
        self.state = state
        self.manager = manager
        self.monitoring_task: Optional[asyncio.Task] = None
        self.poll_interval = 30  # Start with 30 seconds
        self.min_poll_interval = 15  # Minimum 15 seconds
        self.max_poll_interval = 300  # Maximum 5 minutes
        self._stop_called = False  # Prevent double-stop
        self._ai_outcome_recorded = False  # Track if AI learning outcome was recorded
        
    async def start_monitoring(self):
        """Start the monitoring task"""
        if self.monitoring_task and not self.monitoring_task.done():
            return
            
        self.monitoring_task = asyncio.create_task(self._monitor_loop())
        logger.info(f"🔍 Started monitoring {self.state.symbol} ({self.state.address[:8]}...)")
        
        # 📊 SAVE MONITORING SESSION TO DATABASE (AI Learning System)
        try:
            from chart_pattern_saver import save_monitoring_session
            
            # 🔥 FIX: Include ALL required parameters (was missing 7!)
            save_monitoring_session(
                monitoring_session_id=self.state.monitoring_session_id,  # 🔥 Fixed parameter name
                token_address=self.state.address,
                token_name=self.state.name,
                token_symbol=self.state.symbol,
                entry_price=self.state.entry_price,
                entry_market_cap=self.state.entry_market_cap,
                entry_liquidity=getattr(self.state, 'entry_liquidity', 0),  # 🔥 Added
                signal_type=getattr(self.state, 'signal_type', 'UNKNOWN'),  # 🔥 Added
                conviction_score=getattr(self.state, 'conviction_score', 0),  # 🔥 Added
                ai_confidence=getattr(self.state, 'ai_confidence', 0.0),  # 🔥 Added
                tp1_target=self.state.take_profit_levels[0].target_price if len(self.state.take_profit_levels) > 0 else None,  # 🔥 Extract price from TakeProfitLevel object
                tp2_target=self.state.take_profit_levels[1].target_price if len(self.state.take_profit_levels) > 1 else None,  # 🔥 Extract price from TakeProfitLevel object
                tp3_target=self.state.take_profit_levels[2].target_price if len(self.state.take_profit_levels) > 2 else None   # 🔥 Extract price from TakeProfitLevel object
            )
            logger.info(f"💾 [MONITORING_SESSION] Session {self.state.monitoring_session_id[:8]}... saved to database for {self.state.symbol}")
        except Exception as e:
            # Don't fail monitoring if session save fails
            logger.error(f"❌ [MONITORING_SESSION] Failed to save session start: {e}", exc_info=True)  # 🔥 Added exc_info for stack trace
    
    async def stop_monitoring(self, reason: StopReason, notify: bool = True):
        """Stop monitoring and cleanup"""
        # Prevent double-stop (e.g., SELL_SIGNAL then ERROR from task cancellation)
        if self._stop_called:
            logger.debug(f"🛑 {self.state.symbol} stop_monitoring already called, skipping")
            return
        self._stop_called = True
        
        if self.monitoring_task:
            self.monitoring_task.cancel()
            try:
                await self.monitoring_task
            except asyncio.CancelledError:
                pass
        
        # AI LEARNING: Record outcomes ONLY if not already recorded by exit handlers
        # Exit handlers set _ai_outcome_recorded=True after successful recording
        if not self._ai_outcome_recorded:
            try:
                hours_held = (time.time() - self.state.entry_time) / 3600
                token_data = build_enriched_token_data(self.state)
                
                # Record exit strategy outcome
                exit_strategy_ai.record_monitoring_complete(
                    token_data=token_data,
                    final_roi=self.state.current_roi_pct,
                    max_roi_achieved=self.state.max_roi_pct,
                    hours_held=hours_held,
                    stop_reason=reason.value
                )
                
                # Record buy signal outcome for AI learning
                buy_signal_ai.record_buy_signal_outcome(
                    token_data=token_data,
                    final_roi=self.state.current_roi_pct,
                    max_roi=self.state.max_roi_pct,
                    hours_held=hours_held,
                    conviction_score=getattr(self.state, 'conviction_score', 8),
                    exit_reason=reason.value
                )
                
                logger.info(f"✅ Fallback AI learning recorded for {self.state.symbol} ({reason.value})")
                
            except Exception as e:
                logger.error(f"❌ Failed to record AI learning outcomes in fallback: {e}")
        
        # PASSIVE LEARNING: Start post-exit tracking to learn if we sold too early/late
        try:
            from passive_learning_tracker import passive_learning_tracker
            
            # Build state data for passive learning
            # 🎓 Dec 16, 2025: Include exit_signal_id for checkpoint linkage
            passive_state_data = {
                'address': self.state.address,
                'symbol': self.state.symbol,
                'name': self.state.name,
                'final_price': self.state.current_price,
                'current_price': self.state.current_price,
                'final_market_cap': self.state.current_market_cap,
                'current_market_cap': self.state.current_market_cap,
                'final_roi_pct': self.state.current_roi_pct,
                'stop_reason': reason.value,
                'entry_price': self.state.entry_price,
                'entry_market_cap': self.state.entry_market_cap,
                'entry_time': self.state.entry_time,
                # 🎓 Pass exit_signal_id if available (from TP/SELL signal saving)
                'exit_signal_id': getattr(self.state, 'last_exit_signal_id', None)
            }
            
            passive_learning_tracker.start_learning(passive_state_data)
            logger.info(f"🎓 Started passive learning with exit_signal_id={passive_state_data.get('exit_signal_id')}")
            
        except Exception as e:
            logger.error(f"❌ Failed to start passive learning: {e}")
        
        self.state.stop_monitoring(reason)
        self.manager.state_manager.save_state(self.state)
        
        # CRITICAL: Remove this monitor from manager's dict to prevent duplicate signals
        if self.state.address in self.manager.monitors:
            del self.manager.monitors[self.state.address]
            logger.debug(f"🗑️ Removed {self.state.symbol} from active monitors dict")
        
        # No standalone monitoring stopped messages - status included in final sell/take-profit signals only
        
        logger.info(f"⏹️ Stopped monitoring {self.state.symbol}: {reason.value}")
        
        # 📊 STOP MONITORING SESSION IN DATABASE (AI Learning System)
        try:
            from chart_pattern_saver import stop_monitoring_session
            stop_monitoring_session(
                monitoring_session_id=self.state.monitoring_session_id,
                stop_reason=reason.value,
                final_roi=self.state.current_roi_pct,
                tp_count=self.state.take_profit_count
            )
            logger.info(f"💾 [MONITORING_SESSION] Session {self.state.monitoring_session_id} stopped in database")
        except Exception as e:
            # Don't fail monitoring if session save fails
            logger.error(f"❌ [MONITORING_SESSION] Failed to save session stop: {e}")
        
        # 🔥 PRODUCTION LOGGING: Monitor session stop
        from production_logger import prod_log
        prod_log.monitoring_lifecycle(
            lifecycle_event='SESSION_STOP',
            session_id=self.state.monitoring_session_id,
            token_address=self.state.address,
            token_name=self.state.name,
            details={
                'symbol': self.state.symbol,
                'stop_reason': reason.value,
                'final_roi': self.state.current_roi_pct,
                'max_roi': self.state.max_roi_pct,
                'tp_count': self.state.take_profit_count,
                'hours_held': (time.time() - self.state.entry_time) / 3600
            }
        )
    
    async def _monitor_loop(self):
        """Main monitoring loop with adaptive polling"""
        try:
            while not self.state.should_stop_monitoring:
                # 🔒 SESSION-AWARE DATABASE CHECK: Should monitoring stop? (SELL or 3 TPs sent in THIS session)
                from datetime import datetime as dt
                session_start_dt = dt.fromtimestamp(self.state.monitoring_session_start_time) if self.state.monitoring_session_start_time else None
                
                should_stop, stop_reason = check_monitoring_should_stop(
                    self.state.address,
                    session_id=self.state.monitoring_session_id,
                    session_start_time=session_start_dt
                )
                
                if should_stop:
                    logger.info(f"🛑 SESSION-AWARE STOP: {self.state.symbol} - {stop_reason.value}")
                    await self.stop_monitoring(stop_reason, notify=False)
                    break
                
                # Feb 26, 2026: Hard exit if position was already fully closed (prevents phantom signals)
                if getattr(self.state, 'position_fully_closed', False):
                    logger.info(f"🛑 [CLOSED] {self.state.symbol}: position_fully_closed=True — exiting monitor loop")
                    break
                
                # SAFETY: Double-check status hasn't changed (prevent race conditions)
                if self.state.status == MonitoringStatus.STOPPED:
                    logger.debug(f"🛑 {self.state.symbol} already stopped, exiting loop")
                    break
                    
                # Check rate limits before making requests
                await self.manager.rate_limiter.acquire()
                
                # 🔧 Jan 21, 2026: Reset MODE evaluation flag at start of each cycle
                # FAILSAFE can only fire AFTER MODE logic has had a chance to evaluate
                self.state.mode_evaluated_this_tick = False
                
                # Update token data
                success = await self._update_token_data()
                
                if success:
                    # Analyze for signals
                    await self._analyze_signals()
                    
                    # 🔥 UNIFIED LOGGING: Periodic heartbeat every 10 cycles
                    # Format: [TOKEN | MONITORING | STATUS | RESULT]
                    if not hasattr(self, '_heartbeat_counter'):
                        self._heartbeat_counter = 0
                    self._heartbeat_counter += 1
                    
                    if self._heartbeat_counter % 10 == 0:  # Log every 10 cycles (~2.5 min)
                        ai_state = "HEALTHY" if self.state.current_roi_pct > 0 else "AT_RISK"
                        if self.state.current_roi_pct > 100:
                            ai_state = "STRONG_PROFIT"
                        elif self.state.current_roi_pct < -20:
                            ai_state = "SIGNIFICANT_LOSS"
                        
                        support_level = getattr(self.state, 'last_known_support_level', None)
                        resistance_level = getattr(self.state, 'last_known_resistance_level', None)
                        
                        if LOGGING_UTILS_AVAILABLE:
                            log_monitoring_heartbeat(
                                token_ticker=self.state.name,
                                current_roi=self.state.current_roi_pct,
                                peak_roi=self.state.max_roi_pct,
                                current_price=self.state.current_price,
                                support_level=support_level,
                                resistance_level=resistance_level,
                                ai_state=ai_state,
                                hold_reason=f"Cycle #{self._heartbeat_counter}, TP count: {self.state.take_profit_count}"
                            )
                        else:
                            # Fallback to standardized format
                            logger.info(f"[{self.state.name} | MONITORING | STATUS | ⏳ HOLD]")
                            logger.info(f"   📈 ROI: {self.state.current_roi_pct:+.1f}% (Peak: {self.state.max_roi_pct:+.1f}%)")
                            logger.info(f"   💵 Price: ${self.state.current_price:.8f}")
                            logger.info(f"   🤖 AI State: {ai_state}")
                    
                    # Update poll interval based on volatility
                    self._adapt_poll_interval()
                    
                    # Save state
                    self.manager.state_manager.save_state(self.state)
                else:
                    # On error, increase poll interval
                    self.poll_interval = min(self.poll_interval * 1.5, self.max_poll_interval)
                
                # Check if we should stop
                if self.state.should_stop_monitoring:
                    reason = self._determine_stop_reason()
                    await self.stop_monitoring(reason)
                    break
                
                # Wait for next poll
                await asyncio.sleep(self.poll_interval)
                
        except asyncio.CancelledError:
            logger.debug(f"Monitoring cancelled for {self.state.symbol}")
        except Exception as e:
            logger.error(f"❌ Monitor error for {self.state.symbol}: {e}")
            await self.stop_monitoring(StopReason.ERROR)
    
    async def _update_token_data(self) -> bool:
        """Update token price and market data"""
        try:
            # Get current price data
            dex_verifier = DexScreenerDataVerifier()
            data = await dex_verifier.get_token_data_async(self.state.address)
            
            if not data or 'price' not in data:
                # Data validation failed or API error - keep using last known good data
                logger.warning(f"⚠️ {self.state.symbol}: No valid data from DexScreener, using last known values")
                return False
            
            new_price = float(data.get('price', 0))
            if new_price <= 0:
                return False
            
            # 🚨 PRICE SPIKE DETECTION: Reject impossible price changes
            if self.state.current_price > 0:  # Only check if we have previous price
                price_change_pct = ((new_price - self.state.current_price) / self.state.current_price) * 100
                
                # Flag 500%+ changes in one poll cycle (typically 15 seconds)
                if abs(price_change_pct) > 500:
                    logger.error(f"🚨 SUSPICIOUS PRICE SPIKE DETECTED for {self.state.symbol}!")
                    logger.error(f"   Old: ${self.state.current_price:.8f} → New: ${new_price:.8f} ({price_change_pct:+.1f}%)")
                    logger.error(f"   REJECTING THIS DATA READING - likely API glitch or FDV contamination")
                    
                    # Skip this reading, use last known good price
                    return False
            
            # Update price tracking
            price_increased = self.state.update_price(new_price)
            
            # **FIX: Update current market cap for AI and telegram signals**
            current_market_cap = data.get('market_cap', 0)
            if current_market_cap > 0:
                self.state.current_market_cap = int(current_market_cap)
                # Track peak market cap for accurate ROI/drawdown calculations
                if self.state.current_market_cap > self.state.max_market_cap:
                    self.state.max_market_cap = self.state.current_market_cap
                    logger.debug(f"📈 {self.state.symbol}: New peak MC ${self.state.max_market_cap:,.0f}")
                
                # **ATH TRACKING: Update ATH when new high is reached**
                if self.state.current_market_cap > self.state.ath_market_cap:
                    self.state.ath_market_cap = self.state.current_market_cap
                    self.state.ath_price = new_price
                    self.state.ath_timestamp = time.time()
                    logger.info(f"🏆 {self.state.symbol}: NEW ATH - Price: ${new_price:.8f}, MC: ${current_market_cap:,.0f}")
                
                logger.debug(f"📊 {self.state.symbol}: Updated market cap to ${current_market_cap:,.0f}")
            
            # 🚨 CRITICAL RUG FIX: Update current_liquidity for VALID data only
            # Differentiate between real zeros (rug) vs invalid/missing data (API issue)
            liquidity_raw = data.get('liquidity')
            
            # Defensive type conversion: handle None, strings, and non-numeric values
            liquidity_is_valid = False
            liquidity = 0
            
            try:
                if liquidity_raw is not None:
                    liquidity = float(liquidity_raw)
                    liquidity_is_valid = True
                else:
                    # None means data is missing, not zero
                    logger.debug(f"⚠️ {self.state.symbol}: Liquidity data missing from API (None)")
                    liquidity_is_valid = False
            except (ValueError, TypeError):
                # If conversion fails, data is invalid
                logger.warning(f"⚠️ {self.state.symbol}: Invalid liquidity data '{liquidity_raw}' from API")
                liquidity_is_valid = False
            
            # Only update state if we got VALID numeric data (including valid zeros)
            if liquidity_is_valid:
                self.state.current_liquidity = int(liquidity)
                if liquidity > 0:
                    logger.debug(f"💧 {self.state.symbol}: Updated liquidity to ${liquidity:,.0f}")
                else:
                    # Real zero from valid API response = potential rug
                    logger.warning(f"🚨 {self.state.symbol}: Liquidity is $0 from valid API response - potential rug pull!")
            else:
                # Invalid/missing data: keep old liquidity value, don't count as zero
                logger.debug(f"💧 {self.state.symbol}: Keeping previous liquidity ${self.state.current_liquidity:,.0f} (bad API data)")
            
            # Update market correlation detector with token snapshot
            market_correlation_detector.update_token_snapshot(
                address=self.state.address,
                market_cap=current_market_cap,
                price=new_price,
                liquidity=liquidity
            )
            
            # Log significant price movements
            roi = self.state.current_roi_pct
            if abs(roi) > 10:  # Log if >10% movement
                logger.info(f"💰 {self.state.symbol}: {roi:+.1f}% ROI (${new_price:.8f}) | MC: ${self.state.current_market_cap:,.0f}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to update data for {self.state.symbol}: {e}")
            return False
    
    async def _analyze_signals(self):
        """Analyze current conditions for take-profit and sell signals"""
        try:
            # CRITICAL GUARD: Skip ALL signal analysis if already stopped/sold
            if self.state.status == MonitoringStatus.STOPPED:
                logger.info(f"⏸️ Skipping signal analysis for {self.state.symbol} - monitoring stopped")
                return
            
            # 🚨 CRITICAL: If SELL signal was sent, STOP IMMEDIATELY - no more signals!
            if "SELL" in self.state.signals_sent:
                logger.warning(f"🛑 {self.state.symbol} has SELL signal - stopping all monitoring immediately")
                await self.stop_monitoring(StopReason.SELL_SIGNAL)
                return
            
            # 🚨 CRITICAL RUG DETECTION: ALWAYS check first (even after 3 TPs)
            await self._check_rug_detection()
            
            # If RUG was detected and SELL sent, stop immediately
            if "SELL" in self.state.signals_sent or self.state.status == MonitoringStatus.STOPPED:
                return
            
            # 🔥 5-MINUTE ENTRY ACCEPTANCE (Jan 28, 2026) - Expert recommendation
            # If no higher-low OR acceptance above entry within 5 minutes → quick exit (small loss)
            # Good entries get accepted fast, bad entries stall or fade
            await self._check_entry_acceptance()
            
            # If entry was rejected, stop monitoring
            if "SELL" in self.state.signals_sent or self.state.status == MonitoringStatus.STOPPED:
                return
            
            # 🔥 FAST SUPPORT INVALIDATION (Jan 28, 2026)
            # If support breaks and no reclaim in 3-5 min → SELL immediately
            await self._check_fast_support_invalidation()
            
            # If support was invalidated, stop monitoring
            if "SELL" in self.state.signals_sent or self.state.status == MonitoringStatus.STOPPED:
                return
            
            # 🔥 DOUBLE STRUCTURE FAILURE FAST EXIT (Feb 23, 2026)
            # Both trendline AND support broken + bearish trendline above = immediate exit
            await self._check_double_structure_failure()
            
            if "SELL" in self.state.signals_sent or self.state.status == MonitoringStatus.STOPPED:
                return
            
            # 🔥 HARD PAIN CAP (Jan 28, 2026)
            # -35% max loss WITHOUT higher-low formation - absolute limit
            await self._check_hard_pain_cap()
            
            # If pain cap was hit, stop monitoring
            if "SELL" in self.state.signals_sent or self.state.status == MonitoringStatus.STOPPED:
                return
            
            # T005 (Mar 2026): EXTENDED PASSIVE RUG MONITORING after position fully closed
            # Monitoring only ends when total_sold_pct >= 100 (position fully closed).
            # Keeping rug detection active post-close is harmless and prevents QCAT scenarios.
            if getattr(self.state, 'position_fully_closed', False) or getattr(self.state, 'total_sold_pct', 0.0) >= 100.0:
                # Position is fully closed — only run rug detection, stop all other checks
                time_since_close = time.time() - (self.state.last_signal_time or time.time())
                extended_monitoring_hours = 2.0
                if time_since_close > (extended_monitoring_hours * 3600):
                    logger.info(f"⏰ {self.state.symbol}: Extended rug monitoring complete ({extended_monitoring_hours}h after full close) — stopping")
                    await self.stop_monitoring(StopReason.MAX_TAKE_PROFITS)
                    return
                else:
                    remaining_minutes = ((extended_monitoring_hours * 3600) - time_since_close) / 60
                    logger.debug(f"🛡️ {self.state.symbol}: Position fully closed — rug monitoring only ({remaining_minutes:.0f}min remaining)")
                    return
            
            # Normal monitoring: Check sell signal conditions FIRST (higher priority than TP)
            await self._check_sell_signals()
            
            # If SELL was just sent, don't check TP
            if "SELL" in self.state.signals_sent or self.state.status == MonitoringStatus.STOPPED:
                return
            
            # Check take-profit conditions
            await self._check_take_profit_signals()
            
        except Exception as e:
            logger.error(f"❌ Signal analysis error for {self.state.symbol}: {e}")
    
    async def _check_rug_detection(self):
        """
        🚨 CRITICAL RUG DETECTION 🚨
        Monitors liquidity to detect rug pulls in real-time with confirmation mechanism.
        When liquidity is removed, ROI is set to -100% and immediate SELL signal is sent.
        
        DEFENSIVE LOGIC:
        - Requires multiple consecutive zero/low readings to avoid false positives
        - Only applies absolute threshold to tokens with sufficient entry liquidity
        - Differentiates between missing data and actual rugpull
        """
        try:
            # Get current liquidity (updated by _update_token_data)
            current_liquidity = getattr(self.state, 'current_liquidity', 0)
            entry_liquidity = getattr(self.state, 'entry_liquidity', 0)
            
            # Initialize rug confirmation counter if not exists
            if not hasattr(self.state, 'zero_liquidity_count'):
                self.state.zero_liquidity_count = 0
            if not hasattr(self.state, 'last_valid_liquidity'):
                self.state.last_valid_liquidity = entry_liquidity
            
            # Define rug detection thresholds
            RELATIVE_LIQUIDITY_DROP = 0.95  # 95% drop from entry (very aggressive)
            CONFIRMATION_REQUIRED = 3  # Require 3 consecutive zero/low readings
            MIN_ENTRY_LIQUIDITY_FOR_ABSOLUTE_CHECK = 10000  # Only check absolute threshold if entry was >$10K
            
            # Update last valid liquidity if current reading is positive
            if current_liquidity > 0:
                self.state.last_valid_liquidity = current_liquidity
                self.state.zero_liquidity_count = 0  # Reset confirmation counter
            
            # Check for rug pull conditions
            is_rug = False
            rug_reason = ""
            
            # Case 1: Massive liquidity drop (95%+) from entry - ONLY if entry liquidity was substantial
            if entry_liquidity >= MIN_ENTRY_LIQUIDITY_FOR_ABSOLUTE_CHECK:
                if current_liquidity > 0 and current_liquidity < (entry_liquidity * (1 - RELATIVE_LIQUIDITY_DROP)):
                    liquidity_drop_pct = ((entry_liquidity - current_liquidity) / entry_liquidity) * 100
                    is_rug = True
                    rug_reason = f"Liquidity dropped {liquidity_drop_pct:.1f}% from ${entry_liquidity:,.0f} to ${current_liquidity:,.0f}"
            
            # Case 2: Complete liquidity removal - Requires confirmation
            if current_liquidity <= 0:
                self.state.zero_liquidity_count += 1
                logger.warning(f"⚠️ {self.state.symbol}: Zero liquidity reading #{self.state.zero_liquidity_count}/{CONFIRMATION_REQUIRED}")
                
                # Only trigger rug if we have multiple consecutive zero readings
                if self.state.zero_liquidity_count >= CONFIRMATION_REQUIRED:
                    is_rug = True
                    rug_reason = f"All liquidity removed from pool (confirmed over {CONFIRMATION_REQUIRED} consecutive checks)"
            
            if is_rug:
                logger.error(f"🚨 RUG DETECTED: {self.state.symbol} - {rug_reason}")
                logger.error(f"📊 Liquidity stats: Entry=${entry_liquidity:,.0f}, Last Valid=${self.state.last_valid_liquidity:,.0f}, Current=${current_liquidity:,.0f}")
                
                # 🔥 SET ROI TO -100% (position is worthless)
                self.state.current_roi_pct = -100.0
                self.state.current_price = 0.0  # Price is effectively zero
                self.state.current_market_cap = 0  # MC is zero
                
                # Send immediate SELL signal with rug detection reasoning
                await self.manager._send_sell_signal(
                    self.state,
                    f"🚨 RUG PULL DETECTED: {rug_reason}. Token is worthless.",
                    monitoring_hours=(time.time() - self.state.entry_time) / 3600 if self.state.entry_time else None,
                    pattern_analysis=None
                )
                
                # Mark as rugged in state
                self.state.signals_sent.append("RUG_DETECTED")
                
                # Stop monitoring immediately
                logger.error(f"🛑 Stopping monitoring for {self.state.symbol} due to rug pull")
                await self.stop_monitoring(StopReason.SELL_SIGNAL)
                
            elif current_liquidity > 0:
                # Log liquidity status for debugging
                if entry_liquidity > 0:
                    liquidity_change_pct = ((current_liquidity - entry_liquidity) / entry_liquidity) * 100
                    logger.debug(f"💧 {self.state.symbol}: Liquidity ${current_liquidity:,.0f} ({liquidity_change_pct:+.1f}% from entry)")
                else:
                    logger.debug(f"💧 {self.state.symbol}: Current liquidity ${current_liquidity:,.0f}")
                    
        except Exception as e:
            logger.error(f"❌ Rug detection error for {self.state.symbol}: {e}")
    
    async def _check_entry_acceptance(self):
        """
        🔥 5-MINUTE ENTRY ACCEPTANCE (Jan 28, 2026) - Expert recommendation
        
        Good entries get accepted fast, bad entries stall or fade.
        If no higher-low OR acceptance above entry within 5 minutes → quick exit.
        
        This rule prevents slow bleedouts and chop losses by requiring
        the market to "accept" our entry within a short timeframe.
        
        Conditions for ACCEPTANCE:
        - Higher-low formed within 5 minutes, OR
        - Price is above entry price (acceptance), OR
        - Clear support level established above entry
        
        If not accepted → quick exit with small loss (~5-15%)
        """
        try:
            # Calculate time since entry
            time_since_entry = time.time() - self.state.entry_time
            minutes_held = time_since_entry / 60
            
            # Only check during the 5-minute window (not before, not after 10 min)
            ACCEPTANCE_WINDOW_MIN = 5.0
            ACCEPTANCE_WINDOW_MAX = 10.0
            
            if minutes_held < ACCEPTANCE_WINDOW_MIN:
                # Too early - give entry time to develop
                return
            
            if minutes_held > ACCEPTANCE_WINDOW_MAX:
                # Past the acceptance window - let normal stops handle it
                return
            
            # Check if already accepted (tracked via state)
            if getattr(self.state, 'entry_accepted', False):
                return
            
            # Get current price and ROI
            current_price = self.state.current_price
            entry_price = self.state.entry_price
            current_roi = self.state.current_roi_pct
            
            # ACCEPTANCE CRITERIA 1: Price is above entry (easiest acceptance)
            if current_price > entry_price:
                logger.info(f"✅ [ENTRY ACCEPTANCE] {self.state.symbol}: Accepted - price above entry ({current_roi:+.1f}%)")
                self.state.entry_accepted = True
                return
            
            # ACCEPTANCE CRITERIA 2: Very small loss (within 5%) - normal volatility
            if current_roi > -5.0:
                logger.info(f"✅ [ENTRY ACCEPTANCE] {self.state.symbol}: Accepted - small loss within tolerance ({current_roi:+.1f}%)")
                self.state.entry_accepted = True
                return
            
            # ACCEPTANCE CRITERIA 3: Higher-low formed since entry
            # Check if support_was_above indicates a higher-low pattern
            has_higher_low = getattr(self.state, 'support_was_above', False)
            
            # Also check if there's been any recovery (bounce from low)
            if hasattr(self.state, 'low_since_entry') and self.state.low_since_entry > 0:
                recovery_from_low = ((current_price - self.state.low_since_entry) / self.state.low_since_entry) * 100
                if recovery_from_low > 10:  # 10%+ bounce from low = higher-low forming
                    has_higher_low = True
                    logger.info(f"📈 [ENTRY ACCEPTANCE] {self.state.symbol}: Bounce detected (+{recovery_from_low:.1f}% from low)")
            
            if has_higher_low:
                logger.info(f"✅ [ENTRY ACCEPTANCE] {self.state.symbol}: Accepted - higher-low formed ({current_roi:+.1f}%)")
                self.state.entry_accepted = True
                return
            
            # NOT ACCEPTED - should we exit?
            # Only trigger exit if:
            # 1. In the 5-10 min window
            # 2. Price is falling (no recovery signs)
            # 3. Loss is already significant (-8% to -20%)
            
            QUICK_EXIT_THRESHOLD = -8.0  # Exit if down >8% with no acceptance
            MAX_ACCEPTANCE_LOSS = -20.0  # Don't wait past -20%
            
            if current_roi <= MAX_ACCEPTANCE_LOSS:
                # Too far gone - let normal stops handle it
                logger.warning(f"⚠️ [ENTRY ACCEPTANCE] {self.state.symbol}: Deep loss ({current_roi:+.1f}%) - deferring to MODE stops")
                return
            
            if current_roi <= QUICK_EXIT_THRESHOLD:
                # Check if price is still falling (no recovery)
                # Track if we've already warned about this
                if not hasattr(self.state, 'acceptance_warning_given'):
                    self.state.acceptance_warning_given = True
                    logger.warning(f"⏳ [ENTRY ACCEPTANCE] {self.state.symbol}: No acceptance at {minutes_held:.1f}min, ROI={current_roi:+.1f}% - watching for recovery")
                    return  # Give one more cycle to recover
                
                # No acceptance after warning - trigger quick exit
                logger.error(f"🚨 [ENTRY ACCEPTANCE FAILED] {self.state.symbol}: No acceptance after {minutes_held:.1f}min at {current_roi:+.1f}% - triggering quick exit")
                
                # Send SELL signal for entry rejection
                await self.manager._send_sell_signal(
                    self.state,
                    f"⏱️ ENTRY NOT ACCEPTED: No higher-low or price acceptance after {minutes_held:.0f}min. Exiting early to minimize loss.",
                    monitoring_hours=minutes_held / 60,
                    pattern_analysis={'reason': 'entry_not_accepted', 'roi_at_exit': current_roi}
                )
                
                # Stop monitoring
                await self.stop_monitoring(StopReason.SELL_SIGNAL)
            
        except Exception as e:
            logger.error(f"❌ Entry acceptance check error for {self.state.symbol}: {e}")
    
    async def _check_fast_support_invalidation(self):
        """
        🔥 FAST SUPPORT INVALIDATION (Jan 28, 2026)
        🔥 Feb 23, 2026: DOMINANT SUPPORT UPGRADE
        
        Now uses DOMINANT support (most significant level from Dominant Structure Scanner)
        as the primary reference instead of the nearest local support.
        
        Minor/local supports are logged for awareness only - they do NOT trigger exits.
        
        The rule:
        1. Use dominant support (weighted by touches, reaction magnitude, volume)
        2. If bullish trendline is intact, treat support break as retest → BLOCK exit
        3. Detect when price breaks below DOMINANT support
        4. Start a 3-5 minute timer
        5. If no reclaim within the window → exit
        6. If price reclaims → cancel the timer
        """
        try:
            current_price = self.state.current_price
            current_roi = self.state.current_roi_pct
            
            # 🔥 Feb 23, 2026: Use DOMINANT support as primary reference
            dominant_support_level = getattr(self.state, 'dominant_support_level', 0)
            local_support_level = getattr(self.state, 'last_known_support_level', 0)
            
            # Primary: dominant support. Fallback: local support only if no dominant available
            if dominant_support_level > 0:
                support_level = dominant_support_level
                support_type = "DOMINANT"
            elif local_support_level > 0:
                support_level = local_support_level
                support_type = "LOCAL (fallback)"
            else:
                return
            
            # Log minor support awareness (not exit trigger)
            if local_support_level > 0 and dominant_support_level > 0 and abs(local_support_level - dominant_support_level) / dominant_support_level > 0.05:
                local_pct = ((current_price / local_support_level) - 1) * 100
                logger.debug(f"📋 [SUPPORT AWARENESS] {self.state.symbol}: Local support at ${local_support_level:.8f} ({local_pct:+.1f}%) - awareness only, not exit trigger")
            
            SUPPORT_BREAK_THRESHOLD = 0.98
            SUPPORT_RECLAIM_THRESHOLD = 0.99
            INVALIDATION_WINDOW_MINUTES = 3.0
            
            price_vs_support = current_price / support_level
            
            if price_vs_support < SUPPORT_BREAK_THRESHOLD:
                # 🔥 Feb 23, 2026: Check bullish trendline - if intact, this is a retest not a break
                btl_intact = False
                _btl_tol_label = ''
                try:
                    chart_result = getattr(self.state, '_latest_chart_result', None)
                    if chart_result:
                        diagonal = chart_result.get('diagonal_analysis', {})
                        if isinstance(diagonal, dict) and diagonal.get('ascending_support'):
                            tl_data = diagonal['ascending_support']
                            tl_touches = tl_data.get('touches', 0) if isinstance(tl_data, dict) else 0
                            tl_value = tl_data.get('current_value', 0) if isinstance(tl_data, dict) else 0
                            if tl_touches >= 2 and tl_value > 0:
                                # Task #25 (Mar 2026): Dynamic trendline tolerance.
                                # Standard tolerance 0.94 (6% below); expand to 0.90 (10%) in high
                                # volatility because price can spike through the trendline projection
                                # momentarily during a volatile support re-test without invalidating it.
                                # GUARD: the wider 0.90 tolerance only applies when a confirmed
                                # higher-low structure exists — prevents holding dead coins through
                                # a real breakdown.  Confirmation sources (either is sufficient):
                                #   • 3+ trendline touches  (each touch is a distinct higher low)
                                #   • state.support_was_above flag (prior resistance became support)
                                _vol = (chart_result.get('volatility') or
                                        chart_result.get('indicators', {}).get('volatility') or
                                        getattr(self.state, 'volatility', None))
                                _has_hl_struct = (tl_touches >= 3 or
                                                  getattr(self.state, 'support_was_above', False))
                                _high_vol = str(_vol).upper() in ('HIGH', 'VERY_HIGH')
                                if _high_vol and _has_hl_struct:
                                    _tl_tolerance = 0.90
                                    _tl_tol_label = f"high-vol+HHL (vol={_vol}, touches={tl_touches})"
                                else:
                                    _tl_tolerance = 0.94
                                    _tl_tol_label = f"standard (vol={_vol}, touches={tl_touches})"
                                if current_price > tl_value * _tl_tolerance:
                                    btl_intact = True
                                    _btl_tol_label = _tl_tol_label
                except Exception:
                    pass
                
                if btl_intact:
                    percent_below = (1 - price_vs_support) * 100
                    logger.info(f"📐 [SUPPORT BREAK BLOCKED] {self.state.symbol}: {percent_below:.1f}% below {support_type} support BUT bullish trendline intact{f' [{_btl_tol_label}]' if _btl_tol_label else ''} - treating as retest")
                    if hasattr(self.state, 'support_break_timestamp'):
                        delattr(self.state, 'support_break_timestamp')
                    return
                
                if not hasattr(self.state, 'support_break_timestamp'):
                    self.state.support_break_timestamp = time.time()
                    percent_below = (1 - price_vs_support) * 100
                    logger.warning(f"⚠️ [SUPPORT BREAK TIMER] {self.state.symbol}: Started - {percent_below:.1f}% below {support_type} support ${support_level:.8f}")
                    return
                
                time_below_support = time.time() - self.state.support_break_timestamp
                minutes_below = time_below_support / 60
                
                if minutes_below >= INVALIDATION_WINDOW_MINUTES:
                    percent_below = (1 - price_vs_support) * 100

                    # T009 Part B (Mar 2026): Macro Timeframe Filter — delay exit when 5m trend is BULLISH
                    # Catastrophic override: >10% below support = immediate exit regardless of macro trend
                    _macro_catastrophic_sb = percent_below > 10.0
                    _macro_trend_sb = getattr(self.state, 'macro_trend', 'NEUTRAL')
                    if _macro_trend_sb == 'BULLISH' and not _macro_catastrophic_sb:
                        _sb_roi = ((self.state.current_price - self.state.entry_price) / self.state.entry_price) * 100 if self.state.entry_price else 0
                        if ENABLE_MACRO_EXIT_FILTER:
                            logger.info(f"⚠️ [MACRO_FILTER_DELAY] {self.state.symbol}: Support break {percent_below:.1f}% but 5m macro BULLISH — requiring extra cycle")
                            self.state.support_break_timestamp = time.time() - (INVALIDATION_WINDOW_MINUTES - 1) * 60
                            return
                        else:
                            _obs_reason_sb = getattr(self.state, 'macro_trend_reason', '')
                            logger.info(f"📊 [MACRO_FILTER_DELAY OBSERVATION] {self.state.symbol}: Support break — would delay exit (filter disabled, 5m BULLISH: {_obs_reason_sb})")
                            asyncio.create_task(self._send_macro_observation_telegram("Support Break", "SELL", self.state.current_price, _sb_roi))
                    elif _macro_catastrophic_sb:
                        logger.warning(f"🚨 [MACRO_CATASTROPHIC_OVERRIDE] {self.state.symbol}: {percent_below:.1f}% below support — bypassing macro filter")

                    logger.error(f"🚨 [FAST SUPPORT INVALIDATION] {self.state.symbol}: No reclaim after {minutes_below:.1f}min - {support_type} support ${support_level:.8f} is invalid")
                    
                    await self.manager._send_sell_signal(
                        self.state,
                        f"⚠️ SUPPORT INVALIDATED: Price {percent_below:.1f}% below {support_type} support for {minutes_below:.1f}min with no reclaim. Structure broken.",
                        monitoring_hours=(time.time() - self.state.entry_time) / 3600,
                        pattern_analysis={'reason': 'support_invalidated', 'support_level': support_level, 'support_type': support_type, 'minutes_below': minutes_below}
                    )
                    
                    await self.stop_monitoring(StopReason.SELL_SIGNAL)
                else:
                    remaining = INVALIDATION_WINDOW_MINUTES - minutes_below
                    logger.debug(f"⏳ [SUPPORT BREAK TIMER] {self.state.symbol}: {remaining:.1f}min remaining for reclaim ({support_type})")
            
            elif price_vs_support >= SUPPORT_RECLAIM_THRESHOLD:
                if hasattr(self.state, 'support_break_timestamp'):
                    minutes_below = (time.time() - self.state.support_break_timestamp) / 60
                    logger.info(f"✅ [SUPPORT RECLAIMED] {self.state.symbol}: Reclaimed {support_type} support after {minutes_below:.1f}min - timer cleared")
                    delattr(self.state, 'support_break_timestamp')
                    
        except Exception as e:
            logger.error(f"❌ Fast support invalidation check error for {self.state.symbol}: {e}")
    
    async def _check_double_structure_failure(self):
        """
        🔥 DOUBLE STRUCTURE FAILURE FAST EXIT (Feb 23, 2026)
        
        When BOTH bullish trendline AND dominant support break within a short window,
        AND a bearish trendline exists above current price, this is a catastrophic
        structural collapse. Exit immediately - no stabilization window.
        
        This catches the scenario where a token loses ALL bullish structure simultaneously,
        indicating a trend reversal rather than a pullback.
        """
        try:
            if not self.state.current_price or not self.state.entry_price:
                return
            
            current_price = self.state.current_price
            entry_price = self.state.entry_price
            
            dominant_support = getattr(self.state, 'dominant_support_level', 0)
            if dominant_support <= 0:
                return
            
            chart_result = getattr(self.state, '_latest_chart_result', None)
            if not chart_result or not isinstance(chart_result, dict):
                return
            
            # Check 1: Is bullish trendline broken?
            btl_broken = True
            tl_value = 0
            bullish_tl = chart_result.get('bullish_trendline', {})
            if isinstance(bullish_tl, dict):
                tl_touches = bullish_tl.get('touches', 0)
                tl_value = bullish_tl.get('current_value', 0)
                if tl_touches >= 2 and tl_value > 0 and current_price > tl_value * 0.97:
                    btl_broken = False

            # T001 (Mar 2026): TL memory — same principle as Muppin fix in layered_exit_system.py
            # If chart missed the TL this cycle but we confirmed it within the last 30 min, trust memory.
            if btl_broken:
                _mem_tl_level = getattr(self.state, '_confirmed_tl_level', None)
                _mem_tl_time = getattr(self.state, '_confirmed_tl_time', 0)
                if _mem_tl_level and _mem_tl_time and (time.time() - _mem_tl_time) < 1800:
                    if current_price >= _mem_tl_level * 0.97:
                        btl_broken = False
                        logger.info(f"🧠 [DOUBLE STRUCT] {self.state.symbol}: TL MEMORY active — treating TL as intact (level={_mem_tl_level:.8f}, age={time.time()-_mem_tl_time:.0f}s)")

            if not btl_broken:
                # Keep TL memory warm while TL is confirmed
                if tl_value > 0:
                    self.state._confirmed_tl_level = tl_value
                    self.state._confirmed_tl_time = time.time()
                if hasattr(self.state, '_double_structure_fail_timer'):
                    delattr(self.state, '_double_structure_fail_timer')
                return
            
            # Check 2: Is price below dominant support?
            price_vs_dominant = current_price / dominant_support if dominant_support > 0 else 1.0
            support_broken = price_vs_dominant < 0.95  # 5% below dominant support
            
            if not support_broken:
                if hasattr(self.state, '_double_structure_fail_timer'):
                    delattr(self.state, '_double_structure_fail_timer')
                return
            
            # Check 3: Does bearish trendline exist above?
            bearish_tl = chart_result.get('bearish_trendline', {})
            bearish_above = False
            if isinstance(bearish_tl, dict):
                bear_touches = bearish_tl.get('touches', 0)
                bear_value = bearish_tl.get('current_value', 0)
                if bear_touches >= 2 and bear_value > 0 and bear_value > current_price:
                    bearish_above = True
            
            # All conditions met: both structures broken + bearish ceiling
            if not bearish_above:
                # Still dangerous but less urgent without bearish trendline
                # Start timer but require 2 candle persistence
                if not hasattr(self.state, '_double_structure_fail_timer'):
                    self.state._double_structure_fail_timer = time.time()
                    percent_below = (1 - price_vs_dominant) * 100
                    logger.warning(f"⚠️ [DOUBLE STRUCTURE FAIL] {self.state.symbol}: Trendline broken + {percent_below:.1f}% below dominant support - watching (no bearish TL above)")
                    return
                
                elapsed = time.time() - self.state._double_structure_fail_timer
                if elapsed < 120:  # 2 minutes for non-bearish-ceiling case
                    return
            else:
                # With bearish trendline above: immediate exit (worst case scenario)
                if not hasattr(self.state, '_double_structure_fail_timer'):
                    self.state._double_structure_fail_timer = time.time()
                    # Still give 1 minute to avoid false trigger on single bad candle
                
                elapsed = time.time() - self.state._double_structure_fail_timer
                if elapsed < 60:  # 1 minute for bearish-ceiling case
                    percent_below = (1 - price_vs_dominant) * 100
                    logger.warning(f"🔴 [DOUBLE STRUCTURE FAIL] {self.state.symbol}: ALL structures collapsed + bearish TL above - {60 - elapsed:.0f}s to exit")
                    return
            
            # FIRE: Double structure failure confirmed
            percent_below = (1 - price_vs_dominant) * 100
            roi = ((current_price - entry_price) / entry_price) * 100

            # T009 Part C (Mar 2026): Macro Timeframe Filter — require 2nd confirmation when 5m BULLISH
            # Catastrophic override: >10% below dominant support = immediate exit regardless of macro
            _macro_catastrophic_dsf = percent_below > 10.0
            _macro_trend_dsf = getattr(self.state, 'macro_trend', 'NEUTRAL')
            if _macro_trend_dsf == 'BULLISH' and not _macro_catastrophic_dsf:
                if ENABLE_MACRO_EXIT_FILTER:
                    if not getattr(self.state, '_dsf_macro_pending', False):
                        self.state._dsf_macro_pending = True
                        self.state._dsf_macro_pending_time = time.time()
                        logger.info(f"⚠️ [MACRO_FILTER_DELAY] {self.state.symbol}: DSF confirmed but 5m macro BULLISH — waiting for 2nd confirmation (next cycle)")
                        return
                    else:
                        logger.warning(f"🚨 [MACRO_FILTER_OVERRIDE] {self.state.symbol}: DSF confirmed on 2nd cycle — exiting despite bullish macro")
                else:
                    _obs_reason_dsf = getattr(self.state, 'macro_trend_reason', '')
                    logger.info(f"📊 [MACRO_FILTER_DELAY OBSERVATION] {self.state.symbol}: DSF — would have required 2nd confirmation (filter disabled, 5m BULLISH: {_obs_reason_dsf})")
                    asyncio.create_task(self._send_macro_observation_telegram("Double Structure Failure", "SELL", current_price, roi))
            elif _macro_catastrophic_dsf:
                logger.warning(f"🚨 [MACRO_CATASTROPHIC_OVERRIDE] {self.state.symbol}: {percent_below:.1f}% below dominant support — bypassing macro filter")

            self.state.position_fully_closed = True  # T002 (Mar 2026): Block all future TP signals immediately
            _record_position_closed(self.state.address, self.state.symbol)  # T006

            bearish_str = " + bearish trendline ceiling" if bearish_above else ""
            logger.error(f"🚨 [DOUBLE STRUCTURE FAILURE] {self.state.symbol}: Trendline BROKEN + {percent_below:.1f}% below dominant support{bearish_str} → IMMEDIATE FULL EXIT (ROI: {roi:+.1f}%)")
            
            await self.manager._send_sell_signal(
                self.state,
                f"🚨 DOUBLE STRUCTURE FAILURE: Bullish trendline broken AND {percent_below:.1f}% below dominant support${dominant_support:.8f}{bearish_str}. All bullish structure collapsed. ROI: {roi:+.1f}%",
                monitoring_hours=(time.time() - self.state.entry_time) / 3600,
                pattern_analysis={'reason': 'double_structure_failure', 'dominant_support': dominant_support, 'percent_below': percent_below, 'bearish_above': bearish_above}
            )
            
            await self.stop_monitoring(StopReason.SELL_SIGNAL)
            
        except Exception as e:
            logger.error(f"❌ Double structure failure check error for {self.state.symbol}: {e}")

    async def _send_macro_observation_telegram(self, event_type: str, signal_type: str, price: float, roi: float):
        """T008 (Mar 2026): Send MACRO FILTER OBSERVATION message to Telegram.

        Called ONLY in observation mode (ENABLE_MACRO_EXIT_FILTER = False).
        When filter is live, delays are logged internally only — no Telegram to avoid spam
        during volatile markets with frequent 1m dips.
        """
        try:
            import os
            import requests as _req
            _bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
            _channel_id = os.environ.get("TELEGRAM_CHANNEL_ID")
            if not _bot_token or not _channel_id:
                return
            _macro_reason = getattr(self.state, 'macro_trend_reason', '')
            _msg = (
                f"📊 *MACRO FILTER (OBSERVATION)*\n\n"
                f"*{self.state.symbol}*\n"
                f"Event: {event_type}\n"
                f"1m signal: *{signal_type}* would trigger\n"
                f"5m macro: *BULLISH* — {_macro_reason}\n\n"
                f"➡ Would delay exit\n\n"
                f"Price: `{price:.8f}`\n"
                f"ROI: `{roi:+.1f}%`\n\n"
                f"_Observation mode — no action taken_"
            )
            _url = f"https://api.telegram.org/bot{_bot_token}/sendMessage"
            _req.post(_url, data={
                "chat_id": _channel_id,
                "text": _msg,
                "parse_mode": "Markdown",
                "disable_web_page_preview": True
            }, timeout=10)
        except Exception as _e:
            logger.debug(f"Macro observation Telegram send failed for {self.state.symbol}: {_e}")

    async def _check_hard_pain_cap(self):
        """
        🔥 HARD PAIN CAP (Jan 28, 2026)
        
        -35% is the absolute maximum loss allowed WITHOUT a higher-low formation.
        If price drops to -35% and there's no higher-low forming, EXIT immediately.
        
        This prevents catastrophic losses from falling knife entries that slip
        through other defenses. The rule:
        
        1. If ROI <= -35% → Check for higher-low evidence
        2. If no higher-low (bounce from low) → EXIT immediately
        3. If higher-low forming (10%+ bounce from low) → Allow one more cycle
        
        The -35% cap is absolute unless there's clear recovery signs.
        """
        try:
            current_roi = self.state.current_roi_pct
            current_price = self.state.current_price
            
            # Hard pain cap threshold
            HARD_PAIN_CAP = -35.0
            
            if current_roi > HARD_PAIN_CAP:
                # Not at pain cap yet - normal handling
                return
            
            # At or below -35% - check for higher-low formation
            has_higher_low = False
            recovery_pct = 0.0
            
            # Track the low since entry if not tracked
            if not hasattr(self.state, 'lowest_price_seen'):
                self.state.lowest_price_seen = current_price
            elif current_price < self.state.lowest_price_seen:
                self.state.lowest_price_seen = current_price
            
            # Check for recovery (bounce from low)
            if self.state.lowest_price_seen > 0:
                recovery_pct = ((current_price - self.state.lowest_price_seen) / self.state.lowest_price_seen) * 100
                
                # 10%+ bounce from low = higher-low forming
                if recovery_pct > 10.0:
                    has_higher_low = True
            
            if has_higher_low:
                # Higher-low is forming - allow continuation but warn
                if not hasattr(self.state, 'pain_cap_warning_given'):
                    self.state.pain_cap_warning_given = True
                    logger.warning(f"⚠️ [PAIN CAP] {self.state.symbol}: At {current_roi:.1f}% but higher-low forming (+{recovery_pct:.1f}% from low) - allowing one more cycle")
                return  # Give it a chance
            
            # No higher-low and at pain cap - EXIT IMMEDIATELY
            logger.error(f"🚨 [HARD PAIN CAP] {self.state.symbol}: {current_roi:.1f}% with NO higher-low - triggering emergency exit")
            
            # Send SELL signal
            await self.manager._send_sell_signal(
                self.state,
                f"🛑 HARD PAIN CAP: {current_roi:.1f}% loss with no recovery signs. Cutting losses immediately.",
                monitoring_hours=(time.time() - self.state.entry_time) / 3600,
                pattern_analysis={'reason': 'hard_pain_cap', 'roi_at_exit': current_roi, 'recovery_from_low': recovery_pct}
            )
            
            # Stop monitoring
            await self.stop_monitoring(StopReason.SELL_SIGNAL)
            
        except Exception as e:
            logger.error(f"❌ Hard pain cap check error for {self.state.symbol}: {e}")
    
    async def _check_take_profit_signals(self):
        """AI-driven intelligent exit decisions"""
        try:
            # Import AI decision engine
            from ai_exit_decision_engine import ai_exit_engine
            
            # Skip decisions if too recent (avoid spam)
            current_time = time.time()
            if (hasattr(self.state, 'last_ai_decision_time') and 
                current_time - self.state.last_ai_decision_time < 60):  # 1 minute cooldown
                return
                
            # Get enriched token data for AI analysis
            token_data = build_enriched_token_data(self.state)
            
            # 🔥 FIX (Nov 24, 2025): Fetch fresh chart data for exit pattern analysis
            # Without this, decision.pattern_analysis is always NULL and exit_chart_patterns table stays empty
            try:
                from chart_analyzer import ChartAnalyzer
                chart_analyzer = ChartAnalyzer()
                await chart_analyzer.ensure_session()
                
                # Get both chart analysis AND raw price history for pattern analysis
                chart_result = await chart_analyzer.analyze_token_chart(self.state.address)
                # 🆕 Dec 30, 2025 FIX: Use get_1m_candle_history for real OHLCV data
                # 🆕 Jan 2, 2026: Request 90 candles for exit analysis (more than entry's 60)
                # Fair use: Only fetching when actively monitoring, not on every discovery
                price_history = await chart_analyzer.get_1m_candle_history(self.state.address, limit=90)

                # T009 Part A (Mar 2026): Refresh 5m macro trend every 5 minutes.
                # chart_analyzer session is already open — reuse it, no extra connection overhead.
                _MACRO_REFRESH_INTERVAL = 300  # 5 minutes
                if time.time() - self.state.macro_trend_last_update >= _MACRO_REFRESH_INTERVAL:
                    try:
                        _ohlcv_5m = await chart_analyzer.get_5m_candle_history(self.state.address, limit=60)
                        if _ohlcv_5m:
                            from macro_trend_analyzer import detect_macro_trend, MacroTrend
                            _macro, _macro_reason = detect_macro_trend(_ohlcv_5m)
                            self.state.macro_trend = _macro.value
                            self.state.macro_trend_reason = _macro_reason
                            self.state.macro_trend_last_update = time.time()
                            logger.info(f"🌍 [MACRO TREND] {self.state.symbol}: {_macro.value} — {_macro_reason}")
                    except Exception as _macro_e:
                        logger.debug(f"Macro trend update skipped for {self.state.symbol}: {_macro_e}")

                await chart_analyzer.close()
                
                if chart_result and price_history:
                    # Attach both chart analysis and price history for AI exit pattern analysis
                    token_data['chart_result'] = chart_result
                    token_data['price_history'] = price_history
                    
                    # 🔥 NEW: Merge S/R fields to top level for AI Exit Engine (Nov 26, 2025)
                    # The AI context aggregator expects these at token_data level, not nested
                    token_data['support_level'] = chart_result.get('support_level', 0)
                    token_data['resistance_level'] = chart_result.get('resistance_level', 0)
                    token_data['support_strength'] = chart_result.get('support_strength', 'unknown')
                    token_data['resistance_strength'] = chart_result.get('resistance_strength', 'unknown')
                    token_data['support_proximity'] = chart_result.get('support_proximity', 'unknown')
                    token_data['resistance_proximity'] = chart_result.get('resistance_proximity', 'unknown')
                    token_data['distance_to_support_pct'] = chart_result.get('distance_to_support_pct', 0)
                    token_data['distance_to_resistance_pct'] = chart_result.get('distance_to_resistance_pct', 0)
                    token_data['all_support_levels'] = chart_result.get('all_support_levels', [])
                    token_data['all_resistance_levels'] = chart_result.get('all_resistance_levels', [])
                    token_data['fib_levels'] = chart_result.get('fib_levels', {})
                    
                    # 🆕 Jan 2, 2026: Pass support/resistance ladders with full classification data
                    token_data['support_ladder'] = chart_result.get('support_ladder', [])
                    token_data['resistance_ladder'] = chart_result.get('resistance_ladder', [])
                    token_data['support_resistance_available'] = chart_result.get('support_resistance_available', False)
                    
                    # 🔥 Feb 23, 2026: Update dominant support during monitoring refresh
                    dominant_structure = chart_result.get('dominant_structure', {})
                    if isinstance(dominant_structure, dict) and dominant_structure.get('dominant_support'):
                        dom_sup = dominant_structure['dominant_support']
                        dom_sup_price = dom_sup.get('price', 0) if isinstance(dom_sup, dict) else 0
                        if dom_sup_price > 0:
                            old_dom = getattr(self.state, 'dominant_support_level', 0)
                            self.state.dominant_support_level = dom_sup_price
                            self.state.dominant_support_touches = dom_sup.get('touches', 0) if isinstance(dom_sup, dict) else 0
                            self.state.dominant_support_score = dom_sup.get('dominance_score', 0) if isinstance(dom_sup, dict) else 0
                            if old_dom > 0 and abs(dom_sup_price - old_dom) / old_dom > 0.03:
                                logger.info(f"🏗️ [DOMINANT SUPPORT UPDATE] {self.state.symbol}: ${old_dom:.8f} → ${dom_sup_price:.8f}")
                    
                    # Store latest chart result for trendline checks
                    self.state._latest_chart_result = chart_result
                    
                    # 🔥 PHASE 2 FIX (Dec 20, 2025): Merge Enhanced S/R fields for resistance-based exit decisions
                    # These are REQUIRED for evaluate_resistance_exit_decision() in ai_exit_decision_engine.py
                    token_data['resistance_type'] = chart_result.get('resistance_type', 'unknown')  # historical/fib_extension/psychological
                    token_data['resistance_score'] = chart_result.get('resistance_score', 0)  # Multi-factor score (0-10)
                    token_data['resistance_strength_label'] = chart_result.get('resistance_strength_label', 'unknown')  # strong/moderate/weak
                    token_data['support_score'] = chart_result.get('support_score', 0)
                    token_data['support_strength_label'] = chart_result.get('support_strength_label', 'unknown')
                    token_data['fib_extensions'] = chart_result.get('fib_extensions', {})  # {ext_1272, ext_1618, ext_2000, ext_2618}
                    
                    # 🆕 PHASE 1 (Dec 26, 2025): Merge diagonal trendline data for AI exit decisions
                    # These are REQUIRED for diagonal-aware danger index and cohort fingerprinting
                    token_data['diagonal_pressure'] = chart_result.get('diagonal_pressure', 0)  # -1 (bearish) to +1 (bullish)
                    token_data['descending_resistance'] = chart_result.get('descending_resistance')  # Dict with slope, distance, etc.
                    token_data['ascending_support'] = chart_result.get('ascending_support')  # Dict with slope, distance, etc.
                    token_data['diagonal_breakout'] = chart_result.get('diagonal_breakout', False)  # True if broke above/below diagonal
                    token_data['diagonal_breakout_type'] = chart_result.get('diagonal_breakout_type')  # 'bullish_diagonal_break' or 'bearish_diagonal_break'
                    token_data['trendlines_available'] = chart_result.get('trendlines_available', False)
                    
                    # 🆕 Dec 26, 2025: Also store on state for persistence across DB save calls
                    self.state.diagonal_pressure = token_data['diagonal_pressure']
                    self.state.descending_resistance = token_data['descending_resistance']
                    self.state.ascending_support = token_data['ascending_support']
                    self.state.diagonal_breakout = token_data['diagonal_breakout']  # Boolean
                    self.state.diagonal_breakout_type = token_data['diagonal_breakout_type']
                    self.state.trendlines_available = token_data['trendlines_available']
                    
                    # 🆕 Dec 30, 2025: Merge Confluence Exit Scorer data for TP detection
                    # CRITICAL FIX: These fields were calculated but NOT passed to ai_exit_decision_engine!
                    # This caused confluence_score to always be 0.0 (no RSI divergence, no volume exhaustion)
                    token_data['rsi_divergence'] = chart_result.get('rsi_divergence', {})
                    token_data['volume_exhaustion'] = chart_result.get('volume_exhaustion', {})
                    token_data['pattern_detection'] = chart_result.get('pattern_detection', {})
                    token_data['diagonal_analysis'] = chart_result.get('diagonal_analysis', {})
                    # Quick access fields for confluence scoring
                    token_data['has_bearish_divergence'] = chart_result.get('has_bearish_divergence', False)
                    token_data['divergence_strength'] = chart_result.get('divergence_strength', 'none')
                    token_data['volume_exhaustion_score'] = chart_result.get('volume_exhaustion_score', 0)
                    token_data['is_volume_exhausted'] = chart_result.get('is_volume_exhausted', False)
                    token_data['continuation_pattern_type'] = chart_result.get('continuation_pattern_type', 'none')
                    token_data['continuation_pattern_forming'] = chart_result.get('continuation_pattern_forming', False)
                    token_data['continuation_pattern_bullish'] = chart_result.get('continuation_pattern_bullish', False)
                    
                    # Log confluence data for debugging
                    if chart_result.get('has_bearish_divergence'):
                        logger.warning(f"   ⚠️ RSI DIVERGENCE: {chart_result.get('divergence_strength', 'unknown')} bearish")
                    if chart_result.get('is_volume_exhausted'):
                        logger.warning(f"   📉 VOLUME EXHAUSTION: score={chart_result.get('volume_exhaustion_score', 0):.2f}")
                    
                    logger.info(f"📊 [EXIT CHART DATA] Attached chart analysis + {len(price_history)} candles for {self.state.symbol}")
                    
                    # 🆕 Dec 26, 2025: Log diagonal trendline data
                    if chart_result.get('trendlines_available'):
                        diag_pressure = chart_result.get('diagonal_pressure', 0)
                        diag_breakout = chart_result.get('diagonal_breakout_type')
                        desc_res = chart_result.get('descending_resistance')
                        asc_sup = chart_result.get('ascending_support')
                        
                        # 🆕 T002 (Feb 26, 2026): 2-CANDLE PERSISTENCE for bearish_diagonal_break
                        # Single-candle dips below trendline (healthy retest) should NOT trigger "bearish_diagonal_break"
                        # Only confirm break when 2+ consecutive evaluations detect the break
                        if diag_breakout == 'bearish_diagonal_break':
                            self.state._tl_break_streak = getattr(self.state, '_tl_break_streak', 0) + 1
                            if self.state._tl_break_streak < 2:
                                logger.info(f"   📐 [TL BREAK STREAK] {self.state.symbol}: bearish_diagonal_break streak "
                                            f"{self.state._tl_break_streak}/2 — waiting for persistence before confirming")
                                # Override: suppress the break until streak >= 2
                                chart_result['diagonal_breakout_type'] = None
                                diag_breakout = None
                                token_data['diagonal_breakout_type'] = None
                                self.state.diagonal_breakout_type = None
                            else:
                                logger.info(f"   🛑 [TL BREAK CONFIRMED] {self.state.symbol}: bearish_diagonal_break confirmed "
                                            f"({self.state._tl_break_streak} consecutive evals)")
                        else:
                            # Price returned above threshold — reset streak
                            if getattr(self.state, '_tl_break_streak', 0) > 0:
                                logger.info(f"   ✅ [TL BREAK RESET] {self.state.symbol}: break streak reset (price back above TL)")
                            self.state._tl_break_streak = 0
                        
                        logger.info(f"   📐 DIAGONAL_TRENDLINES: pressure={diag_pressure:.2f}, breakout={diag_breakout or 'none'}, "
                                   f"desc_res={'detected' if desc_res else 'none'}, asc_sup={'detected' if asc_sup else 'none'}")
                        if desc_res and diag_pressure < -0.3:
                            logger.info(f"   ⚠️ DIAGONAL_RESISTANCE_DETECTED: slope={desc_res.get('slope', 0):.6f}, dist={desc_res.get('distance_pct', 0):.2f}%")
                    
                    if chart_result.get('support_resistance_available'):
                        res_type = chart_result.get('resistance_type', 'unknown')
                        res_score = chart_result.get('resistance_score', 0)
                        res_prox = chart_result.get('resistance_proximity', 'unknown')
                        logger.info(f"   📊 S/R CONTEXT: Resistance={res_prox} ({res_type}, score={res_score:.1f}), Support={chart_result.get('support_proximity', 'unknown')}")
                        
                        # 🔥 FIX (Dec 21, 2025): Save S/R levels to database for learning
                        # This populates the sr_levels table which was previously empty
                        try:
                            resistance_level = chart_result.get('resistance_level', 0)
                            support_level = chart_result.get('support_level', 0)
                            
                            if resistance_level > 0:
                                resistance_score_data = {
                                    'total_score': chart_result.get('resistance_score', 0),
                                    'components': {
                                        'touches': 1,
                                        'volume_factor': 1.0,
                                        'freshness_score': 1.0,
                                        'type': res_type
                                    },
                                    'strength_label': chart_result.get('resistance_strength_label', 'unknown')
                                }
                                await chart_analyzer.save_sr_level_to_db(
                                    self.state.address, 
                                    resistance_level,
                                    'resistance',
                                    resistance_score_data
                                )
                            
                            if support_level > 0:
                                support_score_data = {
                                    'total_score': chart_result.get('support_score', 0),
                                    'components': {
                                        'touches': 1,
                                        'volume_factor': 1.0,
                                        'freshness_score': 1.0
                                    },
                                    'strength_label': chart_result.get('support_strength_label', 'unknown')
                                }
                                await chart_analyzer.save_sr_level_to_db(
                                    self.state.address,
                                    support_level,
                                    'support',
                                    support_score_data
                                )
                        except Exception as sr_save_error:
                            logger.warning(f"⚠️ Failed to save S/R levels to DB: {sr_save_error}")
                else:
                    logger.warning(f"⚠️ [EXIT CHART DATA] No chart data available for {self.state.symbol}")
            except Exception as chart_error:
                logger.error(f"❌ [EXIT CHART DATA] Failed to fetch chart data: {chart_error}")
            
            # Let AI make the exit decision
            decision = ai_exit_engine.make_exit_decision(token_data, self.state)
            
            # 🔧 Jan 21, 2026: Set MODE evaluation flag - FAILSAFE can now fire if needed
            # This ensures MODE logic always gets first right of refusal
            self.state.mode_evaluated_this_tick = True
            
            # 🔧 Jan 21, 2026: Store current stop_mode for FAILSAFE mode-aware thresholds
            if hasattr(decision, 'technical_context') and decision.technical_context:
                if decision.technical_context.get('stop_mode'):
                    self.state.current_stop_mode = decision.technical_context['stop_mode']
                if decision.technical_context.get('bucket_status'):
                    self.state.bucket_status = decision.technical_context['bucket_status']
            
            # Update decision timestamp
            self.state.last_ai_decision_time = current_time
            
            # Act on AI decision
            if decision.action_type == 'hold':
                # Log AI reasoning but don't send signal
                logger.info(f"🧠 AI Decision for {self.state.symbol}: {decision.reasoning}")
                
            elif decision.action_type == 'partial':
                # AI wants partial exit
                # 🔥 Jan 17, 2026: Extract trade outcome aggregation fields from decision
                if hasattr(decision, 'technical_context') and decision.technical_context:
                    if decision.technical_context.get('stop_mode'):
                        token_data['stop_mode'] = decision.technical_context['stop_mode']
                    if decision.technical_context.get('exit_reason_detail'):
                        token_data['exit_reason_detail'] = decision.technical_context['exit_reason_detail']
                await self._execute_partial_exit(decision, token_data)
                
            elif decision.action_type == 'full':
                # AI wants full exit
                # 🔥 Jan 17, 2026: Extract trade outcome aggregation fields from decision
                if hasattr(decision, 'technical_context') and decision.technical_context:
                    if decision.technical_context.get('stop_mode'):
                        token_data['stop_mode'] = decision.technical_context['stop_mode']
                    if decision.technical_context.get('exit_reason_detail'):
                        token_data['exit_reason_detail'] = decision.technical_context['exit_reason_detail']
                await self._execute_full_exit(decision, token_data)
                
            elif decision.action_type == 'trail_adjust':
                # AI wants to adjust trailing stop
                await self._adjust_trailing_stop(decision, token_data)
            
            elif decision.action_type == 'sell':
                # 🚨 Jan 22, 2026: CRITICAL FIX - Handle KILL-SWITCH decisions
                # The SUPPORT BREAK KILL-SWITCH and other emergency exits return action_type='sell'
                # This was previously missing, causing KILL-SWITCH decisions to be silently ignored!
                logger.error(f"🚨 KILL-SWITCH SELL: {self.state.symbol} - {decision.reasoning[:100]}...")
                
                # Extract trade outcome fields if available
                if hasattr(decision, 'technical_context') and decision.technical_context:
                    if decision.technical_context.get('stop_mode'):
                        token_data['stop_mode'] = decision.technical_context['stop_mode']
                    if decision.technical_context.get('exit_reason_detail'):
                        token_data['exit_reason_detail'] = decision.technical_context['exit_reason_detail']
                
                hours_held = (time.time() - self.state.entry_time) / 3600 if self.state.entry_time else None
                
                # Send SELL signal immediately
                await self.manager._send_sell_signal(
                    self.state,
                    decision.reasoning,
                    monitoring_hours=hours_held,
                    pattern_analysis=decision.pattern_analysis if hasattr(decision, 'pattern_analysis') else None,
                    percent_to_exit=decision.percent_to_exit if hasattr(decision, 'percent_to_exit') else 100.0
                )
                
                # Stop monitoring after SELL
                self.state.position_fully_closed = True  # Feb 26, 2026: Hard-stop all further signals
                _record_position_closed(self.state.address, self.state.symbol)  # T006
                await self.stop_monitoring(StopReason.SELL_SIGNAL)
                return
                
        except Exception as e:
            logger.error(f"❌ AI decision error for {self.state.symbol}: {e}")
            # Fallback to simple trailing stop if AI fails
            await self._fallback_trailing_stop()
    
    async def _execute_partial_exit(self, decision, token_data):
        """Execute AI-recommended partial exit"""
        try:
            current_roi = self.state.current_roi_pct
            
            # 🔧 CRITICAL FIX: Only convert to 100% SELL for SIGNIFICANT losses (< -15%)
            # Root cause: Billy sold at -3.6% → 100% SELL → missed 10X
            # Solution: Small losses should NOT trigger 100% panic sells!
            # - ROI < -15%: Significant loss → convert to SELL (stop bleeding)
            # - ROI -15% to 0%: Small loss → keep as partial or block (early trade protection should handle this)
            # - ROI >= 0%: Profit → normal TP logic
            SIGNIFICANT_LOSS_THRESHOLD = -15.0  # Only convert to SELL below this
            
            if current_roi < SIGNIFICANT_LOSS_THRESHOLD:
                # SIGNIFICANT LOSS - Convert to SELL to stop further bleeding
                logger.warning(f"🚨 Significant loss ({current_roi:.1f}% < {SIGNIFICANT_LOSS_THRESHOLD}%) - Sending SELL for {self.state.symbol}")
                
                # Extract core reason from AI decision
                core_reason = decision.reasoning.split(':', 1)[-1].strip() if ':' in decision.reasoning else decision.reasoning
                loss_reasoning = f"Cut loss (significant) - {core_reason}"
                
                # Record the AI decision as a FULL exit
                exit_strategy_ai.record_ai_exit_decision(
                    token_data=token_data,
                    decision_type='full',
                    percent_exit=100.0,
                    roi_at_decision=current_roi,
                    reasoning=loss_reasoning
                )
                
                # Send SELL signal for significant loss
                hours_held = (time.time() - self.state.entry_time) / 3600 if self.state.entry_time else None
                await self.manager._send_sell_signal(
                    self.state,
                    loss_reasoning,
                    monitoring_hours=hours_held,
                    pattern_analysis=decision.pattern_analysis,
                    percent_to_exit=100.0,
                    decision_evidence=decision.decision_evidence
                )
                
                # Mark as stopped
                self.state.stop_reason = "AI_SELL_SIGNIFICANT_LOSS"
                self.state.signals_sent.append("AI_SELL_100%")
                await self.stop_monitoring(StopReason.SELL_SIGNAL)
                return
            
            # 🛡️ SMALL LOSS PROTECTION: Don't panic sell on small dips!
            # If we're here with ROI between -15% and 0%, the early trade protection
            # in _score_partial_exit should have blocked this. But as a safety net:
            if current_roi < 0:
                logger.info(f"⚠️ Small loss ({current_roi:.1f}%) partial exit blocked - early trade protection should handle this")
                logger.info(f"   → If exit scoring passed threshold, this is a late-stage trade. Proceeding cautiously.")
                # Note: We proceed with partial exit logic but log the concern
                # The early trade protection gates should prevent most panic sells
            
            # POSITIVE ROI - Continue with normal TAKE_PROFIT logic
            
            # 🚨 CRITICAL: Check TP limit (max 4 TP signals per token — Feb 26, 2026: expanded from 3)
            if self.state.tp_signals_count >= 4:
                logger.warning(f"⏸️ {self.state.symbol} reached max 4 TP signals - no more TP allowed")
                return
            
            # Feb 26, 2026: Hard block any signals if position already fully closed
            if getattr(self.state, 'position_fully_closed', False):
                logger.warning(f"🛑 [CLOSED] {self.state.symbol} position_fully_closed=True — blocking TP signal")
                return
            
            # 🎯 CONTEXT-AWARE TP SCHEDULER (Nov 2025 - Anti-Cascade Fix)
            # Check if chart context allows this TP to fire (prevents cascade TPs)
            tp_scheduler = TPScheduler()
            context = decision.technical_context if hasattr(decision, 'technical_context') else {}
            
            # Add current ROI to context for TP decisions
            context['current_roi'] = current_roi
            context['timestamp'] = time.time()
            
            # 🔥 Nov 26, 2025: Add AI confidence so TPScheduler respects AI decisions
            context['ai_exit_confidence'] = getattr(decision, 'confidence', 0)
            context['market_cap'] = self.state.current_market_cap
            context['price'] = self.state.current_price
            
            tp_decision = tp_scheduler.get_tp_decision(context, self.state)
            
            # 💾 CRITICAL: Save state immediately after TPScheduler modifies context fields
            # This ensures context snapshots persist across restarts
            self.manager.state_manager.save_state(self.state)
            
            if tp_decision['override']:
                # Rug detected - fire all remaining TPs immediately
                logger.error(f"🚨 RUG OVERRIDE: {self.state.symbol} - {tp_decision['reason']}")
                # Continue with normal TP logic (will fire cascade)
            elif not tp_decision['should_fire']:
                # Context says NOT to fire TP yet (no new bearish signals)
                logger.info(f"🚫 TP BLOCKED: {self.state.symbol} - {tp_decision['reason']}")
                logger.info(f"   AI wanted partial exit, but context shows no new bearish shift")
                return  # Skip this TP - wait for new context
            else:
                # Context allows TP to fire
                logger.info(f"✅ TP APPROVED: {self.state.symbol} TP_{tp_decision['tp_level']} - {tp_decision['reason']}")
            
            # 🚨 CRITICAL: Check if SELL was already sent
            if "SELL" in self.state.signals_sent:
                logger.error(f"🚫 BLOCKED TP for {self.state.symbol} - SELL signal already sent!")
                return
            
            # ========== FIX Jan 3, 2026: TP COOLDOWN - Prevent TP Clustering ==========
            # This fixes TRAX, Marlee where all 3 TPs fired simultaneously at bad prices
            TP_COOLDOWN_SECONDS = 180  # 3 minutes minimum between TPs (3 candles at 1min timeframe)
            
            if self.state.last_tp_time > 0:
                seconds_since_last_tp = time.time() - self.state.last_tp_time
                if seconds_since_last_tp < TP_COOLDOWN_SECONDS:
                    remaining_cooldown = TP_COOLDOWN_SECONDS - seconds_since_last_tp
                    logger.info(f"🕐 TP COOLDOWN: {self.state.symbol} - Last TP was {seconds_since_last_tp:.0f}s ago, need {TP_COOLDOWN_SECONDS}s. Wait {remaining_cooldown:.0f}s more.")
                    return  # Skip this TP - still in cooldown
                else:
                    logger.info(f"✅ TP COOLDOWN PASSED: {self.state.symbol} - {seconds_since_last_tp:.0f}s since last TP (min: {TP_COOLDOWN_SECONDS}s)")
            # ========== END FIX ==========
            
            # Record the AI decision
            exit_strategy_ai.record_ai_exit_decision(
                token_data=token_data,
                decision_type='partial',
                percent_exit=decision.percent_to_exit,
                roi_at_decision=current_roi,
                reasoning=decision.reasoning
            )
            
            # 🔒 FIX: Calculate TP number BEFORE incrementing (prevents duplicate TP_1 bug)
            tp_number = self.state.tp_signals_count + 1
            
            # Update position tracking BEFORE sending signal
            self.state.take_profits_hit += 1
            self.state.tp_signals_count += 1  # Increment TP signal counter
            self.state.last_tp_time = time.time()

            # T005 (Mar 2026): Track cumulative sold percentage
            pct_sold_this_tp = getattr(decision, 'percent_to_exit', 20.0)
            # Convert from remaining-position % to total-position %
            already_sold = getattr(self.state, 'total_sold_pct', 0.0)
            remaining = max(0.0, 100.0 - already_sold)
            sold_now = remaining * (pct_sold_this_tp / 100.0)
            self.state.total_sold_pct = min(100.0, already_sold + sold_now)
            
            # 💾 SAVE STATE IMMEDIATELY after increment (prevents state loss on reload)
            self.manager.state_manager.save_state(self.state)
            logger.info(f"💾 Saved state: {self.state.symbol} tp_signals_count={self.state.tp_signals_count}, "
                       f"total_sold_pct={self.state.total_sold_pct:.1f}%, last_tp_time={self.state.last_tp_time}")
            
            # T005: Final TP = when position is fully sold (≥100%)
            is_final_tp = self.state.total_sold_pct >= 99.0  # 99% tolerance for float rounding
            if is_final_tp:
                self.state.position_fully_closed = True
                _record_position_closed(self.state.address, self.state.symbol)  # T006
                logger.info(f"🏁 [CLOSED] {self.state.symbol}: Position fully closed — total_sold={self.state.total_sold_pct:.1f}%")
            
            # Send partial take-profit signal with AI reasoning
            await self.manager._send_take_profit_signal(
                self.state,
                tp_number,  # Pass calculated TP number (1, 2, or 3)
                None,  # No fixed TP level for AI decisions
                f"AI Partial Exit ({decision.percent_to_exit:.0f}%): {decision.reasoning}",
                will_stop_monitoring=is_final_tp,  # Stop monitoring after 3rd TP
                pattern_analysis=decision.pattern_analysis,  # Pass chart patterns for AI learning
                percent_to_exit=decision.percent_to_exit,  # Pass % sold for investment calculator
                decision_evidence=decision.decision_evidence,  # NEW: Pass tiered prediction data for learning
                exit_score_result=decision.exit_score_result  # SMART EXIT AI: Pass exit score breakdown for learning
            )
            
            self.state.signals_sent.append(f"AI_PARTIAL_{decision.percent_to_exit:.0f}%")
            
            logger.info(f"🧠 AI Partial Exit: {self.state.symbol} - {decision.reasoning} (TP #{self.state.tp_signals_count}/3)")
            
        except Exception as e:
            logger.error(f"❌ Failed to execute partial exit: {e}")
    
    async def _execute_full_exit(self, decision, token_data):
        """Execute AI-recommended full exit"""
        try:
            # Record the AI decision
            exit_strategy_ai.record_ai_exit_decision(
                token_data=token_data,
                decision_type='full',
                percent_exit=100.0,
                roi_at_decision=self.state.current_roi_pct,
                reasoning=decision.reasoning
            )
            
            # 🔥 FIX: Send FULL EXIT using send_full_exit() for both positive and negative ROI
            # This ensures proper "FULL EXIT" template instead of "TAKE PROFIT #N"
            hours_held = (time.time() - self.state.entry_time) / 3600 if self.state.entry_time else None
            
            # Prepare message based on ROI
            if self.state.current_roi_pct >= 0:
                exit_message = f"AI Full Exit (100%): {decision.reasoning}. Final ROI: +{self.state.current_roi_pct:.1f}%"
                logger.info(f"🧠 AI Full Exit (Profit): {self.state.symbol} at +{self.state.current_roi_pct:.1f}% - {decision.reasoning}")
            else:
                exit_message = f"AI Full Exit: {decision.reasoning}"
                logger.info(f"🧠 AI Full Exit (Loss): {self.state.symbol} at {self.state.current_roi_pct:.1f}% - {decision.reasoning}")
            
            # Send as FULL EXIT (not TP) - uses proper SELL template via send_full_exit()
            await self.manager._send_sell_signal(
                self.state,
                exit_message,
                monitoring_hours=hours_held,
                pattern_analysis=decision.pattern_analysis,
                percent_to_exit=100.0,  # Full exit = 100%
                decision_evidence=decision.decision_evidence,  # NEW: Pass tiered prediction data for learning
                exit_score_result=decision.exit_score_result  # SMART EXIT AI: Pass exit score breakdown for learning
            )
            
            # Mark as stopped and stop monitoring
            self.state.stop_reason = "AI_FULL_EXIT"
            self.state.signals_sent.append("AI_FULL_EXIT")
            self.state.position_fully_closed = True  # Feb 26, 2026: Hard-stop all further signals
            _record_position_closed(self.state.address, self.state.symbol)  # T006
            logger.info(f"🛑 [CLOSED] {self.state.symbol}: position_fully_closed=True (AI_FULL_EXIT)")
            await self.stop_monitoring(StopReason.SELL_SIGNAL)
            
        except Exception as e:
            logger.error(f"❌ Failed to execute full exit: {e}")
    
    async def _adjust_trailing_stop(self, decision, token_data):
        """Adjust trailing stop based on AI recommendation"""
        try:
            # AI can adjust trailing stop based on volatility/momentum
            logger.info(f"🧠 AI Trail Adjust: {self.state.symbol} - {decision.reasoning}")
            
        except Exception as e:
            logger.error(f"❌ Failed to adjust trailing stop: {e}")
    
    async def _fallback_trailing_stop(self):
        """Fallback trailing stop if AI fails"""
        current_roi = self.state.current_roi_pct
        
        # Simple trailing stop as fallback
        if (current_roi > 20 and  # Must be profitable
            self.state.drawdown_from_peak_pct >= self.state.trailing_stop_pct):
            
            # 🚨 CRITICAL: Check TP limit (max 4 TP signals per token — Feb 26, 2026: expanded)
            if self.state.tp_signals_count >= 4:
                logger.warning(f"⏸️ {self.state.symbol} reached max 4 TP signals - no more TP allowed (fallback)")
                return
            if getattr(self.state, 'position_fully_closed', False):
                logger.warning(f"🛑 [CLOSED] {self.state.symbol} position_fully_closed=True — blocking fallback TP")
                return
            
            # 🎯 CONTEXT-AWARE TP SCHEDULER (Even for fallback path)
            # Build minimal context for TPScheduler decision
            tp_scheduler = TPScheduler()
            context = {
                'current_roi': current_roi,
                'timestamp': time.time(),
                'drawdown_from_peak': self.state.drawdown_from_peak_pct,
                'price': self.state.current_price,
                'market_cap': self.state.current_market_cap,
                'liquidity': getattr(self.state, 'current_liquidity', 0),
                # Fallback context assumes bearish (trailing stop triggered)
                'trend_direction': 'downtrend',
                'momentum_score': 0.3,
                'structure_score': -0.4
            }
            
            tp_decision = tp_scheduler.get_tp_decision(context, self.state)
            
            # 💾 Save state after TPScheduler modifies context fields
            self.manager.state_manager.save_state(self.state)
            
            if not tp_decision['should_fire'] and not tp_decision['override']:
                # Context says NOT to fire TP yet
                logger.info(f"🚫 FALLBACK TP BLOCKED: {self.state.symbol} - {tp_decision['reason']}")
                return
            
            # 🔒 FIX: Calculate TP number BEFORE incrementing
            tp_number = self.state.tp_signals_count + 1
            
            # Update counters
            self.state.take_profits_hit += 1
            self.state.tp_signals_count += 1  # Keep both fields in sync

            # T005: Track total_sold_pct for this fallback exit (25% default)
            already_sold_fb = getattr(self.state, 'total_sold_pct', 0.0)
            remaining_fb = max(0.0, 100.0 - already_sold_fb)
            self.state.total_sold_pct = min(100.0, already_sold_fb + remaining_fb * 0.25)
            
            # 💾 SAVE STATE IMMEDIATELY after increment
            self.manager.state_manager.save_state(self.state)
            logger.info(f"💾 Saved state: {self.state.symbol} tp_signals_count={self.state.tp_signals_count}, "
                       f"total_sold_pct={self.state.total_sold_pct:.1f}%")
            
            await self.manager._send_take_profit_signal(
                self.state,
                tp_number,  # Pass calculated TP number
                None, 
                f"Fallback Trailing Stop: {self.state.drawdown_from_peak_pct:.1f}% retracement",
                will_stop_monitoring=False  # Trailing stops continue monitoring
            )
            self.state.signals_sent.append("FALLBACK_TP")
            logger.info(f"📉 Fallback TP for {self.state.symbol}: {self.state.drawdown_from_peak_pct:.1f}% retracement")
    
    async def _check_sell_signals(self):
        """Check for sell signal conditions"""
        # ATOMIC GUARD: Prevent duplicate SELL signals with immediate status change
        if self.state.status == MonitoringStatus.STOPPED:
            return
        if "SELL" in self.state.signals_sent:
            return
        
        # 🚨 HONEYPOT/RUG DETECTION: Check liquidity drain (HIGHEST PRIORITY)
        # This catches tokens like Serif AI that show high market cap but $0 liquidity
        current_liquidity = getattr(self.state, 'current_liquidity', 0)
        entry_liquidity = getattr(self.state, 'entry_liquidity', 0)
        
        # CRITICAL: Detect liquidity drain (honeypot / rug pull)
        if current_liquidity <= 500:  # Less than $500 liquidity = honeypot
            # ATOMIC: Set status and flag IMMEDIATELY
            self.state.status = MonitoringStatus.STOPPED
            self.state.signals_sent.append("SELL")
            
            # 🔥 CRITICAL FIX: Override ROI to -99% for rugs (cannot sell = total loss)
            self.state.current_roi_pct = -99.0
            logger.warning(f"🚨 RUG OVERRIDE: {self.state.symbol} ROI set to -99% (liquidity drained, cannot sell)")
            
            # AI LEARNING: Record honeypot rug outcome
            try:
                hours_held = (time.time() - self.state.entry_time) / 3600
                token_data = build_enriched_token_data(self.state)
                
                exit_strategy_ai.record_sell_signal_outcome(
                    token_data=token_data,
                    sell_reason="honeypot_rug_zero_liquidity",
                    roi_at_exit=-99.0,  # Use -99% for rugs
                    max_roi_achieved=self.state.max_roi_pct,
                    hours_held=hours_held
                )
                
                # BUY SIGNAL AI LEARNING: Critical for AI to learn rug patterns!
                buy_signal_ai.record_buy_signal_outcome(
                    token_data=token_data,
                    final_roi=-99.0,  # Rugs are -99% (cannot sell = total loss)
                    max_roi=self.state.max_roi_pct,
                    hours_held=hours_held,
                    conviction_score=getattr(self.state, 'conviction_score', 8),
                    exit_reason="honeypot_rug_zero_liquidity"
                )
                
                # Mark as recorded
                self._ai_outcome_recorded = True
                
            except Exception as e:
                logger.error(f"❌ Failed to record honeypot outcome: {e}")
            
            hours_held = (time.time() - self.state.entry_time) / 3600
            await self.manager._send_sell_signal(
                self.state,
                f"🚨 HONEYPOT RUG DETECTED 🚨 Liquidity drained to ${current_liquidity:.0f} (CANNOT SELL) - LIQUIDITY REMOVED",
                monitoring_hours=hours_held,
                percent_to_exit=100.0
            )
            self.state.position_fully_closed = True
            _record_position_closed(self.state.address, self.state.symbol)  # T006
            await self.stop_monitoring(StopReason.SELL_SIGNAL)
            logger.error(f"🚨 HONEYPOT RUG: {self.state.symbol} - Liquidity=${current_liquidity:.0f}, MC=${self.state.current_market_cap:,.0f}")
            return
        
        # Check for >90% liquidity drain (rug pull in progress)
        elif entry_liquidity > 0 and current_liquidity < (entry_liquidity * 0.1):
            liquidity_drain_pct = ((entry_liquidity - current_liquidity) / entry_liquidity) * 100
            
            # ATOMIC: Set status and flag IMMEDIATELY
            self.state.status = MonitoringStatus.STOPPED
            self.state.signals_sent.append("SELL")
            
            # 🔥 CRITICAL FIX: Override ROI to -99% for rugs (>90% liquidity drain = cannot sell)
            self.state.current_roi_pct = -99.0
            logger.warning(f"🚨 RUG OVERRIDE: {self.state.symbol} ROI set to -99% ({liquidity_drain_pct:.1f}% liquidity drained, cannot sell)")
            
            # AI LEARNING: Record liquidity drain rug outcome
            try:
                hours_held = (time.time() - self.state.entry_time) / 3600
                token_data = build_enriched_token_data(self.state)
                
                exit_strategy_ai.record_sell_signal_outcome(
                    token_data=token_data,
                    sell_reason="liquidity_drain_rug",
                    roi_at_exit=-99.0,  # Use -99% for rugs
                    max_roi_achieved=self.state.max_roi_pct,
                    hours_held=hours_held
                )
                
                # BUY SIGNAL AI LEARNING: Teach AI to avoid similar tokens
                buy_signal_ai.record_buy_signal_outcome(
                    token_data=token_data,
                    final_roi=-99.0,  # Rugs are -99% (cannot sell = total loss)
                    max_roi=self.state.max_roi_pct,
                    hours_held=hours_held,
                    conviction_score=getattr(self.state, 'conviction_score', 8),
                    exit_reason="liquidity_drain_rug"
                )
                
                # Mark as recorded
                self._ai_outcome_recorded = True
                
            except Exception as e:
                logger.error(f"❌ Failed to record liquidity drain outcome: {e}")
            
            hours_held = (time.time() - self.state.entry_time) / 3600
            await self.manager._send_sell_signal(
                self.state,
                f"🚨 RUG PULL DETECTED 🚨 Liquidity drained {liquidity_drain_pct:.1f}% (${entry_liquidity:,.0f} → ${current_liquidity:,.0f}) - LIQUIDITY REMOVED",
                monitoring_hours=hours_held,
                percent_to_exit=100.0
            )
            self.state.position_fully_closed = True
            _record_position_closed(self.state.address, self.state.symbol)  # T006
            await self.stop_monitoring(StopReason.SELL_SIGNAL)
            logger.error(f"🚨 LIQUIDITY DRAIN RUG: {self.state.symbol} - {liquidity_drain_pct:.1f}% drain (${entry_liquidity:,.0f} → ${current_liquidity:,.0f})")
            return
        
        # Hard stop loss - ATOMIC: Check and set status/flag IMMEDIATELY
        if self.state.current_roi_pct <= -self.state.hard_stop_pct:
            # CRITICAL: Set BOTH status and flag IMMEDIATELY before any async operations
            self.state.status = MonitoringStatus.STOPPED
            self.state.signals_sent.append("SELL")
            
            # AI LEARNING: Record sell signal outcome
            try:
                hours_held = (time.time() - self.state.entry_time) / 3600
                token_data = build_enriched_token_data(self.state)
                
                exit_strategy_ai.record_sell_signal_outcome(
                    token_data=token_data,
                    sell_reason="stop_loss",
                    roi_at_exit=self.state.current_roi_pct,
                    max_roi_achieved=self.state.max_roi_pct,
                    hours_held=hours_held
                )
                
                # BUY SIGNAL AI LEARNING: Critical for AI adaptation!
                buy_signal_ai.record_buy_signal_outcome(
                    token_data=token_data,
                    final_roi=self.state.current_roi_pct,
                    max_roi=self.state.max_roi_pct,
                    hours_held=hours_held,
                    conviction_score=getattr(self.state, 'conviction_score', 8),
                    exit_reason="stop_loss"
                )
                
                # Mark as recorded to prevent double-recording in stop_monitoring
                self._ai_outcome_recorded = True
                
            except Exception as e:
                logger.error(f"❌ Failed to record sell signal outcome: {e}")
                # Don't set flag - let stop_monitoring retry as fallback
            
            hours_held = (time.time() - self.state.entry_time) / 3600
            await self.manager._send_sell_signal(
                self.state, 
                f"Stop Loss: {self.state.current_roi_pct:.1f}% loss exceeds {self.state.hard_stop_pct}% limit",
                monitoring_hours=hours_held
            )
            await self.stop_monitoring(StopReason.SELL_SIGNAL)
            return
        
        # Chart-based sell signals
        try:
            chart_analyzer = ChartAnalyzer()
            try:
                chart_result = await chart_analyzer.analyze_token_chart(self.state.address)
            finally:
                # CRITICAL: Always close the session to prevent resource leaks
                await chart_analyzer.close()
            
            # Death spiral detection
            if chart_result.get('trend_direction') == 'death_spiral':
                # ATOMIC: Set status and flag IMMEDIATELY
                self.state.status = MonitoringStatus.STOPPED
                self.state.signals_sent.append("SELL")
                
                # AI LEARNING: Record death spiral sell outcome
                try:
                    hours_held = (time.time() - self.state.entry_time) / 3600
                    token_data = build_enriched_token_data(self.state)
                    
                    exit_strategy_ai.record_sell_signal_outcome(
                        token_data=token_data,
                        sell_reason="death_spiral",
                        roi_at_exit=self.state.current_roi_pct,
                        max_roi_achieved=self.state.max_roi_pct,
                        hours_held=hours_held
                    )
                    
                    # BUY SIGNAL AI LEARNING: Critical for AI adaptation!
                    buy_signal_ai.record_buy_signal_outcome(
                        token_data=token_data,
                        final_roi=self.state.current_roi_pct,
                        max_roi=self.state.max_roi_pct,
                        hours_held=hours_held,
                        conviction_score=getattr(self.state, 'conviction_score', 8),
                        exit_reason="death_spiral"
                    )
                    
                    # Mark as recorded to prevent double-recording in stop_monitoring
                    self._ai_outcome_recorded = True
                    
                except Exception as e:
                    logger.error(f"❌ Failed to record death spiral outcome: {e}")
                    # Don't set flag - let stop_monitoring retry as fallback
                
                hours_held = (time.time() - self.state.entry_time) / 3600
                await self.manager._send_sell_signal(self.state, "Death Spiral Pattern Detected", monitoring_hours=hours_held)
                await self.stop_monitoring(StopReason.SELL_SIGNAL)
                return
            
            # Extremely bearish trend
            trend_score = chart_result.get('trend_score', 0)
            if trend_score <= -4:
                # 🚨 CRITICAL TRACE LOGGING
                logger.error(f"🚨 [TRACE] Bearish trend detected: {self.state.symbol} (score: {trend_score})")
                
                # 🔧 FIX: Send Telegram FIRST (critical path), AI learning SECOND (non-critical)
                logger.error(f"🚨 [TRACE] Calling _send_sell_signal for {self.state.symbol}...")
                await self.manager._send_sell_signal(
                    self.state, 
                    f"Extremely Bearish Trend (score: {trend_score})"
                )
                logger.error(f"🚨 [TRACE] _send_sell_signal completed for {self.state.symbol}")
                
                # AI LEARNING: Record after Telegram send (non-blocking)
                try:
                    hours_held = (time.time() - self.state.entry_time) / 3600
                    token_data = build_enriched_token_data(self.state)
                    
                    exit_strategy_ai.record_sell_signal_outcome(
                        token_data=token_data,
                        sell_reason="bearish_trend",
                        roi_at_exit=self.state.current_roi_pct,
                        max_roi_achieved=self.state.max_roi_pct,
                        hours_held=hours_held
                    )
                    
                    # BUY SIGNAL AI LEARNING: Critical for AI adaptation!
                    buy_signal_ai.record_buy_signal_outcome(
                        token_data=token_data,
                        final_roi=self.state.current_roi_pct,
                        max_roi=self.state.max_roi_pct,
                        hours_held=hours_held,
                        conviction_score=getattr(self.state, 'conviction_score', 8),
                        exit_reason="bearish_trend"
                    )
                    
                    # Mark as recorded to prevent double-recording in stop_monitoring
                    self._ai_outcome_recorded = True
                    logger.error(f"✅ [TRACE] AI learning recorded for {self.state.symbol}")
                    
                except Exception as e:
                    logger.error(f"❌ Failed to record bearish trend outcome (NON-BLOCKING): {e}", exc_info=True)
                    # Don't set flag - let stop_monitoring retry as fallback
                
                await self.stop_monitoring(StopReason.SELL_SIGNAL)
                return
            
            # ============================================================================
            # 🔧 Jan 21, 2026: FAILSAFE REDESIGN - Mode-aware with 45-min cooldown
            # 
            # OLD BEHAVIOR: Global -15% panic stop at any time - killed all trades
            # NEW BEHAVIOR: Intelligent disaster protection that respects volatility
            #
            # RULES:
            # 1. MODE logic MUST evaluate first (checked via mode_evaluated_this_tick)
            # 2. FAILSAFE is DISABLED for first 45 minutes (memecoins need breathing room)
            # 3. After 45 min, mode-aware thresholds apply:
            #    - MODE_A (weak tokens): -25%
            #    - MODE_B (healthy volatile): -35%  
            #    - MODE_C (runners): -45%
            # 4. ABSOLUTE DISASTER STOP at -65% always applies (rugs/exploits)
            # ============================================================================
            current_roi = self.state.current_roi_pct
            hours_held = (time.time() - self.state.entry_time) / 3600
            minutes_held = hours_held * 60  # Renamed from token_age_minutes for clarity (it's position age)
            
            # Get stop mode (set by LayeredExitSystem after MODE evaluation)
            stop_mode = getattr(self.state, 'current_stop_mode', 'MODE_B_SOFT')
            
            # GUARD: MODE logic must have evaluated first (except for absolute disasters)
            mode_evaluated = getattr(self.state, 'mode_evaluated_this_tick', False)
            
            # Track max drawdowns for learning/telemetry
            max_drawdown_from_entry = min(0, self.state.current_roi_pct)  # Most negative ROI seen
            max_drawdown_from_peak = self.state.drawdown_from_peak_pct
            
            # ============================================================================
            # LAYER 1: ABSOLUTE DISASTER STOP (-65%) - Always fires, no exceptions
            # This catches rugs, exploits, liquidity pulls that MODE logic can't predict
            # ============================================================================
            ABSOLUTE_DISASTER_THRESHOLD = -65.0
            
            if current_roi <= ABSOLUTE_DISASTER_THRESHOLD:
                logger.error(f"☠️ ABSOLUTE DISASTER STOP: {self.state.symbol}")
                logger.error(f"   ROI: {current_roi:.1f}% ≤ {ABSOLUTE_DISASTER_THRESHOLD}% - CATASTROPHIC LOSS")
                logger.error(f"   Mode: {stop_mode}, Held: {minutes_held:.0f}min")
                logger.error(f"   Drawdowns: from_entry={max_drawdown_from_entry:.1f}%, from_peak={max_drawdown_from_peak:.1f}%")
                
                try:
                    from decision_logger import DecisionLogger
                    DecisionLogger.exit_force(
                        token_id=self.state.symbol,
                        roi=current_roi,
                        token_age_minutes=int(minutes_held)
                    )
                except ImportError:
                    pass
                
                await self.manager._send_sell_signal(
                    self.state,
                    f"☠️ DISASTER: ROI {current_roi:.1f}% - Catastrophic loss (rug/exploit protection)",
                    monitoring_hours=hours_held
                )
                
                try:
                    token_data = build_enriched_token_data(self.state)
                    exit_strategy_ai.record_sell_signal_outcome(
                        token_data=token_data,
                        sell_reason="disaster_stop_65pct",
                        roi_at_exit=current_roi,
                        max_roi_achieved=self.state.max_roi_pct,
                        hours_held=hours_held
                    )
                    buy_signal_ai.record_buy_signal_outcome(
                        token_data=token_data,
                        final_roi=current_roi,
                        max_roi=self.state.max_roi_pct,
                        hours_held=hours_held,
                        conviction_score=getattr(self.state, 'conviction_score', 8),
                        exit_reason="disaster_stop_65pct"
                    )
                    self._ai_outcome_recorded = True
                except Exception as e:
                    logger.error(f"❌ Failed to record disaster outcome: {e}")
                
                await self.stop_monitoring(StopReason.SELL_SIGNAL)
                return
            
            # ============================================================================
            # LAYER 2: MODE-AWARE FAILSAFE (with 45-min cooldown)
            # Only fires after cooldown period to give volatile memecoins breathing room
            # ============================================================================
            FAILSAFE_COOLDOWN_MINUTES = 45
            
            # Mode-aware thresholds: higher-quality tokens get more room
            FAILSAFE_THRESHOLDS = {
                'MODE_A_HARD': -25.0,      # Weak tokens: tighter stop
                'MODE_B_SOFT': -35.0,      # Healthy volatile: medium tolerance
                'MODE_C_TRAILING': -45.0,  # Runners: maximum breathing room
            }
            
            if minutes_held < FAILSAFE_COOLDOWN_MINUTES:
                # COOLDOWN PERIOD: Skip FAILSAFE, let MODE logic handle it
                if current_roi <= -15:
                    logger.info(f"⏳ FAILSAFE_SKIPPED: {self.state.symbol} - in cooldown ({minutes_held:.0f}min < {FAILSAFE_COOLDOWN_MINUTES}min)")
                    logger.info(f"   ROI: {current_roi:.1f}% - MODE logic ({stop_mode}) handles this, not panic stop")
                    logger.info(f"   mode_evaluated={mode_evaluated}")
                # Do NOT exit - let MODE_A/B/C handle it
            else:
                # GUARD: Ensure MODE logic had a chance to act this tick
                if not mode_evaluated and current_roi > ABSOLUTE_DISASTER_THRESHOLD:
                    logger.warning(f"⚠️ FAILSAFE_DEFERRED: {self.state.symbol} - MODE logic hasn't evaluated yet")
                    # Skip FAILSAFE this tick, let MODE evaluate first
                else:
                    # After cooldown: Apply mode-aware FAILSAFE thresholds
                    failsafe_threshold = FAILSAFE_THRESHOLDS.get(stop_mode, -35.0)
                    
                    if current_roi <= failsafe_threshold and minutes_held < 240:
                        logger.error(f"🔴 FAILSAFE TRIGGERED: {self.state.symbol}")
                        logger.error(f"   Mode: {stop_mode} → Threshold: {failsafe_threshold}%")
                        logger.error(f"   ROI: {current_roi:.1f}% ≤ {failsafe_threshold}% AND held {minutes_held:.0f}min")
                        logger.error(f"   Drawdowns: from_entry={max_drawdown_from_entry:.1f}%, from_peak={max_drawdown_from_peak:.1f}%")
                        logger.error(f"   → DISASTER EXIT (mode-aware, post-cooldown)")
                        
                        try:
                            from decision_logger import DecisionLogger
                            DecisionLogger.exit_force(
                                token_id=self.state.symbol,
                                roi=current_roi,
                                token_age_minutes=int(minutes_held)
                            )
                        except ImportError:
                            pass
                        
                        await self.manager._send_sell_signal(
                            self.state,
                            f"FAILSAFE: ROI {current_roi:.1f}% at {minutes_held:.0f}min - {stop_mode} threshold ({failsafe_threshold}%)",
                            monitoring_hours=hours_held
                        )
                        
                        try:
                            token_data = build_enriched_token_data(self.state)
                            exit_strategy_ai.record_sell_signal_outcome(
                                token_data=token_data,
                                sell_reason=f"failsafe_{stop_mode}",
                                roi_at_exit=current_roi,
                                max_roi_achieved=self.state.max_roi_pct,
                                hours_held=hours_held
                            )
                            buy_signal_ai.record_buy_signal_outcome(
                                token_data=token_data,
                                final_roi=current_roi,
                                max_roi=self.state.max_roi_pct,
                                hours_held=hours_held,
                                conviction_score=getattr(self.state, 'conviction_score', 8),
                                exit_reason=f"failsafe_{stop_mode}"
                            )
                            self._ai_outcome_recorded = True
                        except Exception as e:
                            logger.error(f"❌ Failed to record failsafe outcome: {e}")
                        
                        await self.stop_monitoring(StopReason.SELL_SIGNAL)
                        return
                    elif current_roi <= -15:
                        # ROI is negative but not at threshold - log for visibility
                        logger.info(f"⚠️ FAILSAFE_MONITORING: {self.state.symbol} at {current_roi:.1f}%")
                        logger.info(f"   Mode: {stop_mode} → Threshold: {failsafe_threshold}% (not triggered yet)")
                        logger.info(f"   Drawdowns: from_entry={max_drawdown_from_entry:.1f}%, from_peak={max_drawdown_from_peak:.1f}%")
            
            # Phase 1 Redesign (Nov 20): Drawdown is AI signal input with learned failsafe
            # REMOVED: All hard-coded gates (30min minimum, 30%/50% ROI thresholds)
            # AI makes ALL decisions based on learned patterns from 368 historical exits
            # 🔥 Jan 8, 2026: Legacy emergency at -40% is now backup only - -15% failsafe fires first
            if self.state.drawdown_from_peak_pct >= 35:
                max_roi = self.state.max_roi_pct
                
                # Log drawdown context as AI signal (not a trigger)
                logger.info(f"📊 Drawdown signal: {self.state.symbol} - {self.state.drawdown_from_peak_pct:.1f}% from peak")
                logger.info(f"   ROI: {current_roi:.1f}% (max: {max_roi:.1f}%), Held: {hours_held*60:.0f}min")
                logger.info(f"   AI will evaluate this context in exit scoring")
                
                # Legacy emergency failsafe (backup - should rarely trigger now that -15% failsafe is active)
                try:
                    from adaptive_thresholds import adaptive_thresholds
                    drawdown_config = adaptive_thresholds.get_drawdown_config()
                    emergency_threshold = drawdown_config.get('emergency_exit_pct', 60)
                    
                    # Only trigger if BOTH conditions met:
                    # 1. Extreme drawdown (learned threshold, typically 55-65%)
                    # 2. Deep negative ROI (<-40%)
                    # Note: With -15% failsafe, this should RARELY trigger anymore
                    if self.state.drawdown_from_peak_pct >= emergency_threshold and current_roi < -40:
                        logger.error(f"🚨 LEARNED EMERGENCY FAILSAFE: {self.state.symbol}")
                        logger.error(f"   Drawdown: {self.state.drawdown_from_peak_pct:.1f}% (threshold: {emergency_threshold:.1f}%)")
                        logger.error(f"   ROI: {current_roi:.1f}% (catastrophic loss detected)")
                        
                        await self.manager._send_sell_signal(
                            self.state,
                            f"Emergency Failsafe: {self.state.drawdown_from_peak_pct:.1f}% drawdown at {current_roi:.1f}% ROI (Learned threshold)",
                            monitoring_hours=hours_held
                        )
                        
                        # Record for learning
                        try:
                            token_data = build_enriched_token_data(self.state)
                            exit_strategy_ai.record_sell_signal_outcome(
                                token_data=token_data,
                                sell_reason="learned_emergency_failsafe",
                                roi_at_exit=current_roi,
                                max_roi_achieved=max_roi,
                                hours_held=hours_held
                            )
                            buy_signal_ai.record_buy_signal_outcome(
                                token_data=token_data,
                                final_roi=current_roi,
                                max_roi=max_roi,
                                hours_held=hours_held,
                                conviction_score=getattr(self.state, 'conviction_score', 8),
                                exit_reason="learned_emergency_failsafe"
                            )
                            self._ai_outcome_recorded = True
                        except Exception as e:
                            logger.error(f"❌ Failed to record failsafe outcome: {e}")
                        
                        await self.stop_monitoring(StopReason.SELL_SIGNAL)
                        return
                except Exception as e:
                    logger.error(f"❌ Failsafe check error: {e} - continuing to AI exit system")
                
                # NO hard blocking - continue to AI exit system
                # AI has access to drawdown via self.state.drawdown_from_peak_pct
                # AI will decide whether to exit based on learned patterns
                logger.info(f"🧠 Drawdown context available to AI - no hard gates blocking exit decision")
                
        except Exception as e:
            logger.error(f"❌ Chart analysis error for sell signals: {e}")
    
    def _adapt_poll_interval(self):
        """Adapt polling interval based on volatility and activity"""
        roi = abs(self.state.current_roi_pct)
        drawdown = self.state.drawdown_from_peak_pct
        
        # Fast polling for high volatility
        if roi > 50 or drawdown > 20:
            self.poll_interval = self.min_poll_interval
        elif roi > 20 or drawdown > 10:
            self.poll_interval = 30
        elif roi > 10:
            self.poll_interval = 60
        else:
            # Slow polling for stable tokens
            self.poll_interval = min(self.poll_interval * 1.1, self.max_poll_interval)
    
    def _determine_stop_reason(self) -> StopReason:
        """Determine why monitoring should stop"""
        if self.state.stop_reason:
            return self.state.stop_reason
        elif self.state.is_expired:
            return StopReason.TIME_EXPIRED
        # T005: Stop when position is fully sold (100%)
        elif getattr(self.state, 'total_sold_pct', 0.0) >= 100.0:
            logger.info(f"🏁 MONITORING COMPLETE: {self.state.symbol} — position 100% sold, stopping")
            return StopReason.MAX_TAKE_PROFITS
        else:
            return StopReason.NO_ACTIVITY

class RateLimiter:
    """Simple rate limiter for API calls"""
    
    def __init__(self, max_calls_per_minute: int = 30):
        self.max_calls = max_calls_per_minute
        self.calls = []
        self.lock = asyncio.Lock()
    
    async def acquire(self):
        """Acquire a rate limit slot"""
        async with self.lock:
            now = time.time()
            # Remove calls older than 1 minute
            self.calls = [call_time for call_time in self.calls if now - call_time < 60]
            
            if len(self.calls) >= self.max_calls:
                # Wait until we can make another call
                wait_time = 60 - (now - self.calls[0]) + 1
                await asyncio.sleep(wait_time)
                return await self.acquire()
            
            self.calls.append(now)

class TokenMonitoringManager:
    """Central manager for all token monitoring activities"""
    
    def __init__(self):
        self.state_manager = TrackingStateManager()
        self.monitors: Dict[str, TokenMonitor] = {}
        self.rate_limiter = RateLimiter(max_calls_per_minute=30)
        self.cleanup_task: Optional[asyncio.Task] = None
        
        logger.info("🔧 TokenMonitoringManager initialized")
    
    def _save_monitoring_event_to_database(
        self, 
        event_type: str,
        token_address: str,
        monitoring_session_id: str,
        current_price: float = None,
        current_roi: float = None,
        current_market_cap: float = None,
        max_roi_seen: float = None,
        event_data: Dict[str, Any] = None
    ):
        """
        Save monitoring event to production database (SYNCHRONOUS - simple and reliable)
        Creates Flask app context for async monitoring (which runs outside Flask request context)
        """
        # Skip if database not available
        if not MONITORING_DB_AVAILABLE:
            logger.debug("Database not available - skipping monitoring event save")
            return
        
        try:
            # Import app for context creation (monitoring runs in async, not Flask request)
            from app import app
            
            # Create Flask app context for database operations
            with app.app_context():
                # Create database record
                monitoring_event = TokenMonitoringEvents(
                    token_address=token_address,
                    monitoring_session_id=monitoring_session_id,
                    event_type=event_type,
                    event_timestamp=datetime.utcnow(),
                    current_price=current_price,
                    current_roi=current_roi,
                    current_market_cap=current_market_cap,
                    max_roi_seen=max_roi_seen,
                    event_data=event_data or {},
                    created_at=datetime.utcnow()
                )
                
                # Save to database (synchronous - simple and reliable)
                db.session.add(monitoring_event)
                db.session.commit()
                
                logger.debug(f"✅ Saved monitoring event to database: {event_type} for {token_address[:8]}...")
            
        except Exception as e:
            # CRITICAL: Don't crash monitoring on database errors - fail gracefully
            logger.warning(f"⚠️ Monitoring event database save failed (non-critical): {e}")
            try:
                # Create app context for rollback too
                from app import app
                with app.app_context():
                    db.session.rollback()
            except Exception as rollback_error:
                logger.debug(f"Rollback also failed: {rollback_error}")
                pass
    
    async def start_monitoring_token(
        self, 
        address: str, 
        symbol: str, 
        name: str,
        entry_price: float,
        entry_market_cap: int,
        take_profit_multipliers: List[float],
        entry_liquidity: int = 0,
        chart_momentum: str = "neutral", 
        social_strength: int = 50,
        conviction_score: int = 8,
        signal_type: str = "UNKNOWN",
        signal_category: str = "UNKNOWN",  # 🔥 Dec 2, 2025: Add signal_category for AI learning
        ai_confidence: float = 0,
        initial_stop_mode: str = None,  # 🔥 Jan 26, 2026: Allow forcing stop mode (e.g., MODE_B for DEDE buys)
        position_confidence: str = 'MEDIUM',  # 🆕 T004 Feb 26, 2026: Entry quality confidence tier (HIGH/MEDIUM/LOW)
        ai_tp_mode: str = 'SWING',
        breakout_entry_resistance: float = 0,
        tp_zones: dict = None,  # 🆕 Apr 17, 2026: Chart-anchored TP zones from AI agent
    ) -> bool:
        """Start monitoring a new token after buy signal"""
        try:
            # 🛡️ SESSION DEDUPLICATION: Check if already being monitored
            if address in self.monitors:
                logger.warning(f"⚠️ {symbol} ({address[:8]}...) is already being monitored - skipping duplicate")
                return True  # Return success since it's already monitored
            
            # 🛡️ HISTORICAL EXIT CHECK: Check if token was already exited in ANY prior session
            # 🔥 Jan 8, 2026: No more LEARNING exception - all signals blocked if already exited
            should_stop, stop_reason = check_monitoring_should_stop(address)
            if should_stop:
                logger.warning(f"🚫 HISTORICAL EXIT FOUND: {symbol} ({address[:8]}...) already exited in prior session - reason: {stop_reason}")
                logger.warning(f"⚠️ BLOCKING new monitoring session to prevent duplicate signals")
                return False  # Block monitoring - token already exited
            
            # Generate session ID for this monitoring session (prevents stale signal checks)
            session_id = str(uuid.uuid4())
            session_start_time = time.time()
            
            # Create tracking state with enhanced AI context and session tracking
            state = TrackingState(
                address=address,
                symbol=symbol,
                name=name,
                entry_time=time.time(),
                entry_price=entry_price,
                entry_market_cap=entry_market_cap,
                entry_liquidity=entry_liquidity,
                chart_momentum=chart_momentum,
                social_strength=social_strength,
                conviction_score=conviction_score,
                signal_type=signal_type,
                signal_category=signal_category,  # 🔥 Dec 2, 2025: Pass signal_category for AI learning
                ai_confidence=ai_confidence,
                monitoring_session_id=session_id,
                monitoring_session_start_time=session_start_time
            )
            
            logger.info(f"🆔 Started monitoring session {session_id[:8]}... for {symbol}")
            
            if ai_tp_mode in ('SCALP', 'SWING', 'RUNNER'):
                state.ai_tp_mode = ai_tp_mode
                logger.info(f"🎯 [TP MODE] {symbol}: AI-selected TP mode = {ai_tp_mode}")

            if breakout_entry_resistance and breakout_entry_resistance > 0:
                state.breakout_entry_resistance = breakout_entry_resistance
                logger.info(f"📐 [TP MODE] {symbol}: Breakout entry resistance = {breakout_entry_resistance:.8f}")

            # 🆕 Apr 17, 2026: Attach chart-anchored TP zones (gated by feature flag at use-site)
            if tp_zones and isinstance(tp_zones, dict):
                state.tp_zones = tp_zones
                logger.info(
                    f"🎯 [CHART_TP] {symbol}: tp_zones attached "
                    f"(tp1={tp_zones.get('tp1_price')}, tp2={tp_zones.get('tp2_price')}, "
                    f"failsafe={tp_zones.get('use_failsafe')})"
                )

            # 🔥 Jan 26, 2026: Set initial stop mode if provided (e.g., MODE_B for DEDE deferred buys)
            if initial_stop_mode:
                state.current_stop_mode = initial_stop_mode
                logger.info(f"🛑 [STOP MODE] {symbol}: Initial stop mode forced to {initial_stop_mode}")
            
            # 🆕 T004 (Feb 26, 2026): Set position confidence tier from entry gate computation
            # Controls MODE_B HL break threshold and trendline retest tolerance during monitoring
            if position_confidence in ('HIGH', 'MEDIUM', 'LOW'):
                state.position_confidence = position_confidence
                logger.info(f"🎯 [CONFIDENCE] {symbol}: position_confidence={position_confidence} "
                            f"(HIGH=7 HL breaks, MEDIUM=5, LOW=3)")
            
            # 🆕 T002 (Feb 26, 2026): Initialize trendline break streak counter
            # Prevents single-candle dips below trendline from triggering bearish_diagonal_break
            state._tl_break_streak = 0
            
            # 🔥 Jan 7, 2026 FIX: Initialize support telemetry for Layer 3 defensive exits
            # Architect diagnosis: last_known_support_level and support_was_above were
            # never populated, causing Layer 3 support break detection to always fail
            chart_analyzer = None
            try:
                chart_analyzer = ChartAnalyzer()
                await chart_analyzer.ensure_session()
                chart_result = await chart_analyzer.analyze_token_chart(address)
                
                if chart_result and chart_result.get('support_level', 0) > 0:
                    state.last_known_support_level = chart_result.get('support_level', 0)
                    state.support_was_above = entry_price > state.last_known_support_level * 0.97
                    
                    # 🔥 Feb 23, 2026: Extract and store DOMINANT support from Dominant Structure Scanner
                    dominant_structure = chart_result.get('dominant_structure', {})
                    if isinstance(dominant_structure, dict) and dominant_structure.get('dominant_support'):
                        dom_sup = dominant_structure['dominant_support']
                        dom_sup_price = dom_sup.get('price', 0) if isinstance(dom_sup, dict) else 0
                        dom_sup_touches = dom_sup.get('touches', 0) if isinstance(dom_sup, dict) else 0
                        dom_sup_score = dom_sup.get('dominance_score', 0) if isinstance(dom_sup, dict) else 0
                        if dom_sup_price > 0:
                            state.dominant_support_level = dom_sup_price
                            state.dominant_support_touches = dom_sup_touches
                            state.dominant_support_score = dom_sup_score
                            logger.info(f"🏗️ [DOMINANT SUPPORT] {symbol}: ${dom_sup_price:.8f} (touches={dom_sup_touches}, score={dom_sup_score:.1f})")
                        else:
                            state.dominant_support_level = state.last_known_support_level
                            logger.info(f"🏗️ [DOMINANT SUPPORT] {symbol}: Falling back to local support ${state.last_known_support_level:.8f}")
                    else:
                        state.dominant_support_level = state.last_known_support_level
                        logger.info(f"🏗️ [DOMINANT SUPPORT] {symbol}: No dominant scanner data, using local ${state.last_known_support_level:.8f}")
                    
                    # Store chart result for trendline checks during monitoring
                    state._latest_chart_result = chart_result
                    
                    logger.info(f"📊 [SUPPORT TELEMETRY] {symbol}: Local=${state.last_known_support_level:.8f}, "
                               f"Dominant=${state.dominant_support_level:.8f}, Entry=${entry_price:.8f}, Above={state.support_was_above}")
                else:
                    logger.warning(f"⚠️ [SUPPORT TELEMETRY] {symbol}: No support level found at entry - Layer 3 break detection limited")
            except Exception as e:
                logger.error(f"❌ [SUPPORT TELEMETRY] Failed to initialize for {symbol}: {e}")
            finally:
                if chart_analyzer:
                    try:
                        await chart_analyzer.close()
                    except Exception:
                        pass  # Ignore close errors
            
            # AI LEARNING: Get AI-adjusted take-profit levels
            try:
                # Build token data for AI assessment  
                token_data = build_enriched_token_data(state)
                
                # Get AI-adjusted multipliers based on learned patterns
                ai_adjusted_multipliers = exit_strategy_ai.get_ai_adjusted_take_profit_levels(token_data)
                
                # Use AI multipliers if available, fallback to provided ones
                if ai_adjusted_multipliers and len(ai_adjusted_multipliers) > 0:
                    final_multipliers = ai_adjusted_multipliers
                    logger.info(f"🤖 Using AI-adjusted TP levels for {symbol}: {final_multipliers}")
                else:
                    final_multipliers = take_profit_multipliers
                    logger.info(f"📈 Using default TP levels for {symbol}: {final_multipliers}")
                
            except Exception as e:
                logger.error(f"❌ Failed to get AI-adjusted levels: {e}")
                final_multipliers = take_profit_multipliers
            
            # Add take-profit levels (using AI-adjusted if available)
            for i, multiplier in enumerate(final_multipliers, 1):
                state.add_take_profit_level(i, multiplier)
            
            # Save initial state
            self.state_manager.save_state(state)
            
            # Create and start monitor
            monitor = TokenMonitor(state, self)
            self.monitors[address] = monitor
            
            await monitor.start_monitoring()
            
            logger.info(f"🎯 Started monitoring {symbol} with {len(take_profit_multipliers)} TP levels")
            
            # 🔥 PRODUCTION LOGGING: Monitor session start
            from production_logger import prod_log
            prod_log.monitoring_lifecycle(
                lifecycle_event='SESSION_START',
                session_id=session_id,
                token_address=address,
                token_name=name,
                details={
                    'symbol': symbol,
                    'entry_price': entry_price,
                    'entry_market_cap': entry_market_cap,
                    'signal_type': signal_type,
                    'conviction_score': conviction_score,
                    'ai_confidence': ai_confidence,
                    'tp_levels': len(final_multipliers),
                    'tp_multipliers': final_multipliers
                }
            )
            
            # 💾 SAVE TO DATABASE: Session start event
            self._save_monitoring_event_to_database(
                event_type='session_start',
                token_address=address,
                monitoring_session_id=session_id,
                current_price=entry_price,
                current_roi=0.0,
                current_market_cap=float(entry_market_cap),
                max_roi_seen=0.0,
                event_data={
                    'symbol': symbol,
                    'name': name,
                    'entry_price': entry_price,
                    'entry_market_cap': entry_market_cap,
                    'entry_liquidity': entry_liquidity,
                    'signal_type': signal_type,
                    'conviction_score': conviction_score,
                    'ai_confidence': ai_confidence,
                    'tp_levels': len(final_multipliers),
                    'tp_multipliers': final_multipliers,
                    'chart_momentum': chart_momentum,
                    'social_strength': social_strength
                }
            )
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to start monitoring {symbol}: {e}")
            return False
    
    async def stop_monitoring_token(self, address: str, reason: StopReason = StopReason.MANUAL_STOP):
        """Manually stop monitoring a token"""
        if address in self.monitors:
            await self.monitors[address].stop_monitoring(reason)
            del self.monitors[address]
    
    async def recovery_startup(self):
        """Recover monitoring from saved states on startup"""
        logger.info("🔄 Recovering monitoring states from storage...")
        
        active_states = self.state_manager.get_all_active_states()
        recovered = 0
        
        for state in active_states:
            try:
                # Check if still valid to monitor
                if state.should_stop_monitoring:
                    # Stop expired monitors
                    reason = StopReason.TIME_EXPIRED if state.is_expired else StopReason.NO_ACTIVITY
                    state.stop_monitoring(reason)
                    self.state_manager.save_state(state)
                    continue
                
                # Recover monitoring
                monitor = TokenMonitor(state, self)
                self.monitors[state.address] = monitor
                await monitor.start_monitoring()  # 🔥 This already saves session to DB (line 348)
                recovered += 1
                
            except Exception as e:
                logger.error(f"❌ Failed to recover monitoring for {state.symbol}: {e}")
        
        logger.info(f"✅ Recovered monitoring for {recovered} tokens")
        
        # Start cleanup task
        if not self.cleanup_task:
            self.cleanup_task = asyncio.create_task(self._periodic_cleanup())
    
    async def get_monitoring_status(self) -> Dict[str, Dict]:
        """Get status of all monitored tokens"""
        status = {}
        
        for address, monitor in self.monitors.items():
            state = monitor.state
            status[address] = {
                'symbol': state.symbol,
                'entry_time': state.entry_time,
                'current_roi_pct': state.current_roi_pct,
                'max_roi_pct': state.max_roi_pct,
                'take_profits_hit': state.take_profits_hit,
                'time_remaining_hours': max(0, (state.monitoring_deadline - time.time()) / 3600),
                'status': state.status.value
            }
        
        return status
    
    async def _send_take_profit_signal(self, state: TrackingState, tp_number: int, tp_level: Optional[str], reason: str, will_stop_monitoring: bool = False, pattern_analysis: Optional[Dict[str, Any]] = None, percent_to_exit: float = 0.0, decision_evidence=None, exit_score_result: Optional[Dict[str, Any]] = None):
        """Send take-profit signal via Telegram through unified sender
        
        Args:
            state: Token tracking state
            tp_number: The TP signal number (1, 2, or 3) - calculated by caller BEFORE increment
            tp_level: Optional level description (e.g., "partial", "100%")
            reason: Exit reasoning from AI
            will_stop_monitoring: Whether monitoring will stop after this signal
            pattern_analysis: Chart pattern analysis data for AI learning
            percent_to_exit: Percentage of position being exited (0-100)
        """
        logger.info(f"🚨 [TRACE] _send_take_profit_signal CALLED for {state.name} TP_{tp_number} at {state.current_roi_pct:.1f}%")
        print(f"🚨 [TRACE] _send_take_profit_signal CALLED for {state.name} TP_{tp_number} at {state.current_roi_pct:.1f}%")
        try:
            # 🔒 DATABASE DUPLICATE PREVENTION (Restart-proof)
            # Use the TP number passed by caller (calculated before state increment)
            signal_type = f"TP_{tp_number}"
            
            # Check database if this exact TP was already sent (with session ID for precision)
            if check_signal_already_sent(state.address, signal_type, state.monitoring_session_id):
                logger.warning(f"🚫 DATABASE BLOCK: {signal_type} already sent for {state.name}")
                return
            
            # Check if monitoring should have stopped (SELL or 3 TPs already sent)
            # 🔒 SESSION-AWARE: Pass session info to check only THIS monitoring session
            from datetime import datetime as dt
            session_start_dt = dt.fromtimestamp(state.monitoring_session_start_time) if state.monitoring_session_start_time else None
            
            should_stop, stop_reason = check_monitoring_should_stop(
                state.address,
                session_id=state.monitoring_session_id,
                session_start_time=session_start_dt
            )
            
            if should_stop:
                logger.warning(f"🛑 MONITORING STOPPED: Cannot send {signal_type} for {state.name} - monitoring already ended ({stop_reason.value})")
                return
            
            # 🔒 CRITICAL: Check if we already have a successful send in database
            # This handles restart scenarios where signal was sent but state was lost
            
            # NO SAFETY FILTER FOR ACTIVE POSITIONS
            # Once monitoring starts, decisions are ONLY: Hold/Sell/TP based on AI + chart analysis
            from unified_sender import signal_bus
            logger.info(f"🚨 [TRACE] About to call signal_bus.send_take_profit for {state.name}")
            
            # Convert state to token_data format
            # 🔥 FIX Nov 29, 2025: Include ALL required fields for database persistence
            # Missing fields caused SELL signals to fail database write (recorded only to Telegram)
            actual_ai_confidence = getattr(state, 'ai_confidence', 0)
            # 🔥 FIX Dec 4, 2025: Log ai_confidence to verify it's being captured
            logger.info(f"📊 [AI_CONFIDENCE DEBUG] {state.name} TP signal: ai_confidence from state = {actual_ai_confidence}")
            
            token_data = {
                'address': state.address,
                'name': state.name,
                'symbol': state.symbol,
                'market_cap': state.current_market_cap,
                'liquidity': getattr(state, 'current_liquidity', 0),
                # 🔥 CRITICAL: These fields are required for exit_signals database write
                'price': state.current_price,
                'entry_price': state.entry_price,
                'entry_market_cap': state.entry_market_cap,
                'max_roi': state.max_roi_pct,
                'entry_signal_type': getattr(state, 'entry_signal_type', 'BUY'),
                'conviction_score': getattr(state, 'conviction_score', 0),
                'ai_confidence': actual_ai_confidence,  # 🔥 Use actual value (no default override)
                'social_score': getattr(state, 'social_score', 50),
                'signal_category': getattr(state, 'signal_category', 'UNKNOWN'),
                # 🆕 Dec 26, 2025: Diagonal trendline data for AI learning
                'diagonal_pressure': getattr(state, 'diagonal_pressure', 0),
                'diagonal_breakout': getattr(state, 'diagonal_breakout', False),
                'diagonal_breakout_type': getattr(state, 'diagonal_breakout_type', None),
                'descending_resistance': getattr(state, 'descending_resistance', None),
                'ascending_support': getattr(state, 'ascending_support', None),
                'trendlines_available': getattr(state, 'trendlines_available', False),
                'bucket_status': getattr(state, 'bucket_status', None),
                # Task #25 (Mar 2026): Pass TP exit % so unified_sender can display
                # "Action: Sell X%" and "Remaining: Y% still open" in the TP message.
                'tp_exit_percent': percent_to_exit,
                'tp_cumulative_before': getattr(state, 'cumulative_tp_pct', 0.0),
            }
            
            # Calculate ROI
            roi_percent = state.current_roi_pct
            level = tp_level or "partial"
            
            # Add monitoring status to reason if stopping
            if will_stop_monitoring:
                reason = f"{reason} - Monitoring will stop"
            
            # Determine if monitoring continues after this take profit
            monitoring_continues = not will_stop_monitoring
            
            telegram_success = await signal_bus.send_take_profit(token_data, level, roi_percent, reason, monitoring_continues, from_active_monitoring=True, pattern_analysis=pattern_analysis, exit_score_result=exit_score_result, tp_number=tp_number)
            
            # Log to production logger
            prod_log.telegram_signal(
                signal_type=signal_type,
                token_address=state.address,
                token_name=state.name,
                success=telegram_success if isinstance(telegram_success, bool) else True
            )
            prod_log.info(
                'exit_signal_generated',
                f"TP signal generated: {state.name} at {roi_percent:.1f}% ROI",
                token_address=state.address,
                token_name=state.name,
                token_symbol=state.symbol,
                details={
                    'signal_type': signal_type,
                    'roi_pct': roi_percent,
                    'max_roi_pct': state.max_roi_pct,
                    'entry_price': state.entry_price,
                    'current_price': state.current_price,
                    'ai_reasoning': reason[:200],
                    'monitoring_continues': monitoring_continues,
                    'pattern_analysis': bool(pattern_analysis)
                }
            )
            
            # Update in-memory state
            state.last_signal_time = time.time()
            logger.info(f"✅ SAFE SIGNAL: {signal_type} sent for {state.name} (from active monitoring)")
            
            # 📊 LOG TO HOURLY STATS
            try:
                from berlin_hourly_scheduler import berlin_scheduler
                berlin_scheduler.log_tp_signal()
                berlin_scheduler.log_token_roi(state.name, roi_percent)
            except Exception as stats_error:
                logger.error(f"❌ Failed to log TP signal to stats: {stats_error}")
            
            # 🔥 FIX Jan 3, 2026: REMOVED DUPLICATE ORM INSERT BLOCK
            # Database persistence is now handled ONLY by unified_sender._record_exit_to_database()
            # which is called inside signal_bus.send_take_profit() above (line 1994)
            # The duplicate insert was causing:
            # 1. Context errors ("Working outside of application context")
            # 2. Session state conflicts with Neon serverless
            # 3. ~45% of tokens failing to persist to token_performance table
            # unified_sender also handles _update_token_performance() after successful exit write
            
        except Exception as e:
            logger.error(f"❌ Failed to send take-profit signal: {e}")
    
    async def _send_sell_signal(self, state: TrackingState, reason: str, monitoring_hours: Optional[float] = None, pattern_analysis: Optional[Dict[str, Any]] = None, percent_to_exit: float = 100.0, decision_evidence=None, exit_score_result: Optional[Dict[str, Any]] = None):
        """Send sell signal via Telegram through unified sender - ALWAYS SENDS
        
        Args:
            state: Token tracking state
            reason: Exit reasoning
            monitoring_hours: Optional tracking duration
            pattern_analysis: Chart pattern analysis data for AI learning
            percent_to_exit: Percentage of position being exited (ALWAYS forced to 100.0 for SELL signals)
        """
        # 🔥 CRITICAL GUARD: SELL signals are ALWAYS 100% exits, never partial
        # This prevents database corruption and user confusion
        if percent_to_exit != 100.0:
            logger.warning(f"⚠️ [SELL GUARD] Caller passed percent_to_exit={percent_to_exit}% for SELL signal - FORCING to 100%")
            logger.warning(f"⚠️ [SELL GUARD] Token: {state.name}, Reason: {reason}")
            percent_to_exit = 100.0  # Hard override
        
        logger.info(f"🚨 [TRACE] _send_sell_signal CALLED for {state.name} at {state.current_roi_pct:.1f}%, reason: {reason}, percent_to_exit={percent_to_exit}%")
        print(f"🚨 [TRACE] _send_sell_signal CALLED for {state.name} at {state.current_roi_pct:.1f}%, reason: {reason}, percent_to_exit={percent_to_exit}%")
        try:
            # 🔒 DATABASE DUPLICATE PREVENTION (Restart-proof)
            # 🔥 FIX Dec 8, 2025: Check if exit already recorded by looking at monitoring_active=false
            # We no longer create SELL rows, so we check the entry signal's monitoring_active flag
            from models import app, db, SignalHistory
            
            exit_already_sent = False
            try:
                with app.app_context():
                    entry_signal = SignalHistory.query.filter_by(
                        token_address=state.address,
                        monitoring_session_id=state.monitoring_session_id
                    ).filter(SignalHistory.signal_type != 'SELL').first()
                    
                    if entry_signal and not entry_signal.monitoring_active:
                        exit_already_sent = True
                        logger.warning(f"🚫 DATABASE BLOCK: Exit already recorded for {state.name} (monitoring_active=false)")
            except Exception as e:
                logger.error(f"❌ Error checking exit status: {e}")
                exit_already_sent = True  # Fail closed
            
            if exit_already_sent:
                logger.warning(f"🚫 DATABASE BLOCK: SELL already sent for {state.name}")
                return
            
            # 🔐 CRITICAL FIX: Write to database FIRST (before Telegram send)
            # This prevents duplicate signals if Telegram succeeds but DB write fails
            session_start_dt = datetime.fromtimestamp(state.monitoring_session_start_time) if state.monitoring_session_start_time else None
            
            # 🔥 FIX Dec 8, 2025: Don't INSERT new SELL row - UPDATE existing entry row instead
            # Exit signals are already saved to exit_signals table by unified_sender
            # Previously this was creating duplicate rows (entry + sell = 2 rows)
            # Now we just update the existing entry row to mark monitoring_active=false
            logger.info(f"💾 [DATABASE] Updating existing signal_history entry for SELL")
            logger.info(f"💾 [DATABASE] Token: {state.name} ({state.address[:12]}...)")
            logger.info(f"💾 [DATABASE] ROI: {state.current_roi_pct:.1f}%, Price: ${state.current_price:.8f}, MC: ${state.current_market_cap:,.0f}")
            logger.info(f"💾 [DATABASE] Session ID: {state.monitoring_session_id}")
            
            try:
                # UPDATE existing entry row to mark exit - don't create new row!
                from models import app, db, SignalHistory
                from sqlalchemy import text
                
                with app.app_context():
                    # Find and update the existing entry signal for this session
                    result = db.session.execute(
                        text("""
                            UPDATE signal_history 
                            SET monitoring_active = false,
                                final_roi = :roi,
                                pnl_percentage = :roi
                            WHERE token_address = :address 
                            AND monitoring_session_id = :session_id
                            AND signal_type != 'SELL'
                        """),
                        {
                            'address': state.address,
                            'session_id': state.monitoring_session_id,
                            'roi': state.current_roi_pct
                        }
                    )
                    db.session.commit()
                    
                    if result.rowcount > 0:
                        logger.info(f"✅ [DATABASE] Updated existing entry signal with final ROI: {state.current_roi_pct:.1f}%")
                    else:
                        logger.warning(f"⚠️ [DATABASE] No entry signal found to update for session {state.monitoring_session_id}")
                
                logger.info(f"✅ [DATABASE] Entry signal updated for exit (no duplicate row created)")
                
            except Exception as db_write_error:
                logger.error(f"❌ [DATABASE] CRITICAL ERROR writing SELL to signal_history: {db_write_error}")
                logger.error(f"❌ [DATABASE] Error type: {type(db_write_error).__name__}")
                logger.error(f"❌ [DATABASE] Full traceback:", exc_info=True)
                
                # Log to production logger
                prod_log.database_write(
                    operation='save_sell_signal_history',
                    token_address=state.address,
                    success=False,
                    error=db_write_error,
                    details={
                        'token_name': state.name,
                        'signal_type': 'SELL',
                        'roi_pct': state.current_roi_pct,
                        'monitoring_session_id': state.monitoring_session_id
                    }
                )
                raise  # Re-raise to prevent Telegram send if DB write failed
            
            # NO SAFETY FILTER FOR ACTIVE POSITIONS
            # Once monitoring starts, decisions are ONLY: Hold/Sell/TP based on AI + chart analysis
            from unified_sender import signal_bus
            logger.info(f"🚨 [TRACE] About to call signal_bus.send_full_exit for {state.name}")
            
            # Convert state to token_data format
            # 🔥 FIX Nov 29, 2025: Include ALL required fields for database persistence
            # Missing fields caused SELL signals to fail database write (recorded only to Telegram)
            actual_ai_confidence = getattr(state, 'ai_confidence', 0)
            # 🔥 FIX Dec 4, 2025: Log ai_confidence to verify it's being captured
            logger.info(f"📊 [AI_CONFIDENCE DEBUG] {state.name} SELL signal: ai_confidence from state = {actual_ai_confidence}")
            
            token_data = {
                'address': state.address,
                'name': state.name,
                'symbol': state.symbol,
                'market_cap': state.current_market_cap,
                'liquidity': getattr(state, 'current_liquidity', 0),
                # 🔥 CRITICAL: These fields are required for exit_signals database write
                'price': state.current_price,
                'entry_price': state.entry_price,
                'entry_market_cap': state.entry_market_cap,
                'max_roi': state.max_roi_pct,
                'entry_signal_type': getattr(state, 'entry_signal_type', 'BUY'),
                'conviction_score': getattr(state, 'conviction_score', 0),
                'ai_confidence': actual_ai_confidence,  # 🔥 Use actual value (no default override)
                'social_score': getattr(state, 'social_score', 50),
                'signal_category': getattr(state, 'signal_category', 'UNKNOWN'),
                # 🆕 Dec 26, 2025: Diagonal trendline data for AI learning
                'diagonal_pressure': getattr(state, 'diagonal_pressure', 0),
                'diagonal_breakout': getattr(state, 'diagonal_breakout', False),
                'diagonal_breakout_type': getattr(state, 'diagonal_breakout_type', None),
                'descending_resistance': getattr(state, 'descending_resistance', None),
                'ascending_support': getattr(state, 'ascending_support', None),
                'trendlines_available': getattr(state, 'trendlines_available', False),
                'bucket_status': getattr(state, 'bucket_status', None),
            }
            
            # Calculate monitoring hours if not provided
            if monitoring_hours is None:
                monitoring_hours = (time.time() - state.entry_time) / 3600
            
            # Send full exit signal with monitoring info
            roi_percent = state.current_roi_pct
            # 🎓 Dec 17, 2025: Capture both telegram success AND exit_signal_id for passive learning
            exit_result = await signal_bus.send_full_exit(token_data, roi_percent, reason, monitoring_hours, from_active_monitoring=True, pattern_analysis=pattern_analysis, exit_score_result=exit_score_result)
            
            # Handle both tuple return (new) and bool return (legacy compatibility)
            if isinstance(exit_result, tuple):
                telegram_success, exit_signal_id = exit_result
                if exit_signal_id:
                    state.last_exit_signal_id = exit_signal_id
                    logger.info(f"🎓 Stored exit_signal_id={exit_signal_id} from send_full_exit for passive learning")
            else:
                telegram_success = exit_result
            
            # Log to production logger
            prod_log.telegram_signal(
                signal_type='SELL',
                token_address=state.address,
                token_name=state.name,
                success=telegram_success if isinstance(telegram_success, bool) else True
            )
            prod_log.info(
                'exit_signal_generated',
                f"SELL signal generated: {state.name} at {roi_percent:.1f}% ROI",
                token_address=state.address,
                token_name=state.name,
                token_symbol=state.symbol,
                details={
                    'signal_type': 'SELL',
                    'roi_pct': roi_percent,
                    'max_roi_pct': state.max_roi_pct,
                    'entry_price': state.entry_price,
                    'current_price': state.current_price,
                    'ai_reasoning': reason[:200],
                    'monitoring_hours': monitoring_hours,
                    'pattern_analysis': bool(pattern_analysis)
                }
            )
            
            # Update in-memory state
            state.signals_sent.append("SELL")
            state.last_signal_time = time.time()
            logger.info(f"✅ SAFE SIGNAL: SELL signal sent for {state.name} (from active monitoring)")
            
            # 🛑 IMMEDIATE MONITORING STOP - NO WAITING FOR NEXT LOOP
            state.should_stop_monitoring = True
            state.status = MonitoringStatus.STOPPED
            state.stop_reason = StopReason.SELL_SIGNAL
            
            # Cancel monitoring task BEFORE removing from monitors
            # NOTE: monitoring_task is in TokenMonitoringContext, not TokenMonitoringManager
            if state.address in self.monitors:
                context = self.monitors.get(state.address)
                if context and hasattr(context, 'monitoring_task') and context.monitoring_task and not context.monitoring_task.done():
                    context.monitoring_task.cancel()
                    logger.info(f"⏹️ Cancelled monitoring task for {state.name}")
            
            # Remove from active monitors IMMEDIATELY (after cancelling task)
            if state.address in self.monitors:
                del self.monitors[state.address]
                logger.info(f"🗑️ Removed {state.name} from active monitors")
            
            # Save state to disk
            # CRITICAL FIX: self.manager doesn't exist - use self.state_manager directly
            self.state_manager.save_state(state)
            logger.info(f"🛑 MONITORING TERMINATED IMMEDIATELY: {state.name}")
            
            # 📊 LOG TO HOURLY STATS
            try:
                from berlin_hourly_scheduler import berlin_scheduler
                berlin_scheduler.log_sell_signal()
                berlin_scheduler.log_token_roi(state.name, roi_percent)
            except Exception as stats_error:
                logger.error(f"❌ Failed to log SELL signal to stats: {stats_error}")
            
            # 🔥 FIX Nov 29, 2025: REMOVED DUPLICATE DATABASE WRITE
            # The exit_signals database write is now handled EXCLUSIVELY by send_full_exit → _record_exit_to_database
            # Having a second write here was causing SQLAlchemy scoped session collision + implicit rollback
            # that was DELETING the committed SELL records from the first write
            # See: unified_sender.py lines 1844-1851 for the correct write path
            logger.info(f"💾 [DATABASE] SELL exit_signals write handled by send_full_exit (no duplicate write)")
            
            # 🧠 RELOAD AI LEARNING DATA - CRITICAL FOR CONTINUOUS IMPROVEMENT
            logger.info(f"🔄 Reloading AI learning data after {state.name} exit...")
            try:
                # Reload exit strategy AI (already imported at top)
                if exit_strategy_ai:
                    exit_strategy_ai.reload_learning_data()
                    logger.info("✅ Exit Strategy AI learning data reloaded")
                
                # Reload buy signal AI (already imported at top)
                if buy_signal_ai:
                    buy_signal_ai.reload_learning_data()
                    logger.info("✅ Buy Signal AI learning data reloaded")
                
                logger.info(f"🎓 AI systems updated - next signal will use {state.name} outcome data")
            except Exception as reload_error:
                logger.error(f"❌ Failed to reload AI learning data: {reload_error}")
            
        except Exception as e:
            logger.error(f"❌ Failed to send sell signal: {e}")
    
    async def _validate_token_safety_for_signaling(self, address: str, name: str, entry_liquidity: float = 0) -> bool:
        """
        🛡️ CONTEXT-AWARE SAFETY VALIDATION: Re-validate token with tolerance for existing positions
        
        Uses entry-time context to avoid blocking legitimate positions due to normal market movement.
        Returns True if token is safe to signal, False if it should be blocked.
        """
        try:
            logger.info(f"🔍 SAFETY CHECK: Validating {name} against current safety filters...")
            
            # 🔥 FIX: Guard import - alpha_security_integration module may not exist
            try:
                from alpha_security_integration import AlphaSecurityIntegration
            except ImportError:
                logger.warning("⚠️ alpha_security_integration not found - skipping advanced security checks")
                return True  # Allow existing positions if security module unavailable
            
            # Get current token data for validation
            try:
                from dexscreener_data_verifier import verify_token_data
                # Basic token data structure for safety checks
                basic_token_data = {
                    'address': address,
                    'name': name
                }
                
                # Get fresh data from DexScreener for current validation
                current_data, was_corrected = await verify_token_data(basic_token_data)
                
                if not current_data or not current_data.get('market_cap'):
                    logger.warning(f"⚠️ SAFETY CHECK: Could not get current data for {name} - allowing existing position")
                    return True  # Don't block existing positions due to data issues
                
                # Check security verification (CRITICAL - always enforce)
                security_verifier = AlphaSecurityIntegration()
                is_safe, security_details = await security_verifier.verify_token_security(address, "solana")
                
                if not is_safe:
                    risk_score = security_details.get("risk_score", 10)
                    risk_factors = security_details.get("risk_factors", [])
                    logger.warning(f"🚫 SAFETY BLOCK: {name} fails security check - Risk: {risk_score}, Factors: {risk_factors[:3]}")
                    return False
                
                # Get current market conditions
                market_cap = current_data.get('market_cap', 0)
                volume_24h = current_data.get('volume_24h', 0)
                liquidity = current_data.get('liquidity', 0)
                
                # Check for death spiral conditions (extreme manipulation)
                vol_mc_ratio = volume_24h / market_cap if market_cap > 0 else 0
                
                if vol_mc_ratio > 200:  # Only block EXTREME manipulation (was 100)
                    logger.warning(f"🚫 SAFETY BLOCK: {name} has extreme volume manipulation - {vol_mc_ratio:.1f}x ratio")
                    return False
                
                # Context-aware liquidity check: compare to entry if available
                if entry_liquidity > 0:
                    # Allow 80% drop from entry liquidity before blocking
                    min_acceptable_liquidity = entry_liquidity * 0.2
                    if liquidity < min_acceptable_liquidity:
                        logger.warning(f"🚫 SAFETY BLOCK: {name} liquidity dropped >80% from entry (${entry_liquidity:,.0f} → ${liquidity:,.0f})")
                        return False
                else:
                    # No entry context - use absolute minimum (lowered threshold)
                    if liquidity < 3000:  # Reduced from $10K to $3K for existing positions
                        logger.warning(f"🚫 SAFETY BLOCK: {name} has critically low liquidity - ${liquidity:,.0f}")
                        return False
                
                logger.info(f"✅ SAFETY PASSED: {name} is safe to send signals (Vol/MC: {vol_mc_ratio:.1f}x, Liq: ${liquidity:,.0f})")
                return True
                
            except Exception as data_error:
                logger.error(f"❌ SAFETY CHECK: Failed to get current data for {name}: {data_error}")
                # Don't block existing positions due to data errors
                return True
                
        except Exception as e:
            logger.error(f"❌ SAFETY VALIDATION ERROR for {name}: {e}")
            # Don't block existing positions due to validation errors
            return True
    
    async def stop_monitoring_token(self, address: str, reason: StopReason, notify: bool = True):
        """Stop monitoring a specific token immediately"""
        try:
            if address in self.monitors:
                monitor = self.monitors[address]
                await monitor.stop_monitoring(reason, notify)
                del self.monitors[address]
                logger.info(f"⏹️ Stopped monitoring {monitor.state.symbol} due to: {reason.value}")
            else:
                logger.warning(f"⚠️ Attempted to stop monitoring unknown token: {address}")
        except Exception as e:
            logger.error(f"❌ Failed to stop monitoring {address}: {e}")
    
    async def _send_stop_notification(self, state: TrackingState):
        """DEPRECATED: Stop notifications now included in profit/sell signals"""
        # Status updates disabled per user request - monitoring status included in actual signals
        pass
    
    async def _periodic_cleanup(self):
        """Periodic cleanup of old states and stopped monitors"""
        while True:
            try:
                # Cleanup old stopped states every hour
                await asyncio.sleep(3600)
                self.state_manager.cleanup_old_states(max_age_days=7)
                
                # Remove completed monitors
                completed = [addr for addr, monitor in self.monitors.items() 
                           if monitor.state.status == MonitoringStatus.STOPPED]
                
                for addr in completed:
                    del self.monitors[addr]
                
                if completed:
                    logger.info(f"🧹 Cleaned up {len(completed)} completed monitors")
                    
            except Exception as e:
                logger.error(f"❌ Cleanup error: {e}")

# Global instance
token_monitor_manager = TokenMonitoringManager()