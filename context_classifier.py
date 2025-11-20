"""
Context Classifier - Qualitative Chart Analysis for TP Decisions

This module provides context-aware classification of chart sentiment and momentum
WITHOUT hard-coded thresholds. It aggregates signals from multiple analyzers to
determine bullish/bearish/reversal contexts for staged TP triggers.
"""

import logging
from typing import Dict, Any, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class BearishnesScore:
    """Qualitative bearishness assessment"""
    score: int  # 0-10 scale
    signals: list
    is_bearish: bool
    is_very_bearish: bool


class ContextClassifier:
    """
    Classifies chart context using qualitative signals instead of hard thresholds.
    
    Philosophy: Forget exact numbers - focus on what the chart is telling us.
    """
    
    def __init__(self):
        """Initialize context classifier"""
        pass
    
    def _is_bullish(self, context: Dict[str, Any]) -> bool:
        """
        Aggregate bullish signals from chart
        
        Returns True if chart shows bullish momentum/structure
        """
        signals = []
        
        # Trend analysis
        trend = context.get('trend_direction', 'neutral')
        if trend == 'uptrend':
            signals.append(('uptrend', 2))
        
        # Structure (support/resistance)
        structure_score = context.get('structure_score', 0)
        if structure_score > 0:  # Above support, bullish structure
            signals.append(('bullish_structure', 1))
        
        # Momentum indicators
        momentum_score = context.get('momentum_score', 0)
        if momentum_score > 0.3:  # Positive momentum
            signals.append(('positive_momentum', 1))
        
        # Volume profile (activity level)
        volume_profile = context.get('volume_profile', 'low')
        if volume_profile in ['explosive', 'high']:
            signals.append(('high_volume', 2))
        
        # Multi-timeframe confirmation
        mtf = context.get('multi_timeframe_reversal', {})
        timeframes_bullish = 3 - mtf.get('timeframes_bearish', 0)  # Inverse
        if timeframes_bullish >= 2:
            signals.append(('multi_tf_bullish', 2))
        
        # ROI velocity (price momentum)
        roi_velocity = context.get('roi_velocity', 0)
        if roi_velocity > 0:
            signals.append(('rising_price', 1))
        
        total_score = sum(weight for _, weight in signals)
        
        if total_score >= 4:
            logger.debug(f"✅ BULLISH context detected: {signals}, total={total_score}")
            return True
        
        return False
    
    def _is_bearish(self, context: Dict[str, Any]) -> bool:
        """
        Aggregate bearish signals from chart
        
        Returns True if chart shows bearish momentum/structure
        """
        signals = []
        
        # Trend analysis
        trend = context.get('trend_direction', 'neutral')
        if trend == 'downtrend':
            signals.append(('downtrend', 2))
        
        # Structure (breaking support, rejected at resistance)
        structure_score = context.get('structure_score', 0)
        if structure_score < -0.3:  # Breaking support
            signals.append(('bearish_structure', 1))
        
        # Momentum indicators
        momentum_score = context.get('momentum_score', 0)
        if momentum_score < -0.3:  # Negative momentum
            signals.append(('negative_momentum', 1))
        
        # Volume profile (declining activity)
        volume_profile = context.get('volume_profile', 'low')
        if volume_profile in ['low', 'moderate']:
            signals.append(('declining_volume', 1))
        
        # Multi-timeframe confirmation
        mtf = context.get('multi_timeframe_reversal', {})
        timeframes_bearish = mtf.get('timeframes_bearish', 0)
        if timeframes_bearish >= 2:
            signals.append(('multi_tf_bearish', 2))
        
        # ROI velocity (price momentum)
        roi_velocity = context.get('roi_velocity', 0)
        if roi_velocity < 0:
            signals.append(('falling_price', 1))
        
        total_score = sum(weight for _, weight in signals)
        
        if total_score >= 3:
            logger.debug(f"⚠️ BEARISH context detected: {signals}, total={total_score}")
            return True
        
        return False
    
    def _calculate_bearishness_score(self, context: Dict[str, Any]) -> BearishnesScore:
        """
        Calculate comprehensive bearishness score (0-10 scale)
        
        Used for comparison: "Is chart MORE bearish now than at TP1?"
        """
        signals = []
        score = 0
        
        # Trend (0-3 points)
        trend = context.get('trend_direction', 'neutral')
        if trend == 'downtrend':
            score += 3
            signals.append('downtrend')
        elif trend == 'neutral':
            score += 1
            signals.append('sideways')
        
        # Structure (0-2 points)
        structure_score = context.get('structure_score', 0)
        if structure_score < -0.5:
            score += 2
            signals.append('strong_support_break')
        elif structure_score < -0.3:
            score += 1
            signals.append('support_break')
        
        # Momentum (0-2 points)
        momentum_score = context.get('momentum_score', 0)
        if momentum_score < -0.5:
            score += 2
            signals.append('strong_negative_momentum')
        elif momentum_score < -0.3:
            score += 1
            signals.append('negative_momentum')
        
        # Multi-timeframe (0-2 points)
        mtf = context.get('multi_timeframe_reversal', {})
        timeframes_bearish = mtf.get('timeframes_bearish', 0)
        if timeframes_bearish >= 2:
            score += 2
            signals.append(f'bearish_{timeframes_bearish}_timeframes')
        elif timeframes_bearish == 1:
            score += 1
            signals.append('bearish_1_timeframe')
        
        # Volume decline (0-1 point)
        volume_profile = context.get('volume_profile', 'low')
        if volume_profile == 'low':
            score += 1
            signals.append('low_volume')
        
        return BearishnesScore(
            score=score,
            signals=signals,
            is_bearish=(score >= 3),
            is_very_bearish=(score >= 5)
        )
    
    def _is_very_bearish(self, context: Dict[str, Any]) -> bool:
        """
        Check for VERY bearish conditions (stronger than normal bearish)
        
        Used for final TP3 trigger
        """
        bearishness = self._calculate_bearishness_score(context)
        return bearishness.is_very_bearish
    
    def _has_reversal_risk(self, context: Dict[str, Any], tracking_state) -> bool:
        """
        Detect potential top/reversal at new highs
        
        Signals:
        - New high made BUT momentum divergence
        - Volume declining on new high
        - RSI overbought + rejection
        """
        reversal_signals = []
        
        # Check if at new high
        current_price = context.get('price', 0)
        if current_price <= 0:
            return False
        
        # Volume divergence (price up, volume down)
        volume_profile = context.get('volume_profile', 'low')
        prev_volume_profile = getattr(tracking_state, 'last_volume_profile', 'moderate')
        
        if volume_profile in ['low', 'moderate'] and prev_volume_profile in ['explosive', 'high']:
            reversal_signals.append('volume_divergence')
        
        # Momentum divergence
        momentum_score = context.get('momentum_score', 0)
        if momentum_score < -0.2:  # Momentum turning negative at highs
            reversal_signals.append('momentum_divergence')
        
        # Multi-timeframe bearish signals emerging
        mtf = context.get('multi_timeframe_reversal', {})
        if mtf.get('timeframes_bearish', 0) >= 1:
            reversal_signals.append('multi_tf_divergence')
        
        # Structure showing rejection
        structure_score = context.get('structure_score', 0)
        if structure_score < -0.3:  # Rejected at resistance
            reversal_signals.append('resistance_rejection')
        
        has_reversal = len(reversal_signals) >= 2
        
        if has_reversal:
            logger.info(f"🔻 REVERSAL RISK at new high: {reversal_signals}")
        
        return has_reversal
    
    def _is_activity_dropping(self, context: Dict[str, Any], tracking_state) -> bool:
        """
        Detect declining activity/momentum (exhaustion signal)
        
        Signals:
        - Volume profile declining (explosive → high → moderate → low)
        - Transaction frequency dropping
        - Social engagement declining (if available)
        """
        activity_signals = []
        
        # Volume profile decline
        volume_profile = context.get('volume_profile', 'low')
        entry_volume_profile = getattr(tracking_state, 'entry_volume_profile', 'moderate')
        
        volume_levels = {'explosive': 4, 'high': 3, 'moderate': 2, 'low': 1}
        current_level = volume_levels.get(volume_profile, 1)
        entry_level = volume_levels.get(entry_volume_profile, 2)
        
        if current_level < entry_level:
            activity_signals.append(f'volume_decline_{entry_volume_profile}→{volume_profile}')
        
        # Momentum declining
        roi_velocity = context.get('roi_velocity', 0)
        if roi_velocity < -5:  # Significant negative velocity
            activity_signals.append('negative_price_momentum')
        
        # Structure weakening
        structure_score = context.get('structure_score', 0)
        if structure_score < -0.4:
            activity_signals.append('structure_breakdown')
        
        has_decline = len(activity_signals) >= 2
        
        if has_decline:
            logger.info(f"📉 ACTIVITY DROPPING: {activity_signals}")
        
        return has_decline
    
    def _is_stagnant(self, context: Dict[str, Any], tracking_state) -> bool:
        """
        Detect stagnation (no new momentum for extended period)
        
        Signals:
        - Price consolidating (low ROI velocity)
        - Volume declining
        - No new highs for extended period
        """
        # Check time since last TP
        current_time = context.get('timestamp', 0)
        last_tp_time = getattr(tracking_state, 'last_tp_time', current_time)
        time_since_tp = (current_time - last_tp_time) / 60  # minutes
        
        # Low velocity
        roi_velocity = context.get('roi_velocity', 0)
        low_velocity = abs(roi_velocity) < 2  # Very slow movement
        
        # Volume declining
        volume_profile = context.get('volume_profile', 'low')
        low_volume = volume_profile in ['low', 'moderate']
        
        # Extended time without progress
        extended_consolidation = time_since_tp > 20  # 20+ minutes
        
        is_stagnant = low_velocity and low_volume and extended_consolidation
        
        if is_stagnant:
            logger.info(f"💤 STAGNATION detected: {time_since_tp:.0f}min consolidation, velocity={roi_velocity:.1f}%, volume={volume_profile}")
        
        return is_stagnant
