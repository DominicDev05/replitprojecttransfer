"""
Exit Score Composer

Intelligent exit scoring system that combines:
- Technical Analysis (trend, structure, momentum)
- ML Risk Predictions
- Memecoin Volatility Awareness
- Chart-Aware HOLD Overrides

Exit Score Scale:
  +0.2 to +1.0 = STRONG HOLD (bullish signals)
  -0.3 to +0.2 = RIDE VOLATILITY (normal memecoin noise - don't panic!)
  -0.6 to -0.3 = CAUTION (partial exits allowed)
  < -0.6 = SELL ALL (genuine dump detected)
"""

import logging
from typing import Dict, Any, Optional
from datetime import datetime
from technical_context_service import technical_context_service
from ml_risk_manager import MLRiskManager
from exhaustion_detector import exhaustion_detector

logger = logging.getLogger(__name__)


class ExitScoreComposer:
    """
    Composes intelligent exit scores from multiple analysis sources
    """
    
    def __init__(self):
        """Initialize exit score composer"""
        self.technical_service = technical_context_service
        self.ml_manager = MLRiskManager()
        
        # 🔥 CRITICAL FIX: Rebalanced weights to prioritize ML risk signals
        # Old weights: ML risk only 15% couldn't overcome HOLD boosts during dumps
        # New weights: ML risk 25%, momentum 20% to catch exhaustion faster
        # 🔥 CRITICAL FIX #3: Weight rebalancing to allow exits during dumps
        # Boost ML risk + momentum (dump predictors), reduce trend + structure (lagging)
        self.weights = {
            'trend': 0.15,       # Reduced from 0.35 (lagging indicator)
            'structure': 0.15,   # Reduced from 0.30 (can be stable during pump)
            'momentum': 0.20,    # Increased from 0.15 (leading indicator for exhaustion)
            'volatility': 0.25,  # 🚨 ARCHITECT FIX: Increased from 0.05 to 0.25 (make weights sum to 1.0)
            'ml_risk': 0.25      # Increased from 0.15 to 0.25 (dump predictor more influential)
        }
        # Total: 0.15 + 0.15 + 0.20 + 0.25 + 0.25 = 1.00 ✓
        
        # Memecoin-aware thresholds
        self.thresholds = {
            'strong_hold': 0.2,      # > 0.2 = strong bullish signals
            'ride_volatility': -0.3,  # -0.3 to +0.2 = normal memecoin noise
            'caution': -0.6,         # -0.6 to -0.3 = allow partial exits
            'sell_all': -0.6         # < -0.6 = immediate full exit
        }
        
        # HOLD boost when at support in uptrend (prevents PEENK-style exits)
        # 🔥 CRITICAL FIX: Reduced from 0.6 to 0.2 (was overwhelming negative factors)
        # Previous 0.6 boost caused Pochita +37%→-4% slide without exits
        self.support_uptrend_boost = 0.2
        
    def calculate_exit_score(self, token_address: str, current_price: float,
                            token_data: Dict[str, Any], tracking_state,
                            technical_context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate comprehensive exit score with full transparency
        
        Returns:
            {
                'exit_score': float,  # -1 to +1 final score
                'action': str,  # 'STRONG_HOLD', 'RIDE_VOLATILITY', 'CAUTION', 'SELL_ALL'
                'component_scores': Dict,  # Breakdown of all components
                'hold_boost_applied': bool,
                'reasoning': List[str],  # Human-readable reasoning
                'confidence': float  # 0-1 confidence in decision
            }
        """
        try:
            # 1. Get Technical Scores
            tech_scores = self.technical_service.get_technical_scores(
                token_address, 
                current_price,
                {'price_at_signal': tracking_state.entry_price}
            )
            
            # 2. Get ML Risk Score
            ml_score = self._get_ml_risk_score(token_data, tracking_state)
            
            # 3. Calculate Volatility Adjustment
            volatility_score = self._calculate_volatility_score(
                technical_context, tracking_state
            )
            
            # 4. Compose weighted exit score
            component_scores = {
                'trend': tech_scores['trend_score'],
                'structure': tech_scores['structure_score'],
                'momentum': tech_scores['momentum_score'],
                'volatility': volatility_score,
                'ml_risk': ml_score
            }
            
            # 🔥 ARCHITECT FIX: Cap structure penalty during high-activity pumps
            # Issue: SPACECAT & 67 dude had excellent liquidity + massive volume but got -0.9 structure penalty
            # Fix: When liquidity >=20% AND high volume, cap structure penalty to prevent panic sells
            # 🚨 SECURITY FIX: Use LATEST data from technical_context, not stale token_data
            liquidity = technical_context.get('liquidity', 0)
            market_cap = technical_context.get('market_cap', 1)
            
            liquidity_ratio = liquidity / max(market_cap, 1)
            
            # Use volume_profile from technical context (already calculated from volume_mc_ratio)
            volume_profile = technical_context.get('volume_profile', 'low')
            
            # 🚨 SECURITY: Verify liquidity hasn't collapsed (check entry vs current)
            entry_liquidity = tracking_state.entry_liquidity if hasattr(tracking_state, 'entry_liquidity') else liquidity
            liquidity_drop_pct = 0
            if entry_liquidity > 0:
                liquidity_drop_pct = ((entry_liquidity - liquidity) / entry_liquidity) * 100
            
            # Liquidity must be BOTH high AND stable (not draining)
            # Pump.fun tokens: Liquidity is locked, so >30% drop = real rug
            high_liquidity = (liquidity_ratio >= 0.20) and (liquidity_drop_pct < 30)  # <30% drop from entry
            high_volume = volume_profile in ['explosive', 'high', 'moderate']  # Volume >0.5x MC (50%)
            
            # Log activity detection for debugging
            if high_liquidity and high_volume:
                logger.info(f"🚀 HIGH ACTIVITY REGIME: liq_ratio={liquidity_ratio:.1%} (drop={liquidity_drop_pct:.1f}%), vol_profile={volume_profile}")
            
            original_structure = component_scores['structure']
            
            if high_liquidity and high_volume and original_structure < -0.3:
                # High activity + good liquidity = memecoin is still bullish despite support breaks
                # Cap penalty at -0.4 to keep exit_score in "ride volatility" range
                component_scores['structure'] = max(-0.4, original_structure)
                logger.info(f"🚀 HIGH ACTIVITY DETECTED: Liquidity={liquidity_ratio:.1%}, Volume={volume_profile}")
                logger.info(f"🚀 Structure penalty capped: {original_structure:.2f} → {component_scores['structure']:.2f} (volatility is normal!)")
            
            # 🚨 ARCHITECT FIX: Normalize structure score to prevent penalty stacking
            # Structure is raw penalty (-0.9 to 0), must clamp to prevent overwhelming exit_score
            # Clamp to -0.5..0 range before weighting so penalties can't suppress exit during dumps
            normalized_structure = max(-0.5, component_scores['structure'])
            
            if component_scores['structure'] < -0.5:
                logger.info(f"📊 Structure penalty clamped: {component_scores['structure']:.2f} → {normalized_structure:.2f} (prevent exit suppression)")
            
            # Calculate base score with structure normalized
            exit_score = (
                self.weights['trend'] * self._normalize_to_score(component_scores['trend']) +
                self.weights['structure'] * normalized_structure +
                self.weights['momentum'] * self._normalize_to_score(component_scores['momentum']) +
                self.weights['volatility'] * volatility_score +
                self.weights['ml_risk'] * ml_score
            )
            
            # 4.5 ENHANCEMENT #1: Detect Exhaustion Signals
            # 🚨 LIMITED FUNCTIONALITY: Full divergence detection requires price/volume history
            # Currently only uses RSI overbought detection (>70) as fallback
            # TODO: Wire real historical price/volume/RSI data from tracking system
            exhaustion_result = exhaustion_detector.detect_exhaustion(
                tech_scores=tech_scores,
                price_history=None,  # TODO: Add price history tracking from context
                volume_history=None,  # TODO: Add volume history tracking from context  
                rsi_history=None     # TODO: Add RSI history tracking from context
            )
            
            # Apply exhaustion boost to exit score (encourages earlier TPs during exhaustion)
            exhaustion_boost = 0.0
            if exhaustion_result['exhaustion_detected']:
                # Scale boost by exhaustion score (0.4-1.0)
                exhaustion_boost = exhaustion_result['exhaustion_score'] * 0.3  # Max +0.3 boost
                exit_score += exhaustion_boost
                logger.info(f"🔥💥 EXHAUSTION DETECTED (Enhancement #1 - Nov 20, 2025)")
                logger.info(f"   📊 Exhaustion Score: {exhaustion_result['exhaustion_score']:.2f}")
                logger.info(f"   🚨 Signals: {', '.join(exhaustion_result['signals'])}")
                logger.info(f"   📈 Volume Divergence: {exhaustion_result['volume_divergence']}")
                logger.info(f"   📉 RSI Divergence: {exhaustion_result['rsi_divergence']}")
                logger.info(f"   🎯 RSI Value: {exhaustion_result['rsi']:.1f}")
                logger.info(f"   ✅ BOOST APPLIED: +{exhaustion_boost:.3f} (exhaustion_score × 0.3)")
            else:
                logger.debug(f"   No exhaustion detected (RSI={exhaustion_result.get('rsi', 50):.1f})")
            
            # 5. Apply HOLD boost if at support in uptrend OR high activity regime OR NEW POSITION
            hold_boost_applied = False
            boost_reason = None
            
            # Phase 1 Redesign (Nov 20): LEARNED hold boost based on 368 exit performance
            # REMOVED: Fixed 45-minute threshold and +0.30 boost
            # NOW: Data-driven boost based on actual early exit performance
            time_in_trade_seconds = datetime.now().timestamp() - tracking_state.entry_time
            minutes_held = time_in_trade_seconds / 60
            current_roi = tracking_state.current_roi_pct
            
            # 🔥 JAN 7, 2026 FIX: Disable HOLD boosts at high ROI
            # Expert rule: "HOLD must earn authority. At ROI >= 60%, HOLD boosts are disabled."
            hold_boost_disabled_reason = None
            if current_roi >= 80:
                hold_boost_disabled_reason = f"ROI {current_roi:.0f}% >= 80% - ALL HOLD boosts disabled"
            elif current_roi >= 60:
                hold_boost_disabled_reason = f"ROI {current_roi:.0f}% >= 60% - LEARNED HOLD boost disabled"
            
            # Get learned hold boost from adaptive thresholds
            try:
                from adaptive_thresholds import adaptive_thresholds
                learned_boost = adaptive_thresholds.get_hold_boost_for_age(minutes_held)
                
                # 🔥 FIX: Only apply learned boost if ROI < 60%
                if learned_boost > 0 and current_roi < 60:
                    # Apply learned boost (value and decay learned from data)
                    exit_score += learned_boost
                    hold_boost_applied = True
                    boost_reason = f"learned new position protection ({minutes_held:.0f} min old)"
                    logger.info(f"🆕 LEARNED HOLD BOOST: Position {minutes_held:.0f} min old - "
                               f"adding +{learned_boost:.3f} HOLD boost (learned from 368 exits)")
                    logger.info(f"   Purpose: Data-driven protection based on historical early exit performance")
                elif learned_boost > 0:
                    logger.info(f"🚫 LEARNED HOLD BOOST BLOCKED: {hold_boost_disabled_reason}")
                    logger.info(f"   Would have added +{learned_boost:.3f} but HOLD disabled at high ROI")
            except Exception as e:
                logger.error(f"❌ Failed to get learned hold boost: {e} - using default behavior")
            
            # Check other HOLD boost conditions if learned boost wasn't applied
            # 🔥 FIX: All HOLD boosts blocked at ROI >= 80%
            if not hold_boost_applied and current_roi < 80 and tech_scores['is_at_support_in_uptrend']:
                exit_score += self.support_uptrend_boost
                hold_boost_applied = True
                boost_reason = "at support in uptrend"
                logger.info(f"🛡️ CHART-AWARE HOLD BOOST: Price at support in uptrend - "
                           f"adding +{self.support_uptrend_boost} to exit score")
            elif not hold_boost_applied and current_roi < 80 and high_liquidity and high_volume:
                # NEW: High activity boost - even if breaking support, high volume + liquidity = still bullish
                activity_boost = 0.25  # Smaller than support boost but still significant
                exit_score += activity_boost
                hold_boost_applied = True
                boost_reason = "high activity regime"
                logger.info(f"🚀 HIGH ACTIVITY BOOST: Excellent liquidity + massive volume - "
                           f"adding +{activity_boost} to exit score (normal volatility)")
            elif current_roi >= 80 and (tech_scores['is_at_support_in_uptrend'] or (high_liquidity and high_volume)):
                logger.info(f"🚫 CHART/ACTIVITY HOLD BOOST BLOCKED: {hold_boost_disabled_reason}")
            
            # 🆕 Dec 14, 2025: STABLE GROWER BOOST - Let winners run!
            # 🔥 JAN 7, 2026 FIX: Disabled at ROI >= 80% (expert rule: no HOLD protection at high ROI)
            # Detect stable growers: positive ROI + healthy structure + held for a while
            # This encourages holding longer on winning positions with steady growth
            stable_grower_boost = 0.0
            max_roi = tracking_state.max_roi_pct
            drawdown_from_peak = tracking_state.drawdown_from_peak_pct
            
            # Stable grower criteria:
            # 1. Currently profitable (ROI > 15%)
            # 2. Not far from peak (drawdown < 20%)
            # 3. Has been held for at least 15 minutes
            # 4. 🔥 NEW: ROI < 80% (no HOLD protection at high ROI)
            is_stable_grower = (
                current_roi >= 15 and  # Currently in profit
                current_roi < 80 and   # 🔥 NEW: HOLD blocked at high ROI
                max_roi >= 20 and  # Has shown potential (hit at least 20%)
                drawdown_from_peak < 20 and  # Not dumping from peak
                minutes_held >= 15  # Not a brand new position
            )
            
            if is_stable_grower:
                # Scale boost based on profit level (higher profit = more protection)
                if current_roi >= 50:
                    stable_grower_boost = 0.35  # Strong winner - max protection
                elif current_roi >= 30:
                    stable_grower_boost = 0.25  # Good winner
                else:
                    stable_grower_boost = 0.15  # Early winner
                
                # Additional boost for low drawdown (very stable)
                if drawdown_from_peak < 10:
                    stable_grower_boost += 0.10  # Near peak = extra hold
                
                exit_score += stable_grower_boost
                logger.info(f"🌱 STABLE GROWER BOOST: ROI={current_roi:.1f}%, MaxROI={max_roi:.1f}%, "
                           f"Drawdown={drawdown_from_peak:.1f}% - adding +{stable_grower_boost:.2f} to HOLD")
                logger.info(f"   Purpose: Let winners run - stable growth pattern detected")
                
                # Mark boost if not already marked
                if not hold_boost_applied:
                    hold_boost_applied = True
                    boost_reason = f"stable grower ({current_roi:.0f}% ROI, {drawdown_from_peak:.0f}% from peak)"
            elif current_roi >= 80 and current_roi >= 15 and max_roi >= 20:
                logger.info(f"🚫 STABLE GROWER BOOST BLOCKED: {hold_boost_disabled_reason}")
            
            # Clamp to [-1, 1] range
            exit_score = max(-1.0, min(1.0, exit_score))
            
            # 6. Determine action and reasoning
            action, reasoning = self._determine_action(exit_score, tech_scores, component_scores)
            
            # 7. Calculate confidence
            confidence = self._calculate_confidence(tech_scores, ml_score)
            
            result = {
                'exit_score': exit_score,
                'action': action,
                'component_scores': component_scores,
                'technical_scores': tech_scores,
                'hold_boost_applied': hold_boost_applied,
                'boost_reason': boost_reason,
                'stable_grower_boost': stable_grower_boost,  # Dec 14, 2025: Track stable grower boost
                'is_stable_grower': is_stable_grower,  # Dec 14, 2025: Flag for stable growers
                'high_activity_regime': (high_liquidity and high_volume),
                'liquidity_ratio': liquidity_ratio,
                'volume_profile': volume_profile,
                'reasoning': reasoning,
                'confidence': confidence,
                'timestamp': datetime.now().isoformat()
            }
            
            # Log detailed breakdown
            self._log_exit_score_breakdown(result)
            
            return result
            
        except Exception as e:
            logger.error(f"Error calculating exit score: {e}")
            return self._get_fallback_exit_score()
    
    def _get_ml_risk_score(self, token_data: Dict[str, Any], tracking_state) -> float:
        """
        Get ML-predicted risk score normalized to -1 to +1
        
        Returns:
            -1 = high predicted downside (bearish)
            0 = neutral
            +1 = low predicted downside (bullish)
        """
        try:
            # Extract features for ML model
            features_dict = self._extract_ml_features(token_data, tracking_state)
            
            # Try to get ML prediction (if models are trained)
            if self.ml_manager.risk_classifier and self.ml_manager.performance_predictor:
                # Use ML manager's extract_features method and predict
                ml_features = self.ml_manager.extract_features(features_dict)
                features_scaled = self.ml_manager.scaler.transform([ml_features])
                
                # Get risk probabilities [safe, risky, very_risky]
                risk_proba = self.ml_manager.risk_classifier.predict_proba(features_scaled)[0]
                
                # Calculate downside probability (risky + very_risky)
                downside_prob = risk_proba[1] + risk_proba[2]
                
                # Convert to score: high downside prob = negative score
                # downside_prob is 0-1, convert to -1 to +1
                ml_score = 1.0 - 2.0 * downside_prob
                
                logger.debug(f"📊 ML Risk: downside_prob={downside_prob:.2f}, ml_score={ml_score:.2f}")
                return ml_score
            else:
                # Fallback: use simple heuristics
                return self._fallback_ml_score(token_data, tracking_state)
                
        except Exception as e:
            logger.warning(f"ML risk prediction failed: {e}, using fallback")
            return self._fallback_ml_score(token_data, tracking_state)
    
    def _extract_ml_features(self, token_data: Dict[str, Any], tracking_state) -> Dict[str, Any]:
        """Extract features for ML model"""
        return {
            'current_roi': tracking_state.current_roi_pct,
            'max_roi': tracking_state.max_roi_pct,
            'time_in_trade': (datetime.now().timestamp() - tracking_state.entry_time) / 3600,
            'market_cap': token_data.get('market_cap', 0),
            'liquidity': token_data.get('liquidity', 0),
            'volume_24h': token_data.get('volume_24h', 0),
            'social_score': token_data.get('social_score', 0),
            'liquidity_ratio': token_data.get('liquidity', 0) / max(token_data.get('market_cap', 1), 1)
        }
    
    def _fallback_ml_score(self, token_data: Dict[str, Any], tracking_state) -> float:
        """
        Fallback ML score based on simple heuristics when ML models unavailable
        """
        # Simple heuristic: good liquidity ratio = lower risk
        liquidity = token_data.get('liquidity', 0)
        market_cap = token_data.get('market_cap', 1)
        liquidity_ratio = liquidity / max(market_cap, 1)
        
        # High liquidity ratio (>30%) = bullish (low risk)
        if liquidity_ratio > 0.3:
            return 0.3
        # Medium liquidity ratio (10-30%) = neutral
        elif liquidity_ratio > 0.1:
            return 0.0
        # Low liquidity ratio (<10%) = bearish (high risk)
        else:
            return -0.3
    
    def _calculate_volatility_score(self, technical_context: Dict[str, Any], 
                                   tracking_state) -> float:
        """
        Calculate volatility normalization score
        
        Memecoin-aware: ±20% ROI swings are NORMAL - don't treat them as danger
        
        🔥 FIX (Dec 3, 2025): Handle None values to prevent abs() TypeError
        """
        # 🔥 FIX: Use getattr with default and fallback with 'or' for None values
        current_roi = getattr(tracking_state, 'current_roi_pct', None) or 0
        roi_velocity_5min = technical_context.get('roi_velocity_5min') or 0
        volatility_regime = technical_context.get('volatility_regime') or 'normal'
        
        # For memecoins, volatility within ±20% is normal noise
        if abs(current_roi) < 20:
            # Low volatility = slight positive bias (don't exit on noise)
            if volatility_regime == 'low':
                return 0.1
            else:
                return 0.0
        
        # High volatility (±20-50%) but not catastrophic
        elif abs(current_roi) < 50:
            # If ROI velocity is slowing, that's slightly bullish
            if abs(roi_velocity_5min) < 10:
                return 0.0
            else:
                return -0.1
        
        # Extreme volatility (>50%)
        else:
            # Very bearish
            return -0.2
    
    def _normalize_to_score(self, value: float) -> float:
        """
        Normalize 0-1 values to -1 to +1 score range
        (0 = bearish, 0.5 = neutral, 1 = bullish)
        """
        return (value - 0.5) * 2.0
    
    def _determine_action(self, exit_score: float, tech_scores: Dict[str, Any],
                         component_scores: Dict[str, Any]) -> tuple:
        """
        Determine action and reasoning based on exit score
        """
        reasoning = []
        
        # Analyze components
        if component_scores['trend'] > 0.7:
            reasoning.append(f"Strong uptrend detected (score: {component_scores['trend']:.2f})")
        elif component_scores['trend'] < 0.3:
            reasoning.append(f"Downtrend detected (score: {component_scores['trend']:.2f})")
        
        if tech_scores['is_at_support_in_uptrend']:
            reasoning.append(f"Price at support level in uptrend - HOLD signal")
        
        if component_scores['structure'] > 0.5:
            reasoning.append(f"Bullish price structure (score: {component_scores['structure']:.2f})")
        elif component_scores['structure'] < -0.3:
            reasoning.append(f"Bearish price structure - breaking support")
        
        if component_scores['momentum'] > 0.7:
            reasoning.append(f"Strong bullish momentum")
        elif component_scores['momentum'] < 0.3:
            reasoning.append(f"Weak momentum")
        
        # Determine action
        if exit_score >= self.thresholds['strong_hold']:
            action = 'STRONG_HOLD'
            reasoning.append(f"Exit score {exit_score:.2f} indicates strong bullish conditions")
        elif exit_score >= self.thresholds['ride_volatility']:
            action = 'RIDE_VOLATILITY'
            reasoning.append(f"Exit score {exit_score:.2f} - within normal memecoin volatility range")
        elif exit_score >= self.thresholds['caution']:
            action = 'CAUTION'
            reasoning.append(f"Exit score {exit_score:.2f} - partial exits may be prudent")
        else:
            action = 'SELL_ALL'
            reasoning.append(f"Exit score {exit_score:.2f} indicates severe bearish conditions - SELL ALL")
        
        return action, reasoning
    
    def _calculate_confidence(self, tech_scores: Dict[str, Any], ml_score: float) -> float:
        """
        Calculate confidence in the exit decision
        """
        # Higher confidence when:
        # 1. Technical data quality is good
        # 2. All components agree (trending in same direction)
        # 3. Strong support/resistance levels detected
        
        data_quality = tech_scores.get('data_quality', 'low')
        
        if data_quality == 'high':
            base_confidence = 0.8
        elif data_quality == 'medium':
            base_confidence = 0.6
        else:
            base_confidence = 0.4
        
        # Boost confidence if at support in uptrend (clear signal)
        if tech_scores.get('is_at_support_in_uptrend'):
            base_confidence = min(1.0, base_confidence + 0.2)
        
        return base_confidence
    
    def _log_exit_score_breakdown(self, result: Dict[str, Any]):
        """Log detailed breakdown of exit score for debugging"""
        logger.info(f"📊 EXIT SCORE BREAKDOWN:")
        logger.info(f"   Final Score: {result['exit_score']:.3f} → Action: {result['action']}")
        logger.info(f"   Components:")
        for component, score in result['component_scores'].items():
            weight = self.weights.get(component, 0)
            logger.info(f"      {component}: {score:.3f} (weight: {weight:.2f})")
        logger.info(f"   HOLD Boost: {'+' if result['hold_boost_applied'] else 'NOT '}applied")
        logger.info(f"   Confidence: {result['confidence']:.2f}")
        logger.info(f"   Reasoning: {'; '.join(result['reasoning'])}")
    
    def _get_fallback_exit_score(self) -> Dict[str, Any]:
        """Fallback when exit score calculation fails"""
        logger.warning("⚠️ Using fallback exit score")
        return {
            'exit_score': 0.0,
            'action': 'RIDE_VOLATILITY',
            'component_scores': {
                'trend': 0.5,
                'structure': 0.0,
                'momentum': 0.5,
                'volatility': 0.0,
                'ml_risk': 0.0
            },
            'technical_scores': {},
            'hold_boost_applied': False,
            'reasoning': ['Fallback: insufficient data for exit scoring'],
            'confidence': 0.3,
            'timestamp': datetime.now().isoformat()
        }


# Global singleton instance
exit_score_composer = ExitScoreComposer()
