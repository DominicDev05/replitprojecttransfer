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
2. Implements DUAL SIGNAL TYPES:
   - BUY signals (≥60% confidence): AI explains WHY it's bullish
   - LEARNING signals (30-59% confidence): "APPROVED FOR DATA LEARNING" - builds historical database
3. Solves data sparsity problem by collecting data from borderline tokens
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

class SuperAIEngine:
    """Unified AI engine for memecoin analysis with dual signal generation"""
    
    def __init__(self, db_session=None):
        self.historical_data = []
        self.learning_data_dir = Path("ai_learning")
        self.learning_data_dir.mkdir(exist_ok=True)
        self.db_session = db_session
        
        # Load all historical data from database (preferred) and JSON (fallback)
        self._load_all_historical_data()
        
        logger.info("🚀 Super AI Engine initialized - UNIFIED INTELLIGENCE ACTIVE")
        logger.info(f"📚 Loaded {len(self.historical_data)} historical patterns for analysis")
    
    def _load_all_historical_data(self):
        """Load all available historical data from database (preferred) and JSON (fallback)"""
        all_signals = []
        db_records_loaded = 0
        
        try:
            # PRIMARY SOURCE: Load from token_performance database table
            if self.db_session:
                try:
                    from models import TokenPerformance
                    
                    # Query all completed trades from token_performance
                    completed_trades = self.db_session.query(TokenPerformance).filter(
                        TokenPerformance.total_roi_pct.isnot(None)  # Has completed ROI calculation
                    ).all()
                    
                    for trade in completed_trades:
                        # Calculate age at entry from timestamp
                        age_hours = trade.entry_age_hours if trade.entry_age_hours else 12.0  # Default if missing
                        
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
                            'final_roi': trade.total_roi_pct or 0,
                            'max_roi': trade.max_roi_pct or 0,
                            'was_profitable': (trade.total_roi_pct or 0) > 0,
                            'hours_held': trade.total_time_held_hours or 0,
                            'outcome_category': trade.outcome_category,
                            'data_source': 'database'
                        }
                        all_signals.append(signal)
                        db_records_loaded += 1
                    
                    logger.info(f"✅ [DATABASE] Loaded {db_records_loaded} historical trades from token_performance table")
                    
                except Exception as e:
                    logger.warning(f"⚠️ Could not load from database: {e}. Falling back to JSON.")
            
            # FALLBACK SOURCE: Load from AI learning outcomes JSON
            outcomes_file = self.learning_data_dir / "buy_outcomes.json"
            if outcomes_file.exists():
                with open(outcomes_file, 'r') as f:
                    outcomes = json.load(f)
                    if isinstance(outcomes, list):
                        json_loaded = 0
                        for outcome in outcomes:
                            # Skip if already loaded from database (check by token_address)
                            token_addr = outcome.get('token_address', '')
                            if token_addr and any(s.get('token_address') == token_addr for s in all_signals):
                                continue  # Skip duplicates
                            
                            signal = {
                                'token_name': outcome.get('token_name', ''),
                                'token_symbol': outcome.get('token_symbol', ''),
                                'token_address': token_addr,
                                'market_cap': outcome.get('entry_market_cap', 0),
                                'liquidity': outcome.get('entry_liquidity', 0),
                                'social_score': outcome.get('social_score', 50),
                                'age_hours': outcome.get('hours_held', 12),  # Use hours_held as proxy
                                'tweet_count': 0,  # Not available in old JSON
                                'unique_users': 0,  # Not available in old JSON
                                'volume_24h': 0,  # Not available in old JSON
                                'final_roi': outcome.get('final_roi', 0),
                                'max_roi': outcome.get('max_roi', 0),
                                'was_profitable': outcome.get('was_profitable', False),
                                'hours_held': outcome.get('hours_held', 0),
                                'data_source': 'json_fallback'
                            }
                            all_signals.append(signal)
                            json_loaded += 1
                        
                        if json_loaded > 0:
                            logger.info(f"📄 [JSON FALLBACK] Loaded {json_loaded} additional historical trades from buy_outcomes.json")
            
            self.historical_data = all_signals
            logger.info(f"📊 TOTAL: {len(all_signals)} historical patterns loaded ({db_records_loaded} from DB, {len(all_signals) - db_records_loaded} from JSON)")
            
            if db_records_loaded == 0 and len(all_signals) > 0:
                logger.warning("⚠️ WARNING: All data loaded from JSON fallback. Database should be primary source for best AI learning.")
            
        except Exception as e:
            logger.error(f"❌ Error loading historical data: {e}", exc_info=True)
            self.historical_data = []
    
    def calculate_fundamental_strength(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate fundamental strength score (0-5) based on social, community, and liquidity metrics.
        
        Tiers:
        - Low: <2.0
        - Medium: 2.0-3.5
        - High: ≥3.5
        
        Returns dict with fundamental_strength, tier, and breakdown
        """
        try:
            # Social Metrics (0-2 points)
            tweet_count = token_data.get('tweet_count', 0)
            unique_users = token_data.get('unique_users', 0)
            avg_engagement = token_data.get('avg_engagement', 0)
            
            social_score = 0.0
            if tweet_count >= 30:
                social_score += 0.8
            elif tweet_count >= 20:
                social_score += 0.5
            elif tweet_count >= 10:
                social_score += 0.3
            
            if unique_users >= 20:
                social_score += 0.6
            elif unique_users >= 15:
                social_score += 0.4
            elif unique_users >= 10:
                social_score += 0.2
            
            if avg_engagement >= 500:
                social_score += 0.6
            elif avg_engagement >= 300:
                social_score += 0.4
            elif avg_engagement >= 150:
                social_score += 0.2
            
            social_score = min(2.0, social_score)  # Cap at 2.0
            
            # Community Metrics (0-2 points)
            holder_count = token_data.get('holder_count', 0)
            top_holder_pct = token_data.get('top_holder_pct', 100)
            has_narrative = bool(token_data.get('narrative_match', False))
            engagement_ratio = token_data.get('engagement_ratio', 0)
            
            community_score = 0.0
            if holder_count >= 100:
                community_score += 0.6
            elif holder_count >= 50:
                community_score += 0.4
            elif holder_count >= 25:
                community_score += 0.2
            
            if top_holder_pct < 20:
                community_score += 0.6
            elif top_holder_pct < 30:
                community_score += 0.4
            elif top_holder_pct < 40:
                community_score += 0.2
            
            if has_narrative:
                community_score += 0.4
            
            if engagement_ratio >= 30:
                community_score += 0.4
            elif engagement_ratio >= 20:
                community_score += 0.2
            
            community_score = min(2.0, community_score)  # Cap at 2.0
            
            # Liquidity Metrics (0-1 point)
            liquidity = token_data.get('liquidity', 0)
            market_cap = token_data.get('market_cap', 0)
            volume_24h = token_data.get('volume_24h', 0)
            
            liquidity_score = 0.0
            if liquidity >= 50000:
                liquidity_score += 0.4
            elif liquidity >= 30000:
                liquidity_score += 0.3
            elif liquidity >= 15000:
                liquidity_score += 0.2
            
            if market_cap > 0:
                liq_mc_ratio = liquidity / market_cap
                if liq_mc_ratio >= 0.3:
                    liquidity_score += 0.3
                elif liq_mc_ratio >= 0.2:
                    liquidity_score += 0.2
                elif liq_mc_ratio >= 0.1:
                    liquidity_score += 0.1
            
            if volume_24h >= 100000:
                liquidity_score += 0.3
            elif volume_24h >= 50000:
                liquidity_score += 0.2
            elif volume_24h >= 25000:
                liquidity_score += 0.1
            
            liquidity_score = min(1.0, liquidity_score)  # Cap at 1.0
            
            # Total Fundamental Strength (0-5)
            fundamental_strength = social_score + community_score + liquidity_score
            
            # Classify tier
            if fundamental_strength >= 3.5:
                tier = "HIGH"
            elif fundamental_strength >= 2.0:
                tier = "MEDIUM"
            else:
                tier = "LOW"
            
            result = {
                'fundamental_strength': round(fundamental_strength, 2),
                'tier': tier,
                'social_score_component': round(social_score, 2),
                'community_score_component': round(community_score, 2),
                'liquidity_score_component': round(liquidity_score, 2)
            }
            
            logger.info(f"💪 Fundamental Strength: {fundamental_strength:.2f}/5.0 ({tier}) - "
                       f"Social={social_score:.2f}, Community={community_score:.2f}, Liquidity={liquidity_score:.2f}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error calculating fundamental strength: {e}")
            return {
                'fundamental_strength': 2.5,
                'tier': "MEDIUM",
                'social_score_component': 0.0,
                'community_score_component': 0.0,
                'liquidity_score_component': 0.0
            }
    
    def classify_momentum_recovery(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Classify momentum state using 3-sample trend analysis instead of single snapshot.
        
        Detects:
        - rising: Consistent upward momentum
        - pullback_reclaim: Dip followed by recovery (tutu pattern)
        - flat: Sideways price action
        - dumping: Continued decline (sob/crashout pattern)
        
        Returns momentum_state and supporting data
        """
        try:
            # Get multi-timeframe price changes
            price_change_m5 = token_data.get('price_change_5min_pct', 0)  # 5-minute
            price_change_h1 = token_data.get('price_change_h1', 0)        # 1-hour
            price_change_h4 = token_data.get('price_change_h4', 0)        # 4-hour
            
            # Get volume data
            volume_5min = float(token_data.get('volume_5min', 0))
            volume_24h = token_data.get('volume_24h', 1)
            avg_5min_volume = volume_24h / 288 if volume_24h > 0 else 0
            volume_pulse = volume_5min / avg_5min_volume if avg_5min_volume > 0 else 0
            
            # Get support context if available
            support_confidence = token_data.get('support_confidence', 0.5)
            support_validation = token_data.get('support_validation', 'UNKNOWN')
            
            # 3-Sample Trend Analysis
            # Sample 1: Long-term (4h) - where did we come from?
            # Sample 2: Mid-term (1h) - recent trend direction
            # Sample 3: Short-term (5min) - current momentum
            
            momentum_state = None
            confidence = 0.5
            
            # Pattern 1: RISING - Consistent upward momentum
            if price_change_m5 > 3 and price_change_h1 > 0 and volume_pulse >= 0.4:
                momentum_state = "rising"
                confidence = 0.8
                pattern = "Strong uptrend across timeframes with volume confirmation"
            
            # Pattern 2: PULLBACK_RECLAIM - Dip then recovery (TUTU PATTERN)
            # Key: Recent dip but showing recovery signs with support holding
            elif (price_change_m5 < 0 and price_change_h1 < -5 and  # Recent dip
                  support_confidence >= 0.4 and  # Support holding
                  volume_pulse >= 0.4):  # Volume on potential bounce
                momentum_state = "pullback_reclaim"
                confidence = 0.6
                pattern = "Pullback to support with volume - potential bounce setup"
            
            # Pattern 2b: V-Shaped Recovery (short dip, quick recovery)
            elif (price_change_m5 > 0 and price_change_h1 < -10 and price_change_h1 > -40 and
                  volume_pulse >= 0.6):  # Strong volume on recovery
                momentum_state = "pullback_reclaim"
                confidence = 0.7
                pattern = "V-shaped recovery from pullback with strong volume"
            
            # Pattern 3: DUMPING - Consistent downward pressure (SOB/CRASHOUT PATTERN)
            elif (price_change_m5 <= 0 and price_change_h1 < -15 and
                  support_validation in ["SUPPORT_BREAKDOWN", "AT_SUPPORT"] and
                  volume_pulse < 0.3):  # Low volume = no buying interest
                momentum_state = "dumping"
                confidence = 0.9
                pattern = "Continued decline with support breakdown - avoid"
            
            # Pattern 3b: Death Spiral
            elif price_change_h1 < -40 or price_change_h4 < -60:
                momentum_state = "dumping"
                confidence = 0.95
                pattern = "Death spiral - massive decline across timeframes"
            
            # Pattern 4: FLAT - Sideways consolidation
            elif abs(price_change_m5) < 2 and abs(price_change_h1) < 10:
                momentum_state = "flat"
                confidence = 0.7
                pattern = "Sideways price action - consolidation"
            
            # Pattern 5: Weak Bounce Attempt (classify as flat or dumping)
            elif price_change_m5 > 0 and price_change_h1 < -20:
                if support_confidence < 0.3:
                    momentum_state = "dumping"
                    confidence = 0.7
                    pattern = "Weak bounce attempt after major decline - likely to fail"
                else:
                    momentum_state = "flat"
                    confidence = 0.6
                    pattern = "Weak bounce after decline - wait for confirmation"
            
            # Default: Classify based on 5-min trend if no clear pattern
            else:
                if price_change_m5 > 0:
                    momentum_state = "rising"
                    confidence = 0.5
                    pattern = "Slight positive momentum"
                else:
                    momentum_state = "dumping"
                    confidence = 0.6
                    pattern = "Negative momentum without recovery signs"
            
            result = {
                'momentum_state': momentum_state,
                'momentum_confidence': round(confidence, 2),
                'momentum_pattern': pattern,
                'price_trend_5min': price_change_m5,
                'price_trend_1h': price_change_h1,
                'price_trend_4h': price_change_h4,
                'volume_pulse': round(volume_pulse, 2),
                'support_confidence': support_confidence
            }
            
            logger.info(f"🎯 Momentum State: {momentum_state.upper()} (confidence={confidence:.2f}) - {pattern}")
            logger.info(f"🎯 Trends: 5min={price_change_m5:.1f}%, 1h={price_change_h1:.1f}%, 4h={price_change_h4:.1f}%, vol_pulse={volume_pulse:.1f}x")
            
            return result
            
        except Exception as e:
            logger.error(f"Error classifying momentum recovery: {e}")
            return {
                'momentum_state': 'flat',
                'momentum_confidence': 0.5,
                'momentum_pattern': 'Error in classification',
                'price_trend_5min': 0,
                'price_trend_1h': 0,
                'price_trend_4h': 0,
                'volume_pulse': 0,
                'support_confidence': 0.5
            }
    
    def analyze_token(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Main analysis function - returns comprehensive AI analysis with signal type
        
        Returns:
        - signal_type: "BUY" or "LEARNING" or "REJECT"
        - confidence: 0-100%
        - ai_reasoning: Detailed explanation
        - category: High confidence category for BUY signals
        """
        try:
            token_name_display = token_data.get('name', 'Unknown')
            logger.info(f"🧠 [SUPER AI START] Analyzing: {token_name_display}")
            
            # Extract features
            market_cap = token_data.get('market_cap', 0)
            liquidity = token_data.get('liquidity', 0)
            social_score = token_data.get('social_score', 50)
            age_hours = token_data.get('age_hours', 24)
            token_name = token_data.get('name', '').lower()
            volume_24h = token_data.get('volume_24h', 0)
            tweet_count = token_data.get('tweet_count', 0)
            unique_users = token_data.get('unique_users', 0)
            
            # 🔥 CRITICAL LOGGING: Input features for pattern matching verification
            logger.info(f"📊 [SUPER AI INPUT] MC=${market_cap:,.0f}, Liq=${liquidity:,.0f}, Social={social_score}, Age={age_hours:.1f}h")
            logger.info(f"📊 [SUPER AI INPUT] Volume24h=${volume_24h:,.0f}, Tweets={tweet_count}, Users={unique_users}")
            
            # 🎯 USER-DRIVEN CONTEXT-AWARE ENTRY SYSTEM
            # User feedback: "Dips are normal! We need strong fundamentals so we don't bail on our thesis."
            # "Always check for support when entering!"
            
            # Calculate fundamental strength (social + community + liquidity)
            fundamental_data = self.calculate_fundamental_strength(token_data)
            fundamental_strength = fundamental_data['fundamental_strength']
            fundamental_tier = fundamental_data['tier']
            
            # Classify momentum state (rising, pullback_reclaim, flat, dumping)
            momentum_data = self.classify_momentum_recovery(token_data)
            momentum_state = momentum_data['momentum_state']
            momentum_confidence = momentum_data['momentum_confidence']
            volume_pulse = momentum_data['volume_pulse']
            
            # Get support analysis (from chart_analyzer)
            support_confidence = token_data.get('support_confidence', 0.5)
            support_validation = token_data.get('support_validation', 'UNKNOWN')
            
            # Context-Aware Decision Logic
            should_reject = False
            reject_reason = ""
            
            # Tier-Based Momentum Requirements
            if fundamental_tier == "LOW":
                # Low fundamentals: STRICT - require rising momentum only
                if momentum_state != "rising":
                    should_reject = True
                    reject_reason = f"Low fundamentals ({fundamental_strength:.1f}/5.0) require RISING momentum, but token is {momentum_state.upper()}"
                    logger.warning(f"❌ [CONTEXT GATE] {token_name_display} - {reject_reason}")
            
            elif fundamental_tier == "MEDIUM":
                # Medium fundamentals: BALANCED - allow pullback if support holds
                if momentum_state == "dumping":
                    should_reject = True
                    reject_reason = f"Medium fundamentals ({fundamental_strength:.1f}/5.0) cannot overcome DUMPING momentum"
                    logger.warning(f"❌ [CONTEXT GATE] {token_name_display} - {reject_reason}")
                elif momentum_state == "pullback_reclaim" and support_confidence < 0.6:
                    should_reject = True
                    reject_reason = f"Medium fundamentals allow pullback ONLY with strong support (have {support_confidence:.2f}, need ≥0.6)"
                    logger.warning(f"❌ [CONTEXT GATE] {token_name_display} - {reject_reason}")
                elif momentum_state == "flat" and support_validation == "SUPPORT_BREAKDOWN":
                    should_reject = True
                    reject_reason = f"Support breakdown detected - unsafe entry even with medium fundamentals"
                    logger.warning(f"❌ [CONTEXT GATE] {token_name_display} - {reject_reason}")
            
            elif fundamental_tier == "HIGH":
                # High fundamentals: FLEXIBLE - allow dips with strong conviction
                if momentum_state == "dumping" and support_validation == "SUPPORT_BREAKDOWN":
                    should_reject = True
                    reject_reason = f"Support breakdown - even high fundamentals ({fundamental_strength:.1f}/5.0) can't save it"
                    logger.warning(f"❌ [CONTEXT GATE] {token_name_display} - {reject_reason}")
                elif momentum_state in ["pullback_reclaim", "flat"] and volume_pulse < 0.4:
                    should_reject = True
                    reject_reason = f"High fundamentals allow dips BUT need volume confirmation (have {volume_pulse:.2f}x, need ≥0.4x)"
                    logger.warning(f"❌ [CONTEXT GATE] {token_name_display} - {reject_reason}")
            
            # Death spiral protection (applies to all tiers)
            price_change_h1 = token_data.get('price_change_h1', 0)
            if price_change_h1 < -50:
                should_reject = True
                reject_reason = f"Death spiral detected ({price_change_h1:.1f}% in 1h) - fundamentals irrelevant"
                logger.warning(f"❌ [CONTEXT GATE] {token_name_display} - {reject_reason}")
            
            # Age gate (still enforce freshness)
            if age_hours > 6:
                should_reject = True
                reject_reason = f"Too old ({age_hours:.1f}h > 6h) - early pump opportunity likely missed"
                logger.warning(f"❌ [CONTEXT GATE] {token_name_display} - {reject_reason}")
            
            # Execute rejection if needed
            if should_reject:
                return {
                    'signal_type': 'REJECT',
                    'confidence': 20.0,
                    'ai_reasoning': reject_reason,
                    'category': 'CONTEXT_FILTERED',
                    'fundamental_strength': fundamental_strength,
                    'fundamental_tier': fundamental_tier,
                    'momentum_state': momentum_state,
                    'support_confidence': support_confidence,
                    'pattern_match_count': 0,
                    'historical_win_rate': 0
                }
            
            # Token passed context-aware gates!
            logger.info(f"✅ [CONTEXT PASS] {token_name_display} - Fundamentals={fundamental_tier} ({fundamental_strength:.1f}/5), "
                       f"Momentum={momentum_state.upper()}, Support={support_confidence:.2f}")
            
            # Base confidence starts at 50% (neutral)
            confidence = 50.0
            confidence_factors = []
            
            # 🎯 MOMENTUM SCORING: Reward active momentum (positive 5min price change + volume)
            if price_change_5min_pct > 5:
                boost = 15
                confidence += boost
                confidence_factors.append(f"+{boost}% (strong 5min momentum +{price_change_5min_pct:.1f}%)")
            elif price_change_5min_pct > 0:
                boost = 8
                confidence += boost
                confidence_factors.append(f"+{boost}% (positive 5min momentum +{price_change_5min_pct:.1f}%)")
            elif price_change_5min_pct < -3:
                penalty = 12
                confidence -= penalty
                confidence_factors.append(f"-{penalty}% (weak 5min momentum {price_change_5min_pct:.1f}%)")
            
            # Age freshness bonus (favor <4h tokens)
            if age_hours <= 2:
                boost = 8
                confidence += boost
                confidence_factors.append(f"+{boost}% (very fresh token {age_hours:.1f}h)")
            elif age_hours <= 4:
                boost = 4
                confidence += boost
                confidence_factors.append(f"+{boost}% (fresh token {age_hours:.1f}h)")
            elif age_hours > 8:
                penalty = 8
                confidence -= penalty
                confidence_factors.append(f"-{penalty}% (aging token {age_hours:.1f}h)")
            
            # === SOCIAL SCORE BOOST (0-20%) ===
            if social_score >= 80:
                boost = 20
                confidence += boost
                confidence_factors.append(f"+{boost}% (viral social activity)")
            elif social_score >= 60:
                boost = 12
                confidence += boost
                confidence_factors.append(f"+{boost}% (strong social presence)")
            elif social_score >= 40:
                boost = 5
                confidence += boost
                confidence_factors.append(f"+{boost}% (moderate social activity)")
            elif social_score < 25:
                penalty = 15
                confidence -= penalty
                confidence_factors.append(f"-{penalty}% (weak social engagement)")
            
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
            pattern_result = self._find_similar_patterns(token_data)
            
            # 🔥 CRITICAL LOGGING: Pattern matching results for verification
            matched_count = pattern_result.get('matched_count', 0)
            win_rate = pattern_result.get('win_rate', 0)
            logger.info(f"🔍 [PATTERN MATCH] Found {matched_count} similar patterns, Win rate: {win_rate:.1%}")
            
            if matched_count > 0:
                if win_rate >= 0.6:  # 60%+ win rate
                    boost = 25
                    confidence += boost
                    confidence_factors.append(f"+{boost}% (similar patterns won {win_rate:.0%})")
                    logger.info(f"✅ [PATTERN MATCH] High win rate → +{boost}% confidence boost")
                elif win_rate >= 0.4:
                    boost = 15
                    confidence += boost
                    confidence_factors.append(f"+{boost}% (moderate pattern match {win_rate:.0%})")
                    logger.info(f"⚠️ [PATTERN MATCH] Moderate win rate → +{boost}% confidence boost")
                else:
                    penalty = 10
                    confidence -= penalty
                    confidence_factors.append(f"-{penalty}% (similar patterns failed {win_rate:.0%})")
                    logger.warning(f"❌ [PATTERN MATCH] Low win rate → -{penalty}% confidence penalty")
            else:
                # No historical patterns - use fallback heuristics
                logger.warning(f"⚠️ [PATTERN MATCH] No similar patterns found → Using fallback scoring")
                fallback_score = self._calculate_fallback_score(token_data)
                if fallback_score > 0:
                    confidence += fallback_score
                    confidence_factors.append(f"+{fallback_score:.0f}% (fallback heuristics - no pattern data)")
            
            # === CHART PATTERN ANALYSIS (0-20%) ===
            chart_patterns = self._analyze_chart_patterns(token_data)
            if chart_patterns:
                pattern_signal = chart_patterns.get('primary_signal', 'neutral')
                pattern_confidence = chart_patterns.get('confidence', 0)
                
                if pattern_signal == 'bullish' and pattern_confidence >= 0.7:
                    boost = 20
                    confidence += boost
                    patterns_list = ', '.join([p['pattern'] for p in chart_patterns.get('patterns', [])])
                    confidence_factors.append(f"+{boost}% (bullish chart patterns: {patterns_list})")
                elif pattern_signal == 'bullish' and pattern_confidence >= 0.5:
                    boost = 12
                    confidence += boost
                    patterns_list = ', '.join([p['pattern'] for p in chart_patterns.get('patterns', [])])
                    confidence_factors.append(f"+{boost}% (moderate bullish patterns: {patterns_list})")
                elif pattern_signal == 'bearish' and pattern_confidence >= 0.7:
                    penalty = 20
                    confidence -= penalty
                    patterns_list = ', '.join([p['pattern'] for p in chart_patterns.get('patterns', [])])
                    confidence_factors.append(f"-{penalty}% (bearish chart patterns: {patterns_list})")
                elif pattern_signal == 'bearish' and pattern_confidence >= 0.5:
                    penalty = 12
                    confidence -= penalty
                    patterns_list = ', '.join([p['pattern'] for p in chart_patterns.get('patterns', [])])
                    confidence_factors.append(f"-{penalty}% (moderate bearish patterns: {patterns_list})")
            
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
            
            # 🎯 ARCHITECT FIX #3: WASH TRADING + ISOLATED SPIKE DETECTION
            # === SUSPICIOUS PATTERNS (0-20%) ===
            if market_cap > 0 and volume_24h > 0:
                vol_mc_ratio = volume_24h / market_cap
                
                # Isolated spike detection: High volume but minimal price movement = wash trading
                volume_price_efficiency = abs(price_change_5min_pct) / (volume_5min / market_cap) if volume_5min > 0 and market_cap > 0 else 0
                is_isolated_spike = volume_5min > avg_5min_volume_rate * 5 and abs(price_change_5min_pct) < 3
                
                if vol_mc_ratio > 10:  # Extreme volume manipulation
                    penalty = 20
                    confidence -= penalty
                    confidence_factors.append(f"-{penalty}% (volume manipulation {vol_mc_ratio:.1f}x)")
                elif vol_mc_ratio > 5:
                    penalty = 10
                    confidence -= penalty
                    confidence_factors.append(f"-{penalty}% (suspicious volume {vol_mc_ratio:.1f}x)")
                
                # Wash trading: Isolated volume spikes without price movement
                if is_isolated_spike and age_hours > 4:
                    penalty = 15
                    confidence -= penalty
                    confidence_factors.append(f"-{penalty}% (isolated spike: ${volume_5min:,.0f} volume but only {price_change_5min_pct:.1f}% price move)")
                    logger.warning(f"⚠️ [WASH TRADING] {token_name_display}: Isolated spike detected (5min vol ${volume_5min:,.0f}, price {price_change_5min_pct:.1f}%)")
            
            # === PENALTY CAP: Max -40% total from penalties ===
            total_penalties = sum(abs(float(f.split('%')[0])) for f in confidence_factors if '-' in f)
            if total_penalties > 40:
                excess = total_penalties - 40
                confidence += excess
                confidence_factors.append(f"+{excess:.0f}% (penalty cap applied)")
            
            # Final confidence clamped to 0-100%
            final_confidence = max(0, min(100, confidence))
            
            # === CONVICTION ENFORCEMENT (≥9 requirement for BUY signals) ===
            # Calculate actual conviction score using adaptive conviction system
            # CRITICAL: No fallback allowed - if conviction fails, signal becomes LEARNING/REJECT
            conviction_score = 0
            conviction_failed = False
            try:
                from adaptive_conviction_system import AdaptiveConvictionSystem
                conviction_system = AdaptiveConvictionSystem()
                conviction_score, conviction_details = conviction_system.enhanced_conviction_scoring(token_data)
                logger.info(f"🎯 [CONVICTION] {token_data.get('name')} scored {conviction_score}/15 points")
            except Exception as e:
                # NO FALLBACK - conviction failure blocks BUY signals (downgrades to LEARNING)
                conviction_failed = True
                conviction_score = 0  # Force failure
                logger.error(f"🚨 [CONVICTION FAILURE] {token_data.get('name')} - Conviction system error, blocking BUY eligibility")
                logger.error(f"   Error: {str(e)}", exc_info=True)
                logger.error(f"   Result: Signal will be downgraded to LEARNING/REJECT to maintain quality gate")
            
            # === DETERMINE SIGNAL TYPE ===
            # Architect-optimized: 65% confidence for BUY BUT requires ≥9 conviction for quality gate
            # LEARNING signals (50-64% OR <9 conviction OR conviction failure) populate TokenPerformance
            # CRITICAL: Conviction failure blocks BUY eligibility regardless of confidence
            if conviction_failed:
                # CONVICTION SYSTEM FAILURE: Always downgrade to LEARNING (never BUY)
                signal_type = "LEARNING"
                category = "CONVICTION_FAILURE"
                ai_reasoning = f"AI confidence {final_confidence:.1f}% but conviction system unavailable. Downgraded to LEARNING to maintain quality gate. This signal will help improve conviction model reliability."
                logger.warning(f"⚠️ [CONVICTION FAILURE DOWNGRADE] {token_data.get('name')}: Conviction system error → Forced LEARNING")
            elif final_confidence >= 65 and conviction_score >= 9:
                signal_type = "BUY"
                category = self._determine_buy_category(final_confidence, token_data)
                ai_reasoning = self._generate_buy_reasoning(token_data, final_confidence, confidence_factors)
            elif final_confidence >= 65 and conviction_score < 9:
                # CONVICTION DOWNGRADE: High confidence but low conviction → LEARNING for data collection
                signal_type = "LEARNING"
                category = "CONVICTION_LEARNING"  # Special category for high-confidence low-conviction
                ai_reasoning = f"High AI confidence ({final_confidence:.1f}%) but conviction score {conviction_score}/15 below 9-point quality threshold. Collecting data to improve conviction model."
                logger.info(f"⬇️ [CONVICTION DOWNGRADE] {token_data.get('name')}: {final_confidence:.1f}% confidence but only {conviction_score}/15 conviction → LEARNING")
            elif final_confidence >= 50:
                signal_type = "LEARNING"
                category = "DATA_COLLECTION"
                ai_reasoning = self._generate_learning_reasoning(token_data, final_confidence, confidence_factors)
            else:
                signal_type = "REJECT"
                category = "TOO_RISKY"
                ai_reasoning = self._generate_rejection_reasoning(token_data, final_confidence, confidence_factors)
            
            result = {
                'signal_type': signal_type,
                'confidence': round(final_confidence, 1),
                'confidence_factors': confidence_factors,
                'ai_reasoning': ai_reasoning,
                'category': category,
                'pattern_match_count': pattern_result['matched_count'],
                'historical_win_rate': pattern_result.get('win_rate', 0),
                'ai_engine_version': 'super_ai_v1.0',
                'chart_pattern_analysis': chart_patterns  # For database persistence
            }
            
            # 🔥 CRITICAL LOGGING: Final decision breakdown for verification
            logger.info(f"🎯 [SUPER AI DECISION] {token_data.get('name')} → {signal_type} ({final_confidence:.1f}%)")
            logger.info(f"📋 [DECISION DETAILS] Category: {category}, Pattern Matches: {pattern_result['matched_count']}, Historical Win Rate: {pattern_result.get('win_rate', 0):.1%}")
            logger.info(f"🔧 [CONFIDENCE BREAKDOWN] All factors: {', '.join(confidence_factors)}")
            
            # Log threshold check result
            if signal_type == "BUY":
                logger.info(f"✅ [THRESHOLD CHECK] Confidence {final_confidence:.1f}% ≥ 65% AND Conviction {conviction_score}/15 ≥ 9 → BUY Signal APPROVED")
            elif signal_type == "LEARNING" and category == "CONVICTION_LEARNING":
                logger.info(f"⬇️ [CONVICTION DOWNGRADE] Confidence {final_confidence:.1f}% ≥ 65% BUT Conviction {conviction_score}/15 < 9 → LEARNING Signal")
            elif signal_type == "LEARNING":
                logger.info(f"📚 [THRESHOLD CHECK] Confidence {final_confidence:.1f}% (50%-64%) → LEARNING Signal for Data Collection")
            else:
                logger.warning(f"❌ [THRESHOLD CHECK] Confidence {final_confidence:.1f}% < 50% → Signal REJECTED")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ Super AI analysis failed: {e}", exc_info=True)
            return {
                'signal_type': 'REJECT',
                'confidence': 20.0,
                'ai_reasoning': f"Analysis failed: {str(e)}",
                'category': 'ERROR',
                'pattern_match_count': 0,
                'historical_win_rate': 0
            }
    
    def _find_similar_patterns(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """Find similar historical patterns with smart matching"""
        if not self.historical_data or len(self.historical_data) < 5:
            logger.debug(f"⚠️ PATTERN MATCH: Insufficient data ({len(self.historical_data) if self.historical_data else 0} records)")
            return {'matched_count': 0, 'win_rate': 0}
        
        target_mc = token_data.get('market_cap', 0)
        target_social = token_data.get('social_score', 50)
        target_liquidity = token_data.get('liquidity', 0)
        
        similar_tokens = []
        
        for hist in self.historical_data:
            hist_mc = hist.get('market_cap', 0)
            hist_social = hist.get('social_score', 50)
            hist_liq = hist.get('liquidity', 0)
            
            similarity_score = 0
            factors = 0
            
            # Market cap similarity (within 3x range) - HIGHEST WEIGHT
            if target_mc > 0 and hist_mc > 0:
                mc_ratio = min(target_mc, hist_mc) / max(target_mc, hist_mc)
                if mc_ratio > 0.33:  # Within 3x
                    similarity_score += mc_ratio * 2  # Double weight for MC
                    factors += 2
            
            # Social similarity (within 30 points)
            social_diff = abs(target_social - hist_social)
            if social_diff < 30:
                social_sim = 1 - (social_diff / 100)
                similarity_score += social_sim
                factors += 1
            
            # Liquidity similarity (within 3x) - OPTIONAL (many old records have 0)
            if target_liquidity > 0 and hist_liq > 0:
                liq_ratio = min(target_liquidity, hist_liq) / max(target_liquidity, hist_liq)
                if liq_ratio > 0.33:
                    similarity_score += liq_ratio
                    factors += 1
            # IMPORTANT: Don't penalize if liquidity data is missing from historical record
            # This allows matching old data that didn't track liquidity
            
            # Average similarity - require at least 2 factors matched
            if factors >= 2:
                avg_sim = similarity_score / factors
                if avg_sim > 0.4:  # 40%+ similarity (lowered from 50% for better matching)
                    hist['similarity'] = avg_sim
                    similar_tokens.append(hist)
        
        if not similar_tokens:
            logger.debug(f"⚠️ PATTERN MATCH: No similar tokens found for MC=${target_mc:,.0f}, Social={target_social}")
            return {'matched_count': 0, 'win_rate': 0}
        
        # Calculate win rate from similar tokens
        winners = [t for t in similar_tokens if t.get('was_profitable', t.get('final_roi', 0) > 0)]
        win_rate = len(winners) / len(similar_tokens) if similar_tokens else 0
        
        # 📊 PROOF OF LEARNING: Log pattern matches
        logger.info(f"📊 PATTERN MATCH: Found {len(similar_tokens)} similar tokens")
        logger.info(f"   Win Rate: {win_rate:.1%} ({len(winners)} wins, {len(similar_tokens) - len(winners)} losses)")
        logger.info(f"   Target: MC=${target_mc:,.0f}, Social={target_social}")
        
        # Log top 3 most similar for debugging
        top_matches = sorted(similar_tokens, key=lambda x: x.get('similarity', 0), reverse=True)[:3]
        for i, match in enumerate(top_matches, 1):
            roi = match.get('final_roi', 0)
            logger.debug(f"   #{i}: {match.get('token_name', 'Unknown')} (ROI: {roi:+.1f}%, Sim: {match.get('similarity', 0):.1%})")
        
        return {
            'matched_count': len(similar_tokens),
            'win_rate': win_rate,
            'winners': len(winners),
            'losers': len(similar_tokens) - len(winners)
        }
    
    def _analyze_chart_patterns(self, token_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Analyze candlestick and chart patterns for entry signal
        Returns pattern analysis with bullish/bearish/neutral signal
        """
        try:
            # Try to get price history from token_data first
            price_history = token_data.get('price_history', [])
            
            # If not provided, fetch from DexScreener using chart_analyzer
            if not price_history or len(price_history) < 3:
                # Import here to avoid circular dependency
                from chart_analyzer import ChartAnalyzer
                import asyncio
                
                token_address = token_data.get('address', '')
                if not token_address:
                    return None
                
                # Fetch price history
                analyzer = ChartAnalyzer()
                try:
                    # Use asyncio.run() to avoid event loop issues
                    price_data = asyncio.run(analyzer.get_price_history(token_address))
                    
                    if price_data and len(price_data) >= 3:
                        # Extract prices from price_data
                        prices = [p.get('price', p.get('current_price', 0)) for p in price_data]
                    else:
                        logger.debug(f"Insufficient price history for pattern analysis: {token_address[:8]}")
                        return None
                except Exception as e:
                    logger.debug(f"Could not fetch price history: {e}")
                    return None
            else:
                # Extract price list from provided data
                if isinstance(price_history[0], dict):
                    prices = [p.get('price', 0) for p in price_history]
                else:
                    prices = price_history
            
            # Detect candlestick patterns
            pattern_analysis = candlestick_detector.detect_patterns(prices)
            
            logger.info(f"📊 Chart Pattern Analysis: {pattern_analysis.get('primary_signal', 'neutral')} "
                       f"(confidence: {pattern_analysis.get('confidence', 0):.2f}, "
                       f"patterns: {pattern_analysis.get('pattern_count', 0)})")
            
            return pattern_analysis
            
        except Exception as e:
            logger.error(f"Error analyzing chart patterns: {e}")
            return None
    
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
            
            # Get primary signal (bullish/bearish/neutral)
            primary_signal = pattern_analysis.get('primary_signal', 'neutral')
            
            # Extract pattern data matching database schema
            entry_pattern = EntryChartPatterns(
                # Token identification
                token_address=token_data.get('address', ''),
                token_symbol=token_data.get('symbol', ''),
                signal_timestamp=datetime.utcnow(),
                signal_type=token_data.get('signal_type', 'LEARNING'),
                
                # Candlestick patterns
                candlestick_pattern=pattern_analysis.get('primary_pattern', 'none'),
                candlestick_confidence=pattern_analysis.get('confidence', 0.5),
                
                # Chart formations (if available)
                chart_formation=pattern_analysis.get('chart_formation', None),
                formation_signal=primary_signal,
                formation_confidence=pattern_analysis.get('formation_confidence', 0.5),
                
                # Technical indicators
                rsi=token_data.get('rsi', 50.0),
                rsi_signal='oversold' if token_data.get('rsi', 50) < 30 else ('overbought' if token_data.get('rsi', 50) > 70 else 'neutral'),
                trend_direction=token_data.get('trend_direction', 'neutral'),
                trend_strength=token_data.get('trend_score', 0.5) / 100.0 if token_data.get('trend_score', 0) > 1 else token_data.get('trend_score', 0.5),
                
                # Support/Resistance levels
                support_level=pattern_analysis.get('support_level', 0.0),
                resistance_level=pattern_analysis.get('resistance_level', 0.0),
                entry_position=pattern_analysis.get('entry_position', 'mid_range'),
                distance_from_support_pct=pattern_analysis.get('distance_from_support_pct', 0.0),
                distance_from_resistance_pct=pattern_analysis.get('distance_from_resistance_pct', 0.0),
                
                # Fibonacci levels
                fibonacci_retracement=pattern_analysis.get('fibonacci_level', None),
                at_fibonacci_level=pattern_analysis.get('is_bounce_zone', False),
                
                # Volume analysis
                volume_trend='increasing' if token_data.get('volume_5min', 0) > token_data.get('volume_24h', 0) / 288 else 'stable',
                volume_breakout=token_data.get('volume_5min', 0) > token_data.get('volume_24h', 0) / 100,
                
                # Entry quality
                entry_quality='GOOD' if primary_signal == 'bullish' else ('POOR' if primary_signal == 'bearish' else 'FAIR'),
                overextended_signals=token_data.get('overextension_count', 0),
                
                # Outcome tracking (updated later by exit system)
                final_roi=None,
                max_roi=None,
                was_profitable=None,
                hit_target=None,
                was_rug=None
            )
            
            db_session.add(entry_pattern)
            db_session.commit()
            
            logger.info(f"✅ Saved entry pattern to database: {pattern_analysis.get('primary_pattern')} ({primary_signal}, signal_id={signal_id})")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to save entry pattern to database: {e}", exc_info=True)
            db_session.rollback()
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
        logger.info(f"📚 Loaded {len(super_ai.historical_data)} historical patterns from database")
        
        # CRITICAL: Verify database loading worked
        if len(super_ai.historical_data) == 0:
            logger.warning("⚠️ WARNING: SuperAI loaded 0 historical patterns from database!")
            logger.warning("⚠️ Check that token_performance table has data with total_roi_pct populated")
        else:
            # Log data source breakdown
            db_count = sum(1 for p in super_ai.historical_data if p.get('data_source') == 'database')
            json_count = len(super_ai.historical_data) - db_count
            logger.info(f"📊 Data sources: {db_count} from database, {json_count} from JSON fallback")
            
    except Exception as e:
        logger.error(f"❌ Could not initialize SuperAI with database session: {e}", exc_info=True)
        logger.warning("⚠️ Falling back to JSON-only mode (degraded learning capability)")
        super_ai = SuperAIEngine(db_session=None)
        logger.warning(f"📚 Loaded {len(super_ai.historical_data)} historical patterns from JSON fallback")
    
    return super_ai
