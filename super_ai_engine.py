#!/usr/bin/env python3
"""
🔒 LOCKED SYSTEM - DO NOT MODIFY 🔒
=====================================
This buy signal system is WORKING and LOCKED.
DO NOT make changes without explicit user approval.

UNIFIED SUPER AI ENGINE - Memecoin Analysis System
===================================================

This unified AI system replaces the fragmented conviction scoring + multiple AI analyzers
with ONE intelligent engine that:

1. Combines pattern matching, confidence analysis, and sentiment into unified reasoning
2. Implements SINGLE SIGNAL TYPE:
   - BUY signals (≥40% confidence): AI explains WHY it's bullish
   - REJECT: Below 40% confidence - blocked from signaling
3. All signals use LayeredExitSystem with -15% failsafe protection
4. Smart scoring without over-penalization

IMPROVEMENTS:
- Context-aware name analysis (not blanket penalties)
- Time-aware age penalties (tied to social proof)
- Reduced penalty stacking (max -40% total)
- Smart fallback when no historical patterns found
- Feature-based clustering for pattern matching
"""

import json
import logging
import numpy as np
from datetime import datetime
from typing import Dict, Any, List, Tuple, Optional
from pathlib import Path
from candlestick_pattern_detector import candlestick_detector
from sqlalchemy.orm import Session

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("super_ai")

try:
    from logging_utils import log_super_ai_decision, log_rejection_to_db
    LOGGING_UTILS_AVAILABLE = True
except ImportError:
    LOGGING_UTILS_AVAILABLE = False
    log_rejection_to_db = None

# 🆕 Onboarding mode integration (Dec 3, 2025) - User approved
# Allows dynamic threshold adjustment during data collection phase
try:
    from onboarding_tracker import get_active_thresholds, is_onboarding_mode_active, get_onboarding_status
    ONBOARDING_AVAILABLE = True
except ImportError:
    ONBOARDING_AVAILABLE = False
    logger.warning("⚠️ Onboarding tracker not available - using default thresholds")

