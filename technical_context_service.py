"""
Technical Context Service

Production-grade wrapper for TechnicalPatternAnalyzer that provides:
1. Caching and error handling
2. Normalized numeric scores (0-1 ranges)
3. Fallback mechanisms for API failures
4. Integration-ready outputs for ExitScoreComposer
"""

import logging
import time
from typing import Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from technical_pattern_analyzer import TechnicalPatternAnalyzer

logger = logging.getLogger(__name__)


class TechnicalContextService:
    """
    Production wrapper for technical analysis with caching, normalization, and resilience
    """
    
    def __init__(self):
        """Initialize technical context service"""
        self.analyzer = TechnicalPatternAnalyzer()
        # 🚨 ARCHITECT FIX: Cache entries now store (scores, reference_price, timestamp)
        # This ensures cache hits require BOTH time validity AND price proximity
        self.cache = {}  # {token_address: (scores, reference_price, timestamp)}
        self.cache_ttl = 5  # 5 second TTL
        self.price_change_threshold = 3.0  # 3% price movement invalidates cache
        self.last_api_call = 0
        self.min_api_interval = 1.0  # Minimum 1 second between API calls (rate limiting)
        
    def get_technical_scores(self, token_address: str, current_price: float, 
                           signal_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Get normalized technical analysis scores for exit decision making
        
        Returns:
            Dict with normalized scores (0-1) for:
            - trend_score: 0=downtrend, 0.5=sideways, 1=uptrend
            - structure_score: -1=breaking support, 0=neutral, 1=at support in uptrend
            - momentum_score: 0=bearish, 0.5=neutral, 1=bullish
            - support_proximity: How close to support (0=far, 1=at support)
            - resistance_proximity: How close to resistance (0=far, 1=at resistance)
            - is_at_support_in_uptrend: Boolean flag for HOLD boost logic
        """
        try:
            # 🔥 CRITICAL FIX: Cache invalidation with reference price coupling
            # 🚨 ARCHITECT FIX: Cache hit requires BOTH conditions:
            #    1. TTL not expired (5s)
            #    2. Price within threshold (3%) of reference price
            cache_entry = self.cache.get(token_address)
            cache_reason = ""
            
            if cache_entry is None:
                # First time seeing this token → must calculate
                cache_reason = "first_calculation"
                
            elif current_price <= 0:
                # Invalid price → must recalculate and evict bad cache
                cache_reason = "invalid_price"
                if token_address in self.cache:
                    del self.cache[token_address]
                    
            else:
                # Cache exists - check if still valid
                cached_scores, reference_price, cached_timestamp = cache_entry
                
                # 🚨 ZERO-PRICE GUARD: Skip percentage math if reference price is zero/invalid
                if reference_price <= 0:
                    cache_reason = "invalid_reference_price"
                    del self.cache[token_address]  # Evict bad entry
                    
                else:
                    # Check both conditions:
                    time_elapsed = time.time() - cached_timestamp
                    price_change_pct = abs((current_price - reference_price) / reference_price) * 100
                    
                    if time_elapsed >= self.cache_ttl:
                        cache_reason = f"time_expired_{time_elapsed:.1f}s"
                        del self.cache[token_address]  # Evict expired entry
                        
                    elif price_change_pct >= self.price_change_threshold:
                        cache_reason = f"price_moved_{price_change_pct:.1f}pct"
                        del self.cache[token_address]  # Evict stale price entry
                        
                    else:
                        # ✅ CACHE HIT - Both conditions met!
                        logger.debug(f"📊 CACHE HIT for {token_address[:8]} (age={time_elapsed:.1f}s, price Δ={price_change_pct:.1f}%)")
                        return cached_scores
            
            # Rate limiting
            time_since_last_call = time.time() - self.last_api_call
            if time_since_last_call < self.min_api_interval:
                wait_time = self.min_api_interval - time_since_last_call
                time.sleep(wait_time)
            
            # 🔥 CACHE MISS - Recalculate technical scores
            logger.info(f"📊 CACHE MISS for {token_address[:8]} - reason: {cache_reason}")
            
            # Get raw analysis from TechnicalPatternAnalyzer
            self.last_api_call = time.time()
            if signal_data is None:
                signal_data = {'price_at_signal': current_price}
            
            raw_analysis = self.analyzer.analyze_technical_patterns(token_address, signal_data)
            
            # Normalize to scores
            scores = self._normalize_technical_analysis(raw_analysis, current_price)
            
            # 🚨 ARCHITECT FIX: Store (scores, reference_price, timestamp) as atomic unit
            # This ensures future cache hits can verify both time AND price validity
            cache_timestamp = time.time()
            self.cache[token_address] = (scores, current_price, cache_timestamp)
            
            # Cleanup old cache entries (keep only recent tokens)
            self._cleanup_cache()
            
            logger.info(f"📊 Technical scores for {token_address[:8]}: trend={scores['trend_score']:.2f}, "
                       f"structure={scores['structure_score']:.2f}, momentum={scores['momentum_score']:.2f} [FRESH]")
            
            return scores
            
        except Exception as e:
            logger.error(f"Error getting technical scores: {e}")
            return self._get_fallback_scores()
    
    def _normalize_technical_analysis(self, raw_analysis: Dict[str, Any], 
                                     current_price: float) -> Dict[str, Any]:
        """
        Normalize raw technical analysis into 0-1 scores for exit engine
        """
        try:
            # Extract components
            trend_analysis = raw_analysis.get('trend_analysis', {})
            support_resistance = raw_analysis.get('support_resistance', {})
            momentum_signals = raw_analysis.get('momentum_signals', {})
            position_analysis = raw_analysis.get('position_analysis', {})
            chart_patterns = raw_analysis.get('chart_patterns', {})
            
            # 1. TREND SCORE (0-1): Based on trend structure
            trend_score = self._calculate_trend_score(trend_analysis, chart_patterns)
            
            # 2. STRUCTURE SCORE (-1 to +1): Based on support/resistance position
            structure_score = self._calculate_structure_score(
                position_analysis, support_resistance, trend_analysis
            )
            
            # 3. MOMENTUM SCORE (0-1): Based on RSI and momentum
            momentum_score = self._calculate_momentum_score(momentum_signals)
            
            # 4. SUPPORT/RESISTANCE PROXIMITY (0-1)
            support_proximity = self._calculate_support_proximity(position_analysis)
            resistance_proximity = self._calculate_resistance_proximity(position_analysis)
            
            # 5. SPECIAL FLAG: At support in uptrend (for HOLD boost)
            is_at_support_in_uptrend = self._check_support_uptrend_condition(
                position_analysis, trend_analysis
            )
            
            # 🆕 Phase 1 (Dec 26, 2025): Extract diagonal trendline data
            # Note: TechnicalPatternAnalyzer.analyze_technical_patterns returns diagonal data as:
            # raw_analysis['diagonal_trendlines'] = {diagonal_pressure, descending_resistance, ascending_support, ...}
            diagonal_analysis = raw_analysis.get('diagonal_trendlines', {})
            diagonal_pressure = diagonal_analysis.get('diagonal_pressure', 0.0)  # -1 to +1 (was incorrectly 'net_pressure')
            diagonal_breakout_type = diagonal_analysis.get('breakout_type')  # 'bullish_diagonal_break', 'bearish_diagonal_break', or None
            descending_resistance = diagonal_analysis.get('descending_resistance')  # Dict with slope, distance, etc.
            ascending_support = diagonal_analysis.get('ascending_support')  # Dict with slope, distance, etc.
            descending_resistance_slope = descending_resistance.get('slope') if descending_resistance else None
            ascending_support_slope = ascending_support.get('slope') if ascending_support else None
            
            return {
                # Main scoring components (for ExitScoreComposer)
                'trend_score': trend_score,
                'structure_score': structure_score,
                'momentum_score': momentum_score,
                
                # Additional context
                'support_proximity': support_proximity,
                'resistance_proximity': resistance_proximity,
                'is_at_support_in_uptrend': is_at_support_in_uptrend,
                
                # Raw data for logging/debugging
                'trend_structure': trend_analysis.get('structure', 'undefined'),
                'nearest_support': position_analysis.get('nearest_support'),
                'nearest_resistance': position_analysis.get('nearest_resistance'),
                'rsi': momentum_signals.get('rsi', 50),
                
                # 🆕 Phase 1 (Dec 26, 2025): Diagonal trendline analysis
                'diagonal_pressure': diagonal_pressure,  # -1 (bearish) to +1 (bullish)
                'diagonal_breakout_type': diagonal_breakout_type,  # Breakout signal type
                'descending_resistance_slope': descending_resistance_slope,  # Slope of descending resistance
                'ascending_support_slope': ascending_support_slope,  # Slope of ascending support
                
                # Quality metrics
                'data_quality': self._assess_data_quality(raw_analysis),
                'analysis_timestamp': raw_analysis.get('analysis_timestamp', datetime.now().isoformat())
            }
            
        except Exception as e:
            logger.error(f"Error normalizing technical analysis: {e}")
            return self._get_fallback_scores()
    
    def _calculate_trend_score(self, trend_analysis: Dict[str, Any], 
                              chart_patterns: Dict[str, Any]) -> float:
        """
        Calculate trend score: 0=strong downtrend, 0.5=sideways, 1=strong uptrend
        """
        structure = trend_analysis.get('structure', 'undefined')
        quality = trend_analysis.get('quality', 'poor')
        
        # Base score from structure
        if structure == 'uptrend':
            base_score = 0.8
        elif structure == 'downtrend':
            base_score = 0.2
        elif structure == 'sideways':
            base_score = 0.5
        else:
            base_score = 0.5  # undefined
        
        # Adjust based on quality
        if quality == 'good':
            quality_multiplier = 1.0
        elif quality == 'moderate':
            quality_multiplier = 0.85
        else:
            quality_multiplier = 0.7
        
        # Factor in chart patterns
        patterns = chart_patterns.get('patterns', [])
        pattern_adjustment = 0
        for pattern in patterns:
            if pattern.get('signal') == 'bullish':
                pattern_adjustment += 0.1 * pattern.get('confidence', 0.5)
            elif pattern.get('signal') == 'bearish':
                pattern_adjustment -= 0.1 * pattern.get('confidence', 0.5)
        
        # Final score (clamped 0-1)
        score = base_score * quality_multiplier + pattern_adjustment
        return max(0.0, min(1.0, score))
    
    def _calculate_structure_score(self, position_analysis: Dict[str, Any],
                                   support_resistance: Dict[str, Any],
                                   trend_analysis: Dict[str, Any]) -> float:
        """
        Calculate structure score: -1=breaking support, 0=neutral, +1=bouncing at strong support
        """
        support_distance = position_analysis.get('support_distance_percent', 100)
        support_strength = position_analysis.get('support_strength', 0)
        structure = trend_analysis.get('structure', 'undefined')
        
        # Price at support (within 5%)
        if support_distance <= 5:
            # Strong support in uptrend = very bullish structure
            if structure == 'uptrend' and support_strength >= 3:
                return 1.0
            # Moderate support
            elif support_strength >= 2:
                return 0.6
            # Weak support
            else:
                return 0.3
        
        # Price slightly above support (5-15%)
        elif support_distance <= 15:
            if structure == 'uptrend':
                return 0.4
            else:
                return 0.0
        
        # Price far from support
        else:
            # In uptrend but far from levels = neutral
            if structure == 'uptrend':
                return 0.2
            # In downtrend = bearish structure
            elif structure == 'downtrend':
                return -0.5
            else:
                return 0.0
    
    def _calculate_momentum_score(self, momentum_signals: Dict[str, Any]) -> float:
        """
        Calculate momentum score: 0=bearish, 0.5=neutral, 1=bullish
        """
        rsi = momentum_signals.get('rsi', 50)
        momentum = momentum_signals.get('momentum', 'neutral')
        
        # RSI-based scoring (with memecoin adjustments - wider bands)
        if rsi >= 75:  # Strong overbought (memecoins can stay overbought longer)
            rsi_score = 0.9
        elif rsi >= 60:  # Bullish
            rsi_score = 0.75
        elif rsi >= 50:  # Slightly bullish
            rsi_score = 0.6
        elif rsi >= 40:  # Slightly bearish
            rsi_score = 0.4
        elif rsi >= 25:  # Bearish (memecoins wider band)
            rsi_score = 0.25
        else:  # Oversold
            rsi_score = 0.1
        
        # Adjust based on momentum label
        if momentum == 'bullish':
            return min(1.0, rsi_score + 0.1)
        elif momentum == 'bearish':
            return max(0.0, rsi_score - 0.1)
        else:
            return rsi_score
    
    def _calculate_support_proximity(self, position_analysis: Dict[str, Any]) -> float:
        """
        Calculate how close price is to nearest support: 0=far, 1=at support
        """
        support_distance = position_analysis.get('support_distance_percent', 100)
        
        if support_distance <= 2:
            return 1.0
        elif support_distance <= 5:
            return 0.8
        elif support_distance <= 10:
            return 0.5
        elif support_distance <= 20:
            return 0.3
        else:
            return 0.0
    
    def _calculate_resistance_proximity(self, position_analysis: Dict[str, Any]) -> float:
        """
        Calculate how close price is to nearest resistance: 0=far, 1=at resistance
        """
        resistance_distance = position_analysis.get('resistance_distance_percent', 100)
        
        if resistance_distance <= 2:
            return 1.0
        elif resistance_distance <= 5:
            return 0.8
        elif resistance_distance <= 10:
            return 0.5
        elif resistance_distance <= 20:
            return 0.3
        else:
            return 0.0
    
    def _check_support_uptrend_condition(self, position_analysis: Dict[str, Any],
                                        trend_analysis: Dict[str, Any]) -> bool:
        """
        Check if price is at support in an uptrend (triggers HOLD boost to prevent PEENK-style exits)
        """
        support_distance = position_analysis.get('support_distance_percent', 100)
        support_strength = position_analysis.get('support_strength', 0)
        structure = trend_analysis.get('structure', 'undefined')
        quality = trend_analysis.get('quality', 'poor')
        
        # Conditions for HOLD boost:
        # 1. Price within 5% of support
        # 2. Support has strength >= 2 (tested multiple times)
        # 3. Clear uptrend with good quality
        return (
            support_distance <= 5.0 and
            support_strength >= 2 and
            structure == 'uptrend' and
            quality in ['good', 'moderate']
        )
    
    def _assess_data_quality(self, raw_analysis: Dict[str, Any]) -> str:
        """
        Assess overall quality of technical analysis data
        """
        support_resistance = raw_analysis.get('support_resistance', {})
        trend_analysis = raw_analysis.get('trend_analysis', {})
        
        # Check if we have meaningful data
        has_support = len(support_resistance.get('support_levels', [])) > 0
        has_resistance = len(support_resistance.get('resistance_levels', [])) > 0
        has_trend = trend_analysis.get('structure', 'undefined') != 'undefined'
        
        if has_support and has_resistance and has_trend:
            return 'high'
        elif has_support or has_resistance or has_trend:
            return 'medium'
        else:
            return 'low'
    
    def _get_fallback_scores(self) -> Dict[str, Any]:
        """
        Fallback scores when technical analysis fails
        """
        logger.warning("⚠️ Using fallback technical scores (API failure)")
        return {
            'trend_score': 0.5,  # Neutral
            'structure_score': 0.0,  # Neutral
            'momentum_score': 0.5,  # Neutral
            'support_proximity': 0.0,
            'resistance_proximity': 0.0,
            'is_at_support_in_uptrend': False,
            'trend_structure': 'undefined',
            'nearest_support': None,
            'nearest_resistance': None,
            'rsi': 50,
            # 🆕 Phase 1 (Dec 26, 2025): Diagonal trendline fallbacks
            'diagonal_pressure': 0.0,  # Neutral
            'diagonal_breakout_type': None,
            'descending_resistance_slope': None,
            'ascending_support_slope': None,
            'data_quality': 'fallback',
            'analysis_timestamp': datetime.now().isoformat()
        }
    
    def _cleanup_cache(self):
        """Remove old cache entries to prevent memory leaks"""
        current_time = time.time()
        keys_to_delete = []
        
        for token_address, cache_entry in list(self.cache.items()):
            # Cache entry format: (scores, reference_price, timestamp)
            if isinstance(cache_entry, tuple) and len(cache_entry) >= 3:
                _, _, cached_timestamp = cache_entry
                # Delete entries older than 60s (12x TTL for safety margin)
                if current_time - cached_timestamp > self.cache_ttl * 12:
                    keys_to_delete.append(token_address)
            else:
                # Invalid format - delete
                keys_to_delete.append(token_address)
        
        for key in keys_to_delete:
            del self.cache[key]
        
        if keys_to_delete:
            logger.debug(f"🧹 Cache cleanup: removed {len(keys_to_delete)} expired entries")


# Global singleton instance
technical_context_service = TechnicalContextService()
