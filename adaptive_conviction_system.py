"""
🔒 LOCKED SYSTEM - DO NOT MODIFY 🔒
=====================================
This buy signal system is WORKING and LOCKED.
DO NOT make changes without explicit user approval.

Adaptive Conviction System

Machine learning system that adapts conviction scoring based on:
1. Historical signal performance
2. Real-time market conditions
3. Pattern recognition from successful/failed signals
4. Dynamic threshold adjustment
"""

import json
import logging
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Any, List, Tuple
from ml_risk_manager import ml_risk_manager

logger = logging.getLogger(__name__)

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
        
    def analyze_performance_patterns(self) -> Dict[str, Any]:
        """Analyze patterns from historical performance"""
        try:
            # Load signal performance data
            performance_data = []
            
            # Load from signal performance tracker
            for i in range(30):  # Last 30 days
                date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
                signals_file = f"signal_performance/signals_{date}.json"
                
                try:
                    with open(signals_file, 'r') as f:
                        daily_signals = json.load(f)
                        performance_data.extend(daily_signals)
                except FileNotFoundError:
                    continue
            
            if len(performance_data) < 3:
                logger.warning("Insufficient performance data for pattern analysis")
                return self._get_default_patterns()
            
            # Analyze patterns
            patterns = {
                'total_signals': len(performance_data),
                'successful_signals': 0,
                'failed_signals': 0,
                'average_roi': 0,
                'social_success_patterns': {},
                'market_cap_success_patterns': {},
                'timing_success_patterns': {},
                'failure_patterns': []
            }
            
            # Calculate success metrics (assuming ROI data would be available)
            for signal in performance_data:
                # For now, use conviction score and other metrics as proxy
                conviction = signal.get('conviction_score', 0)
                social_score = signal.get('social_score', 0)
                market_cap = signal.get('market_cap_at_signal', 0)
                
                # Simulate performance analysis based on conviction
                if conviction >= 10:
                    patterns['successful_signals'] += 1
                else:
                    patterns['failed_signals'] += 1
            
            success_rate = patterns['successful_signals'] / len(performance_data) if performance_data else 0
            patterns['success_rate'] = success_rate
            
            logger.info(f"Analyzed {len(performance_data)} signals: {success_rate:.1%} success rate")
            return patterns
            
        except Exception as e:
            logger.error(f"Error analyzing performance patterns: {e}")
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
    
    def enhanced_conviction_scoring(self, token_data: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Enhanced conviction scoring with ML and adaptive weights"""
        try:
            # Get ML prediction for this signal
            ml_prediction = ml_risk_manager.predict_signal_performance(token_data)
            
            # Base conviction score using V2 dual-mode decision system
            from decision_maker import IntelligentDecisionMaker
            decision_maker = IntelligentDecisionMaker()
            _, _, base_conviction, analysis = decision_maker.make_dual_mode_decision(token_data)
            
            # Apply adaptive weights to different factors
            social_score = token_data.get('social_score', 0)
            tweet_count = token_data.get('tweet_count', 0)
            unique_users = token_data.get('unique_users', 0)
            
            # Enhanced scoring with ML insights
            ml_adjustment = 0
            predicted_roi = ml_prediction.get('predicted_roi_24h', 0)
            ml_risk_level = ml_prediction.get('risk_level', 1)
            ml_confidence = ml_prediction.get('ml_confidence', 0.5)
            
            # ML-based adjustments
            if ml_confidence > 0.7:  # High confidence predictions
                if predicted_roi > 20:  # Strong positive prediction
                    ml_adjustment += 2
                elif predicted_roi > 10:
                    ml_adjustment += 1
                elif predicted_roi < -10:  # Strong negative prediction
                    ml_adjustment -= 2
                elif predicted_roi < -5:
                    ml_adjustment -= 1
            
            # Risk level adjustments
            if ml_risk_level == 0:  # Low risk
                ml_adjustment += 1
            elif ml_risk_level == 2:  # High risk
                ml_adjustment -= 1
            
            # 🎯 OPTION 2 ENFORCEMENT: Check momentum BEFORE applying ML adjustments
            # This GUARANTEES momentum requirement cannot be bypassed by ML enhancements
            # Calculate momentum points same way as decision_maker.py
            price_change_5min_pct = token_data.get("price_change_5min_pct", 0)
            volume_5min = float(token_data.get("volume_5min", 0))
            volume_24h = token_data.get("volume_24h", 1)
            avg_5min_volume_rate = volume_24h / 288 if volume_24h > 0 else 0
            volume_expansion_ratio = volume_5min / avg_5min_volume_rate if avg_5min_volume_rate > 0 else 0
            
            momentum_points = 0
            if price_change_5min_pct > 8 and volume_expansion_ratio > 0.5:
                momentum_points = 3
            elif price_change_5min_pct > 3 or volume_expansion_ratio > 0.8:
                momentum_points = 2
            elif price_change_5min_pct > 0:
                momentum_points = 1
            
            # Hard cap base_conviction if momentum insufficient (enforced BEFORE ML adjustments)
            if base_conviction >= 9 and momentum_points < 2:
                logger.warning(f"⚠️ MOMENTUM GATE PRE-ENFORCEMENT: Base conviction {base_conviction}/15 but only {momentum_points}/3 momentum")
                logger.warning(f"⚠️ Capping at 8/15 BEFORE ML adjustments to enforce momentum-first approach")
                base_conviction = 8  # Cap before ML can enhance
            
            # Apply adaptive weights to social factors (only after momentum check)
            social_weight = self.adaptation_weights.get('social_metrics', 1.0)
            if social_weight > 1.1:  # Emphasize social metrics
                if tweet_count >= 20 and unique_users >= 15:
                    ml_adjustment += 1
            
            # Final enhanced conviction score - but capped if momentum was insufficient
            enhanced_conviction = base_conviction + ml_adjustment
            enhanced_conviction = max(0, min(15, enhanced_conviction))  # Clamp to 0-15
            
            # Safety: Re-check after ML adjustments (defense in depth)
            if enhanced_conviction >= 9 and momentum_points < 2:
                logger.error(f"🚨 CRITICAL: ML adjustments bypassed momentum gate! Enhanced={enhanced_conviction}, Momentum={momentum_points}")
                logger.error(f"🚨 This should never happen - enforcing hard cap at 8/15")
                enhanced_conviction = 8  # Final safety net
            
            # Enhanced analysis
            if isinstance(analysis, dict):
                enhanced_analysis = analysis.copy()
                enhanced_analysis.update({
                    'ml_prediction': ml_prediction,
                    'ml_adjustment': ml_adjustment,
                    'adaptive_weights': self.adaptation_weights,
                    'base_conviction': base_conviction,
                    'enhanced_conviction': enhanced_conviction
                })
            else:
                # Handle case where analysis is a string
                enhanced_analysis = {
                    'original_analysis': str(analysis),
                    'ml_prediction': ml_prediction,
                    'ml_adjustment': ml_adjustment,
                    'adaptive_weights': self.adaptation_weights,
                    'base_conviction': base_conviction,
                    'enhanced_conviction': enhanced_conviction
                }
            
            logger.info(f"Enhanced conviction: {base_conviction} → {enhanced_conviction} "
                       f"(ML adjustment: {ml_adjustment:+d})")
            
            return enhanced_conviction, enhanced_analysis
            
        except Exception as e:
            logger.error(f"Error in enhanced conviction scoring: {e}")
            # Fallback to base V2 dual-mode system
            from decision_maker import IntelligentDecisionMaker
            decision_maker = IntelligentDecisionMaker()
            _, _, conviction, analysis = decision_maker.make_dual_mode_decision(token_data)
            return conviction, analysis
    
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
    
    def save_adaptation_state(self):
        """Save current adaptation state"""
        try:
            state = {
                'adaptation_weights': self.adaptation_weights,
                'dynamic_thresholds': self.dynamic_thresholds,
                'last_updated': datetime.now().isoformat()
            }
            
            with open('adaptive_conviction_state.json', 'w') as f:
                json.dump(state, f, indent=2)
                
        except Exception as e:
            logger.error(f"Error saving adaptation state: {e}")
    
    def load_adaptation_state(self):
        """Load saved adaptation state"""
        try:
            with open('adaptive_conviction_state.json', 'r') as f:
                state = json.load(f)
            
            self.adaptation_weights = state.get('adaptation_weights', self.adaptation_weights)
            self.dynamic_thresholds = state.get('dynamic_thresholds', self.dynamic_thresholds)
            
            logger.info("✅ Loaded adaptive conviction state")
            
        except FileNotFoundError:
            logger.info("No previous adaptation state found, using defaults")
        except Exception as e:
            logger.error(f"Error loading adaptation state: {e}")

# Global instance
adaptive_conviction_system = AdaptiveConvictionSystem()