class SuperAIEngine:
    """Unified AI engine for memecoin analysis with dual signal generation"""
    
    def __init__(self, db_session=None):
        # 🔥 GOLDEN RULE (Dec 25, 2025): db_session MUST be provided for production use
        # Without db_session, AI cannot access historical ROI data and is blind
        if db_session is None:
            logger.critical("⚠️ GOLDEN RULE WARNING: SuperAIEngine created without db_session!")
            logger.critical("⚠️ AI will NOT have access to production ROI data - predictions will be unreliable!")
        
        self.historical_data = []
        self.learning_data_dir = Path("ai_learning")
        self.learning_data_dir.mkdir(exist_ok=True)
        self.db_session = db_session
        
        # Load all historical data from PRODUCTION DATABASE (GOLDEN RULE)
        self._load_all_historical_data()
        
        logger.info("🚀 Super AI Engine initialized - UNIFIED INTELLIGENCE ACTIVE")
        logger.info(f"📚 Loaded {len(self.historical_data)} historical patterns for analysis")
    
    def _load_all_historical_data(self):
        """
        Load all available historical data from database for similarity matching.
        
        🔥 FIX Dec 10, 2025: JOIN with entry_chart_patterns to get all 25 sub-factors.
        Previous bug: Loaded from token_performance/signal_history which lack technical indicators,
        causing similarity_scorer to get NULL values → 0 matches for all signals.
        
        Data sources (in priority order):
        1. entry_chart_patterns (has 25 sub-factors for AI learning)
        2. token_performance (has ROI outcomes)  
        3. signal_history (fallback for entry metrics if above tables are sparse)
        """
        all_signals = []
        db_records_loaded = 0
        entry_patterns_count = 0
        
        try:
            if self.db_session:
                # 🔥 FIX Dec 10, 2025: Clear any poisoned transaction state BEFORE querying
                # PostgreSQL transactions become "poisoned" after any error - all subsequent
                # queries fail with "current transaction is aborted" until rollback()
                try:
                    self.db_session.rollback()
                except Exception:
                    pass  # Ignore if no transaction to rollback
                # 🆕 PRIMARY SOURCE: Load from entry_chart_patterns (has ALL 25 sub-factors)
                # This table stores the rich entry metrics needed for similarity matching
                try:
                    from models import EntryChartPatterns, TokenPerformance, SignalHistory
                    from sqlalchemy import or_
                    
                    # Build a lookup of token_address → ROI from token_performance
                    roi_lookup = {}
                    try:
                        completed_trades = self.db_session.query(TokenPerformance).filter(
                            or_(
                                TokenPerformance.total_roi_pct.isnot(None),
                                TokenPerformance.exit1_roi_pct.isnot(None),
                                TokenPerformance.outcome_category.isnot(None)
                            )
                        ).all()
                        
                        for trade in completed_trades:
                            final_roi = 0
                            for roi_field in [trade.total_roi_pct, trade.exit3_roi_pct, trade.exit2_roi_pct, trade.exit1_roi_pct]:
                                if roi_field is not None:
                                    final_roi = roi_field
                                    break
                            roi_lookup[trade.token_address] = {
                                'final_roi': final_roi,
                                'max_roi': trade.max_roi_pct or 0,
                                'outcome_category': trade.outcome_category,
                                'hours_held': trade.total_time_held_hours or 0
                            }
                        logger.info(f"📊 [ROI LOOKUP] Built lookup with {len(roi_lookup)} completed trades")
                    except Exception as e:
                        logger.warning(f"⚠️ Could not build ROI lookup: {e}")
                        try:
                            self.db_session.rollback()  # 🔥 Clear poisoned transaction
                        except Exception:
                            pass
                    
                    # Also build ROI lookup from signal_history (has final_roi for recent exits)
                    try:
                        signal_records = self.db_session.query(SignalHistory).filter(
                            SignalHistory.final_roi.isnot(None)
                        ).all()
                        for record in signal_records:
                            if record.token_address not in roi_lookup:
                                roi_lookup[record.token_address] = {
                                    'final_roi': record.final_roi or 0,
                                    'max_roi': record.max_multiplier or 0,
                                    'outcome_category': 'SIGNAL_HISTORY',
                                    'hours_held': 0
                                }
                        logger.info(f"📊 [ROI LOOKUP] Added signal_history ROIs (total: {len(roi_lookup)})")
                    except Exception as e:
                        logger.warning(f"⚠️ Could not add signal_history to ROI lookup: {e}")
                        try:
                            self.db_session.rollback()  # 🔥 Clear poisoned transaction
                        except Exception:
                            pass
                    
                    # Load from entry_chart_patterns with full 25 sub-factors
                    entry_patterns = self.db_session.query(EntryChartPatterns).order_by(
                        EntryChartPatterns.created_at.desc()
                    ).limit(500).all()
                    
                    seen_addresses = set()
                    for pattern in entry_patterns:
                        if pattern.token_address in seen_addresses:
                            continue
                        seen_addresses.add(pattern.token_address)
                        
                        # Get ROI data from lookup
                        roi_data = roi_lookup.get(pattern.token_address, {})
                        final_roi = roi_data.get('final_roi', 0)
                        
                        signal = {
                            'token_name': pattern.token_name or '',
                            'token_symbol': pattern.token_symbol or '',
                            'token_address': pattern.token_address,
                            'market_cap': 0,  # Will be enriched if available
                            'liquidity': 0,
                            'social_score': pattern.social_score or 50,
                            'age_hours': 12.0,
                            'tweet_count': pattern.tweet_count or 0,
                            'unique_users': pattern.unique_users or 0,
                            'volume_24h': 0,
                            'conviction_score': pattern.conviction_score or 0,
                            'final_roi': final_roi,
                            'max_roi': roi_data.get('max_roi', 0),
                            'was_profitable': final_roi > 0,
                            'hours_held': roi_data.get('hours_held', 0),
                            'outcome_category': roi_data.get('outcome_category', 'PENDING'),
                            'data_source': 'entry_chart_patterns',
                            'candlestick_pattern': pattern.candlestick_pattern,
                            'chart_formation': pattern.chart_formation,
                            'trend_direction': pattern.trend_direction,
                            'trend_strength': pattern.trend_strength,
                            'trend_score': pattern.trend_score,
                            'rsi': pattern.rsi,
                            'rsi_signal': pattern.rsi_signal,
                            'entry_position': pattern.entry_position,
                            'distance_from_support_pct': pattern.distance_from_support_pct,
                            'distance_from_resistance_pct': pattern.distance_from_resistance_pct,
                            'fibonacci_retracement': pattern.fibonacci_retracement,
                            'lifecycle_stage': pattern.lifecycle_stage,
                            'peak_distance_pct': pattern.peak_distance_pct,
                            'h1_change': pattern.h1_change,
                            'whale_activity_tier': pattern.whale_activity_tier,
                            'whale_buy_ratio': pattern.whale_buy_ratio,
                            'dex_pair_count': pattern.dex_pair_count,
                            'price_velocity_h1': pattern.price_velocity_h1,
                            'price_velocity_h6': pattern.price_velocity_h6,
                            'primary_pattern': pattern.primary_pattern,
                            'primary_signal': pattern.primary_signal,
                            'ai_confidence': pattern.ai_confidence,
                            'entry_confidence': pattern.entry_confidence,
                            # 🔥 FIX Dec 14, 2025: Add granular sub-factors for AI learning
                            # These enable natural learning: at_ath entries → poor ROI → lower matches
                            'lifecycle_sub': pattern.lifecycle_sub,  # at_ath, near_ath, mid_decline, etc.
                            'trend_sub': pattern.trend_sub,  # explosive, strong, consolidating, etc.
                        }
                        all_signals.append(signal)
                        entry_patterns_count += 1
                    
                    if entry_patterns_count > 0:
                        logger.info(f"✅ [DATABASE] Loaded {entry_patterns_count} patterns from entry_chart_patterns (full 25 sub-factors)")
                    
                except Exception as e:
                    logger.warning(f"⚠️ Could not load from entry_chart_patterns: {e}")
                    try:
                        self.db_session.rollback()  # 🔥 Clear poisoned transaction
                    except Exception:
                        pass
                
                # SECONDARY SOURCE: token_performance (for market data + ROI)
                # Enrich existing signals or add new ones
                try:
                    from models import TokenPerformance
                    from sqlalchemy import or_
                    
                    completed_trades = self.db_session.query(TokenPerformance).filter(
                        or_(
                            TokenPerformance.total_roi_pct.isnot(None),
                            TokenPerformance.exit1_roi_pct.isnot(None),
                            TokenPerformance.outcome_category.isnot(None)
                        )
                    ).all()
                    
                    existing_addresses = {s.get('token_address') for s in all_signals}
                    
                    for trade in completed_trades:
                        age_hours = trade.entry_age_hours if trade.entry_age_hours else 12.0
                        
                        final_roi = 0
                        for roi_field in [trade.total_roi_pct, trade.exit3_roi_pct, trade.exit2_roi_pct, trade.exit1_roi_pct]:
                            if roi_field is not None:
                                final_roi = roi_field
                                break
                        
                        if trade.token_address in existing_addresses:
                            # Enrich existing signal with market data
                            for sig in all_signals:
                                if sig.get('token_address') == trade.token_address:
                                    sig['market_cap'] = trade.entry_market_cap or sig.get('market_cap', 0)
                                    sig['liquidity'] = trade.entry_liquidity or sig.get('liquidity', 0)
                                    sig['volume_24h'] = trade.entry_volume_24h or sig.get('volume_24h', 0)
                                    sig['final_roi'] = final_roi
                                    sig['max_roi'] = trade.max_roi_pct or 0
                                    sig['was_profitable'] = final_roi > 0
                                    sig['hours_held'] = trade.total_time_held_hours or 0
                                    sig['outcome_category'] = trade.outcome_category
                                    break
                        else:
                            # Add new signal with defaults for technical fields
                            signal = {
                                'token_name': trade.token_name,
                                'token_symbol': trade.token_symbol,
                                'token_address': trade.token_address,
                                'market_cap': trade.entry_market_cap or 0,
                                'liquidity': trade.entry_liquidity or 0,
                                'social_score': trade.entry_social_score or 50,
                                'age_hours': age_hours,
                                'tweet_count': trade.entry_tweet_count or 0,
                                'unique_users': trade.entry_unique_users or 0,
                                'volume_24h': trade.entry_volume_24h or 0,
                                'conviction_score': trade.conviction_score or 0,
                                'final_roi': final_roi,
                                'max_roi': trade.max_roi_pct or 0,
                                'was_profitable': final_roi > 0,
                                'hours_held': trade.total_time_held_hours or 0,
                                'outcome_category': trade.outcome_category,
                                'data_source': 'token_performance',
                                'candlestick_pattern': None,
                                'chart_formation': None,
                                'trend_direction': 'neutral',
                                'rsi': 50,
                                'entry_position': 'mid_range',
                                'lifecycle_stage': 'unknown',
                                'whale_activity_tier': 'neutral',
                                'dex_pair_count': 1,
                                'price_velocity_h1': 0,
                                'price_velocity_h6': 0,
                            }
                            all_signals.append(signal)
                            existing_addresses.add(trade.token_address)
                            db_records_loaded += 1
                    
                    if db_records_loaded > 0:
                        logger.info(f"✅ [DATABASE] Added {db_records_loaded} trades from token_performance (market data + ROI)")
                    
                except Exception as e:
                    logger.warning(f"⚠️ Could not load from token_performance: {e}")
                    try:
                        self.db_session.rollback()  # 🔥 Clear poisoned transaction
                    except Exception:
                        pass
                
                # TERTIARY SOURCE: signal_history (fallback when both above are sparse)
                if len(all_signals) < 10:
                    try:
                        from models import SignalHistory
                        signal_records = self.db_session.query(SignalHistory).filter(
                            SignalHistory.signal_type == 'BUY'
                        ).order_by(SignalHistory.created_at.desc()).limit(200).all()
                        
                        signal_history_loaded = 0
                        existing_addresses = {s.get('token_address') for s in all_signals}
                        
                        for record in signal_records:
                            if record.token_address in existing_addresses:
                                continue
                            
                            signal = {
                                'token_name': record.token_name,
                                'token_symbol': record.token_symbol,
                                'token_address': record.token_address,
                                'market_cap': record.market_cap_at_signal or 0,
                                'liquidity': 0,
                                'social_score': record.social_score or 50,
                                'age_hours': 12.0,
                                'tweet_count': record.tweet_count or 0,
                                'unique_users': record.unique_users or 0,
                                'volume_24h': 0,
                                'conviction_score': record.conviction_score or 0,
                                'final_roi': record.final_roi or 0,
                                'max_roi': record.max_multiplier or 0,
                                'was_profitable': (record.final_roi or 0) > 0,
                                'hours_held': 0,
                                'outcome_category': 'LEARNING_DATA',
                                'data_source': 'signal_history',
                                'candlestick_pattern': None,
                                'chart_formation': None,
                                'trend_direction': 'neutral',
                                'rsi': 50,
                                'entry_position': 'mid_range',
                                'lifecycle_stage': 'unknown',
                                'whale_activity_tier': 'neutral',
                                'dex_pair_count': 1,
                                'price_velocity_h1': 0,
                                'price_velocity_h6': 0,
                            }
                            all_signals.append(signal)
                            existing_addresses.add(record.token_address)
                            signal_history_loaded += 1
                        
                        if signal_history_loaded > 0:
                            logger.info(f"✅ [DATABASE] Added {signal_history_loaded} from signal_history (total: {len(all_signals)})")
                    except Exception as e:
                        logger.warning(f"⚠️ Could not load from signal_history: {e}")
                        try:
                            self.db_session.rollback()  # 🔥 Clear poisoned transaction
                        except Exception:
                            pass
                
                # 🆕 PASSIVE LEARNING INTEGRATION (Dec 15, 2025)
                # Load post-exit performance data to learn from "sold too early" mistakes
                # This enables the AI to see: "I sold at +100% but token went to +250%"
                try:
                    from models import PassiveLearningState
                    
                    # Build lookup of token_address → passive learning outcomes
                    passive_learning_lookup = {}
                    passive_records = self.db_session.query(PassiveLearningState).filter(
                        PassiveLearningState.max_roi_after_exit.isnot(None)
                    ).all()
                    
                    sold_too_early_count = 0
                    sold_correctly_count = 0
                    
                    for record in passive_records:
                        exit_roi = record.exit_roi_pct or 0
                        max_roi_after = record.max_roi_after_exit or 0
                        missed_upside = max_roi_after - exit_roi if max_roi_after > exit_roi else 0
                        
                        # Classify exit quality based on missed upside
                        # If we could have made 50%+ more by holding, we sold too early
                        if missed_upside >= 50:
                            exit_quality = 'sold_too_early'
                            sold_too_early_count += 1
                        elif missed_upside >= 20:
                            exit_quality = 'sold_slightly_early'
                        elif max_roi_after < exit_roi * 0.5:
                            exit_quality = 'sold_perfectly'  # Token dumped after we sold
                            sold_correctly_count += 1
                        else:
                            exit_quality = 'sold_ok'
                        
                        passive_learning_lookup[record.address] = {
                            'exit_roi': exit_roi,
                            'max_roi_after_exit': max_roi_after,
                            'missed_upside_pct': missed_upside,
                            'exit_quality': exit_quality,
                            'learning_outcome': record.learning_outcome,
                            'peak_mc_after_exit': record.peak_mc_after_exit or 0,
                        }
                    
                    # Enrich existing signals with passive learning data
                    enriched_count = 0
                    for sig in all_signals:
                        token_addr = sig.get('token_address')
                        if token_addr and token_addr in passive_learning_lookup:
                            passive_data = passive_learning_lookup[token_addr]
                            sig['max_roi_after_exit'] = passive_data['max_roi_after_exit']
                            sig['missed_upside_pct'] = passive_data['missed_upside_pct']
                            sig['exit_quality'] = passive_data['exit_quality']
                            sig['passive_learning_outcome'] = passive_data['learning_outcome']
                            sig['peak_mc_after_exit'] = passive_data['peak_mc_after_exit']
                            enriched_count += 1
                    
                    if len(passive_records) > 0:
                        logger.info(f"🔬 [PASSIVE LEARNING] Loaded {len(passive_records)} post-exit records")
                        logger.info(f"   📈 Enriched {enriched_count}/{len(all_signals)} signals with exit quality data")
                        logger.info(f"   ⚠️ {sold_too_early_count} times sold too early (missed 50%+ upside)")
                        logger.info(f"   ✅ {sold_correctly_count} times sold correctly (token dumped after)")
                    
                except Exception as e:
                    logger.warning(f"⚠️ Could not load passive learning data: {e}")
                    try:
                        self.db_session.rollback()
                    except Exception:
                        pass
            
            self.historical_data = all_signals
            
            # Summary logging
            if len(all_signals) == 0:
                logger.info("🚀 [ONBOARDING MODE] Database is empty - AI will approve tokens based on analysis without historical pattern matching")
                logger.info("📊 First ~50 tokens will build the learning baseline for future pattern matching")
            elif len(all_signals) < 5:
                logger.info(f"🚀 [ONBOARDING MODE] Building baseline data ({len(all_signals)}/5 completed trades)")
                logger.info("📊 AI will approve tokens to collect outcome data for pattern learning")
            else:
                patterns_with_tech = sum(1 for s in all_signals if s.get('candlestick_pattern') or s.get('trend_direction'))
                # 🔥 FIX Dec 11, 2025: Add diagnostic to confirm ROI data is loaded correctly
                profitable_count = sum(1 for s in all_signals if s.get('was_profitable', False) or (s.get('final_roi', 0) or 0) > 0)
                with_roi_data = sum(1 for s in all_signals if s.get('final_roi') is not None and s.get('final_roi') != 0)
                logger.info(f"📊 TOTAL: {len(all_signals)} historical patterns loaded - SIMILARITY MATCHING ACTIVE")
                logger.info(f"   📈 {patterns_with_tech}/{len(all_signals)} have technical indicators for matching")
                logger.info(f"   💰 {profitable_count}/{len(all_signals)} are profitable (was_profitable=True or final_roi>0)")
                logger.info(f"   📉 {with_roi_data}/{len(all_signals)} have ROI data for win rate calculation")
            
        except Exception as e:
            logger.error(f"❌ Error loading historical data: {e}", exc_info=True)
            self.historical_data = []
    
    def analyze_token(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Main analysis function - returns comprehensive AI analysis with signal type
        
        Returns:
        - signal_type: "BUY" or "REJECT" (no more LEARNING signals as of Jan 8, 2026)
        - confidence: 0-100%
        - ai_reasoning: Detailed explanation
        - category: High confidence category for BUY signals
        """
        try:
            token_name_display = token_data.get('name', 'Unknown')
            logger.info(f"🧠 [SUPER AI START] Analyzing: {token_name_display}")
            
            # 🔥 FIX Dec 9, 2025: Initialize all AI learning variables early so they're available in crash handler
            # Any values computed before a crash will be preserved in the error response
            chart_patterns = None
            pattern_result = {'matched_count': 0, 'win_rate': 0, 'avg_category_matches': 0, 'avg_breakdown': {}}
            conviction_score = 0
            conviction_details = {}
            final_confidence = 50.0
            
            # Extract features
            market_cap = token_data.get('market_cap', 0)
            liquidity = token_data.get('liquidity', 0)
            social_score = token_data.get('social_score', 50)
            social_available = token_data.get('social_available', True)  # Assume available for legacy data
            social_boost = token_data.get('social_boost', 0)  # Pre-calculated boost from social assessment
            age_hours = token_data.get('age_hours', 24)
            token_name = token_data.get('name', '').lower()
            volume_24h = token_data.get('volume_24h', 0)
            tweet_count = token_data.get('tweet_count', 0)
            unique_users = token_data.get('unique_users', 0)
            
            # 🔥 CRITICAL LOGGING: Input features for pattern matching verification
            logger.info(f"📊 [SUPER AI INPUT] MC=${market_cap:,.0f}, Liq=${liquidity:,.0f}, Social={social_score}, Age={age_hours:.1f}h")
            logger.info(f"📊 [SUPER AI INPUT] Volume24h=${volume_24h:,.0f}, Tweets={tweet_count}, Users={unique_users}")
            logger.info(f"📊 [SOCIAL AS BONUS] Available={social_available}, Boost=+{social_boost}%")
            
            # Base confidence starts at 50% (neutral)
            confidence = 50.0
            confidence_factors = []
            
            # === SOCIAL AS BONUS (Dec 5, 2025) ===
            # Social data is a BONUS, not a rejection gate
            # - If social data available: apply the pre-calculated social_boost
            # - If social data NOT available: apply neutral (no boost, no penalty)
            if social_available:
                # Apply the pre-calculated social_boost from social_verification.py
                # social_boost is already calculated: 15 for strong, 10 for moderate, 5 for weak, 0 for minimal
                if social_boost > 0:
                    confidence += social_boost
                    confidence_factors.append(f"+{social_boost}% (social bonus: {social_score}/100)")
                    logger.info(f"✅ [SOCIAL BONUS APPLIED] +{social_boost}% confidence from social score {social_score}")
                else:
                    # Social data available but very weak - no boost, no penalty
                    confidence_factors.append(f"+0% (social present but minimal)")
                # NOTE: No penalty for weak social - it's a bonus system now!
                # Tokens with weak social still get evaluated by chart patterns and historical data
            else:
                # No social data available - NEUTRAL (no penalty, no boost)
                # Token will be judged by chart patterns and historical similarity
                confidence_factors.append(f"+0% (social data pending - neutral)")
                logger.info(f"📊 [SOCIAL AS BONUS] No social data - AI will judge by chart patterns and history")
            
            # === LIQUIDITY SAFETY (0-15%) ===
            if liquidity > 0 and market_cap > 0:
                liq_ratio = liquidity / market_cap
                if liq_ratio > 0.5:  # Very high liquidity
                    boost = 15
                    confidence += boost
                    confidence_factors.append(f"+{boost}% (excellent liquidity {liq_ratio:.1%})")
                elif liq_ratio > 0.3:
                    boost = 10
                    confidence += boost
                    confidence_factors.append(f"+{boost}% (good liquidity {liq_ratio:.1%})")
                elif liq_ratio < 0.1:  # Low liquidity risk
                    penalty = 12
                    confidence -= penalty
                    confidence_factors.append(f"-{penalty}% (low liquidity {liq_ratio:.1%})")
            
            # === HISTORICAL PATTERN MATCH (0-25%) ===
            # 🆕 TIGHT SIMILARITY MATCHING (Dec 6, 2025)
            # Uses 5-category weighted scoring instead of loose matching
            pattern_result = self._find_similar_patterns(token_data)
            
            # Extract results from tight matching
            matched_count = pattern_result.get('similar_count', 0)
            win_rate = pattern_result.get('win_rate', 0)
            profitable_matches = pattern_result.get('profitable_match_count', 0)
            exploratory_matches = pattern_result.get('exploratory_match_count', 0)
            learning_mode = pattern_result.get('learning_mode', False)
            signal_routing = pattern_result.get('signal_routing', 'LEARNING')
            
            # 🆕 Dec 11, 2025: WINNER-BIASED PATTERN MATCHING
            # 🔧 FIX Dec 17, 2025: Added win rate filter - must have ≥50% win rate for full boost
            # 🔧 FIX Dec 18, 2025: Relaxed to 2+ winners at ≥45% win rate (was 3+ at ≥50%)
            #    Reason: With winner threshold raised to 30% ROI, we have fewer winners in the pool
            #    This was causing ALL signals to be LEARNING instead of BUY
            # Uses new routing logic based on profitable_matches count AND win rate
            if signal_routing == 'BUY_CANDIDATE' and profitable_matches >= 2 and win_rate >= 0.45:
                boost = 25
                confidence += boost
                confidence_factors.append(f"+{boost}% (winner-biased: {profitable_matches} profitable matches, {win_rate:.0%} weighted WR)")
                logger.info(f"✅ [WINNER-BIASED] {profitable_matches} profitable matches with {win_rate:.0%} WR → +{boost}% confidence boost")
            elif signal_routing == 'BUY_CANDIDATE' and profitable_matches >= 2 and win_rate < 0.45:
                # Has 2+ matches but win rate is poor - reduced boost
                boost = 8
                confidence += boost
                confidence_factors.append(f"+{boost}% (mixed pattern: {profitable_matches} winners but {win_rate:.0%} WR < 45%)")
                logger.warning(f"⚠️ [WINNER-BIASED] {profitable_matches} profitable matches BUT {win_rate:.0%} WR is below 45% → reduced +{boost}% boost")
            elif profitable_matches > 0 and profitable_matches < 2:
                boost = 10
                confidence += boost
                confidence_factors.append(f"+{boost}% (building winner profile: {profitable_matches} winners found)")
                logger.info(f"📈 [WINNER-BIASED] {profitable_matches} winners (need 2+) → +{boost}% boost, LEARNING mode")
            elif matched_count < 5:
                confidence_factors.append(f"+0% (insufficient data: {matched_count}/5 matches - collecting)")
                logger.info(f"📊 [WINNER-BIASED] Only {matched_count} similar tokens → LEARNING mode")
            elif profitable_matches == 0 and exploratory_matches > 0:
                confidence_factors.append(f"+0% (similar to losers: 0 winners, {exploratory_matches} losers)")
                logger.warning(f"⚠️ [WINNER-BIASED] Matches {exploratory_matches} losers, 0 winners → LEARNING mode")
            else:
                confidence_factors.append(f"+0% ({pattern_result.get('routing_reason', 'collecting data')})")
                logger.info(f"📊 [WINNER-BIASED] {pattern_result.get('routing_reason', 'unknown')} → LEARNING mode")
            
            # === ENTRY PIPELINE DATA (replaces old candlestick chart analysis) ===
            # 🆕 Task #11: SuperAI is now the FINAL consensus layer.
            # When entry_type is present, the entry_gates pipeline has already run
            # BullishPatternDetector, pressure scoring, and 4-stage classification.
            # Use those pre-computed results instead of re-running a basic candlestick detector.
            # Fallback: when entry_type is absent (tests, edge cases), use legacy candlestick analysis.
            entry_type_input = token_data.get('entry_type')

            if entry_type_input is not None:
                # ── Pipeline data available: use rich pre-computed signals ──
                logger.info(f"📊 [SUPER AI] Using pre-computed entry pipeline data for {token_name_display}")

                confirmed_pattern  = token_data.get('confirmed_pattern')
                pattern_conf       = int(token_data.get('pattern_confidence', 0) or 0)
                pressure_score_val = int(token_data.get('pressure_score', 0) or 0)
                signal_tier_input  = token_data.get('signal_tier')
                ignition_score_val = float(token_data.get('ignition_score', 0) or 0)
                s3_past_pump_flag  = bool(token_data.get('s3_past_pump', False))
                s3_wyckoff_flag    = bool(token_data.get('s3_wyckoff_weak', False))
                s3_cont_flag       = bool(token_data.get('s3_continuation_weak', False))

                logger.info(
                    f"   entry_type={entry_type_input} | tier={signal_tier_input} | "
                    f"pattern={confirmed_pattern}@{pattern_conf}% | pressure={pressure_score_val} | "
                    f"ignition={ignition_score_val:.0f} | "
                    f"s3_flags: pump={s3_past_pump_flag}, wyckoff={s3_wyckoff_flag}, cont={s3_cont_flag}"
                )

                # -- 1. Pattern quality (from BullishPatternDetector, 0 to +20 / -8) --
                if confirmed_pattern and pattern_conf >= 70:
                    boost = 20
                    confidence += boost
                    confidence_factors.append(f"+{boost}% (confirmed pattern: {confirmed_pattern} @ {pattern_conf}%)")
                    logger.info(f"   ✅ [PATTERN] High-confidence {confirmed_pattern} → +{boost}%")
                elif confirmed_pattern and pattern_conf >= 50:
                    boost = 12
                    confidence += boost
                    confidence_factors.append(f"+{boost}% (moderate pattern: {confirmed_pattern} @ {pattern_conf}%)")
                    logger.info(f"   ✅ [PATTERN] Moderate {confirmed_pattern} → +{boost}%")
                else:
                    penalty = 8
                    confidence -= penalty
                    confidence_factors.append(f"-{penalty}% (no confirmed bullish pattern)")
                    logger.info(f"   ⚠️ [PATTERN] No confirmed pattern → -{penalty}%")

                # -- 2. Pressure score: buying pressure from full candle analysis (0 to +12 / -10) --
                if pressure_score_val >= 70:
                    boost = 12
                    confidence += boost
                    confidence_factors.append(f"+{boost}% (strong buying pressure: {pressure_score_val}/100)")
                    logger.info(f"   ✅ [PRESSURE] High pressure {pressure_score_val} → +{boost}%")
                elif pressure_score_val >= 50:
                    boost = 6
                    confidence += boost
                    confidence_factors.append(f"+{boost}% (moderate buying pressure: {pressure_score_val}/100)")
                elif pressure_score_val < 30:
                    penalty = 10
                    confidence -= penalty
                    confidence_factors.append(f"-{penalty}% (weak buying pressure: {pressure_score_val}/100)")
                    logger.info(f"   ⚠️ [PRESSURE] Low pressure {pressure_score_val} → -{penalty}%")

                # -- 3. Entry type quality (-5 to +8) --
                if entry_type_input == 'BREAKOUT':
                    boost = 8
                    confidence += boost
                    confidence_factors.append(f"+{boost}% (breakout entry — confirmed above resistance)")
                elif entry_type_input == 'SUPPORT':
                    boost = 5
                    confidence += boost
                    confidence_factors.append(f"+{boost}% (support bounce entry — tested and held)")
                elif entry_type_input == 'TREND':
                    boost = 3
                    confidence += boost
                    confidence_factors.append(f"+{boost}% (trend continuation entry)")
                elif entry_type_input == 'SPECULATIVE':
                    penalty = 5
                    confidence -= penalty
                    confidence_factors.append(f"-{penalty}% (speculative entry — lower quality signal)")
                logger.info(f"   📌 [ENTRY TYPE] {entry_type_input}")

                # -- 4. Signal tier — 4-stage pipeline verdict (+2 to +15) --
                if signal_tier_input == 'STRONG_BUY':
                    boost = 15
                    confidence += boost
                    confidence_factors.append(f"+{boost}% (pipeline verdict: STRONG_BUY — all stages aligned)")
                    logger.info(f"   ✅ [TIER] STRONG_BUY → +{boost}%")
                elif signal_tier_input == 'BUY':
                    boost = 8
                    confidence += boost
                    confidence_factors.append(f"+{boost}% (pipeline verdict: BUY — solid multi-stage agreement)")
                elif signal_tier_input == 'SPECULATIVE':
                    boost = 2
                    confidence += boost
                    confidence_factors.append(f"+{boost}% (pipeline verdict: SPECULATIVE — borderline entry)")

                # -- 5. Stage 3 negative flags (0 to -26 combined) --
                if s3_past_pump_flag:
                    penalty = 12
                    confidence -= penalty
                    confidence_factors.append(f"-{penalty}% (stage3: past pump detected)")
                    logger.info(f"   🚨 [S3] Past pump → -{penalty}%")
                if s3_wyckoff_flag:
                    penalty = 8
                    confidence -= penalty
                    confidence_factors.append(f"-{penalty}% (stage3: weak Wyckoff accumulation)")
                if s3_cont_flag:
                    penalty = 6
                    confidence -= penalty
                    confidence_factors.append(f"-{penalty}% (stage3: weak continuation signal)")

                # -- 6. Ignition score (0 to +10) --
                if ignition_score_val >= 60:
                    boost = 10
                    confidence += boost
                    confidence_factors.append(f"+{boost}% (ignition score {ignition_score_val:.0f}: breakout imminent)")
                    logger.info(f"   🔥 [IGNITION] Score {ignition_score_val:.0f} → +{boost}%")
                elif ignition_score_val >= 40:
                    boost = 5
                    confidence += boost
                    confidence_factors.append(f"+{boost}% (ignition score {ignition_score_val:.0f}: moderate signal)")

                # chart_patterns remains None — no legacy candlestick run needed
                chart_patterns = None

            else:
                # ── Fallback: no pipeline data — run legacy candlestick detector ──
                logger.info(f"📊 [SUPER AI] No pipeline data — falling back to legacy chart analysis for {token_name_display}")
                chart_patterns = self._analyze_chart_patterns(token_data)
                if chart_patterns:
                    pattern_signal = chart_patterns.get('primary_signal', 'neutral')
                    pattern_confidence_val = chart_patterns.get('confidence', 0)
                    if pattern_signal == 'bullish' and pattern_confidence_val >= 0.7:
                        boost = 20
                        confidence += boost
                        patterns_list = ', '.join([p['pattern'] for p in chart_patterns.get('patterns', [])])
                        confidence_factors.append(f"+{boost}% (bullish chart patterns [fallback]: {patterns_list})")
                    elif pattern_signal == 'bullish' and pattern_confidence_val >= 0.5:
                        boost = 12
                        confidence += boost
                        patterns_list = ', '.join([p['pattern'] for p in chart_patterns.get('patterns', [])])
                        confidence_factors.append(f"+{boost}% (moderate bullish patterns [fallback]: {patterns_list})")
                    elif pattern_signal == 'bearish' and pattern_confidence_val >= 0.7:
                        penalty = 20
                        confidence -= penalty
                        patterns_list = ', '.join([p['pattern'] for p in chart_patterns.get('patterns', [])])
                        confidence_factors.append(f"-{penalty}% (bearish chart patterns [fallback]: {patterns_list})")
                    elif pattern_signal == 'bearish' and pattern_confidence_val >= 0.5:
                        penalty = 12
                        confidence -= penalty
                        patterns_list = ', '.join([p['pattern'] for p in chart_patterns.get('patterns', [])])
                        confidence_factors.append(f"-{penalty}% (moderate bearish patterns [fallback]: {patterns_list})")
            
            # === TRENDING/ACCELERATION (0-10%) ===
            trending_acceleration = token_data.get('trending_acceleration', 1.0)
            if trending_acceleration >= 3.0:
                boost = 10
                confidence += boost
                confidence_factors.append(f"+{boost}% (viral acceleration {trending_acceleration:.1f}x)")
            elif trending_acceleration >= 2.0:
                boost = 6
                confidence += boost
                confidence_factors.append(f"+{boost}% (strong acceleration {trending_acceleration:.1f}x)")
            
            # === SECURITY RISKS (0-30%) ===
            risk_score = token_data.get('risk_score', 0)
            if risk_score <= -5:  # Very high risk
                penalty = 30
                confidence -= penalty
                confidence_factors.append(f"-{penalty}% (critical security risks)")
            elif risk_score <= -3:
                penalty = 20
                confidence -= penalty
                confidence_factors.append(f"-{penalty}% (moderate security risks)")
            elif risk_score <= 0:
                penalty = 10
                confidence -= penalty
                confidence_factors.append(f"-{penalty}% (minor security concerns)")
            
            # === 🔥 CLUSTER DETECTION FAILURE (Dec 29, 2025) ===
            # If Helius API failed and cluster detection couldn't run, this is a MAJOR risk flag
            # EXARION and Whale Wifhat slipped through because cluster detection failed silently
            # Now: BLOCK BUY signals entirely - force conviction failure when cluster unverified
            cluster_detection_failed = token_data.get('cluster_detection_failed', False)
            cluster_forces_learning = False
            if cluster_detection_failed:
                cluster_forces_learning = True  # Will downgrade to LEARNING below
                confidence_factors.append(f"-50% (CLUSTER UNVERIFIED: BUY BLOCKED)")
                logger.warning(f"=" * 60)
                logger.warning(f"🚨🚨🚨 CLUSTER UNVERIFIED - BLOCKING BUY SIGNAL 🚨🚨🚨")
                logger.warning(f"   Token: {token_name}")
                logger.warning(f"   Helius API unavailable - wallet clusters NOT checked!")
                logger.warning(f"   BUY signal BLOCKED - downgrading to LEARNING")
                logger.warning(f"=" * 60)
            
            # === SMART NAME ANALYSIS (context-aware, not blanket penalties) ===
            name_adjustment = self._analyze_token_name(token_name, token_data)
            if name_adjustment != 0:
                confidence += name_adjustment
                if name_adjustment > 0:
                    confidence_factors.append(f"+{name_adjustment:.0f}% (positive name signals)")
                else:
                    confidence_factors.append(f"{name_adjustment:.0f}% (name concerns)")
            
            # === TIME-AWARE AGE PENALTY (smart calibration) ===
            age_adjustment = self._calculate_age_adjustment(age_hours, tweet_count, unique_users)
            if age_adjustment != 0:
                confidence += age_adjustment
                if age_adjustment > 0:
                    confidence_factors.append(f"+{abs(age_adjustment):.0f}% (proven resilience)")
                else:
                    confidence_factors.append(f"{age_adjustment:.0f}% (age risk)")
            
            # === SUSPICIOUS PATTERNS (0-20%) ===
            if market_cap > 0 and volume_24h > 0:
                vol_mc_ratio = volume_24h / market_cap
                if vol_mc_ratio > 10:  # Extreme volume manipulation
                    penalty = 20
                    confidence -= penalty
                    confidence_factors.append(f"-{penalty}% (volume manipulation {vol_mc_ratio:.1f}x)")
                elif vol_mc_ratio > 5:
                    penalty = 10
                    confidence -= penalty
                    confidence_factors.append(f"-{penalty}% (suspicious volume {vol_mc_ratio:.1f}x)")
            
            # === PENALTY CAP: Max -40% total from penalties ===
            # 🔧 FIX Dec 17, 2025: Properly clamp penalties WITHOUT adding a visible boost
            # OLD BUG: When penalties > 40%, excess was added back AND shown as "+X% (penalty cap applied)"
            #          This made risky tokens look BETTER than they were (high confidence = high penalties capped = bad tokens!)
            # NEW: Restore confidence to the -40% level internally, but don't show it as a positive factor
            total_penalties = sum(abs(float(f.split('%')[0])) for f in confidence_factors if '-' in f)
            if total_penalties > 40:
                excess = total_penalties - 40
                # Restore the excess internally so net penalty is exactly -40%
                confidence += excess
                # Log as informational note, NOT as a positive confidence factor
                # This prevents the "high penalties = high confidence boost" reverse correlation
                logger.info(f"📊 [PENALTY CAP] Total penalties {total_penalties:.0f}% exceed cap, clamped to -40% (internal adjustment +{excess:.0f}%)")
            
            # Final confidence clamped to 0-100%
            final_confidence = max(0, min(100, confidence))
            
            # === CONVICTION ENFORCEMENT (≥9 requirement for BUY signals) ===
            # Calculate actual conviction score using adaptive conviction system
            # CRITICAL: No fallback allowed - if conviction fails, signal becomes LEARNING/REJECT
            conviction_score = 0
            conviction_score_legacy = 0  # 🔥 Dec 25, 2025: Legacy 0-15 score for backward compatibility
            conviction_confidence = 0.0  # 🔥 Dec 25, 2025: New 0-100 weighted confidence
            conviction_details = {}  # 🆕 Dec 7, 2025: Initialize for AI learning persistence
            conviction_failed = False
            try:
                from adaptive_conviction_system import AdaptiveConvictionSystem
                conviction_system = AdaptiveConvictionSystem()
                # 🔥 Dec 25, 2025: Now returns (0-100 confidence, analysis_dict)
                conviction_confidence, conviction_details = conviction_system.enhanced_conviction_scoring(token_data)
                # Extract legacy 0-15 score from analysis for threshold comparisons
                conviction_score_legacy = conviction_details.get('legacy_conviction', int(conviction_confidence / 6.67))
                conviction_score = conviction_score_legacy  # Use legacy for threshold comparisons
                
                logger.info(f"🎯 [WEIGHTED CONVICTION] {token_data.get('name')}: {conviction_confidence:.1f}% confidence (legacy: {conviction_score_legacy}/15)")
                if conviction_details.get('factor_breakdown'):
                    fb = conviction_details['factor_breakdown']
                    logger.info(f"   📊 Factors: ROI={fb.get('historical_roi_score', 0):.0f}%, Security={fb.get('security_score', 0):.0f}%, S/R={fb.get('sr_score', 0):.0f}%, Liq={fb.get('liquidity_score', 0):.0f}%, Social={fb.get('social_score', 0):.0f}%")
            except Exception as e:
                # NO FALLBACK - conviction failure blocks BUY signals (downgrades to LEARNING)
                conviction_failed = True
                conviction_score = 0  # Force failure
                conviction_score_legacy = 0
                conviction_confidence = 0.0
                logger.error(f"🚨 [CONVICTION FAILURE] {token_data.get('name')} - Conviction system error, blocking BUY eligibility")
                logger.error(f"   Error: {str(e)}", exc_info=True)
                logger.error(f"   Result: Signal will be downgraded to LEARNING/REJECT to maintain quality gate")
            
            # === 🆕 Jan 8, 2026: UNIFIED SIGNAL SYSTEM ===
            # No more LEARNING bypass - insufficient data tokens follow same BUY/REJECT logic
            # If confidence ≥40% and conviction ≥60%, it's a BUY (even with limited data)
            # Otherwise it's a REJECT
            # This ensures ALL signals get the same -15% failsafe protection via LayeredExitSystem
            
            # === DETERMINE SIGNAL TYPE (Normal flow when sufficient data) ===
            # 🆕 ONBOARDING MODE (Dec 3, 2025): Dynamic thresholds during data collection
            # 🔥 Dec 25, 2025: ALL thresholds now in 0-100% scale (not legacy /15)
            # Normal: 65% confidence + ≥60% conviction for BUY
            # Onboarding: Relaxed thresholds to collect clean training data
            if ONBOARDING_AVAILABLE and is_onboarding_mode_active():
                thresholds = get_active_thresholds()
                min_confidence = thresholds['min_confidence']
                # 🔥 Convert legacy /15 threshold to 0-100% if still stored in old format
                min_conviction_legacy = thresholds.get('min_conviction', 9)
                min_conviction_pct = min_conviction_legacy * 6.67 if min_conviction_legacy <= 15 else min_conviction_legacy
                logger.info(f"📊 [ONBOARDING MODE] Using relaxed thresholds: {min_confidence}% confidence, {min_conviction_pct:.0f}% conviction")
            else:
                # 🔥 Jan 8, 2026: UNIFIED SIGNAL SYSTEM - All signals are BUY or REJECT
                # Minimum 40% confidence for BUY, anything below is REJECT
                min_confidence = 40  # Unified threshold - no more LEARNING signals
                min_conviction_pct = 60.0  # Conviction threshold still applies
            
            # 🆕 Dec 11, 2025: WINNER-BIASED PATTERN GATE
            # BUY requires signal_routing == 'BUY_CANDIDATE' for pattern-matched confidence boost
            pattern_routing = pattern_result.get('signal_routing', 'REJECT')
            pattern_allows_buy = pattern_routing == 'BUY_CANDIDATE'
            
            # === UNIFIED SIGNAL LOGIC (Jan 8, 2026) ===
            # All signals are either BUY or REJECT - no LEARNING signals
            # BUY: ≥40% confidence + passes safety gates
            # REJECT: <40% confidence OR fails critical gates
            
            # CRITICAL: Conviction failure blocks BUY eligibility
            if conviction_failed:
                signal_type = "REJECT"
                category = "CONVICTION_FAILURE"
                ai_reasoning = f"AI confidence {final_confidence:.1f}% but conviction system unavailable. Blocked for safety."
                logger.warning(f"❌ [CONVICTION FAILURE] {token_data.get('name')}: Conviction system error → REJECT")
            # 🔥 Dec 29, 2025: Cluster detection failure BLOCKS BUY signals completely
            elif cluster_forces_learning:
                signal_type = "REJECT"
                category = "CLUSTER_UNVERIFIED"
                ai_reasoning = f"AI confidence {final_confidence:.1f}% and conviction {conviction_confidence:.1f}% but cluster detection FAILED. Helius API unavailable - wallet clusters NOT verified. BLOCKED for safety."
                logger.warning(f"🚨 [CLUSTER BLOCK] {token_data.get('name')}: Cluster detection failed → REJECT (no BUY when Helius down)")
            elif final_confidence < min_confidence:
                # 🔥 Jan 8, 2026: Below 40% = REJECT (no more LEARNING)
                signal_type = "REJECT"
                category = "LOW_CONFIDENCE"
                ai_reasoning = self._generate_rejection_reasoning(token_data, final_confidence, confidence_factors)
                logger.info(f"❌ [LOW CONFIDENCE] {token_data.get('name')}: {final_confidence:.1f}% < {min_confidence}% → REJECT")
            elif conviction_confidence < min_conviction_pct:
                # High confidence but low conviction → REJECT (no more LEARNING)
                signal_type = "REJECT"
                category = "LOW_CONVICTION"
                ai_reasoning = f"AI confidence ({final_confidence:.1f}%) but conviction {conviction_confidence:.1f}% below {min_conviction_pct:.0f}% quality threshold. Blocked."
                logger.info(f"❌ [LOW CONVICTION] {token_data.get('name')}: {final_confidence:.1f}% confidence but only {conviction_confidence:.1f}% conviction → REJECT")
            elif not pattern_allows_buy:
                # Pattern gate not met → REJECT (no more LEARNING) 
                signal_type = "REJECT"
                category = "PATTERN_GATE_FAILED"
                pattern_reason = pattern_result.get('routing_reason', 'insufficient winner matches')
                ai_reasoning = f"AI confidence {final_confidence:.1f}% and conviction {conviction_confidence:.1f}% meet thresholds, but winner-biased pattern gate not met: {pattern_reason}. Blocked."
                logger.info(f"❌ [PATTERN GATE] {token_data.get('name')}: {pattern_reason} → REJECT (need 2+ winners)")
            elif final_confidence >= min_confidence and conviction_confidence >= min_conviction_pct:
                # 🔥 Jan 8, 2026: All signals that pass gates are BUY signals
                signal_type = "BUY"
                category = self._determine_buy_category(final_confidence, token_data)
                ai_reasoning = self._generate_buy_reasoning(token_data, final_confidence, confidence_factors)
            else:
                # Fallback: anything else is REJECT
                signal_type = "REJECT"
                category = "TOO_RISKY"
                ai_reasoning = self._generate_rejection_reasoning(token_data, final_confidence, confidence_factors)
            
            result = {
                'signal_type': signal_type,
                'confidence': round(final_confidence, 1),
                'confidence_factors': confidence_factors,
                'ai_reasoning': ai_reasoning,
                'category': category,
                'pattern_match_count': matched_count,
                'profitable_match_count': profitable_matches,
                'exploratory_match_count': exploratory_matches,
                'historical_win_rate': pattern_result.get('win_rate', 0),
                'avg_similarity_score': pattern_result.get('avg_score', 0),
                'similarity_category_matches': int(pattern_result.get('avg_category_matches', 0)),
                'similarity_breakdown': pattern_result.get('avg_breakdown', {}),
                'conviction_score': conviction_score,  # Legacy 0-15 for backward compat
                'conviction_confidence': conviction_confidence,  # 🔥 New 0-100 weighted score
                'conviction_breakdown': conviction_details,
                'ai_engine_version': 'super_ai_v1.0',
                'chart_pattern_analysis': chart_patterns
            }
            
            # 🔥 UNIFIED LOGGING: Single searchable summary
            # Format: [TOKEN | SUPER_AI | DECISION | RESULT]
            token_name = token_data.get('name', 'Unknown')
            if LOGGING_UTILS_AVAILABLE:
                log_super_ai_decision(
                    token_ticker=token_name,
                    decision=signal_type,
                    ai_confidence=final_confidence,
                    conviction_score=conviction_confidence,
                    pattern_matches=matched_count,
                    pattern_win_rate=pattern_result.get('win_rate', 0) * 100,
                    reasons=confidence_factors[:5]
                )
            else:
                # Fallback to standardized format
                result_icon = "✅ BUY" if signal_type == "BUY" else "❌ REJECT"
                logger.info(f"[{token_name} | SUPER_AI | DECISION | {result_icon}]")
                logger.info(f"   AI Confidence: {final_confidence:.0f}%")
                logger.info(f"   Conviction Score: {conviction_confidence:.0f}")
                logger.info(f"   Pattern Matches: {matched_count} ({pattern_result.get('win_rate', 0):.0%} win rate)")
                logger.info(f"   Factors: {', '.join(confidence_factors[:3])}")
            
            # 🔥 Log AI/Conviction rejections to database for analysis
            if log_rejection_to_db and signal_type != "BUY":
                token_address = token_data.get('address', token_data.get('token_address', ''))
                market_cap = token_data.get('market_cap', 0)
                
                if category == "CONVICTION_LEARNING":
                    rejection_stage = "CONVICTION"
                    rejection_reason = f"Conviction {conviction_confidence:.1f}% below {min_conviction_pct:.0f}% threshold (confidence was {final_confidence:.1f}%)"
                elif category == "PATTERN_LEARNING":
                    rejection_stage = "AI_ANALYSIS"
                    rejection_reason = f"Pattern gate failed: {pattern_result.get('routing_reason', 'insufficient matches')} (confidence {final_confidence:.1f}%)"
                elif final_confidence < min_confidence:
                    rejection_stage = "AI_ANALYSIS"
                    rejection_reason = f"AI confidence {final_confidence:.1f}% below {min_confidence}% threshold"
                else:
                    rejection_stage = None
                
                if rejection_stage:
                    log_rejection_to_db(
                        token_address=token_address,
                        token_ticker=token_name,
                        rejection_stage=rejection_stage,
                        rejection_reason=rejection_reason,
                        market_cap=market_cap
                    )
            
            return result
            
        except Exception as e:
            # 🆕 Jan 8, 2026: FAIL-CLOSED - Crashes result in REJECT (not LEARNING)
            # No more bypassing safety gates due to errors
            token_name = token_data.get('name', 'Unknown')
            token_address = token_data.get('address', 'Unknown')
            logger.error(f"❌ [SUPER AI CRASH] Analysis failed for {token_name} ({token_address[:16]}...)")
            logger.error(f"   Error type: {type(e).__name__}")
            logger.error(f"   Error message: {str(e)}")
            logger.error(f"   Token data keys: {list(token_data.keys())}")
            logger.error(f"   Market cap: ${token_data.get('market_cap', 0):,.0f}")
            logger.error(f"   Full traceback:", exc_info=True)
            logger.warning(f"   Returning REJECT signal - fail-closed for safety")
            return {
                'signal_type': 'REJECT',
                'confidence': 0,
                'ai_reasoning': f"Analysis crashed ({type(e).__name__}: {str(e)}) - REJECTED for safety.",
                'category': 'ANALYSIS_CRASH',
                'pattern_match_count': 0,
                'profitable_match_count': 0,
                'exploratory_match_count': 0,
                'historical_win_rate': 0,
                'chart_pattern_analysis': {},
                'similarity_breakdown': {},
                'conviction_breakdown': {},
                'conviction_score': 0,
                'conviction_confidence': 0,
                'similarity_category_matches': 0
            }
    
    def _find_similar_patterns(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        🆕 TIGHT SIMILARITY MATCHING (Dec 6, 2025)
        
        Find truly similar historical patterns using 5-category weighted scoring:
        1. Market Metrics (25%): Market cap, liquidity, volume
        2. Technical Patterns (30%): Candlestick, trend, RSI, S/R
        3. Social Metrics (20%): Social score, tweets, users
        4. Lifecycle/Timing (15%): Age, lifecycle stage, peak distance
        5. Security Profile (10%): LP lock, holder concentration
        
        Requirements for a "similar" match:
        - Composite score >= 50
        - At least 3 categories matched
        - At least 1 technical + 1 market match
        """
        from similarity_scorer import similarity_scorer
        
        if not self.historical_data or len(self.historical_data) < 5:
            current_count = len(self.historical_data) if self.historical_data else 0
            logger.info(f"🚀 [ONBOARDING MODE] Building baseline data ({current_count}/5 completed trades)")
            logger.info(f"   → Signal follows BUY/REJECT logic based on confidence/conviction")
            logger.info(f"   → Similarity matching activates after 5 completed trades")
            return {
                'similar_count': 0,
                'win_rate': 0,
                'profitable_match_count': 0,
                'exploratory_match_count': 0,
                'learning_mode': True,
                'signal_routing': 'BUY_CANDIDATE',  # 🔥 Jan 8, 2026: Allow BUY during onboarding
                'routing_reason': f'ONBOARDING MODE - confidence/conviction gates apply ({current_count}/5 trades)',
                'avg_score': 0,
                'avg_category_matches': 0,
                'avg_breakdown': {},
                'onboarding_mode': True,
                'onboarding_progress': f'{current_count}/5'
            }
        
        # Use tight similarity matching
        result = similarity_scorer.find_similar_tokens(token_data, self.historical_data)
        
        # Log results with breakdown
        logger.info(f"📊 TIGHT PATTERN MATCH: {result['similar_count']}/{result['total_compared']} truly similar tokens")
        logger.info(f"🔍 [PATTERN MATCH] Found {result['similar_count']} similar patterns, Win rate: {result['win_rate']:.1%}")
        
        if result['similar_count'] > 0:
            logger.info(f"   Average similarity score: {result['avg_score']:.1f}/100")
            logger.info(f"   Signal routing: {result['signal_routing']}")
            logger.info(f"   Reason: {result['routing_reason']}")
        else:
            logger.info(f"   No truly similar tokens found - will route to LEARNING")
        
        # Log top 3 similar tokens for debugging
        for i, match in enumerate(result.get('similar_tokens', [])[:3], 1):
            token = match['token']
            sim = match['similarity']
            roi = token.get('total_roi_pct', token.get('final_roi', 0)) or 0
            logger.debug(f"   #{i}: {token.get('token_name', 'Unknown')} (Score: {sim.total_score}/100, Categories: {sim.category_matches}/5, ROI: {roi:+.1f}%)")
        
        profitable_matches = result.get('profitable_match_count', 0)
        exploratory_matches = result.get('exploratory_match_count', 0)
        learning_mode = result.get('learning_mode', True)
        
        logger.info(f"📊 [WINNER-BIASED SUMMARY] {profitable_matches} profitable + {exploratory_matches} exploratory matches")
        logger.info(f"   Signal routing: {result['signal_routing']} - {result['routing_reason']}")
        
        return {
            'similar_count': result['similar_count'],
            'win_rate': result['win_rate'],
            'raw_win_rate': result.get('raw_win_rate', 0),
            'profitable_match_count': profitable_matches,
            'exploratory_match_count': exploratory_matches,
            'profitable_pool_size': result.get('profitable_pool_size', 0),
            'exploratory_pool_size': result.get('exploratory_pool_size', 0),
            'avg_score': result['avg_score'],
            'avg_category_matches': result.get('avg_category_matches', 0),
            'avg_breakdown': result.get('avg_breakdown', {}),
            'signal_routing': result['signal_routing'],
            'routing_reason': result['routing_reason'],
            'learning_mode': learning_mode,
            'apply_penalty': False
        }
    
    def _analyze_chart_patterns(self, token_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Analyze candlestick and chart patterns for entry signal
        Returns pattern analysis with bullish/bearish/neutral signal
        
        LEARNING MODE: Returns minimal data instead of None for data collection
        """
        def _create_minimal_pattern(reason: str, data_points: int = 0) -> Dict[str, Any]:
            """Return minimal pattern data for LEARNING signal data collection"""
            return {
                'primary_signal': 'neutral',
                'primary_pattern': 'none',  # 🔥 FIX (Nov 29, 2025): Include primary_pattern for database
                'confidence': 0.0,
                'pattern_count': 0,
                'patterns': [],
                'data_status': 'INSUFFICIENT_DATA',
                'data_points': data_points,
                'failure_reason': reason
            }
        
        try:
            # Try to get price history from token_data first
            price_history = token_data.get('price_history', [])
            
            # If not provided, fetch from DexScreener using chart_analyzer
            if not price_history or len(price_history) < 3:
                # Import here to avoid circular dependency
                from chart_analyzer import ChartAnalyzer
                import asyncio
                
                token_address = token_data.get('address', '')
                token_name = token_data.get('name', 'Unknown')
                
                if not token_address:
                    logger.warning(f"⚠️ [CHART PATTERN] No token address for {token_name} - using minimal data for LEARNING")
                    return _create_minimal_pattern('NO_ADDRESS', 0)
                
                # Fetch price history
                analyzer = ChartAnalyzer()
                try:
                    # 🔥 FIX (Dec 5, 2025): Handle nested event loop properly
                    # asyncio.run() fails when called from an already running event loop
                    import concurrent.futures
                    
                    def fetch_price_history_sync(addr):
                        """Wrapper to run async function in new event loop"""
                        return asyncio.run(analyzer.get_price_history(addr))
                    
                    try:
                        # Check if we're in an async context
                        loop = asyncio.get_running_loop()
                        # We're in an async context - run in thread pool to avoid nested loop error
                        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                            future = pool.submit(fetch_price_history_sync, token_address)
                            price_data = future.result(timeout=15)
                    except RuntimeError:
                        # No running loop - safe to use asyncio.run() directly
                        price_data = asyncio.run(analyzer.get_price_history(token_address))
                    
                    if price_data and len(price_data) >= 3:
                        # Extract prices from price_data
                        prices = [p.get('price', p.get('current_price', 0)) for p in price_data]
                    else:
                        data_points = len(price_data) if price_data else 0
                        logger.warning(f"⚠️ [CHART PATTERN] Insufficient price history for {token_name}: {data_points} points - using minimal data for LEARNING")
                        return _create_minimal_pattern('INSUFFICIENT_HISTORY', data_points)
                except Exception as e:
                    logger.warning(f"⚠️ [CHART PATTERN] Could not fetch price history for {token_name}: {e} - using minimal data for LEARNING")
                    return _create_minimal_pattern(f'FETCH_FAILED: {str(e)}', 0)
            else:
                # Extract price list from provided data
                if isinstance(price_history[0], dict):
                    prices = [p.get('price', 0) for p in price_history]
                else:
                    prices = price_history
            
            # Detect candlestick patterns
            pattern_analysis = candlestick_detector.detect_patterns(prices)
            
            # Mark as complete data (not insufficient)
            pattern_analysis['data_status'] = 'COMPLETE'
            pattern_analysis['data_points'] = len(prices)
            
            # 🔥 FIX Dec 12, 2025: Calculate REAL technical indicators for AI learning
            # Previously RSI was always 50, entry_position always mid_range - useless for AI!
            try:
                # 🔥 FIX Dec 12: Always create ChartAnalyzer instance unconditionally
                from chart_analyzer import ChartAnalyzer
                analyzer = ChartAnalyzer()
                
                # Get current price FIRST
                current_price = prices[-1] if prices else 0
                
                # 🔥 FIX Dec 12: Build PROPER price_data format with ALL required keys
                # ChartAnalyzer.calculate_trend_indicators() requires: timeframe, price, current_price, change_pct, volume
                # Previous bug: Our dicts only had 'price' and 'current_price' → KeyError on 'timeframe' → empty {} → RSI=50
                
                if price_history and isinstance(price_history[0], dict) and 'timeframe' in price_history[0]:
                    # Already proper DexScreener format - use directly
                    price_data_for_indicators = price_history
                elif 'price_data' in dir() and price_data and isinstance(price_data[0], dict) and 'timeframe' in price_data[0]:
                    price_data_for_indicators = price_data
                else:
                    # 🔥 FIX: Build properly formatted dicts from raw prices
                    # We need to simulate timeframe-based data for RSI calculation
                    # Use actual price variance to calculate realistic change_pct
                    price_data_for_indicators = []
                    
                    # Assign synthetic timeframes based on price list position
                    # Assuming prices are roughly ordered from newest to oldest OR just sequential
                    timeframes = ['m5', 'h1', 'h4', 'h6', 'h24']
                    
                    # Take evenly spaced samples for each timeframe
                    num_prices = len(prices)
                    for i, tf in enumerate(timeframes):
                        if num_prices > 0:
                            # Calculate index to sample from price list
                            idx = min(int(i * num_prices / len(timeframes)), num_prices - 1)
                            historical_price = prices[idx]
                            
                            # Calculate change_pct from historical to current
                            change_pct = ((current_price - historical_price) / historical_price * 100) if historical_price > 0 else 0
                            
                            price_data_for_indicators.append({
                                'timeframe': tf,
                                'price': historical_price,
                                'current_price': current_price,
                                'change_pct': change_pct,
                                'volume': 0  # Volume not available from raw prices
                            })
                    
                    logger.debug(f"📊 [RSI FIX] Built {len(price_data_for_indicators)} timeframe dicts from {num_prices} raw prices")
                
                # 🔥 FIX Dec 12 v2: ALWAYS calculate RSI directly from raw prices first (most reliable)
                # Previous approach using synthetic timeframe buckets was failing silently
                real_rsi = 50  # Default
                rsi_source = 'default'
                
                # PRIMARY: Calculate RSI directly from raw price list (most reliable)
                if len(prices) >= 6:
                    try:
                        real_rsi = analyzer._calculate_rsi(prices, period=min(14, len(prices)))
                        rsi_source = 'direct'
                        logger.debug(f"📊 [RSI DIRECT] Calculated from {len(prices)} raw prices: {real_rsi:.1f}")
                    except Exception as e:
                        logger.warning(f"⚠️ Direct RSI calculation failed: {e}")
                
                # SECONDARY: Try calculate_trend_indicators for other metrics (momentum, peak_distance)
                try:
                    indicators = analyzer.calculate_trend_indicators(price_data_for_indicators)
                    # Only use RSI from indicators if direct calculation failed and indicators has it
                    if rsi_source == 'default' and indicators.get('rsi'):
                        real_rsi = indicators.get('rsi', 50)
                        rsi_source = 'indicators'
                except Exception as e:
                    logger.debug(f"⚠️ calculate_trend_indicators failed: {e}")
                    indicators = {}  # Use empty dict so we can still get defaults
                
                logger.debug(f"📊 [RSI RESULT] RSI={real_rsi:.1f} (source: {rsi_source})")
                
                # Get current price for support/resistance calculation
                current_price = prices[-1] if prices else 0
                
                # Calculate real support/resistance levels
                sr_analysis = analyzer.calculate_support_resistance(prices, current_price)
                
                # Determine REAL entry_position based on support/resistance distances
                dist_to_support = sr_analysis.get('distance_to_support_pct', 0) or 0
                dist_to_resistance = sr_analysis.get('distance_to_resistance_pct', 0) or 0
                
                # 🔥 FIX Dec 12: Improved entry_position classification with more granularity
                # Previous bug: 87% were mid_range because thresholds were too tight
                # Now use RELATIVE position within the price range for better AI learning
                
                # Calculate relative position (0 = at support, 100 = at resistance)
                total_range = dist_to_support + dist_to_resistance
                if total_range > 0:
                    relative_position = (dist_to_support / total_range) * 100
                else:
                    relative_position = 50  # Default to middle if no range
                
                # 🔥 New classification based on relative position AND absolute distances
                # This gives AI more discriminative power:
                # - at_support (0-15%): Great entry, buying at lows
                # - near_support (15-30%): Good entry, close to support
                # - lower_mid (30-45%): Slightly below midpoint
                # - mid_range (45-55%): True middle of range
                # - upper_mid (55-70%): Slightly above midpoint
                # - near_resistance (70-85%): Approaching resistance, caution
                # - at_resistance (85-100%): At highs, risky entry
                # - breakout (special): Price above all known resistance
                
                if dist_to_resistance == 0 and dist_to_support > 20:
                    entry_position = 'breakout'  # New high, above resistance
                elif relative_position <= 15:
                    entry_position = 'at_support'
                elif relative_position <= 30:
                    entry_position = 'near_support'
                elif relative_position <= 45:
                    entry_position = 'lower_mid'
                elif relative_position <= 55:
                    entry_position = 'mid_range'
                elif relative_position <= 70:
                    entry_position = 'upper_mid'
                elif relative_position <= 85:
                    entry_position = 'near_resistance'
                else:
                    entry_position = 'at_resistance'
                
                logger.debug(f"📊 Entry position: relative={relative_position:.1f}% → {entry_position} "
                            f"(support_dist={dist_to_support:.1f}%, resistance_dist={dist_to_resistance:.1f}%)")
                
                # RSI signal classification
                if real_rsi < 30:
                    rsi_signal = 'oversold'
                elif real_rsi > 70:
                    rsi_signal = 'overbought'
                else:
                    rsi_signal = 'neutral'
                
                # Add ALL technical values to pattern_analysis for database saving
                pattern_analysis['rsi'] = real_rsi
                pattern_analysis['rsi_signal'] = rsi_signal
                pattern_analysis['support_level'] = sr_analysis.get('support_level', 0)
                pattern_analysis['resistance_level'] = sr_analysis.get('resistance_level', 0)
                pattern_analysis['distance_from_support_pct'] = dist_to_support or 0
                pattern_analysis['distance_from_resistance_pct'] = dist_to_resistance or 0
                pattern_analysis['entry_position'] = entry_position
                pattern_analysis['support_strength'] = sr_analysis.get('support_strength', 'unknown')
                pattern_analysis['resistance_strength'] = sr_analysis.get('resistance_strength', 'unknown')
                
                # Also add indicators that were calculated
                pattern_analysis['peak_distance_pct'] = indicators.get('peak_distance_pct', 0)
                pattern_analysis['price_velocity_h1'] = indicators.get('price_velocity_h1', 0)
                pattern_analysis['price_velocity_h6'] = indicators.get('price_velocity_h6', 0)
                pattern_analysis['volatility'] = indicators.get('volatility', 0)
                
                # 🔥 FIX Dec 12: Calculate and save fibonacci_retracement level
                # Get Fibonacci levels from S/R analysis
                fib_levels = sr_analysis.get('fib_levels', {})
                fib_382 = fib_levels.get('fib_382', 0)
                fib_500 = fib_levels.get('fib_500', 0)
                fib_618 = fib_levels.get('fib_618', 0)
                
                # Determine which Fibonacci level current price is closest to
                fib_retracement = None
                if current_price > 0 and fib_382 > 0:
                    # Calculate distances to each Fib level
                    fib_distances = {
                        0.236: abs(current_price - (sr_analysis.get('resistance_level', 0) * 0.764)),  # Approx
                        0.382: abs(current_price - fib_382),
                        0.500: abs(current_price - fib_500),
                        0.618: abs(current_price - fib_618),
                        0.786: abs(current_price - (sr_analysis.get('support_level', 0) * 1.2)),  # Approx
                    }
                    # Find closest Fib level (within 5% of current price)
                    for fib_level, distance in sorted(fib_distances.items(), key=lambda x: x[1]):
                        if current_price > 0 and (distance / current_price) < 0.05:
                            fib_retracement = fib_level
                            break
                
                pattern_analysis['fibonacci_retracement'] = fib_retracement
                pattern_analysis['at_fibonacci_level'] = fib_retracement is not None
                
                # 🔥 FIX Dec 12: Add granular trend_direction sub-classification
                # Instead of just "bullish", classify as early_bullish, strong_bullish, etc.
                h1_change = indicators.get('change_h1', 0)
                h4_change = indicators.get('change_h4', 0) 
                peak_dist = indicators.get('peak_distance_pct', 0)
                
                # Determine trend strength within bullish/bearish
                if h1_change > 100:
                    trend_sub = 'explosive'  # >100% in 1 hour
                elif h1_change > 50:
                    trend_sub = 'strong'  # 50-100% in 1 hour
                elif h1_change > 20:
                    trend_sub = 'moderate'  # 20-50% in 1 hour
                elif h1_change > 0:
                    trend_sub = 'early'  # 0-20% in 1 hour
                elif h1_change > -20:
                    trend_sub = 'consolidating'  # -20 to 0%
                elif h1_change > -50:
                    trend_sub = 'pullback'  # -50 to -20%
                else:
                    trend_sub = 'dumping'  # <-50%
                
                pattern_analysis['trend_sub'] = trend_sub  # New field for AI learning
                
                # 🔥 FIX Dec 12: Add granular lifecycle_stage sub-classification  
                # Use peak_distance + h1_change to determine lifecycle position
                if peak_dist < 5:
                    lifecycle_sub = 'at_ath'  # At or near all-time high
                elif peak_dist < 20:
                    lifecycle_sub = 'near_ath'  # Within 20% of ATH
                elif peak_dist < 40:
                    lifecycle_sub = 'mid_decline'  # 20-40% from ATH
                elif peak_dist < 60:
                    lifecycle_sub = 'significant_decline'  # 40-60% from ATH
                else:
                    lifecycle_sub = 'deep_decline'  # >60% from ATH
                
                pattern_analysis['lifecycle_sub'] = lifecycle_sub  # New field for AI learning
                
                logger.info(f"📊 [REAL TECHNICALS] RSI={real_rsi:.1f} ({rsi_signal}, src={rsi_source}), "
                           f"entry_position={entry_position}, fib={fib_retracement}")
                logger.info(f"   📈 trend_sub={trend_sub}, lifecycle_sub={lifecycle_sub}")
                logger.info(f"   📊 S/R: support_dist={dist_to_support:.1f}%, resistance_dist={dist_to_resistance:.1f}%")
                
            except Exception as e:
                logger.warning(f"⚠️ [TECHNICALS] Could not calculate real indicators: {e} - using defaults")
                # Set defaults if calculation fails
                pattern_analysis['rsi'] = 50
                pattern_analysis['rsi_signal'] = 'neutral'
                pattern_analysis['entry_position'] = 'mid_range'
                pattern_analysis['distance_from_support_pct'] = 0
                pattern_analysis['distance_from_resistance_pct'] = 0
            
            logger.info(f"📊 Chart Pattern Analysis: {pattern_analysis.get('primary_signal', 'neutral')} "
                       f"(confidence: {pattern_analysis.get('confidence', 0):.2f}, "
                       f"patterns: {pattern_analysis.get('pattern_count', 0)})")
            
            return pattern_analysis
            
        except Exception as e:
            logger.error(f"❌ [CHART PATTERN] Error analyzing chart patterns: {e} - using minimal data for LEARNING")
            return _create_minimal_pattern(f'ANALYSIS_ERROR: {str(e)}', 0)
    
    def _calculate_fallback_score(self, token_data: Dict[str, Any]) -> float:
        """Fallback heuristics when no historical patterns found"""
        score = 0
        
        market_cap = token_data.get('market_cap', 0)
        social_score = token_data.get('social_score', 50)
        tweet_count = token_data.get('tweet_count', 0)
        
        # Sweet spot market cap range
        if 100000 <= market_cap <= 500000:
            score += 10  # Goldilocks zone
        
        # Strong social metrics
        if tweet_count >= 30 and social_score >= 60:
            score += 8  # Viral potential
        
        return score
    
    def _analyze_token_name(self, name: str, token_data: Dict[str, Any]) -> float:
        """Context-aware name analysis (not blanket penalties)"""
        adjustment = 0
        
        # Scam keywords only penalized if combined with red flags
        scam_keywords = ['pump', 'moon', 'scam', 'rug', 'honeypot']
        has_scam_word = any(word in name for word in scam_keywords)
        
        if has_scam_word:
            # Only penalize if also has security issues
            risk_score = token_data.get('risk_score', 0)
            if risk_score <= -3:  # Security red flags present
                adjustment -= 15  # Confirmed scam pattern
            else:
                # Just a name, not necessarily a scam
                adjustment -= 3  # Minor concern only
        
        # Positive signals
        if any(word in name for word in ['ai', 'agent', 'beta', 'protocol', 'network']):
            adjustment += 5  # Professional/technical names
        
        return adjustment
    
    def _calculate_age_adjustment(self, age_hours: float, tweet_count: int, unique_users: int) -> float:
        """Time-aware age adjustment tied to social proof"""
        adjustment = 0
        
        if age_hours < 1:  # Very new (<1 hour)
            # Only penalize if social proof is weak
            if tweet_count >= 50 and unique_users >= 20:
                adjustment = 0  # Strong social proof = no penalty
            elif tweet_count >= 30:
                adjustment = -5  # Moderate proof = small penalty
            else:
                adjustment = -15  # Weak proof = risky
        
        elif age_hours < 6:  # 1-6 hours (sweet spot)
            adjustment = 5  # Bonus for being in optimal window
        
        elif 6 <= age_hours <= 24:  # 6-24 hours
            adjustment = 8  # Bonus for proven resilience
        
        elif age_hours > 24:  # Over 24 hours
            adjustment = -5  # Penalty for being late
        
        return adjustment
    
    def _determine_buy_category(self, confidence: float, token_data: Dict[str, Any]) -> str:
        """Determine BUY signal category based on confidence and metrics"""
        if confidence >= 80:
            return "SNIPER"  # Highest confidence
        elif confidence >= 70:
            return "HIGH_CONVICTION"  # Strong buy
        else:
            return "EARLY_ENTRY"  # Good opportunity
    
    def _generate_buy_reasoning(self, token_data: Dict[str, Any], confidence: float, factors: List[str]) -> str:
        """Generate detailed bullish reasoning for BUY signals"""
        name = token_data.get('name', 'Token')
        
        # Extract key strengths
        strengths = [f for f in factors if '+' in f and 'penalty cap' not in f]
        top_strengths = strengths[:3] if len(strengths) >= 3 else strengths
        
        reasoning = f"🚀 BULLISH SIGNAL ({confidence:.0f}% confidence)\n\n"
        reasoning += f"**Why {name} is a BUY:**\n"
        
        for i, strength in enumerate(top_strengths, 1):
            reasoning += f"{i}. {strength.split('(')[1].rstrip(')')}\n"
        
        # Add specific catalysts
        social_score = token_data.get('social_score', 0)
        if social_score >= 70:
            reasoning += f"\n✅ Strong social momentum ({social_score}/100) indicates viral potential"
        
        trending_acc = token_data.get('trending_acceleration', 1.0)
        if trending_acc >= 2.0:
            reasoning += f"\n✅ Accelerating interest ({trending_acc:.1f}x) - catching attention"
        
        return reasoning.strip()
    
    def _generate_learning_reasoning(self, token_data: Dict[str, Any], confidence: float, factors: List[str]) -> str:
        """Generate reasoning for LEARNING signals"""
        name = token_data.get('name', 'Token')
        
        reasoning = f"📚 APPROVED FOR DATA LEARNING ({confidence:.0f}% confidence)\n\n"
        reasoning += f"**Why collecting data on {name}:**\n"
        reasoning += "• Passes basic security checks (not a rug pull)\n"
        reasoning += "• Has measurable social activity for tracking\n"
        reasoning += "• Will help build historical pattern database\n"
        reasoning += "• Borderline metrics make it perfect for learning\n\n"
        reasoning += "**Note:** This is a data collection signal. The token shows promise but needs more validation. "
        reasoning += "By tracking its performance, we'll improve future predictions and escape the data sparsity trap."
        
        return reasoning.strip()
    
    def _generate_rejection_reasoning(self, token_data: Dict[str, Any], confidence: float, factors: List[str]) -> str:
        """Generate reasoning for REJECT signals"""
        name = token_data.get('name', 'Token')
        
        # Extract key risks
        risks = [f for f in factors if '-' in f and 'penalty cap' not in f]
        top_risks = risks[:3] if len(risks) >= 3 else risks
        
        reasoning = f"❌ REJECTED ({confidence:.0f}% confidence - too risky)\n\n"
        reasoning += f"**Why {name} failed:**\n"
        
        for i, risk in enumerate(top_risks, 1):
            reasoning += f"{i}. {risk.split('(')[1].rstrip(')')}\n"
        
        return reasoning.strip()
    
    def save_entry_pattern_to_database(self, pattern_analysis: Optional[Dict[str, Any]], 
                                      token_data: Dict[str, Any], 
                                      signal_id: int,
                                      db_session: Session) -> bool:
        """
        Save entry chart patterns to database for AI learning
        
        Args:
            pattern_analysis: Pattern analysis data from _analyze_chart_patterns()
            token_data: Token information
            signal_id: ID of the generated signal (links to SignalHistory)
            db_session: Database session
            
        Returns:
            True if saved successfully, False otherwise
        """
        try:
            if not pattern_analysis:
                logger.debug(f"No pattern analysis to save for signal {signal_id}")
                return False
            
            # Import here to avoid circular dependency
            from models import EntryChartPatterns
            
            # 🔥 FIX Dec 4, 2025: Prevent duplicate entry_chart_patterns for same token
            # The save is called twice (monitoring_active=False then True), causing duplicates
            token_address = token_data.get('address', '')
            if token_address:
                # Check if a record for this token was created in the last 2 minutes
                from datetime import timedelta
                two_minutes_ago = datetime.utcnow() - timedelta(minutes=2)
                existing = db_session.query(EntryChartPatterns).filter(
                    EntryChartPatterns.token_address == token_address,
                    EntryChartPatterns.signal_timestamp > two_minutes_ago
                ).first()
                if existing:
                    logger.info(f"⏭️ Skipping duplicate entry_chart_patterns for {token_address[:12]}... (already saved {existing.id})")
                    return True  # Return True since data already exists
            
            # 🔥 FIX Dec 3, 2025: Helper to convert numpy types to native Python types
            # Bug: numpy.float64 values cause "schema 'np' does not exist" PostgreSQL error
            def to_native(value, default=None):
                """Convert numpy types to native Python types for database storage"""
                if value is None:
                    return default
                try:
                    # Handle numpy types by converting to Python native
                    if hasattr(value, 'item'):  # numpy scalar
                        return value.item()
                    elif hasattr(value, 'tolist'):  # numpy array
                        return value.tolist()
                    elif isinstance(value, (int, float, str, bool)):
                        return value
                    else:
                        return float(value) if isinstance(value, (int, float)) else str(value)
                except (TypeError, ValueError):
                    return default
            
            # Get primary signal (bullish/bearish/neutral)
            primary_signal = pattern_analysis.get('primary_signal', 'neutral')
            
            # 🔥 FIX Dec 2, 2025: Build primary_pattern from components for AI learning
            candlestick = pattern_analysis.get('primary_pattern', '') or pattern_analysis.get('candlestick', '')
            trend_dir = token_data.get('trend_direction', '')
            chart_form = pattern_analysis.get('chart_formation', '')
            
            pattern_parts = []
            if candlestick:
                pattern_parts.append(str(candlestick))
            if trend_dir:
                pattern_parts.append(f"trend_{trend_dir}")
            if chart_form:
                pattern_parts.append(str(chart_form))
            primary_pattern_value = "_".join(pattern_parts) if pattern_parts else None
            
            # 🔥 FIX Dec 12, 2025: Pre-compute all numeric values with to_native() to avoid numpy errors
            # CRITICAL: Get RSI from pattern_analysis (real calculated value) NOT token_data (was always defaulting to 50!)
            rsi_val = to_native(pattern_analysis.get('rsi'), to_native(token_data.get('rsi'), 50.0))
            trend_score_val = to_native(token_data.get('trend_score'), 0.5)
            vol_5min = to_native(token_data.get('volume_5min'), 0)
            vol_24h = to_native(token_data.get('volume_24h'), 0)
            
            # 🔥 FIX Dec 12, 2025: Also get peak_distance and velocities from pattern_analysis if available
            peak_dist_val = to_native(pattern_analysis.get('peak_distance_pct'), to_native(token_data.get('peak_distance_pct'), 0))
            velocity_h1_val = to_native(pattern_analysis.get('price_velocity_h1'), to_native(token_data.get('price_velocity_h1'), 0))
            velocity_h6_val = to_native(pattern_analysis.get('price_velocity_h6'), to_native(token_data.get('price_velocity_h6'), 0))
            volatility_val = to_native(pattern_analysis.get('volatility'), to_native(token_data.get('volatility'), 0))
            
            # Extract pattern data matching database schema
            entry_pattern = EntryChartPatterns(
                # Token identification
                token_address=str(token_data.get('address', '')),
                token_symbol=str(token_data.get('symbol', '')),
                signal_timestamp=datetime.utcnow(),
                signal_type=str(token_data.get('signal_type', 'BUY')),
                
                # Candlestick patterns - convert floats to native Python types
                candlestick_pattern=str(pattern_analysis.get('primary_pattern', 'none')),
                candlestick_confidence=to_native(pattern_analysis.get('confidence'), 0.5),
                
                # Chart formations (if available) - 🔥 FIX Dec 9: Use primary_pattern since chart_formation doesn't exist
                chart_formation=str(pattern_analysis.get('primary_pattern', 'none')) if pattern_analysis.get('primary_pattern') else None,
                formation_signal=str(primary_signal),
                formation_confidence=to_native(pattern_analysis.get('formation_confidence'), 0.5),
                primary_signal=str(primary_signal),  # 🔥 FIX Dec 6: Add primary_signal for AI learning
                
                # Technical indicators - all converted to native Python types
                rsi=rsi_val,
                rsi_signal='oversold' if rsi_val < 30 else ('overbought' if rsi_val > 70 else 'neutral'),
                trend_direction=str(token_data.get('trend_direction', 'neutral')),
                trend_strength=trend_score_val / 100.0 if trend_score_val > 1 else trend_score_val,
                # 🔥 FIX Dec 9, 2025: Add trend_score - was missing from database save!
                trend_score=int(to_native(token_data.get('trend_score'), 0)) if token_data.get('trend_score') is not None else None,
                
                # Support/Resistance levels - all converted to native Python types
                support_level=to_native(pattern_analysis.get('support_level'), 0.0),
                resistance_level=to_native(pattern_analysis.get('resistance_level'), 0.0),
                entry_position=str(pattern_analysis.get('entry_position', 'mid_range')),
                distance_from_support_pct=to_native(pattern_analysis.get('distance_from_support_pct'), 0.0),
                distance_from_resistance_pct=to_native(pattern_analysis.get('distance_from_resistance_pct'), 0.0),
                
                # Fibonacci levels
                fibonacci_retracement=to_native(pattern_analysis.get('fibonacci_retracement')),
                at_fibonacci_level=bool(pattern_analysis.get('at_fibonacci_level', False)),
                
                # Volume analysis
                volume_trend='increasing' if vol_5min > vol_24h / 288 else 'stable',
                volume_breakout=vol_5min > vol_24h / 100,
                
                # Entry quality
                entry_quality='GOOD' if primary_signal == 'bullish' else ('POOR' if primary_signal == 'bearish' else 'FAIR'),
                overextended_signals=int(to_native(token_data.get('overextension_count'), 0)),
                
                # 🔥 FIX Dec 2 + Dec 3, 2025: Add missing AI learning fields WITH to_native() conversion
                primary_pattern=primary_pattern_value,
                ai_confidence=to_native(token_data.get('ai_confidence')),
                conviction_score=int(to_native(token_data.get('conviction_score'), 0)) if token_data.get('conviction_score') is not None else None,
                entry_confidence=to_native(token_data.get('entry_confidence')),
                momentum_score=to_native(token_data.get('momentum_score') or token_data.get('price_momentum')),
                volatility=volatility_val,  # 🔥 FIX Dec 12: Use real volatility from pattern_analysis
                lifecycle_stage=str(token_data.get('lifecycle_stage')) if token_data.get('lifecycle_stage') else None,
                peak_distance_pct=peak_dist_val,  # 🔥 FIX Dec 12: Use real peak_distance from pattern_analysis
                h1_change=to_native(token_data.get('h1_change') or token_data.get('price_change_1h')),
                volume_profile=str(token_data.get('volume_profile') or token_data.get('volume_trend', '')) if token_data.get('volume_profile') or token_data.get('volume_trend') else None,
                signal_category=str(token_data.get('signal_category')) if token_data.get('signal_category') else None,
                
                # Also add token_name
                token_name=str(token_data.get('name', '')),
                
                # 🆕 Social metrics (Dec 5, 2025) - For AI learning
                social_score=to_native(token_data.get('social_score')),
                tweet_count=int(to_native(token_data.get('tweet_count'), 0)) if token_data.get('tweet_count') is not None else None,
                unique_users=int(to_native(token_data.get('unique_users'), 0)) if token_data.get('unique_users') is not None else None,
                
                # 🆕 Dec 9, 2025: NEW AI learning sub-factors (expanding from 22 to 25)
                # Note: Check both token_data AND pattern_analysis since values may come from different sources
                whale_activity_tier=str(token_data.get('whale_activity_tier') or pattern_analysis.get('whale_activity_tier')) if (token_data.get('whale_activity_tier') or pattern_analysis.get('whale_activity_tier')) else None,
                whale_buy_ratio=to_native(token_data.get('whale_buy_ratio') or pattern_analysis.get('whale_buy_ratio')),
                dex_pair_count=int(to_native(token_data.get('dex_pair_count') or pattern_analysis.get('dex_pair_count'), 0)) if (token_data.get('dex_pair_count') or pattern_analysis.get('dex_pair_count')) is not None else None,
                price_velocity_h1=velocity_h1_val,  # 🔥 FIX Dec 12: Use real velocity from pattern_analysis
                price_velocity_h6=velocity_h6_val,  # 🔥 FIX Dec 12: Use real velocity from pattern_analysis
                
                # 🆕 Dec 12, 2025: NEW Market category columns for full 25-factor AI learning
                entry_market_cap=to_native(token_data.get('market_cap')),
                entry_liquidity=to_native(token_data.get('liquidity')),
                entry_volume_5m=to_native(token_data.get('volume_5min') or token_data.get('volume_5m')),
                
                # 🆕 Dec 12, 2025: NEW Security category columns for full 25-factor AI learning
                holder_concentration=to_native(token_data.get('holder_concentration') or token_data.get('top_holder_pct')),
                lp_lock_pct=to_native(token_data.get('lp_lock_pct') or token_data.get('liquidity_locked_pct')),
                wallet_cluster_risk=str(token_data.get('wallet_cluster_risk') or token_data.get('cluster_risk')) if (token_data.get('wallet_cluster_risk') or token_data.get('cluster_risk')) else None,
                
                # 🆕 Dec 12, 2025: NEW granular sub-classifications for better AI discrimination
                trend_sub=str(pattern_analysis.get('trend_sub')) if pattern_analysis.get('trend_sub') else None,
                lifecycle_sub=str(pattern_analysis.get('lifecycle_sub')) if pattern_analysis.get('lifecycle_sub') else None,
                
                # 🆕 Dec 26, 2025: Diagonal trendline analysis for AI learning
                # These fields come from chart_analyzer.analyze_diagonal_trendlines() via token_data or pattern_analysis
                diagonal_pressure=to_native(token_data.get('diagonal_pressure') or pattern_analysis.get('diagonal_pressure')),
                descending_resistance=bool(token_data.get('descending_resistance') or pattern_analysis.get('descending_resistance')) if (token_data.get('descending_resistance') is not None or pattern_analysis.get('descending_resistance') is not None) else None,
                descending_resistance_slope=to_native(token_data.get('descending_resistance_slope') or pattern_analysis.get('descending_resistance_slope')),
                ascending_support=bool(token_data.get('ascending_support') or pattern_analysis.get('ascending_support')) if (token_data.get('ascending_support') is not None or pattern_analysis.get('ascending_support') is not None) else None,
                ascending_support_slope=to_native(token_data.get('ascending_support_slope') or pattern_analysis.get('ascending_support_slope')),
                diagonal_breakout_type=str(token_data.get('diagonal_breakout_type') or pattern_analysis.get('diagonal_breakout_type')) if (token_data.get('diagonal_breakout_type') or pattern_analysis.get('diagonal_breakout_type')) else None,
                resistance_proximity=str(token_data.get('resistance_proximity') or pattern_analysis.get('resistance_proximity')) if (token_data.get('resistance_proximity') or pattern_analysis.get('resistance_proximity')) else None,
                support_proximity=str(token_data.get('support_proximity') or pattern_analysis.get('support_proximity')) if (token_data.get('support_proximity') or pattern_analysis.get('support_proximity')) else None,
                
                # Outcome tracking (updated later by exit system)
                final_roi=None,
                max_roi=None,
                was_profitable=None,
                hit_target=None,
                was_rug=None
            )
            
            db_session.add(entry_pattern)
            db_session.flush()  # 🔥 FIX: Use flush() not commit() to prevent retry-wrapper conflicts
            
            # 🔥 FIX Dec 12, 2025: Enhanced logging to verify REAL technical values are being saved
            logger.info(f"✅ Saved entry pattern to database: {pattern_analysis.get('primary_pattern')} ({primary_signal}, signal_id={signal_id})")
            logger.info(f"   📊 REAL TECHNICALS: RSI={rsi_val:.1f}, entry_position={pattern_analysis.get('entry_position', 'mid_range')}")
            logger.info(f"   📊 S/R distances: support={pattern_analysis.get('distance_from_support_pct', 0):.1f}%, resistance={pattern_analysis.get('distance_from_resistance_pct', 0):.1f}%")
            logger.info(f"   📊 Peak/Velocity: peak_dist={peak_dist_val:.1f}%, velocity_h1={velocity_h1_val:.2f}%")
            
            # 🆕 Dec 26, 2025: Log diagonal trendline data for AI learning verification
            diagonal_pressure_val = token_data.get('diagonal_pressure') or pattern_analysis.get('diagonal_pressure')
            if diagonal_pressure_val is not None:
                logger.info(f"   📐 Diagonal: pressure={diagonal_pressure_val:.2f}, desc_res={token_data.get('descending_resistance')}, asc_sup={token_data.get('ascending_support')}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to save entry pattern to database: {e}", exc_info=True)
            try:
                db_session.rollback()
            except:
                pass
            return False
    
    def save_exit_pattern_to_database(self, pattern_analysis: Dict, exit_data: Dict, db_session) -> bool:
        """
        Save exit chart patterns to database for AI learning.
        🔥 FIX: Uses caller's transaction - does NOT commit (to avoid nested commits)
        
        Args:
            pattern_analysis: Chart pattern analysis from Exit AI
            exit_data: Exit signal data (token info, ROI, exit type, etc.)
            db_session: SQLAlchemy database session (MUST be in active transaction)
            
        Returns:
            bool: True if saved successfully
        """
        try:
            if not pattern_analysis:
                logger.debug(f"No pattern analysis to save for exit signal")
                return False
            
            # Import here to avoid circular dependency
            from models import ExitChartPatterns
            
            # Get primary signal (bullish/bearish/neutral)
            primary_signal = pattern_analysis.get('primary_signal', 'neutral')
            
            # 🔥 FIX: Map exit_data fields to model schema correctly
            # Extract pattern data matching ExitChartPatterns model
            exit_pattern = ExitChartPatterns(
                # Token identification
                token_address=exit_data.get('address', ''),
                token_symbol=exit_data.get('symbol', ''),
                exit_timestamp=datetime.utcnow(),
                exit_type=exit_data.get('exit_type', 'UNKNOWN'),
                
                # ROI context at exit
                roi_at_exit=exit_data.get('roi_at_exit', 0.0),
                max_roi_before_exit=exit_data.get('max_roi_pct', 0.0),
                drawdown_from_peak=exit_data.get('drawdown_from_peak', 0.0),
                
                # Candlestick patterns
                candlestick_pattern=pattern_analysis.get('primary_pattern', 'none'),
                candlestick_signal=primary_signal,
                candlestick_confidence=pattern_analysis.get('confidence', 0.5),
                
                # Chart formations (if available)
                chart_formation=pattern_analysis.get('chart_formation', None),
                formation_signal=primary_signal,
                formation_confidence=pattern_analysis.get('formation_confidence', 0.5),
                
                # Technical indicators
                rsi=pattern_analysis.get('rsi', 50.0),
                rsi_signal='oversold' if pattern_analysis.get('rsi', 50) < 30 else ('overbought' if pattern_analysis.get('rsi', 50) > 70 else 'neutral'),
                trend_direction=pattern_analysis.get('trend_direction', 'neutral'),
                trend_strength=pattern_analysis.get('trend_strength', 0.5),
                momentum_score=pattern_analysis.get('momentum', 0.5),
                
                # Support/Resistance at exit
                support_level=pattern_analysis.get('support_level', 0.0),
                resistance_level=pattern_analysis.get('resistance_level', 0.0),
                exit_position=pattern_analysis.get('exit_position', 'mid_range'),
                
                # Reversal signals
                reversal_signals_count=pattern_analysis.get('reversal_signals_count', 0),
                reversal_risk=pattern_analysis.get('reversal_risk', 'low'),
                multi_timeframe_reversal=pattern_analysis.get('multi_timeframe_reversal', False),
                
                # Volume at exit
                volume_trend=pattern_analysis.get('volume_trend', 'stable'),
                volume_spike=pattern_analysis.get('volume_spike', False),
                
                # Outcome tracking (updated later by passive learning)
                final_roi_7d=None,
                max_roi_after_exit=None,
                was_good_exit=None,
                should_have_held_longer=None
            )
            
            # 🔥 FIX: Add to session but DON'T commit (let caller commit to avoid nested commits)
            db_session.add(exit_pattern)
            # Caller will commit the transaction
            
            logger.info(f"✅ Added exit pattern to session: {pattern_analysis.get('primary_pattern')} ({primary_signal}, exit_type={exit_data.get('exit_type')})")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to add exit pattern to session: {e}", exc_info=True)
            return False

# Global instance - MUST be initialized in start_bot.py after app context is ready
super_ai = None

def get_super_ai():
    """
    Get SuperAI instance - MUST be initialized first by calling initialize_super_ai()
    in start_bot.py after Flask app context is entered.
    """
    global super_ai
    
    if super_ai is None:
        raise RuntimeError("SuperAI not initialized! Call initialize_super_ai() first from start_bot.py")
    
    return super_ai

def initialize_super_ai():
    """
    Initialize SuperAI with database session.
    MUST be called from start_bot.py inside Flask app context.
    Sets the global super_ai instance for use by all modules.
    """
    global super_ai
    
    if super_ai is not None:
        logger.warning("⚠️ SuperAI already initialized, skipping re-initialization")
        return super_ai
    
    # Initialize with database session
    try:
        from models import db, app
        # Verify we're in app context
        if not hasattr(app, 'app_context'):
            raise RuntimeError("Flask app not properly initialized")
        
        # Create SuperAI with database session for learning from production data  
        super_ai = SuperAIEngine(db_session=db.session)
        logger.info("✅ SuperAI initialized with database session for AI learning")
        
        # 🆕 FIX (Nov 29, 2025): Support onboarding mode with empty database
        if len(super_ai.historical_data) == 0:
            logger.info("🚀 [ONBOARDING MODE] Starting fresh with empty database")
            logger.info("📊 AI will approve tokens based on analysis - first ~50 will build learning baseline")
        else:
            logger.info(f"📚 Loaded {len(super_ai.historical_data)} historical patterns from database")
            
    except Exception as e:
        logger.error(f"❌ Could not initialize SuperAI with database session: {e}", exc_info=True)
        # 🔥 GOLDEN RULE (Dec 25, 2025): NEVER use fallback without production database
        # AI MUST have access to real ROI data to make meaningful predictions
        raise RuntimeError(f"GOLDEN RULE VIOLATION: SuperAI requires production database connection. Error: {e}")
    
    return super_ai
