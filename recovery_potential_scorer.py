"""
Recovery Potential Scorer
Predicts likelihood of price recovery after a dip/correction
Combines support proximity, momentum, and historical rebound rates
"""

import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

class RecoveryPotentialScorer:
    """Scores the probability of price recovery after a potential dump"""
    
    def __init__(self):
        self.logger = logger
    
    def score_recovery_potential(self, context: Dict[str, Any], historical_profile: Any = None) -> float:
        """
        Score recovery potential on 0-1 scale
        
        Args:
            context: Technical context with support, momentum, trend data
            historical_profile: Optional historical recovery data
        
        Returns:
            Float 0-1: Recovery probability (0=unlikely, 1=very likely)
        """
        try:
            recovery_score = 0.5  # Start neutral
            
            # === FACTOR 1: Support Proximity ===
            # Near strong support = higher recovery potential
            resistance_proximity = context.get('resistance_proximity', 'clear')
            current_roi = context.get('current_roi', 0)
            
            # Check if we're near support levels (psychologically important levels)
            if current_roi >= 180 and current_roi < 200:
                # Near 200% (3x) - major resistance, likely to pull back
                recovery_score -= 0.15
            elif current_roi >= 80 and current_roi < 100:
                # Near 100% (2x) - significant resistance
                recovery_score -= 0.10
            elif current_roi >= 45 and current_roi < 50:
                # Near 50% - minor resistance
                recovery_score -= 0.05
            elif current_roi >= 20 and current_roi < 30:
                # Above initial resistance - good support area
                recovery_score += 0.10
            
            # === FACTOR 2: Momentum Strength ===
            momentum = context.get('momentum_score', 0.5)
            
            if momentum > 0.8:
                # Very strong momentum - likely to recover from dips
                recovery_score += 0.25
            elif momentum > 0.6:
                # Good momentum
                recovery_score += 0.15
            elif momentum > 0.4:
                # Moderate momentum
                recovery_score += 0.05
            elif momentum < 0.3:
                # Weak momentum - unlikely to recover
                recovery_score -= 0.20
            elif momentum < 0.4:
                # Below average momentum
                recovery_score -= 0.10
            
            # === FACTOR 3: Trend Strength ===
            trend_strength = context.get('trend_strength', 0.5)
            
            if trend_strength > 0.7:
                # Strong uptrend - dips are buying opportunities
                recovery_score += 0.20
            elif trend_strength > 0.5:
                # Moderate uptrend
                recovery_score += 0.10
            elif trend_strength < 0.3:
                # Weak/downtrend - unlikely to recover
                recovery_score -= 0.15
            
            # === FACTOR 4: ROI Velocity ===
            roi_velocity_5min = context.get('roi_velocity_5min')
            roi_velocity_15min = context.get('roi_velocity_15min')
            
            # Positive velocity = still climbing, likely to recover from small dips
            if roi_velocity_5min is not None:
                if roi_velocity_5min > 20:
                    # Rapid gains - strong recovery potential
                    recovery_score += 0.15
                elif roi_velocity_5min > 10:
                    # Good gains
                    recovery_score += 0.10
                elif roi_velocity_5min > 0:
                    # Positive but slowing
                    recovery_score += 0.05
            
            # === FACTOR 5: Multi-Timeframe Reversal Analysis ===
            mtf_reversal = context.get('multi_timeframe_reversal', {})
            timeframes_bullish = mtf_reversal.get('timeframes_bullish', 0)
            timeframes_bearish = mtf_reversal.get('timeframes_bearish', 0)
            
            if timeframes_bullish >= 2:
                # Multiple timeframes bullish - strong recovery potential
                recovery_score += 0.20
            elif timeframes_bearish >= 2:
                # Multiple timeframes bearish - weak recovery potential
                recovery_score -= 0.25
            
            # === FACTOR 6: Liquidity Health ===
            liquidity_health = context.get('liquidity_health', 'unknown')
            
            if liquidity_health == 'excellent':
                # Strong liquidity = better recovery potential
                recovery_score += 0.15
            elif liquidity_health == 'good':
                recovery_score += 0.10
            elif liquidity_health == 'poor':
                # Weak liquidity = hard to recover
                recovery_score -= 0.15
            
            # === FACTOR 7: Volume Profile ===
            volume_profile = context.get('volume_profile', 'moderate')
            
            if volume_profile == 'explosive':
                # High volume = strong interest, better recovery
                recovery_score += 0.15
            elif volume_profile == 'high':
                recovery_score += 0.10
            elif volume_profile == 'low':
                # Low volume = weak recovery potential
                recovery_score -= 0.10
            
            # === FACTOR 8: Historical Recovery Rate ===
            if historical_profile:
                historical_recovery_rate = historical_profile.recovery_rate
                rebound_strength = historical_profile.rebound_strength
                
                # Strong historical recovery at this level
                if historical_recovery_rate > 0.7:
                    recovery_score += 0.25
                elif historical_recovery_rate > 0.5:
                    recovery_score += 0.15
                elif historical_recovery_rate < 0.3:
                    recovery_score -= 0.20
                
                # Add rebound strength factor
                recovery_score += rebound_strength * 0.2
            
            # === FACTOR 9: Time in Trade (Fatigue Factor) ===
            time_hours = context.get('time_in_trade_hours', 0)
            
            if time_hours > 48:
                # Extended holding - token may be exhausted
                recovery_score -= 0.10
            elif time_hours < 6:
                # Fresh position - more recovery potential
                recovery_score += 0.05
            
            # === FACTOR 10: Market Correlation ===
            market_corr = context.get('market_correlation', {})
            sector_bearish = market_corr.get('sector_bearish', False)
            
            if sector_bearish:
                # Sector-wide dump - hard to recover independently
                recovery_score -= 0.25
            elif market_corr.get('correlation_strength', 0) > 0.6:
                # Strong bearish correlation
                recovery_score -= 0.15
            
            # Clamp to 0-1 range
            recovery_score = max(0.0, min(1.0, recovery_score))
            
            # Classify recovery potential
            if recovery_score > 0.7:
                classification = "HIGH"
            elif recovery_score > 0.5:
                classification = "MODERATE"
            elif recovery_score > 0.3:
                classification = "LOW"
            else:
                classification = "VERY_LOW"
            
            logger.info(f"🔄 RECOVERY POTENTIAL: {classification} (score: {recovery_score:.2f})")
            
            return recovery_score
            
        except Exception as e:
            logger.error(f"Error scoring recovery potential: {e}")
            return 0.5  # Neutral default


# Singleton instance
recovery_potential_scorer = RecoveryPotentialScorer()
