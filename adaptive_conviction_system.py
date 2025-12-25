"""
🔒 GOLDEN RULE ENFORCED (Dec 25, 2025) 🔒
==========================================
ALL AI data MUST come from production database only.
NO JSON snapshots, NO development DB fallbacks.

Adaptive Conviction System

Machine learning system that adapts conviction scoring based on:
1. Historical signal performance FROM PRODUCTION DATABASE
2. Real-time market conditions
3. Pattern recognition from successful/failed signals
4. Dynamic threshold adjustment
5. WEIGHTED CONFIDENCE MODEL: 40% ROI, 18% Security, 18% S/R, 12% Liquidity, 12% Social
"""

import logging
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Any, List, Tuple, Optional
from ml_risk_manager import ml_risk_manager

logger = logging.getLogger(__name__)

# 🔥 GOLDEN RULE: Import database session for production queries
def get_db_session():
    """Get database session - GOLDEN RULE: MUST use production DB"""
    try:
        from app import db
        return db.session
    except ImportError:
        logger.critical("🚨 GOLDEN RULE VIOLATION: Cannot import db.session")
        return None

class AdaptiveConvictionSystem:
    """
    Adaptive conviction scoring that learns from performance
    """
    
    def __init__(self):
        """Initialize adaptive conviction system"""
        self.performance_history = []
        self.adaptation_weights = {
            'social_metrics': 1.0,
            'market_conditions': 1.0, 
            'chart_patterns': 1.0,
            'liquidity_factors': 1.0,
            'timing_factors': 1.0
        }
        self.dynamic_thresholds = {
            'sniper_threshold': 9,       # Lowered from 11 - missing too many 8-10 point opportunities
            'early_entry_threshold': 7   # Lowered from 9 - capturing quality 7-8 point tokens
        }
        
    def analyze_performance_patterns(self, db_session=None) -> Dict[str, Any]:
        """
        Analyze patterns from historical performance using PRODUCTION DATABASE.
        🔥 GOLDEN RULE: ALL data comes from database, NO JSON files.
        """
        try:
            # 🔥 GOLDEN RULE: Use provided db_session or get from app
            session = db_session or get_db_session()
            if not session:
                logger.warning("🔒 GOLDEN RULE: No db_session - using defaults (no JSON fallback)")
                return self._get_default_patterns()
            
            # Query ExitSignal table for REAL performance data with ROI
            from models import ExitSignal, SignalHistory
            from sqlalchemy import func
            
            # Get signals from last 30 days
            cutoff_date = datetime.utcnow() - timedelta(days=30)
            
            # Query exit signals with actual ROI data
            exit_signals = session.query(
                ExitSignal.exit_roi_pct,
                ExitSignal.entry_conviction_score,
                ExitSignal.entry_social_score,
                ExitSignal.entry_market_cap,
                ExitSignal.signal_category
            ).filter(
                ExitSignal.exit_timestamp >= cutoff_date,
                ExitSignal.exit_roi_pct.isnot(None)
            ).all()
            
            if len(exit_signals) < 3:
                logger.warning(f"🔒 GOLDEN RULE: Only {len(exit_signals)} signals with ROI - using defaults")
                return self._get_default_patterns()
            
            # Calculate REAL success metrics from database
            patterns = {
                'total_signals': len(exit_signals),
                'successful_signals': 0,
                'failed_signals': 0,
                'average_roi': 0,
                'roi_distribution': {'wins': 0, 'losses': 0, 'rugs': 0},
                'social_success_patterns': {},
                'market_cap_success_patterns': {},
                'timing_success_patterns': {},
                'failure_patterns': []
            }
            
            total_roi = 0
            for signal in exit_signals:
                roi = signal.exit_roi_pct or 0
                total_roi += roi
                
                # Real profitability check (not conviction-based proxy)
                if roi > 0:
                    patterns['successful_signals'] += 1
                    patterns['roi_distribution']['wins'] += 1
                elif roi < -50:
                    patterns['failed_signals'] += 1
                    patterns['roi_distribution']['rugs'] += 1
                else:
                    patterns['failed_signals'] += 1
                    patterns['roi_distribution']['losses'] += 1
            
            patterns['average_roi'] = total_roi / len(exit_signals) if exit_signals else 0
            success_rate = patterns['successful_signals'] / len(exit_signals) if exit_signals else 0
            patterns['success_rate'] = success_rate
            
            logger.info(f"📊 GOLDEN RULE: Analyzed {len(exit_signals)} signals from DB: "
                       f"{success_rate:.1%} win rate, avg ROI {patterns['average_roi']:.1f}%")
            logger.info(f"   ROI distribution: {patterns['roi_distribution']}")
            
            return patterns
            
        except Exception as e:
            logger.error(f"🔒 GOLDEN RULE: Error analyzing patterns from DB: {e}")
            return self._get_default_patterns()
    
    def _get_default_patterns(self) -> Dict[str, Any]:
        """Get default patterns when insufficient data"""
        return {
            'total_signals': 0,
            'successful_signals': 0,
            'failed_signals': 0,
            'success_rate': 0.5,
            'social_success_patterns': {},
            'market_cap_success_patterns': {},
            'timing_success_patterns': {},
            'failure_patterns': []
        }
    
    def adapt_conviction_weights(self, patterns: Dict[str, Any]) -> Dict[str, float]:
        """Adapt conviction scoring weights based on patterns"""
        try:
            success_rate = patterns.get('success_rate', 0.5)
            total_signals = patterns.get('total_signals', 0)
            
            # Adaptive logic based on performance
            if total_signals >= 10:  # Sufficient data for adaptation
                if success_rate < 0.3:  # Poor performance
                    # Increase social and chart analysis weight
                    self.adaptation_weights['social_metrics'] = 1.3
                    self.adaptation_weights['chart_patterns'] = 1.3
                    self.adaptation_weights['market_conditions'] = 0.8
                    
                elif success_rate > 0.7:  # Good performance
                    # Current system working well, minor adjustments
                    self.adaptation_weights['social_metrics'] = 1.1
                    self.adaptation_weights['chart_patterns'] = 1.1
                    
                else:  # Moderate performance
                    # Balanced approach with slight emphasis on timing
                    self.adaptation_weights['timing_factors'] = 1.2
            
            logger.info(f"Adapted weights based on {success_rate:.1%} success rate")
            return self.adaptation_weights
            
        except Exception as e:
            logger.error(f"Error adapting conviction weights: {e}")
            return self.adaptation_weights
    
    def adjust_dynamic_thresholds(self, patterns: Dict[str, Any]) -> Dict[str, int]:
        """Dynamically adjust conviction thresholds"""
        try:
            success_rate = patterns.get('success_rate', 0.5)
            total_signals = patterns.get('total_signals', 0)
            
            if total_signals >= 5:  # Minimum data for threshold adjustment
                if success_rate < 0.2:  # Very poor performance
                    # Raise thresholds significantly
                    self.dynamic_thresholds['sniper_threshold'] = 12
                    self.dynamic_thresholds['early_entry_threshold'] = 11
                    
                elif success_rate < 0.4:  # Poor performance
                    # Raise thresholds moderately
                    self.dynamic_thresholds['sniper_threshold'] = 11
                    self.dynamic_thresholds['early_entry_threshold'] = 10
                    
                elif success_rate > 0.8:  # Excellent performance
                    # Lower thresholds to capture more opportunities
                    self.dynamic_thresholds['sniper_threshold'] = 10
                    self.dynamic_thresholds['early_entry_threshold'] = 8
                    
                else:  # Moderate performance - keep current thresholds
                    pass
            
            logger.info(f"Dynamic thresholds: Sniper={self.dynamic_thresholds['sniper_threshold']}, "
                       f"Early Entry={self.dynamic_thresholds['early_entry_threshold']}")
            
            return self.dynamic_thresholds
            
        except Exception as e:
            logger.error(f"Error adjusting thresholds: {e}")
            return self.dynamic_thresholds
    
    def enhanced_conviction_scoring(self, token_data: Dict[str, Any], db_session=None) -> Tuple[float, Dict[str, Any]]:
        """
        Enhanced conviction scoring with WEIGHTED CONFIDENCE MODEL.
        
        🔥 WEIGHTED CONFIDENCE MODEL (Dec 25, 2025):
        - 40% Historical ROI (from production DB)
        - 18% Security score
        - 18% Support/Resistance (chart analysis)
        - 12% Liquidity factors
        - 12% Social factors
        
        Returns 0-100 confidence (NOT /15 anymore!)
        """
        try:
            # Get ML prediction for this signal
            ml_prediction = ml_risk_manager.predict_signal_performance(token_data)
            
            # Initialize factor contributions
            factor_breakdown = {
                'historical_roi_score': 0.0,
                'security_score': 0.0,
                'sr_score': 0.0,
                'liquidity_score': 0.0,
                'social_score': 0.0,
                'weights': {
                    'historical_roi': 0.40,
                    'security': 0.18,
                    'sr': 0.18,
                    'liquidity': 0.12,
                    'social': 0.12
                }
            }
            
            # 1️⃣ HISTORICAL ROI (40%) - From production database
            historical_roi_score = self._calculate_historical_roi_score(token_data, db_session)
            factor_breakdown['historical_roi_score'] = historical_roi_score
            logger.info(f"📊 FACTOR [Historical ROI 40%]: {historical_roi_score:.1f}/100")
            
            # 2️⃣ SECURITY (18%) - From security verification
            security_score = self._calculate_security_score(token_data)
            factor_breakdown['security_score'] = security_score
            logger.info(f"🔒 FACTOR [Security 18%]: {security_score:.1f}/100")
            
            # 3️⃣ SUPPORT/RESISTANCE (18%) - From chart analysis
            sr_score = self._calculate_sr_score(token_data)
            factor_breakdown['sr_score'] = sr_score
            logger.info(f"📈 FACTOR [S/R 18%]: {sr_score:.1f}/100")
            
            # 4️⃣ LIQUIDITY (12%) - From liquidity analysis
            liquidity_score = self._calculate_liquidity_score(token_data)
            factor_breakdown['liquidity_score'] = liquidity_score
            logger.info(f"💧 FACTOR [Liquidity 12%]: {liquidity_score:.1f}/100")
            
            # 5️⃣ SOCIAL (12%) - From social verification
            social_score = self._calculate_social_factor_score(token_data)
            factor_breakdown['social_score'] = social_score
            logger.info(f"🐦 FACTOR [Social 12%]: {social_score:.1f}/100")
            
            # Calculate weighted confidence (0-100)
            weighted_confidence = (
                historical_roi_score * 0.40 +
                security_score * 0.18 +
                sr_score * 0.18 +
                liquidity_score * 0.12 +
                social_score * 0.12
            )
            
            # Apply ML adjustment bonus/penalty (±10 max)
            ml_adjustment = 0.0
            predicted_roi = ml_prediction.get('predicted_roi_24h', 0)
            ml_confidence = ml_prediction.get('ml_confidence', 0.5)
            
            if ml_confidence > 0.7:
                if predicted_roi > 20:
                    ml_adjustment = 10.0
                elif predicted_roi > 10:
                    ml_adjustment = 5.0
                elif predicted_roi < -10:
                    ml_adjustment = -10.0
                elif predicted_roi < -5:
                    ml_adjustment = -5.0
            
            final_confidence = max(0, min(100, weighted_confidence + ml_adjustment))
            
            # Build enhanced analysis
            enhanced_analysis = {
                'factor_breakdown': factor_breakdown,
                'weighted_confidence': weighted_confidence,
                'ml_prediction': ml_prediction,
                'ml_adjustment': ml_adjustment,
                'final_confidence': final_confidence,
                'scoring_model': 'WEIGHTED_CONFIDENCE_v1'
            }
            
            logger.info(f"🎯 WEIGHTED CONFIDENCE: {weighted_confidence:.1f}% + ML({ml_adjustment:+.0f}) = {final_confidence:.1f}%")
            
            # Include legacy conviction score in analysis for backward compatibility (0-15 scale)
            # 🔥 Dec 25, 2025: Use round() not int() to avoid subtle downgrade (60.0% → 9, not 8)
            legacy_conviction = round(final_confidence / 6.67)  # 100/15 = 6.67
            legacy_conviction = max(0, min(15, legacy_conviction))
            enhanced_analysis['legacy_conviction'] = legacy_conviction
            
            # 🔥 RETURN 0-100 confidence as primary value (not legacy /15)
            return final_confidence, enhanced_analysis
            
        except Exception as e:
            logger.error(f"Error in weighted confidence scoring: {e}")
            # Fallback to 50% confidence (neutral)
            fallback_analysis = {
                'error': str(e), 
                'fallback': True, 
                'final_confidence': 50.0,
                'legacy_conviction': 7  # For backward compatibility
            }
            return 50.0, fallback_analysis
    
    def _calculate_historical_roi_score(self, token_data: Dict[str, Any], db_session=None) -> float:
        """
        Calculate score based on historical ROI of similar tokens.
        🔥 GOLDEN RULE: Uses production database only.
        """
        try:
            session = db_session or get_db_session()
            if not session:
                logger.warning("🔒 GOLDEN RULE: No db_session for historical ROI - neutral score")
                return 50.0  # Neutral if no DB
            
            from models import ExitSignal
            from sqlalchemy import func
            
            # Get market cap range for similar tokens
            market_cap = token_data.get('market_cap', 100000)
            mc_lower = market_cap * 0.5
            mc_upper = market_cap * 2.0
            
            # Query similar tokens from last 30 days
            cutoff = datetime.utcnow() - timedelta(days=30)
            
            from sqlalchemy import Integer, case
            
            # Query similar tokens from last 30 days with ROI-based win counting
            similar_signals = session.query(
                func.avg(ExitSignal.exit_roi_pct).label('avg_roi'),
                func.count(ExitSignal.id).label('total_count')
            ).filter(
                ExitSignal.entry_market_cap >= mc_lower,
                ExitSignal.entry_market_cap <= mc_upper,
                ExitSignal.exit_timestamp >= cutoff,
                ExitSignal.exit_roi_pct.isnot(None)
            ).first()
            
            if similar_signals is None:
                logger.info("🔒 GOLDEN RULE: No similar signals query result - neutral score")
                return 50.0
            
            count = int(similar_signals.total_count or 0)
            if count < 3:
                logger.info("🔒 GOLDEN RULE: <3 similar tokens in DB - neutral score")
                return 50.0
            
            # Get win count separately to avoid type issues
            win_count_result = session.query(
                func.count(ExitSignal.id)
            ).filter(
                ExitSignal.entry_market_cap >= mc_lower,
                ExitSignal.entry_market_cap <= mc_upper,
                ExitSignal.exit_timestamp >= cutoff,
                ExitSignal.exit_roi_pct > 0
            ).scalar() or 0
            
            avg_roi = float(similar_signals.avg_roi or 0)
            win_rate = float(win_count_result) / float(count)
            
            # Score based on win rate and avg ROI
            # Win rate 50% = 50 score, 75% = 75 score, 100% = 100 score
            win_score = win_rate * 100
            
            # Avg ROI bonus: +20% avg ROI = +10 score, -20% = -10 score
            roi_bonus = min(10.0, max(-10.0, avg_roi / 2))
            
            score = min(100.0, max(0.0, win_score + roi_bonus))
            
            logger.info(f"📊 Historical ROI: {count} similar, "
                       f"win_rate={win_rate:.1%}, avg_roi={avg_roi:.1f}%, score={score:.1f}")
            
            return score
            
        except Exception as e:
            logger.error(f"Error calculating historical ROI score: {e}")
            return 50.0  # Neutral on error
    
    def _calculate_security_score(self, token_data: Dict[str, Any]) -> float:
        """Calculate score based on security verification."""
        try:
            # Check if security passed
            security_verified = token_data.get('security_verified', False)
            if not security_verified:
                return 0.0  # Failed security = 0 score
            
            # Get security confidence penalty (0-0.3 = 0-30%)
            security_penalty = token_data.get('security_confidence_penalty', 0)
            
            # Base 100 if passed, minus penalty
            score = 100.0 - (security_penalty * 100)
            
            # Additional penalties for holder concentration
            top_holder_pct = token_data.get('top_holder_pct', 0)
            if top_holder_pct > 0.30:  # >30% = penalty
                score -= (top_holder_pct - 0.30) * 50
            
            return max(0, min(100, score))
            
        except Exception as e:
            logger.error(f"Error calculating security score: {e}")
            return 50.0
    
    def _calculate_sr_score(self, token_data: Dict[str, Any]) -> float:
        """Calculate score based on support/resistance analysis."""
        try:
            trend_direction = token_data.get('trend_direction', 'neutral')
            trend_score = token_data.get('trend_score', 0)
            lifecycle_stage = token_data.get('lifecycle_stage', 'unknown')
            
            # Base score from trend direction
            direction_scores = {
                'strong_bullish': 90,
                'bullish': 75,
                'neutral': 50,
                'bearish': 30,
                'strong_bearish': 15,
                'death_spiral': 0
            }
            base_score = direction_scores.get(trend_direction, 50)
            
            # Trend score adjustment (-10 to +10 range → ±20 score)
            trend_adjustment = trend_score * 2
            
            # Lifecycle stage bonus
            lifecycle_bonus = {
                'birth': 10,
                'early_growth': 15,
                'growth': 10,
                'maturity': 0,
                'decline': -10,
                'death': -20
            }.get(lifecycle_stage, 0)
            
            score = base_score + trend_adjustment + lifecycle_bonus
            return max(0, min(100, score))
            
        except Exception as e:
            logger.error(f"Error calculating S/R score: {e}")
            return 50.0
    
    def _calculate_liquidity_score(self, token_data: Dict[str, Any]) -> float:
        """Calculate score based on liquidity factors."""
        try:
            liquidity = token_data.get('liquidity', 0)
            market_cap = token_data.get('market_cap', 1)
            
            liq_mc_ratio = liquidity / market_cap if market_cap > 0 else 0
            
            # Ideal ratio is 20-40%
            if 0.20 <= liq_mc_ratio <= 0.40:
                score = 90.0
            elif 0.15 <= liq_mc_ratio < 0.20 or 0.40 < liq_mc_ratio <= 0.50:
                score = 75.0
            elif 0.10 <= liq_mc_ratio < 0.15 or 0.50 < liq_mc_ratio <= 0.60:
                score = 60.0
            elif liq_mc_ratio < 0.10:
                score = 30.0  # Low liquidity = risky
            else:
                score = 50.0  # Very high ratio might indicate issues
            
            # LP lock bonus
            lp_lock_pct = token_data.get('lp_lock_pct', 0)
            if lp_lock_pct >= 100:
                score += 10
            elif lp_lock_pct >= 80:
                score += 5
            
            return max(0, min(100, score))
            
        except Exception as e:
            logger.error(f"Error calculating liquidity score: {e}")
            return 50.0
    
    def _calculate_social_factor_score(self, token_data: Dict[str, Any]) -> float:
        """Calculate score based on social factors."""
        try:
            social_available = token_data.get('social_available', False)
            if not social_available:
                return 50.0  # Neutral if no social data
            
            social_score = token_data.get('social_score', 50)
            social_boost = token_data.get('social_boost', 0)
            tweet_count = token_data.get('tweet_count', 0)
            unique_users = token_data.get('unique_users', 0)
            
            # Base from social score
            base = min(100, max(0, social_score))
            
            # Tweet activity bonus
            if tweet_count >= 30:
                base += 10
            elif tweet_count >= 15:
                base += 5
            
            # Unique users bonus
            if unique_users >= 20:
                base += 10
            elif unique_users >= 10:
                base += 5
            
            return max(0, min(100, base + social_boost))
            
        except Exception as e:
            logger.error(f"Error calculating social score: {e}")
            return 50.0
    
    def update_system(self):
        """Update the adaptive system with latest patterns"""
        try:
            logger.info("🔄 Updating adaptive conviction system...")
            
            # Analyze latest performance patterns
            patterns = self.analyze_performance_patterns()
            
            # Adapt weights and thresholds
            self.adapt_conviction_weights(patterns)
            self.adjust_dynamic_thresholds(patterns)
            
            # Save adaptation state
            self.save_adaptation_state()
            
            logger.info("✅ Adaptive conviction system updated")
            
        except Exception as e:
            logger.error(f"Error updating adaptive system: {e}")
    
    def save_adaptation_state(self, db_session=None):
        """
        Save current adaptation state to DATABASE.
        🔥 GOLDEN RULE: NO JSON files for state persistence.
        """
        session = None
        try:
            session = db_session or get_db_session()
            if not session:
                logger.warning("🔒 GOLDEN RULE: Cannot save state - no db_session")
                return
            
            # Store state in SystemConfig table (key-value store pattern)
            from models import SystemConfig
            import json
            
            state_data = json.dumps({
                'adaptation_weights': self.adaptation_weights,
                'dynamic_thresholds': self.dynamic_thresholds,
                'last_updated': datetime.now().isoformat()
            })
            
            # Upsert pattern
            config = session.query(SystemConfig).filter_by(key='adaptive_conviction_state').first()
            if config:
                config.value = state_data
                config.updated_at = datetime.utcnow()
            else:
                config = SystemConfig()
                config.key = 'adaptive_conviction_state'
                config.value = state_data
                session.add(config)
            
            session.commit()
            logger.info("✅ GOLDEN RULE: Saved adaptive conviction state to DB")
                
        except Exception as e:
            logger.error(f"🔒 GOLDEN RULE: Error saving adaptation state to DB: {e}")
            # Rollback on error
            if session:
                try:
                    session.rollback()
                except:
                    pass
    
    def load_adaptation_state(self, db_session=None):
        """
        Load saved adaptation state from DATABASE.
        🔥 GOLDEN RULE: NO JSON files for state persistence.
        """
        try:
            session = db_session or get_db_session()
            if not session:
                logger.info("🔒 GOLDEN RULE: Cannot load state - no db_session, using defaults")
                return
            
            from models import SystemConfig
            import json
            
            config = session.query(SystemConfig).filter_by(key='adaptive_conviction_state').first()
            if config and config.value:
                state = json.loads(config.value)
                self.adaptation_weights = state.get('adaptation_weights', self.adaptation_weights)
                self.dynamic_thresholds = state.get('dynamic_thresholds', self.dynamic_thresholds)
                logger.info("✅ GOLDEN RULE: Loaded adaptive conviction state from DB")
            else:
                logger.info("🔒 GOLDEN RULE: No previous state in DB, using defaults")
            
        except Exception as e:
            logger.error(f"🔒 GOLDEN RULE: Error loading adaptation state from DB: {e}")

# Global instance
adaptive_conviction_system = AdaptiveConvictionSystem()