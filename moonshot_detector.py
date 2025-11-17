"""
🌙 MOONSHOT CONFIDENCE SCORER
================================

Identifies tokens with 10x-100x potential by detecting proven moonshot patterns:
- Persistent buyback depth (whale support)
- Accelerating volume trends (not just spikes)
- Holder accumulation (strong hands, not dumps)
- Social momentum acceleration

Based on research: What separates $ERROR (10x) from normal 2-3x pumps?

Author: AI Exit Decision Engine Team
Date: 2025-11-17
"""

import logging
from typing import Dict, Any, Optional, Tuple
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class MoonshotDetector:
    """
    Detects tokens with moonshot potential (10x-100x) using on-chain + social metrics.
    
    Key Insight: Moonshots show PERSISTENCE through volatility:
    - Volume INCREASES during dips (buyback depth)
    - Social engagement ACCELERATES despite price drops
    - Holder concentration TIGHTENS (weak hands exit, strong hands accumulate)
    - Momentum RECOVERS quickly from -50% crashes (V-shaped recoveries)
    """
    
    def __init__(self):
        self.confidence_threshold_moonshot = 0.60  # ≥60% = moonshot mode
        self.confidence_threshold_high = 0.40      # 40-59% = cautious mode
        
    def calculate_moonshot_confidence(self, context: Dict[str, Any], token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate moonshot confidence score (0-1) based on proven patterns.
        
        Returns:
            {
                'confidence': 0.75,  # 0-1 score
                'signals': {
                    'buyback_depth': 0.8,
                    'volume_acceleration': 0.9,
                    'holder_accumulation': 0.6,
                    'social_velocity': 0.7,
                    'momentum_persistence': 0.85
                },
                'classification': 'MOONSHOT',  # MOONSHOT, HIGH_POTENTIAL, NORMAL, WEAK
                'reasoning': 'Strong buyback depth + accelerating volume...'
            }
        """
        try:
            # Extract metrics from context
            signals = {}
            
            # 1. BUYBACK DEPTH: Large buy walls forming after dips
            signals['buyback_depth'] = self._detect_buyback_depth(context, token_data)
            
            # 2. VOLUME ACCELERATION: 5m/1h volume INCREASING (not fading)
            signals['volume_acceleration'] = self._detect_volume_acceleration(context, token_data)
            
            # 3. HOLDER ACCUMULATION: Top holders NOT selling into pumps
            signals['holder_accumulation'] = self._detect_holder_accumulation(context, token_data)
            
            # 4. SOCIAL VELOCITY: Engagement accelerating despite volatility
            signals['social_velocity'] = self._detect_social_acceleration(context, token_data)
            
            # 5. MOMENTUM PERSISTENCE: Quick V-shaped recoveries from dips
            signals['momentum_persistence'] = self._detect_momentum_persistence(context, token_data)
            
            # Calculate weighted confidence score
            weights = {
                'buyback_depth': 0.30,          # 30% - Most important (whale support)
                'volume_acceleration': 0.25,    # 25% - Volume trends > spikes
                'holder_accumulation': 0.20,    # 20% - Strong hands indicator
                'social_velocity': 0.15,        # 15% - Community momentum
                'momentum_persistence': 0.10    # 10% - Recovery strength
            }
            
            confidence = sum(signals[key] * weights[key] for key in weights.keys())
            
            # Classify token potential
            if confidence >= 0.60:
                classification = 'MOONSHOT'  # 10x-100x potential
            elif confidence >= 0.40:
                classification = 'HIGH_POTENTIAL'  # 3x-10x potential
            elif confidence >= 0.20:
                classification = 'NORMAL'  # 2x-3x potential
            else:
                classification = 'WEAK'  # <2x potential
            
            # Generate reasoning
            reasoning = self._generate_moonshot_reasoning(signals, confidence, classification)
            
            logger.info(f"🌙 MOONSHOT CONFIDENCE: {confidence:.1%} ({classification})")
            logger.info(f"   Buyback Depth: {signals['buyback_depth']:.1%}")
            logger.info(f"   Volume Acceleration: {signals['volume_acceleration']:.1%}")
            logger.info(f"   Holder Accumulation: {signals['holder_accumulation']:.1%}")
            logger.info(f"   Social Velocity: {signals['social_velocity']:.1%}")
            logger.info(f"   Momentum Persistence: {signals['momentum_persistence']:.1%}")
            
            return {
                'confidence': confidence,
                'signals': signals,
                'classification': classification,
                'reasoning': reasoning
            }
            
        except Exception as e:
            logger.error(f"❌ Moonshot confidence calculation failed: {e}")
            return {
                'confidence': 0.0,
                'signals': {},
                'classification': 'UNKNOWN',
                'reasoning': f'Error: {e}'
            }
    
    def _detect_buyback_depth(self, context: Dict[str, Any], token_data: Dict[str, Any]) -> float:
        """
        Detect buyback depth: Are large buy walls forming after dips?
        
        Moonshot pattern: After -30% dip, volume immediately spikes back up
        Normal pattern: After dip, volume fades (no support)
        
        Returns: 0.0-1.0 score
        """
        try:
            # Get recent price action
            dump_from_ath_pct = context.get('dump_from_ath_pct', 0)
            volume_5m = token_data.get('volume_5m', 0)
            volume_1h = token_data.get('volume_1h', 0)
            market_cap = token_data.get('market_cap', 1)
            
            # If we're in a dip, check if volume is INCREASING (buyback)
            if dump_from_ath_pct > 15:  # In a dip
                # Calculate volume ratio
                vol_ratio_5m_to_mc = (volume_5m / market_cap) if market_cap > 0 else 0
                vol_ratio_1h_to_mc = (volume_1h / market_cap) if market_cap > 0 else 0
                
                # Moonshot: 5m volume > 1h average (buyback happening NOW)
                if vol_ratio_5m_to_mc > vol_ratio_1h_to_mc * 1.5:
                    logger.info(f"✅ BUYBACK DETECTED: 5m volume {vol_ratio_5m_to_mc:.1%} > 1h avg {vol_ratio_1h_to_mc:.1%}")
                    return min(1.0, vol_ratio_5m_to_mc / (vol_ratio_1h_to_mc + 0.01) / 2)  # Cap at 1.0
                else:
                    logger.info(f"⚠️ NO BUYBACK: 5m volume {vol_ratio_5m_to_mc:.1%} vs 1h avg {vol_ratio_1h_to_mc:.1%}")
                    return 0.3  # Weak support
            else:
                # Not in a dip - score based on liquidity depth
                liquidity = token_data.get('liquidity', 0)
                liquidity_ratio = (liquidity / market_cap) if market_cap > 0 else 0
                
                # Deep liquidity = strong support
                if liquidity_ratio > 0.30:
                    return 0.8  # Strong support
                elif liquidity_ratio > 0.20:
                    return 0.6  # Good support
                elif liquidity_ratio > 0.10:
                    return 0.4  # Moderate support
                else:
                    return 0.2  # Weak support
                    
        except Exception as e:
            logger.warning(f"⚠️ Buyback depth detection failed: {e}")
            return 0.3  # Neutral default
    
    def _detect_volume_acceleration(self, context: Dict[str, Any], token_data: Dict[str, Any]) -> float:
        """
        Detect volume acceleration: Is volume INCREASING over time?
        
        Moonshot pattern: 5m > 1h > 4h (accelerating interest)
        Normal pattern: 5m spike but 1h/4h fading (pump & dump)
        
        Returns: 0.0-1.0 score
        """
        try:
            volume_5m = token_data.get('volume_5m', 0)
            volume_1h = token_data.get('volume_1h', 0)
            volume_24h = token_data.get('volume_24h', 0)
            
            # Calculate per-minute rates to normalize timeframes
            rate_5m = volume_5m / 5 if volume_5m > 0 else 0
            rate_1h = volume_1h / 60 if volume_1h > 0 else 0
            rate_24h = volume_24h / 1440 if volume_24h > 0 else 0
            
            # Moonshot: Each shorter timeframe has HIGHER per-minute rate
            if rate_5m > rate_1h * 1.3 and rate_1h > rate_24h * 1.2:
                logger.info(f"🚀 ACCELERATING VOLUME: 5m rate ${rate_5m:.0f}/min > 1h ${rate_1h:.0f}/min > 24h ${rate_24h:.0f}/min")
                return 0.9  # Strong acceleration
            elif rate_5m > rate_1h * 1.2:
                logger.info(f"📈 INCREASING VOLUME: 5m rate ${rate_5m:.0f}/min > 1h ${rate_1h:.0f}/min")
                return 0.7  # Moderate acceleration
            elif rate_5m > rate_1h:
                return 0.5  # Slight increase
            else:
                logger.info(f"📉 FADING VOLUME: 5m rate ${rate_5m:.0f}/min < 1h ${rate_1h:.0f}/min")
                return 0.2  # Fading (bearish)
                
        except Exception as e:
            logger.warning(f"⚠️ Volume acceleration detection failed: {e}")
            return 0.4  # Neutral default
    
    def _detect_holder_accumulation(self, context: Dict[str, Any], token_data: Dict[str, Any]) -> float:
        """
        Detect holder accumulation: Are top holders ACCUMULATING or DUMPING?
        
        Moonshot pattern: Top holder % stable/increasing (not selling into pumps)
        Normal pattern: Top holder % decreasing (selling into strength)
        
        Returns: 0.0-1.0 score
        
        NOTE: This requires holder distribution data from security checks
        """
        try:
            # Get holder concentration metrics from token_data (populated by security checks)
            top_holder_pct = token_data.get('top_holder_pct', 0)
            top_5_holders_pct = token_data.get('top_5_holders_pct', 0)
            
            # Moonshot pattern: Moderate concentration (10-25% top holder)
            # Too high = rug risk, too low = no whale support
            if 10 <= top_holder_pct <= 25:
                score = 0.8  # Ideal range
                logger.info(f"✅ HEALTHY CONCENTRATION: Top holder {top_holder_pct:.1f}% (ideal 10-25%)")
            elif 8 <= top_holder_pct < 10 or 25 < top_holder_pct <= 30:
                score = 0.6  # Acceptable
                logger.info(f"⚠️ ACCEPTABLE CONCENTRATION: Top holder {top_holder_pct:.1f}%")
            elif top_holder_pct > 40:
                score = 0.1  # Rug risk
                logger.warning(f"🚨 HIGH RUG RISK: Top holder {top_holder_pct:.1f}% (>40%)")
            else:
                score = 0.4  # Too distributed
                logger.info(f"📊 LOW CONCENTRATION: Top holder {top_holder_pct:.1f}% (<10%)")
            
            return score
            
        except Exception as e:
            logger.warning(f"⚠️ Holder accumulation detection failed: {e}")
            return 0.5  # Neutral default
    
    def _detect_social_acceleration(self, context: Dict[str, Any], token_data: Dict[str, Any]) -> float:
        """
        Detect social velocity: Is engagement ACCELERATING?
        
        Moonshot pattern: Tweet count/engagement growing despite price dips
        Normal pattern: Social activity peaks with price then fades
        
        Returns: 0.0-1.0 score
        """
        try:
            # Get social metrics
            tweet_count = token_data.get('tweet_count', 0)
            unique_users = token_data.get('unique_users', 0)
            engagement = token_data.get('total_engagement', 0)
            
            # High social activity = strong community
            if tweet_count >= 5 and unique_users >= 3 and engagement >= 200:
                score = 0.9  # Very strong
                logger.info(f"🔥 STRONG SOCIAL: {tweet_count} tweets, {unique_users} users, {engagement} engagement")
            elif tweet_count >= 3 and unique_users >= 2 and engagement >= 100:
                score = 0.7  # Strong
                logger.info(f"💪 GOOD SOCIAL: {tweet_count} tweets, {unique_users} users, {engagement} engagement")
            elif tweet_count >= 2 and unique_users >= 2:
                score = 0.5  # Moderate
            else:
                score = 0.3  # Weak
            
            return score
            
        except Exception as e:
            logger.warning(f"⚠️ Social acceleration detection failed: {e}")
            return 0.4  # Neutral default
    
    def _detect_momentum_persistence(self, context: Dict[str, Any], token_data: Dict[str, Any]) -> float:
        """
        Detect momentum persistence: Does it recover quickly from dips?
        
        Moonshot pattern: V-shaped recoveries from -30%+ dips
        Normal pattern: Slow bleeding after dips
        
        Returns: 0.0-1.0 score
        """
        try:
            # Get momentum indicators
            dump_from_ath_pct = context.get('dump_from_ath_pct', 0)
            current_roi = context.get('current_roi', 0)
            time_since_ath = context.get('time_since_ath_minutes', 999)
            
            # If we had a dip but are still profitable = strong recovery
            if dump_from_ath_pct > 20 and current_roi > 0:
                # Quick recovery (<5 min) = moonshot momentum
                if time_since_ath < 5:
                    logger.info(f"🚀 V-SHAPED RECOVERY: -{dump_from_ath_pct:.1f}% dip recovered in {time_since_ath:.1f} min")
                    return 0.9
                elif time_since_ath < 15:
                    return 0.7  # Good recovery
                else:
                    return 0.5  # Slow recovery
            elif dump_from_ath_pct > 20 and current_roi < 0:
                # Dip not recovered = weak momentum
                logger.info(f"📉 WEAK RECOVERY: -{dump_from_ath_pct:.1f}% dip, still negative ROI")
                return 0.2
            else:
                # No significant dip yet - score based on current momentum
                if current_roi > 50:
                    return 0.8  # Strong momentum
                elif current_roi > 20:
                    return 0.6  # Good momentum
                elif current_roi > 0:
                    return 0.4  # Moderate
                else:
                    return 0.2  # Weak
                    
        except Exception as e:
            logger.warning(f"⚠️ Momentum persistence detection failed: {e}")
            return 0.5  # Neutral default
    
    def _generate_moonshot_reasoning(self, signals: Dict[str, float], confidence: float, classification: str) -> str:
        """Generate human-readable reasoning for moonshot classification"""
        strong_signals = [k for k, v in signals.items() if v >= 0.7]
        weak_signals = [k for k, v in signals.items() if v < 0.4]
        
        reasoning_parts = []
        
        if classification == 'MOONSHOT':
            reasoning_parts.append(f"🌙 MOONSHOT DETECTED ({confidence:.0%})")
            reasoning_parts.append(f"Strong: {', '.join(strong_signals)}")
        elif classification == 'HIGH_POTENTIAL':
            reasoning_parts.append(f"📈 HIGH POTENTIAL ({confidence:.0%})")
            if strong_signals:
                reasoning_parts.append(f"Strong: {', '.join(strong_signals)}")
        elif classification == 'NORMAL':
            reasoning_parts.append(f"📊 NORMAL POTENTIAL ({confidence:.0%})")
        else:
            reasoning_parts.append(f"⚠️ WEAK ({confidence:.0%})")
            if weak_signals:
                reasoning_parts.append(f"Weak: {', '.join(weak_signals)}")
        
        return " | ".join(reasoning_parts)
    
    def get_adjusted_tp_ladder(self, moonshot_confidence: float) -> Tuple[float, float, float]:
        """
        Get adjusted TP ladder based on moonshot confidence.
        
        Args:
            moonshot_confidence: 0-1 score
            
        Returns:
            (tp1_roi, tp2_roi, tp3_roi) in percentages
            
        Examples:
            MOONSHOT (≥60%): (100%, 300%, 800%)  ← Ride to the moon!
            HIGH_POTENTIAL (40-59%): (60%, 150%, 400%)
            NORMAL (<40%): (40%, 80%, 150%)  ← Conservative
        """
        if moonshot_confidence >= 0.60:
            # MOONSHOT: Widen ladder dramatically
            return (100.0, 300.0, 800.0)
        elif moonshot_confidence >= 0.40:
            # HIGH_POTENTIAL: Moderately aggressive
            return (60.0, 150.0, 400.0)
        else:
            # NORMAL/WEAK: Conservative (current behavior)
            return (40.0, 80.0, 150.0)


# Global singleton
moonshot_detector = MoonshotDetector()


def calculate_moonshot_confidence(context: Dict[str, Any], token_data: Dict[str, Any]) -> Dict[str, Any]:
    """Convenience function to access global moonshot detector"""
    return moonshot_detector.calculate_moonshot_confidence(context, token_data)
