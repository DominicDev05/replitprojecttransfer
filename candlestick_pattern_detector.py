#!/usr/bin/env python3
"""
Candlestick Pattern Detector
============================

Identifies common candlestick patterns for entry/exit signal analysis.
Patterns include: doji, hammer, shooting star, engulfing, morning/evening star, etc.

Each pattern has:
- Pattern name
- Bullish/Bearish signal
- Confidence (0-1)
"""

import logging
import numpy as np
from typing import Dict, Any, List, Optional, Tuple

logger = logging.getLogger(__name__)

class CandlestickPatternDetector:
    """Detects candlestick patterns from price data"""
    
    def __init__(self):
        """Initialize pattern detector"""
        self.min_body_ratio = 0.1  # Minimum body size to avoid noise
        
    def detect_patterns(self, prices: List[float], volumes: Optional[List[float]] = None) -> Dict[str, Any]:
        """
        Detect candlestick patterns from price list
        
        Args:
            prices: List of prices (oldest to newest)
            volumes: Optional volume data
            
        Returns:
            Dictionary with detected patterns and signals
        """
        if not prices or len(prices) < 3:
            return {'patterns': [], 'primary_signal': 'neutral', 'confidence': 0}
        
        # Convert to OHLC approximation (since we only have prices)
        candles = self._prices_to_candles(prices)
        
        detected_patterns = []
        
        # Single candlestick patterns
        last_candle = candles[-1] if candles else None
        if last_candle:
            doji = self._is_doji(last_candle)
            if doji:
                detected_patterns.append(doji)
            
            hammer = self._is_hammer(last_candle)
            if hammer:
                detected_patterns.append(hammer)
            
            shooting_star = self._is_shooting_star(last_candle)
            if shooting_star:
                detected_patterns.append(shooting_star)
                
            spinning_top = self._is_spinning_top(last_candle)
            if spinning_top:
                detected_patterns.append(spinning_top)
        
        # Two candlestick patterns
        if len(candles) >= 2:
            engulfing = self._is_engulfing(candles[-2], candles[-1])
            if engulfing:
                detected_patterns.append(engulfing)
            
            harami = self._is_harami(candles[-2], candles[-1])
            if harami:
                detected_patterns.append(harami)
        
        # Three candlestick patterns
        if len(candles) >= 3:
            morning_star = self._is_morning_star(candles[-3], candles[-2], candles[-1])
            if morning_star:
                detected_patterns.append(morning_star)
            
            evening_star = self._is_evening_star(candles[-3], candles[-2], candles[-1])
            if evening_star:
                detected_patterns.append(evening_star)
            
            three_soldiers = self._is_three_white_soldiers(candles[-3], candles[-2], candles[-1])
            if three_soldiers:
                detected_patterns.append(three_soldiers)
            
            three_crows = self._is_three_black_crows(candles[-3], candles[-2], candles[-1])
            if three_crows:
                detected_patterns.append(three_crows)
        
        # 🔥 FIX (Nov 29, 2025): Add trend-based patterns ONLY when no candlestick patterns detected
        # This ensures we get meaningful data even with limited price history
        # Trend patterns have lower priority than candlestick patterns
        trend_pattern = None
        if len(prices) >= 3:
            trend_pattern = self._detect_trend_pattern(prices)
        
        # Determine primary signal - prioritize candlestick patterns over trend patterns
        if detected_patterns:
            primary_signal, confidence = self._aggregate_signals(detected_patterns)
            # 🔥 FIX (Nov 29, 2025): Set primary_pattern to most confident candlestick pattern name
            # Sort by confidence and get the best CANDLESTICK pattern (trend patterns are secondary)
            sorted_patterns = sorted(detected_patterns, key=lambda x: x.get('confidence', 0), reverse=True)
            primary_pattern = sorted_patterns[0].get('pattern', 'unknown') if sorted_patterns else 'none'
        elif trend_pattern:
            # Only use trend pattern if no candlestick patterns found
            primary_signal = trend_pattern.get('signal', 'neutral')
            confidence = trend_pattern.get('confidence', 0)
            primary_pattern = trend_pattern.get('pattern', 'none')
            detected_patterns = [trend_pattern]  # Include for pattern_count
        else:
            primary_signal = 'neutral'
            confidence = 0
            primary_pattern = 'none'
        
        return {
            'patterns': detected_patterns,
            'primary_signal': primary_signal,  # bullish, bearish, neutral
            'primary_pattern': primary_pattern,  # 🔥 FIX: Pattern name for database (hammer, doji, etc.)
            'confidence': confidence,  # 0-1
            'pattern_count': len(detected_patterns)
        }
    
    def _prices_to_candles(self, prices: List[float]) -> List[Dict[str, float]]:
        """Convert price list to approximate OHLC candles"""
        candles = []
        
        # Use sliding window to approximate candles
        window_size = min(4, len(prices))
        
        for i in range(len(prices) - window_size + 1):
            window = prices[i:i+window_size]
            candle = {
                'open': window[0],
                'high': max(window),
                'low': min(window),
                'close': window[-1]
            }
            candles.append(candle)
        
        # Add final candle (most recent)
        if len(prices) >= 2:
            candles.append({
                'open': prices[-2],
                'high': max(prices[-2], prices[-1]),
                'low': min(prices[-2], prices[-1]),
                'close': prices[-1]
            })
        
        return candles
    
    def _get_body_size(self, candle: Dict[str, float]) -> float:
        """Calculate body size"""
        return abs(candle['close'] - candle['open'])
    
    def _get_upper_shadow(self, candle: Dict[str, float]) -> float:
        """Calculate upper shadow length"""
        return candle['high'] - max(candle['open'], candle['close'])
    
    def _get_lower_shadow(self, candle: Dict[str, float]) -> float:
        """Calculate lower shadow length"""
        return min(candle['open'], candle['close']) - candle['low']
    
    def _get_candle_range(self, candle: Dict[str, float]) -> float:
        """Calculate total candle range"""
        return candle['high'] - candle['low']
    
    def _is_bullish(self, candle: Dict[str, float]) -> bool:
        """Check if candle is bullish"""
        return candle['close'] > candle['open']
    
    # === SINGLE CANDLESTICK PATTERNS ===
    
    def _is_doji(self, candle: Dict[str, float]) -> Optional[Dict[str, Any]]:
        """Detect doji pattern (indecision)"""
        body = self._get_body_size(candle)
        candle_range = self._get_candle_range(candle)
        
        if candle_range == 0:
            return None
        
        # Doji: very small body relative to range
        if body / candle_range < 0.1:
            return {
                'pattern': 'doji',
                'signal': 'neutral',  # Indecision
                'confidence': 0.7,
                'description': 'Market indecision - potential reversal point'
            }
        return None
    
    def _is_hammer(self, candle: Dict[str, float]) -> Optional[Dict[str, Any]]:
        """Detect hammer pattern (bullish reversal)"""
        body = self._get_body_size(candle)
        lower_shadow = self._get_lower_shadow(candle)
        upper_shadow = self._get_upper_shadow(candle)
        candle_range = self._get_candle_range(candle)
        
        if candle_range == 0:
            return None
        
        # Hammer: small body at top, long lower shadow
        if (lower_shadow > body * 2 and 
            upper_shadow < body * 0.3 and
            body / candle_range < 0.3):
            return {
                'pattern': 'hammer',
                'signal': 'bullish',
                'confidence': 0.75,
                'description': 'Bullish reversal - rejection of lower prices'
            }
        return None
    
    def _is_shooting_star(self, candle: Dict[str, float]) -> Optional[Dict[str, Any]]:
        """Detect shooting star pattern (bearish reversal)"""
        body = self._get_body_size(candle)
        lower_shadow = self._get_lower_shadow(candle)
        upper_shadow = self._get_upper_shadow(candle)
        candle_range = self._get_candle_range(candle)
        
        if candle_range == 0:
            return None
        
        # Shooting star: small body at bottom, long upper shadow
        if (upper_shadow > body * 2 and
            lower_shadow < body * 0.3 and
            body / candle_range < 0.3):
            return {
                'pattern': 'shooting_star',
                'signal': 'bearish',
                'confidence': 0.75,
                'description': 'Bearish reversal - rejection of higher prices'
            }
        return None
    
    def _is_spinning_top(self, candle: Dict[str, float]) -> Optional[Dict[str, Any]]:
        """Detect spinning top (indecision)"""
        body = self._get_body_size(candle)
        lower_shadow = self._get_lower_shadow(candle)
        upper_shadow = self._get_upper_shadow(candle)
        candle_range = self._get_candle_range(candle)
        
        if candle_range == 0:
            return None
        
        # Spinning top: small body, long shadows both sides
        if (body / candle_range < 0.3 and
            lower_shadow > body * 0.5 and
            upper_shadow > body * 0.5):
            return {
                'pattern': 'spinning_top',
                'signal': 'neutral',
                'confidence': 0.6,
                'description': 'Market indecision - equal buying/selling pressure'
            }
        return None
    
    # === TWO CANDLESTICK PATTERNS ===
    
    def _is_engulfing(self, prev: Dict[str, float], curr: Dict[str, float]) -> Optional[Dict[str, Any]]:
        """Detect engulfing pattern"""
        prev_body = self._get_body_size(prev)
        curr_body = self._get_body_size(curr)
        
        if prev_body == 0 or curr_body == 0:
            return None
        
        # Bullish engulfing: bearish candle followed by larger bullish
        if (not self._is_bullish(prev) and self._is_bullish(curr) and
            curr['close'] > prev['open'] and curr['open'] < prev['close']):
            return {
                'pattern': 'bullish_engulfing',
                'signal': 'bullish',
                'confidence': 0.8,
                'description': 'Strong bullish reversal - buyers overwhelm sellers'
            }
        
        # Bearish engulfing: bullish candle followed by larger bearish
        if (self._is_bullish(prev) and not self._is_bullish(curr) and
            curr['close'] < prev['open'] and curr['open'] > prev['close']):
            return {
                'pattern': 'bearish_engulfing',
                'signal': 'bearish',
                'confidence': 0.8,
                'description': 'Strong bearish reversal - sellers overwhelm buyers'
            }
        
        return None
    
    def _is_harami(self, prev: Dict[str, float], curr: Dict[str, float]) -> Optional[Dict[str, Any]]:
        """Detect harami pattern (inside bar)"""
        prev_body = self._get_body_size(prev)
        curr_body = self._get_body_size(curr)
        
        if prev_body == 0 or curr_body == 0:
            return None
        
        # Current candle inside previous candle's body
        if (curr['high'] < prev['high'] and curr['low'] > prev['low'] and
            curr_body < prev_body * 0.7):
            
            if self._is_bullish(prev) and not self._is_bullish(curr):
                return {
                    'pattern': 'bearish_harami',
                    'signal': 'bearish',
                    'confidence': 0.65,
                    'description': 'Potential bearish reversal - momentum weakening'
                }
            elif not self._is_bullish(prev) and self._is_bullish(curr):
                return {
                    'pattern': 'bullish_harami',
                    'signal': 'bullish',
                    'confidence': 0.65,
                    'description': 'Potential bullish reversal - momentum weakening'
                }
        
        return None
    
    # === THREE CANDLESTICK PATTERNS ===
    
    def _is_morning_star(self, first: Dict[str, float], second: Dict[str, float], 
                         third: Dict[str, float]) -> Optional[Dict[str, Any]]:
        """Detect morning star pattern (bullish reversal)"""
        first_body = self._get_body_size(first)
        second_body = self._get_body_size(second)
        third_body = self._get_body_size(third)
        
        if first_body == 0 or third_body == 0:
            return None
        
        # Morning star: bearish, small body, bullish
        if (not self._is_bullish(first) and 
            second_body < first_body * 0.3 and
            self._is_bullish(third) and
            third['close'] > (first['close'] + first['open']) / 2):
            return {
                'pattern': 'morning_star',
                'signal': 'bullish',
                'confidence': 0.85,
                'description': 'Strong bullish reversal - trend change likely'
            }
        return None
    
    def _is_evening_star(self, first: Dict[str, float], second: Dict[str, float],
                         third: Dict[str, float]) -> Optional[Dict[str, Any]]:
        """Detect evening star pattern (bearish reversal)"""
        first_body = self._get_body_size(first)
        second_body = self._get_body_size(second)
        third_body = self._get_body_size(third)
        
        if first_body == 0 or third_body == 0:
            return None
        
        # Evening star: bullish, small body, bearish
        if (self._is_bullish(first) and
            second_body < first_body * 0.3 and
            not self._is_bullish(third) and
            third['close'] < (first['close'] + first['open']) / 2):
            return {
                'pattern': 'evening_star',
                'signal': 'bearish',
                'confidence': 0.85,
                'description': 'Strong bearish reversal - trend change likely'
            }
        return None
    
    def _is_three_white_soldiers(self, first: Dict[str, float], second: Dict[str, float],
                                  third: Dict[str, float]) -> Optional[Dict[str, Any]]:
        """Detect three white soldiers (strong bullish continuation)"""
        # Three consecutive bullish candles with higher closes
        if (self._is_bullish(first) and self._is_bullish(second) and self._is_bullish(third) and
            second['close'] > first['close'] and third['close'] > second['close'] and
            second['open'] > first['open'] and third['open'] > second['open']):
            return {
                'pattern': 'three_white_soldiers',
                'signal': 'bullish',
                'confidence': 0.9,
                'description': 'Very strong bullish momentum - continuation likely'
            }
        return None
    
    def _is_three_black_crows(self, first: Dict[str, float], second: Dict[str, float],
                               third: Dict[str, float]) -> Optional[Dict[str, Any]]:
        """Detect three black crows (strong bearish continuation)"""
        # Three consecutive bearish candles with lower closes
        if (not self._is_bullish(first) and not self._is_bullish(second) and not self._is_bullish(third) and
            second['close'] < first['close'] and third['close'] < second['close'] and
            second['open'] < first['open'] and third['open'] < second['open']):
            return {
                'pattern': 'three_black_crows',
                'signal': 'bearish',
                'confidence': 0.9,
                'description': 'Very strong bearish momentum - continuation likely'
            }
        return None
    
    def _detect_trend_pattern(self, prices: List[float]) -> Optional[Dict[str, Any]]:
        """
        🔥 FIX (Nov 29, 2025): Detect trend-based patterns when candlestick detection fails
        This provides meaningful pattern data even with limited OHLC data
        
        Args:
            prices: List of prices (oldest to newest)
            
        Returns:
            Trend pattern dict or None
        """
        if len(prices) < 3:
            return None
        
        # Calculate price changes
        first_price = prices[0]
        last_price = prices[-1]
        mid_price = prices[len(prices) // 2]
        
        if first_price <= 0:
            return None
            
        total_change_pct = ((last_price - first_price) / first_price) * 100
        first_half_change = ((mid_price - first_price) / first_price) * 100 if first_price > 0 else 0
        second_half_change = ((last_price - mid_price) / mid_price) * 100 if mid_price > 0 else 0
        
        # 🔥 FIX (Dec 6, 2025): Adjusted thresholds for Pump.fun volatility
        # Pump.fun tokens are HIGHLY volatile - 30-50% swings are NORMAL
        # Old thresholds were designed for stable assets and penalized normal pullbacks
        
        # Detect trend patterns based on price movement
        if total_change_pct > 100:
            # Explosive pump - very bullish
            return {
                'pattern': 'explosive_pump',
                'signal': 'bullish',
                'confidence': min(0.8, 0.6 + total_change_pct / 500),
                'description': f'Explosive pump: +{total_change_pct:.1f}% price increase'
            }
        elif total_change_pct > 50:
            # Strong uptrend
            return {
                'pattern': 'strong_uptrend',
                'signal': 'bullish',
                'confidence': min(0.7, 0.5 + total_change_pct / 200),
                'description': f'Strong uptrend: +{total_change_pct:.1f}% price increase'
            }
        elif total_change_pct > 20:
            # Moderate uptrend
            return {
                'pattern': 'uptrend',
                'signal': 'bullish',
                'confidence': 0.6,
                'description': f'Uptrend: +{total_change_pct:.1f}% price increase'
            }
        elif total_change_pct < -75:
            # Catastrophic dump (likely rug) - strong bearish
            return {
                'pattern': 'catastrophic_dump',
                'signal': 'bearish',
                'confidence': 0.8,
                'description': f'Catastrophic dump: {total_change_pct:.1f}% - likely rug pull'
            }
        elif total_change_pct < -50:
            # Strong downtrend - but only moderate penalty for Pump.fun
            return {
                'pattern': 'strong_downtrend',
                'signal': 'bearish',
                'confidence': 0.6,  # Reduced from 0.7
                'description': f'Strong downtrend: {total_change_pct:.1f}% price decrease'
            }
        elif total_change_pct < -30:
            # Moderate downtrend - NEUTRAL for Pump.fun (normal volatility)
            return {
                'pattern': 'pullback',
                'signal': 'neutral',  # Changed from bearish to neutral
                'confidence': 0.5,
                'description': f'Normal pullback: {total_change_pct:.1f}% - typical Pump.fun volatility'
            }
        elif total_change_pct < -10:
            # Minor pullback - also neutral
            return {
                'pattern': 'minor_pullback',
                'signal': 'neutral',
                'confidence': 0.4,
                'description': f'Minor pullback: {total_change_pct:.1f}%'
            }
        elif first_half_change > 10 and second_half_change < -10:
            # V-top reversal (pumped then dumped)
            return {
                'pattern': 'v_top_reversal',
                'signal': 'bearish',
                'confidence': 0.65,
                'description': 'V-top reversal: price pumped then dumped'
            }
        elif first_half_change < -10 and second_half_change > 10:
            # V-bottom reversal (dumped then recovered)
            return {
                'pattern': 'v_bottom_reversal',
                'signal': 'bullish',
                'confidence': 0.65,
                'description': 'V-bottom reversal: price dumped then recovered'
            }
        elif abs(total_change_pct) < 5:
            # Consolidation/ranging
            return {
                'pattern': 'consolidation',
                'signal': 'neutral',
                'confidence': 0.5,
                'description': 'Consolidation: price moving sideways'
            }
        
        return None
    
    def _aggregate_signals(self, patterns: List[Dict[str, Any]]) -> Tuple[str, float]:
        """Aggregate multiple pattern signals into primary signal"""
        if not patterns:
            return 'neutral', 0
        
        bullish_score = 0
        bearish_score = 0
        total_confidence = 0
        
        for pattern in patterns:
            signal = pattern['signal']
            confidence = pattern['confidence']
            
            if signal == 'bullish':
                bullish_score += confidence
            elif signal == 'bearish':
                bearish_score += confidence
            
            total_confidence += confidence
        
        # Determine primary signal
        if bullish_score > bearish_score * 1.5:  # Strong bullish
            return 'bullish', min(bullish_score / len(patterns), 1.0)
        elif bearish_score > bullish_score * 1.5:  # Strong bearish
            return 'bearish', min(bearish_score / len(patterns), 1.0)
        else:
            return 'neutral', min(total_confidence / (len(patterns) * 2), 1.0)


# Global instance
candlestick_detector = CandlestickPatternDetector()
