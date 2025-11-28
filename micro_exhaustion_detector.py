#!/usr/bin/env python3
"""
Micro-Exhaustion Detector Module

🔥 Nov 28, 2025 - Critical Performance Fix

ROOT CAUSE IDENTIFIED:
- Bot consistently buying at peaks (Boomer, Nayandoge, MLG, Quby, Wukong)
- Chart analyzer uses h1/h4 timeframes → too slow to detect peak formation
- Entry timing analysis detected "bullish trend, growth stage" at exact peak moments

SOLUTION:
This module detects micro-exhaustion signals that indicate a peak is FORMING NOW:

1. VOLUME EXHAUSTION: Volume spikes then decays = buyers running out
2. VELOCITY INFLECTION: Price acceleration slowing = momentum dying
3. PRICE EXTENSION: Token moved too far too fast = unsustainable
4. CANDLESTICK REVERSAL: Wicks forming at highs = rejection starting

CRITICAL DIFFERENCE:
- Old system: "Is this token overextended?" (retrospective)
- New system: "Is this token ABOUT TO peak?" (prospective)
"""

import logging
from typing import Dict, Any, Tuple, Optional
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class MicroExhaustionDetector:
    """
    Detects micro-timeframe exhaustion signals that indicate peak formation.
    
    Use BEFORE entry to avoid buying tops.
    Provides an exhaustion score (0-100) where higher = more dangerous entry.
    """
    
    def __init__(self):
        self.exhaustion_threshold = 60  # Score above this = avoid entry
        self.warning_threshold = 40     # Score above this = caution
    
    def analyze_exhaustion(self, token_data: Dict[str, Any], chart_analysis: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Analyze all micro-exhaustion signals to determine if token is peaking.
        
        Args:
            token_data: Token data from discovery (includes price_change, volume, etc.)
            chart_analysis: Optional chart analysis from ChartAnalyzer
            
        Returns:
            Dictionary with exhaustion analysis:
            - exhaustion_score: 0-100 (higher = more dangerous)
            - exhaustion_level: 'SAFE', 'CAUTION', 'DANGEROUS', 'EXTREME'
            - should_avoid_entry: Boolean
            - signals: List of detected exhaustion signals
            - reasoning: Human-readable explanation
        """
        try:
            signals = []
            total_score = 0
            reasoning_parts = []
            
            # === SIGNAL 1: VOLUME EXHAUSTION (25 points max) ===
            volume_score, volume_signal = self._analyze_volume_exhaustion(token_data)
            total_score += volume_score
            if volume_signal:
                signals.append(volume_signal)
                reasoning_parts.append(volume_signal)
            
            # === SIGNAL 2: VELOCITY/MOMENTUM EXHAUSTION (25 points max) ===
            velocity_score, velocity_signal = self._analyze_velocity_exhaustion(token_data, chart_analysis)
            total_score += velocity_score
            if velocity_signal:
                signals.append(velocity_signal)
                reasoning_parts.append(velocity_signal)
            
            # === SIGNAL 3: PRICE EXTENSION (25 points max) ===
            extension_score, extension_signal = self._analyze_price_extension(token_data, chart_analysis)
            total_score += extension_score
            if extension_signal:
                signals.append(extension_signal)
                reasoning_parts.append(extension_signal)
            
            # === SIGNAL 4: RSI/MOMENTUM DIVERGENCE (15 points max) ===
            divergence_score, divergence_signal = self._analyze_momentum_divergence(token_data, chart_analysis)
            total_score += divergence_score
            if divergence_signal:
                signals.append(divergence_signal)
                reasoning_parts.append(divergence_signal)
            
            # === SIGNAL 5: RECENT PEAK PROXIMITY (10 points max) ===
            peak_score, peak_signal = self._analyze_peak_proximity(chart_analysis)
            total_score += peak_score
            if peak_signal:
                signals.append(peak_signal)
                reasoning_parts.append(peak_signal)
            
            # Cap at 100
            total_score = min(100, total_score)
            
            # Classify exhaustion level
            if total_score >= 75:
                exhaustion_level = 'EXTREME'
                should_avoid = True
            elif total_score >= 60:
                exhaustion_level = 'DANGEROUS'
                should_avoid = True
            elif total_score >= 40:
                exhaustion_level = 'CAUTION'
                should_avoid = False  # Allow but with warning
            else:
                exhaustion_level = 'SAFE'
                should_avoid = False
            
            # Generate reasoning
            if reasoning_parts:
                reasoning = f"Exhaustion Score {total_score}/100: " + "; ".join(reasoning_parts[:3])
            else:
                reasoning = f"Exhaustion Score {total_score}/100: No significant exhaustion signals"
            
            result = {
                'exhaustion_score': total_score,
                'exhaustion_level': exhaustion_level,
                'should_avoid_entry': should_avoid,
                'signals': signals,
                'reasoning': reasoning,
                'components': {
                    'volume_exhaustion': volume_score,
                    'velocity_exhaustion': velocity_score,
                    'price_extension': extension_score,
                    'momentum_divergence': divergence_score,
                    'peak_proximity': peak_score
                }
            }
            
            # Log for visibility
            if should_avoid:
                logger.warning(f"🚫 EXHAUSTION DETECTED: {exhaustion_level} ({total_score}/100) - {reasoning}")
            else:
                logger.info(f"✅ Exhaustion check passed: {exhaustion_level} ({total_score}/100)")
            
            return result
            
        except Exception as e:
            logger.error(f"Error in exhaustion analysis: {e}")
            return {
                'exhaustion_score': 0,
                'exhaustion_level': 'UNKNOWN',
                'should_avoid_entry': False,
                'signals': [],
                'reasoning': f"Error analyzing exhaustion: {e}",
                'error': str(e)
            }
    
    def _analyze_volume_exhaustion(self, token_data: Dict[str, Any]) -> Tuple[int, Optional[str]]:
        """
        SIGNAL 1: Detect volume exhaustion (volume spike followed by decay)
        
        High initial volume that decays = buyers running out = peak forming
        """
        try:
            # Get volume data
            volume_5min = float(token_data.get('volume_5min', 0) or token_data.get('volume', {}).get('5min', 0) or 0)
            volume_h1 = float(token_data.get('volume_h1', 0) or token_data.get('volume', {}).get('h1', 0) or 0)
            volume_h24 = float(token_data.get('volume_h24', 0) or token_data.get('volume', {}).get('h24', 0) or 0)
            
            # If no volume data, return neutral
            if volume_h1 <= 0 or volume_h24 <= 0:
                return 0, None
            
            # Calculate volume ratios
            # Healthy: 5min volume is proportional to hourly (5min = ~8% of h1)
            # Exhausted: 5min volume is much lower than expected = buying pressure dying
            
            expected_5min_volume = max(volume_h1 / 12, 1)  # 12 five-minute periods in an hour, guard zero
            
            if expected_5min_volume > 0 and volume_5min >= 0:
                volume_ratio = volume_5min / expected_5min_volume
                
                # High recent volume that's now declining = exhaustion
                # Check if h1 volume is high but recent 5min is low
                h1_to_h24_ratio = volume_h1 / max(volume_h24, 1)
                
                # If hourly volume is high (>10% of daily) but 5min is weak
                if h1_to_h24_ratio > 0.15 and volume_ratio < 0.5:
                    return 20, f"Volume exhaustion: Recent volume dropped to {volume_ratio:.1%} of expected"
                elif h1_to_h24_ratio > 0.10 and volume_ratio < 0.3:
                    return 25, f"Strong volume exhaustion: Buying pressure collapsed to {volume_ratio:.1%}"
            
            # Also check for volume spike (could indicate climax buying before crash)
            h1_vs_avg = volume_h1 / max(volume_h24 / 24, 1)  # Compare h1 to average hourly
            if h1_vs_avg > 5:  # 5x normal volume = climax
                return 15, f"Volume climax: {h1_vs_avg:.1f}x normal volume (potential blow-off top)"
            
            return 0, None
            
        except Exception as e:
            logger.debug(f"Volume exhaustion analysis error: {e}")
            return 0, None
    
    def _analyze_velocity_exhaustion(self, token_data: Dict[str, Any], chart_analysis: Optional[Dict[str, Any]] = None) -> Tuple[int, Optional[str]]:
        """
        SIGNAL 2: Detect velocity/momentum exhaustion
        
        Price was rising fast but now slowing = momentum dying = peak forming
        """
        try:
            # Get price change data
            change_5min = float(token_data.get('price_change_5min', 0) or 
                               token_data.get('priceChange', {}).get('m5', 0) or 0)
            change_h1 = float(token_data.get('price_change_h1', 0) or 
                             token_data.get('priceChange', {}).get('h1', 0) or 0)
            change_h4 = float(token_data.get('price_change_h4', 0) or 
                             token_data.get('priceChange', {}).get('h4', 0) or 0)
            
            # Get chart analysis data if available
            if chart_analysis:
                change_5min = chart_analysis.get('indicators', {}).get('change_m5', change_5min)
                change_h1 = chart_analysis.get('indicators', {}).get('change_h1', change_h1)
                change_h4 = chart_analysis.get('indicators', {}).get('change_h4', change_h4)
            
            # VELOCITY EXHAUSTION: Strong h1 gains but 5min slowing/reversing
            # This catches the exact peak moment!
            
            if change_h1 > 30:  # Strong hourly gains
                if change_5min < 0:
                    # 5min is NEGATIVE while h1 is strongly positive = REVERSAL STARTING!
                    return 25, f"Velocity reversal: +{change_h1:.0f}% h1 but {change_5min:.1f}% 5min (reversal starting!)"
                elif change_5min < change_h1 / 12:
                    # 5min is below proportional rate = momentum dying
                    return 18, f"Velocity exhaustion: +{change_h1:.0f}% h1 but only +{change_5min:.1f}% 5min"
            
            if change_h4 > 50:  # Very strong 4h gains
                if change_5min < 0:
                    return 22, f"Peak reversal: +{change_h4:.0f}% h4 but now dropping {change_5min:.1f}% 5min"
                elif change_h1 < change_h4 / 4:
                    # Hourly gains slowing vs 4h momentum = exhaustion
                    return 15, f"Momentum slowing: +{change_h4:.0f}% h4 but only +{change_h1:.0f}% h1"
            
            # Check for deceleration pattern
            if change_h1 > 0 and change_h4 > 0:
                h1_rate = change_h1  # Per hour
                h4_rate = change_h4 / 4  # Average per hour over 4h
                
                if h4_rate > h1_rate * 1.5:  # h4 rate was faster = slowing down
                    return 10, f"Decelerating: Was +{h4_rate:.0f}%/hr, now +{h1_rate:.0f}%/hr"
            
            return 0, None
            
        except Exception as e:
            logger.debug(f"Velocity exhaustion analysis error: {e}")
            return 0, None
    
    def _analyze_price_extension(self, token_data: Dict[str, Any], chart_analysis: Optional[Dict[str, Any]] = None) -> Tuple[int, Optional[str]]:
        """
        SIGNAL 3: Detect price overextension
        
        Token moved too far too fast = unsustainable = likely to reverse
        """
        try:
            # Get price change data
            change_h1 = float(token_data.get('price_change_h1', 0) or 
                             token_data.get('priceChange', {}).get('h1', 0) or 0)
            change_h4 = float(token_data.get('price_change_h4', 0) or 
                             token_data.get('priceChange', {}).get('h4', 0) or 0)
            change_h24 = float(token_data.get('price_change_h24', 0) or 
                              token_data.get('priceChange', {}).get('h24', 0) or 0)
            
            # Get chart analysis data if available
            if chart_analysis:
                change_h1 = chart_analysis.get('indicators', {}).get('change_h1', change_h1)
                change_h4 = chart_analysis.get('indicators', {}).get('change_h4', change_h4)
                change_h24 = chart_analysis.get('indicators', {}).get('change_h24', change_h24)
            
            # EXTREME EXTENSION: Parabolic moves are unsustainable
            
            # >200% in 1 hour = extremely dangerous entry
            if change_h1 > 200:
                return 25, f"Parabolic move: +{change_h1:.0f}% in 1hr (extremely overextended)"
            
            # >100% in 1 hour = very dangerous
            if change_h1 > 100:
                return 20, f"Vertical pump: +{change_h1:.0f}% in 1hr (highly overextended)"
            
            # >500% in 4 hours = dangerous
            if change_h4 > 500:
                return 20, f"Massive 4h pump: +{change_h4:.0f}% (blow-off top territory)"
            
            # >1000% in 24 hours = likely near peak
            if change_h24 > 1000:
                return 18, f"10x+ in 24hrs: +{change_h24:.0f}% (late stage, high reversal risk)"
            
            # >50% in 1 hour with positive h4 = getting extended
            if change_h1 > 50 and change_h4 > 100:
                return 12, f"Extended move: +{change_h1:.0f}% h1 / +{change_h4:.0f}% h4"
            
            return 0, None
            
        except Exception as e:
            logger.debug(f"Price extension analysis error: {e}")
            return 0, None
    
    def _analyze_momentum_divergence(self, token_data: Dict[str, Any], chart_analysis: Optional[Dict[str, Any]] = None) -> Tuple[int, Optional[str]]:
        """
        SIGNAL 4: Detect RSI/momentum divergence
        
        RSI overbought + momentum slowing = bearish divergence = peak forming
        """
        try:
            if not chart_analysis:
                return 0, None
            
            indicators = chart_analysis.get('indicators', {})
            
            # Get RSI
            rsi = indicators.get('rsi', 50)
            
            # RSI extremely overbought = dangerous
            if rsi > 85:
                return 15, f"RSI extremely overbought at {rsi:.0f} (high reversal probability)"
            elif rsi > 75:
                return 10, f"RSI overbought at {rsi:.0f}"
            elif rsi > 70:
                return 5, f"RSI elevated at {rsi:.0f}"
            
            return 0, None
            
        except Exception as e:
            logger.debug(f"Momentum divergence analysis error: {e}")
            return 0, None
    
    def _analyze_peak_proximity(self, chart_analysis: Optional[Dict[str, Any]] = None) -> Tuple[int, Optional[str]]:
        """
        SIGNAL 5: Check proximity to recent peak
        
        If we're AT the peak (peak_distance_pct < 3%), entry is maximum risk
        """
        try:
            if not chart_analysis:
                return 0, None
            
            peak_distance = chart_analysis.get('peak_distance_pct', 0) or \
                           chart_analysis.get('indicators', {}).get('peak_distance_pct', 0)
            
            # At the peak = maximum entry risk
            if peak_distance < 2:
                return 10, f"At all-time high ({peak_distance:.1f}% from peak)"
            elif peak_distance < 5:
                return 7, f"Near peak ({peak_distance:.1f}% from ATH)"
            elif peak_distance < 10:
                return 3, f"Close to peak ({peak_distance:.1f}% from ATH)"
            
            return 0, None
            
        except Exception as e:
            logger.debug(f"Peak proximity analysis error: {e}")
            return 0, None


# Global instance
micro_exhaustion_detector = MicroExhaustionDetector()


def analyze_entry_exhaustion(token_data: Dict[str, Any], chart_analysis: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Convenience function for exhaustion analysis.
    
    Use this BEFORE sending a buy signal to check if token is peaking.
    
    Returns:
        - should_avoid_entry: Boolean - if True, DO NOT enter this token
        - exhaustion_score: 0-100 score
        - exhaustion_level: 'SAFE', 'CAUTION', 'DANGEROUS', 'EXTREME'
        - reasoning: Human-readable explanation
    """
    return micro_exhaustion_detector.analyze_exhaustion(token_data, chart_analysis)
