"""
Technical Pattern Analyzer

Advanced technical analysis for memecoin risk management:
1. Support and resistance levels
2. Chart patterns (head & shoulders, triangles, etc.)
3. Volume analysis
4. Moving averages and momentum
5. Breakout/breakdown detection
"""

import json
import logging
import numpy as np
import requests
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple

logger = logging.getLogger(__name__)

class TechnicalPatternAnalyzer:
    """
    Technical pattern analysis for memecoin trading signals
    """
    
    def __init__(self):
        """Initialize technical analyzer"""
        self.support_resistance_cache = {}
        self.pattern_cache = {}
        
    def analyze_technical_patterns(self, token_address: str, signal_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Comprehensive technical analysis for risk assessment
        """
        try:
            # Get extended price history
            price_history = self._get_extended_price_history(token_address)
            
            if not price_history or len(price_history) < 10:
                return self._get_default_analysis()
            
            # Core technical analysis
            support_resistance = self._find_support_resistance(price_history)
            chart_patterns = self._detect_chart_patterns(price_history)
            volume_analysis = self._analyze_volume_patterns(price_history)
            momentum_signals = self._calculate_momentum_indicators(price_history)
            trend_analysis = self._analyze_trend_structure(price_history)
            fibonacci_levels = self._calculate_fibonacci_levels(price_history)
            
            # Current position relative to levels
            current_price = price_history[-1]['price']
            position_analysis = self._analyze_current_position(
                current_price, support_resistance, signal_data
            )
            
            # Generate trading signals
            trading_signals = self._generate_trading_signals(
                support_resistance, chart_patterns, volume_analysis, 
                momentum_signals, position_analysis
            )
            
            return {
                'support_resistance': support_resistance,
                'chart_patterns': chart_patterns,
                'volume_analysis': volume_analysis,
                'momentum_signals': momentum_signals,
                'trend_analysis': trend_analysis,
                'fibonacci_levels': fibonacci_levels,
                'position_analysis': position_analysis,
                'trading_signals': trading_signals,
                'current_price': current_price,
                'analysis_timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error in technical analysis: {e}")
            return self._get_default_analysis()
    
    def _get_extended_price_history(self, token_address: str) -> List[Dict[str, Any]]:
        """
        Get extended price history for technical analysis.
        
        🆕 Dec 26, 2025 FIX: Now fetches REAL 1m OHLCV candles from Birdeye API
        instead of synthesizing 5-6 data points from percentage changes.
        This enables accurate pattern detection (head & shoulders, triangles, etc.)
        
        Priority:
        1. Birdeye OHLCV API (120 real candles)
        2. Fallback: Interpolated data from DexScreener percentage changes
        """
        import os
        
        # === PRIORITY 1: Try Birdeye OHLCV API (real candle data) ===
        birdeye_api_key = os.environ.get("BIRDEYE_API_KEY", "")
        if birdeye_api_key:
            try:
                birdeye_url = "https://public-api.birdeye.so/defi/ohlcv"
                time_to = int(datetime.now().timestamp())
                time_from = int((datetime.now() - timedelta(hours=2)).timestamp())
                
                params = {
                    "address": token_address,
                    "type": "1m",
                    "time_from": time_from,
                    "time_to": time_to
                }
                headers = {"X-API-KEY": birdeye_api_key}
                
                response = requests.get(birdeye_url, params=params, headers=headers, timeout=10)
                
                if response.status_code == 200:
                    data = response.json()
                    items = data.get('data', {}).get('items', [])
                    
                    if items and len(items) >= 20:
                        price_history = []
                        for item in items:
                            price_history.append({
                                'timestamp': datetime.fromtimestamp(item.get('unixTime', 0)),
                                'price': float(item.get('c', 0)),  # Close price
                                'open': float(item.get('o', 0)),
                                'high': float(item.get('h', 0)),
                                'low': float(item.get('l', 0)),
                                'volume': float(item.get('v', 0))
                            })
                        
                        price_history.sort(key=lambda x: x['timestamp'])
                        logger.info(f"📊 BIRDEYE OHLCV: Got {len(price_history)} REAL 1m candles for pattern analysis {token_address[:8]}...")
                        return price_history
                    else:
                        logger.debug(f"Birdeye returned {len(items) if items else 0} candles, trying fallback")
                else:
                    logger.debug(f"Birdeye OHLCV returned {response.status_code}, trying fallback")
                    
            except Exception as e:
                logger.debug(f"Birdeye OHLCV failed: {e}, trying fallback")
        
        # === PRIORITY 2: Fallback to interpolated DexScreener data ===
        try:
            url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
            response = requests.get(url, timeout=10)
            
            if response.status_code != 200:
                return []
            
            data = response.json()
            pairs = data.get('pairs', [])
            
            if not pairs:
                return []
            
            best_pair = max(pairs, key=lambda x: float(x.get('liquidity', {}).get('usd', 0)))
            current_price = float(best_pair.get('priceUsd', 0))
            
            if current_price <= 0:
                return []
            
            price_changes = best_pair.get('priceChange', {})
            volume_data = best_pair.get('volume', {})
            
            m5_change = float(price_changes.get('m5', 0))
            h1_change = float(price_changes.get('h1', 0))
            
            price_5m_ago = current_price / (1 + m5_change / 100) if m5_change != -100 else current_price * 2
            price_1h_ago = current_price / (1 + h1_change / 100) if h1_change != -100 else current_price * 2
            
            now = datetime.now()
            price_history = []
            volatility = max(abs(h1_change) / 100, 0.01)
            
            for minute in range(60, -1, -1):
                if minute == 0:
                    base_price = current_price
                elif minute <= 5:
                    ratio = minute / 5
                    base_price = current_price + ratio * (price_5m_ago - current_price)
                else:
                    ratio = (minute - 5) / (60 - 5)
                    base_price = price_5m_ago + ratio * (price_1h_ago - price_5m_ago)
                
                noise = (np.random.random() - 0.5) * volatility * 0.15
                close_price = base_price * (1 + noise)
                
                candle_vol = volatility * 0.05
                high_price = close_price * (1 + abs(np.random.random()) * candle_vol)
                low_price = close_price * (1 - abs(np.random.random()) * candle_vol)
                
                price_history.append({
                    'timestamp': now - timedelta(minutes=minute),
                    'price': close_price,
                    'open': low_price + np.random.random() * (high_price - low_price),
                    'high': high_price,
                    'low': low_price,
                    'volume': float(volume_data.get('h1', 0)) / 60
                })
            
            price_history.sort(key=lambda x: x['timestamp'])
            logger.info(f"📊 INTERPOLATED: Generated {len(price_history)} pseudo-candles for pattern analysis {token_address[:8]}... (pattern detection may be limited)")
            return price_history
            
        except Exception as e:
            logger.error(f"Error getting price history: {e}")
            return []
    
    def _find_support_resistance(self, price_history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Find support and resistance levels"""
        try:
            prices = [p['price'] for p in price_history]
            
            if len(prices) < 3:
                return {'support_levels': [], 'resistance_levels': [], 'strength': 'weak'}
            
            # Find local minima (support) and maxima (resistance)
            support_levels = []
            resistance_levels = []
            
            for i in range(1, len(prices) - 1):
                # Local minimum (support)
                if prices[i] < prices[i-1] and prices[i] < prices[i+1]:
                    support_levels.append({
                        'price': prices[i],
                        'timestamp': price_history[i]['timestamp'],
                        'strength': self._calculate_level_strength(prices, prices[i])
                    })
                
                # Local maximum (resistance)
                if prices[i] > prices[i-1] and prices[i] > prices[i+1]:
                    resistance_levels.append({
                        'price': prices[i],
                        'timestamp': price_history[i]['timestamp'],
                        'strength': self._calculate_level_strength(prices, prices[i])
                    })
            
            # Cluster nearby levels
            support_levels = self._cluster_levels(support_levels)
            resistance_levels = self._cluster_levels(resistance_levels)
            
            # Sort by strength
            support_levels.sort(key=lambda x: x['strength'], reverse=True)
            resistance_levels.sort(key=lambda x: x['strength'], reverse=True)
            
            # Overall strength assessment
            avg_strength = 'weak'
            if support_levels and resistance_levels:
                total_strength = sum(s['strength'] for s in support_levels[:3]) + \
                               sum(r['strength'] for r in resistance_levels[:3])
                if total_strength > 6:
                    avg_strength = 'strong'
                elif total_strength > 3:
                    avg_strength = 'moderate'
            
            return {
                'support_levels': support_levels[:5],  # Top 5 support levels
                'resistance_levels': resistance_levels[:5],  # Top 5 resistance levels
                'strength': avg_strength
            }
            
        except Exception as e:
            logger.error(f"Error finding support/resistance: {e}")
            return {'support_levels': [], 'resistance_levels': [], 'strength': 'weak'}
    
    def _calculate_level_strength(self, prices: List[float], level_price: float) -> int:
        """Calculate strength of support/resistance level"""
        touches = 0
        tolerance = level_price * 0.02  # 2% tolerance
        
        for price in prices:
            if abs(price - level_price) <= tolerance:
                touches += 1
        
        return min(touches, 5)  # Max strength of 5
    
    def _cluster_levels(self, levels: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Cluster nearby support/resistance levels"""
        if len(levels) <= 1:
            return levels
        
        clustered = []
        used_indices = set()
        
        for i, level in enumerate(levels):
            if i in used_indices:
                continue
            
            cluster = [level]
            cluster_price = level['price']
            cluster_strength = level['strength']
            
            # Find nearby levels to cluster
            for j, other_level in enumerate(levels[i+1:], i+1):
                if j in used_indices:
                    continue
                
                price_diff = abs(other_level['price'] - cluster_price) / cluster_price
                if price_diff <= 0.03:  # 3% tolerance for clustering
                    cluster.append(other_level)
                    cluster_strength += other_level['strength']
                    used_indices.add(j)
            
            # Create clustered level
            avg_price = sum(l['price'] for l in cluster) / len(cluster)
            clustered.append({
                'price': avg_price,
                'strength': cluster_strength,
                'touches': len(cluster),
                'timestamp': cluster[0]['timestamp']
            })
            
            used_indices.add(i)
        
        return clustered
    
    def _detect_chart_patterns(self, price_history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Detect chart patterns"""
        try:
            prices = [p['price'] for p in price_history]
            
            if len(prices) < 5:
                return {'patterns': [], 'trend': 'neutral'}
            
            patterns = []
            
            # Head and shoulders pattern
            if self._is_head_and_shoulders(prices):
                patterns.append({
                    'pattern': 'head_and_shoulders',
                    'signal': 'bearish',
                    'confidence': 0.7
                })
            
            # Inverse head and shoulders
            if self._is_inverse_head_and_shoulders(prices):
                patterns.append({
                    'pattern': 'inverse_head_and_shoulders',
                    'signal': 'bullish',
                    'confidence': 0.7
                })
            
            # Triangle patterns
            triangle_pattern = self._detect_triangle_pattern(prices)
            if triangle_pattern:
                patterns.append(triangle_pattern)
            
            # Double top/bottom
            double_pattern = self._detect_double_pattern(prices)
            if double_pattern:
                patterns.append(double_pattern)
            
            # Wedge patterns (rising wedge = bearish, falling wedge = bullish)
            wedge_pattern = self._detect_wedge_pattern(prices)
            if wedge_pattern:
                patterns.append(wedge_pattern)
            
            # Trend analysis
            trend = self._analyze_price_trend(prices)
            
            return {
                'patterns': patterns,
                'trend': trend,
                'pattern_count': len(patterns)
            }
            
        except Exception as e:
            logger.error(f"Error detecting chart patterns: {e}")
            return {'patterns': [], 'trend': 'neutral'}
    
    def _is_head_and_shoulders(self, prices: List[float]) -> bool:
        """Detect head and shoulders pattern"""
        if len(prices) < 5:
            return False
        
        # Simplified detection - look for high-low-higher_high-low-high pattern
        try:
            recent_prices = prices[-5:]
            
            # Check if it follows the pattern
            if (recent_prices[1] < recent_prices[0] and  # Left shoulder
                recent_prices[2] > recent_prices[1] and  # Head
                recent_prices[2] > recent_prices[0] and
                recent_prices[3] < recent_prices[2] and  # Right side down
                recent_prices[4] < recent_prices[2]):    # Right shoulder
                return True
        except:
            pass
        
        return False
    
    def _is_inverse_head_and_shoulders(self, prices: List[float]) -> bool:
        """Detect inverse head and shoulders pattern"""
        if len(prices) < 5:
            return False
        
        try:
            recent_prices = prices[-5:]
            
            # Inverse pattern - low-high-lower_low-high-low
            if (recent_prices[1] > recent_prices[0] and
                recent_prices[2] < recent_prices[1] and
                recent_prices[2] < recent_prices[0] and
                recent_prices[3] > recent_prices[2] and
                recent_prices[4] > recent_prices[2]):
                return True
        except:
            pass
        
        return False
    
    def _detect_triangle_pattern(self, prices: List[float]) -> Optional[Dict[str, Any]]:
        """Detect triangle patterns"""
        if len(prices) < 6:
            return None
        
        try:
            recent_prices = prices[-6:]
            highs = [recent_prices[i] for i in range(len(recent_prices)) if 
                    i == 0 or i == len(recent_prices)-1 or 
                    (recent_prices[i] > recent_prices[i-1] and recent_prices[i] > recent_prices[i+1])]
            
            lows = [recent_prices[i] for i in range(len(recent_prices)) if 
                   i == 0 or i == len(recent_prices)-1 or 
                   (recent_prices[i] < recent_prices[i-1] and recent_prices[i] < recent_prices[i+1])]
            
            if len(highs) >= 2 and len(lows) >= 2:
                # Ascending triangle - flat resistance, rising support
                if abs(highs[-1] - highs[0]) / highs[0] < 0.05 and lows[-1] > lows[0]:
                    return {
                        'pattern': 'ascending_triangle',
                        'signal': 'bullish',
                        'confidence': 0.6
                    }
                
                # Descending triangle - flat support, declining resistance
                if abs(lows[-1] - lows[0]) / lows[0] < 0.05 and highs[-1] < highs[0]:
                    return {
                        'pattern': 'descending_triangle',
                        'signal': 'bearish',
                        'confidence': 0.6
                    }
        except:
            pass
        
        return None
    
    def _detect_double_pattern(self, prices: List[float]) -> Optional[Dict[str, Any]]:
        """Detect double top/bottom patterns"""
        if len(prices) < 5:
            return None
        
        try:
            recent_prices = prices[-5:]
            max_price = max(recent_prices)
            min_price = min(recent_prices)
            
            max_indices = [i for i, p in enumerate(recent_prices) if p == max_price]
            min_indices = [i for i, p in enumerate(recent_prices) if p == min_price]
            
            # Double top
            if len(max_indices) >= 2 and max_indices[-1] - max_indices[0] >= 2:
                return {
                    'pattern': 'double_top',
                    'signal': 'bearish',
                    'confidence': 0.6
                }
            
            # Double bottom
            if len(min_indices) >= 2 and min_indices[-1] - min_indices[0] >= 2:
                return {
                    'pattern': 'double_bottom',
                    'signal': 'bullish',
                    'confidence': 0.6
                }
        except:
            pass
        
        return None
    
    def _detect_wedge_pattern(self, prices: List[float]) -> Optional[Dict[str, Any]]:
        """
        Detect wedge patterns (rising wedge = bearish, falling wedge = bullish)
        
        Rising Wedge: Both highs and lows trending up, but highs rising slower
        (converging trendlines) - signals bearish reversal
        
        Falling Wedge: Both highs and lows trending down, but lows falling slower
        (converging trendlines) - signals bullish reversal
        
        STRICT CRITERIA to avoid false positives on normal uptrends:
        - Requires minimum 3 pivot points for each trendline
        - Requires clear convergence (slopes must differ significantly)
        - Range must be narrowing measurably
        """
        if len(prices) < 15:  # Need more data for reliable wedge detection
            return None
        
        try:
            # Use more data for wedge detection
            recent_prices = prices[-20:] if len(prices) >= 20 else prices
            n = len(recent_prices)
            
            # Find pivot highs (local maxima) - require clearer peaks
            highs = []
            for i in range(2, n - 2):
                if (recent_prices[i] > recent_prices[i-1] and 
                    recent_prices[i] > recent_prices[i-2] and
                    recent_prices[i] > recent_prices[i+1] and
                    recent_prices[i] > recent_prices[i+2]):
                    highs.append((i, recent_prices[i]))
            
            # Find pivot lows (local minima) - require clearer troughs
            lows = []
            for i in range(2, n - 2):
                if (recent_prices[i] < recent_prices[i-1] and 
                    recent_prices[i] < recent_prices[i-2] and
                    recent_prices[i] < recent_prices[i+1] and
                    recent_prices[i] < recent_prices[i+2]):
                    lows.append((i, recent_prices[i]))
            
            # STRICT: Require minimum 3 pivot points for reliable trendline
            if len(highs) < 3 or len(lows) < 3:
                return None
            
            # Calculate slopes using linear regression-like approach (first and last pivots)
            high_slope = (highs[-1][1] - highs[0][1]) / max(highs[-1][0] - highs[0][0], 1)
            low_slope = (lows[-1][1] - lows[0][1]) / max(lows[-1][0] - lows[0][0], 1)
            
            # Normalize slopes relative to price
            avg_price = sum(recent_prices) / n
            high_slope_norm = high_slope / avg_price
            low_slope_norm = low_slope / avg_price
            
            # Calculate range convergence (range should be narrowing)
            first_range = highs[0][1] - lows[0][1]
            last_range = highs[-1][1] - lows[-1][1]
            range_ratio = last_range / first_range if first_range > 0 else 1.0
            
            # STRICT RISING WEDGE CRITERIA:
            # 1. Both slopes positive (uptrend)
            # 2. High slope CLEARLY less than low slope (converging)
            # 3. Range is narrowing (ratio < 0.7 = 30% narrower)
            if (high_slope_norm > 0.003 and low_slope_norm > 0.005 and
                low_slope_norm > high_slope_norm * 1.3 and  # Low slope at least 30% steeper
                range_ratio < 0.7):  # Range at least 30% narrower
                confidence = min(0.7, 0.5 + (1 - range_ratio) * 0.3)
                return {
                    'pattern': 'rising_wedge',
                    'signal': 'bearish',
                    'confidence': confidence
                }
            
            # STRICT FALLING WEDGE CRITERIA:
            # 1. Both slopes negative (downtrend)
            # 2. High slope CLEARLY more negative than low slope (converging)
            # 3. Range is narrowing
            if (high_slope_norm < -0.005 and low_slope_norm < -0.003 and
                high_slope_norm < low_slope_norm * 1.3 and  # High slope at least 30% steeper down
                range_ratio < 0.7):
                confidence = min(0.7, 0.5 + (1 - range_ratio) * 0.3)
                return {
                    'pattern': 'falling_wedge',
                    'signal': 'bullish',
                    'confidence': confidence
                }
                    
        except Exception as e:
            logger.debug(f"Wedge detection error: {e}")
        
        return None
    
    def _analyze_price_trend(self, prices: List[float]) -> str:
        """Analyze overall price trend"""
        if len(prices) < 3:
            return 'neutral'
        
        try:
            # Simple trend analysis
            start_price = prices[0]
            end_price = prices[-1]
            mid_price = prices[len(prices)//2]
            
            if end_price > start_price * 1.1:
                return 'bullish'
            elif end_price < start_price * 0.9:
                return 'bearish'
            else:
                return 'sideways'
        except:
            return 'neutral'
    
    def _analyze_volume_patterns(self, price_history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze volume patterns"""
        try:
            if len(price_history) < 3:
                return {'trend': 'neutral', 'strength': 'weak'}
            
            volumes = [p['volume'] for p in price_history if p['volume'] > 0]
            
            if not volumes:
                return {'trend': 'neutral', 'strength': 'weak'}
            
            # Volume trend
            if len(volumes) >= 3:
                recent_avg = sum(volumes[-3:]) / 3
                earlier_avg = sum(volumes[:-3]) / max(len(volumes[:-3]), 1)
                
                if recent_avg > earlier_avg * 1.2:
                    volume_trend = 'increasing'
                elif recent_avg < earlier_avg * 0.8:
                    volume_trend = 'decreasing'
                else:
                    volume_trend = 'stable'
            else:
                volume_trend = 'neutral'
            
            # Volume strength
            avg_volume = sum(volumes) / len(volumes)
            latest_volume = volumes[-1]
            
            if latest_volume > avg_volume * 2:
                strength = 'strong'
            elif latest_volume > avg_volume * 1.5:
                strength = 'moderate'
            else:
                strength = 'weak'
            
            return {
                'trend': volume_trend,
                'strength': strength,
                'latest_volume': latest_volume,
                'average_volume': avg_volume
            }
            
        except Exception as e:
            logger.error(f"Error analyzing volume: {e}")
            return {'trend': 'neutral', 'strength': 'weak'}
    
    def _calculate_fibonacci_levels(self, price_history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calculate Fibonacci retracement levels from recent swing high/low
        Returns key retracement levels and identifies if price is near a level
        """
        try:
            prices = [p['price'] for p in price_history]
            
            if len(prices) < 5:
                return {'levels': {}, 'current_level': None, 'at_fibonacci': False}
            
            # Find swing high and low
            swing_high = max(prices)
            swing_low = min(prices)
            current_price = prices[-1]
            
            if swing_high == swing_low:
                return {'levels': {}, 'current_level': None, 'at_fibonacci': False}
            
            price_range = swing_high - swing_low
            
            # Calculate Fibonacci retracement levels
            fib_levels = {
                '0.0': swing_low,
                '0.236': swing_low + (price_range * 0.236),
                '0.382': swing_low + (price_range * 0.382),
                '0.5': swing_low + (price_range * 0.5),
                '0.618': swing_low + (price_range * 0.618),
                '0.786': swing_low + (price_range * 0.786),
                '1.0': swing_high
            }
            
            # Check if current price is near a Fibonacci level (within 2%)
            tolerance = price_range * 0.02  # 2% tolerance
            at_fibonacci = False
            current_level = None
            
            for level_name, level_price in fib_levels.items():
                if abs(current_price - level_price) <= tolerance:
                    at_fibonacci = True
                    current_level = level_name
                    break
            
            return {
                'levels': fib_levels,
                'swing_high': swing_high,
                'swing_low': swing_low,
                'current_level': current_level,
                'at_fibonacci': at_fibonacci,
                'current_retracement_pct': ((current_price - swing_low) / price_range) if price_range > 0 else 0
            }
            
        except Exception as e:
            logger.error(f"Error calculating Fibonacci levels: {e}")
            return {'levels': {}, 'current_level': None, 'at_fibonacci': False}
    
    def _calculate_momentum_indicators(self, price_history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate momentum indicators"""
        try:
            prices = [p['price'] for p in price_history]
            
            if len(prices) < 3:
                return {'rsi': 50, 'momentum': 'neutral'}
            
            # Simple RSI calculation
            gains = []
            losses = []
            
            for i in range(1, len(prices)):
                change = prices[i] - prices[i-1]
                if change > 0:
                    gains.append(change)
                    losses.append(0)
                else:
                    gains.append(0)
                    losses.append(abs(change))
            
            if gains and losses:
                avg_gain = sum(gains) / len(gains)
                avg_loss = sum(losses) / len(losses)
                
                if avg_loss == 0:
                    rsi = 100
                else:
                    rs = avg_gain / avg_loss
                    rsi = 100 - (100 / (1 + rs))
            else:
                rsi = 50
            
            # Momentum analysis
            if rsi > 70:
                momentum = 'overbought'
            elif rsi < 30:
                momentum = 'oversold'
            elif rsi > 55:
                momentum = 'bullish'
            elif rsi < 45:
                momentum = 'bearish'
            else:
                momentum = 'neutral'
            
            return {
                'rsi': rsi,
                'momentum': momentum
            }
            
        except Exception as e:
            logger.error(f"Error calculating momentum: {e}")
            return {'rsi': 50, 'momentum': 'neutral'}
    
    def _analyze_trend_structure(self, price_history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze trend structure"""
        try:
            prices = [p['price'] for p in price_history]
            
            if len(prices) < 4:
                return {'structure': 'undefined', 'quality': 'poor'}
            
            # Find swing highs and lows
            swing_highs = []
            swing_lows = []
            
            for i in range(1, len(prices) - 1):
                if prices[i] > prices[i-1] and prices[i] > prices[i+1]:
                    swing_highs.append(prices[i])
                elif prices[i] < prices[i-1] and prices[i] < prices[i+1]:
                    swing_lows.append(prices[i])
            
            # Trend structure analysis
            structure = 'undefined'
            quality = 'poor'
            
            if len(swing_highs) >= 2 and len(swing_lows) >= 2:
                # Higher highs and higher lows = uptrend
                if swing_highs[-1] > swing_highs[0] and swing_lows[-1] > swing_lows[0]:
                    structure = 'uptrend'
                    quality = 'good'
                # Lower highs and lower lows = downtrend
                elif swing_highs[-1] < swing_highs[0] and swing_lows[-1] < swing_lows[0]:
                    structure = 'downtrend'
                    quality = 'good'
                # Mixed signals = sideways
                else:
                    structure = 'sideways'
                    quality = 'moderate'
            
            return {
                'structure': structure,
                'quality': quality,
                'swing_highs': len(swing_highs),
                'swing_lows': len(swing_lows)
            }
            
        except Exception as e:
            logger.error(f"Error analyzing trend structure: {e}")
            return {'structure': 'undefined', 'quality': 'poor'}
    
    def _analyze_current_position(self, current_price: float, support_resistance: Dict[str, Any], 
                                signal_data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze current price position relative to S/R levels"""
        try:
            signal_price = signal_data.get('price_at_signal', current_price)
            support_levels = support_resistance.get('support_levels', [])
            resistance_levels = support_resistance.get('resistance_levels', [])
            
            # Find nearest support and resistance
            nearest_support = None
            nearest_resistance = None
            
            for level in support_levels:
                if level['price'] < current_price:
                    if not nearest_support or level['price'] > nearest_support['price']:
                        nearest_support = level
            
            for level in resistance_levels:
                if level['price'] > current_price:
                    if not nearest_resistance or level['price'] < nearest_resistance['price']:
                        nearest_resistance = level
            
            # Calculate distances
            position_analysis = {
                'current_price': current_price,
                'signal_price': signal_price,
                'roi_percent': ((current_price - signal_price) / signal_price * 100) if signal_price > 0 else 0
            }
            
            if nearest_support:
                support_distance = ((current_price - nearest_support['price']) / current_price) * 100
                position_analysis.update({
                    'nearest_support': nearest_support['price'],
                    'support_distance_percent': support_distance,
                    'support_strength': nearest_support['strength']
                })
            
            if nearest_resistance:
                resistance_distance = ((nearest_resistance['price'] - current_price) / current_price) * 100
                position_analysis.update({
                    'nearest_resistance': nearest_resistance['price'],
                    'resistance_distance_percent': resistance_distance,
                    'resistance_strength': nearest_resistance['strength']
                })
            
            return position_analysis
            
        except Exception as e:
            logger.error(f"Error analyzing current position: {e}")
            return {'current_price': current_price}
    
    def _generate_trading_signals(self, support_resistance: Dict[str, Any], 
                                chart_patterns: Dict[str, Any], volume_analysis: Dict[str, Any],
                                momentum_signals: Dict[str, Any], position_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Generate trading signals based on technical analysis"""
        try:
            signals = {
                'action': 'HOLD',
                'urgency': 'LOW',
                'reasons': [],
                'confidence': 0.5
            }
            
            current_price = position_analysis.get('current_price', 0)
            nearest_support = position_analysis.get('nearest_support')
            nearest_resistance = position_analysis.get('nearest_resistance')
            support_distance = position_analysis.get('support_distance_percent', 100)
            resistance_distance = position_analysis.get('resistance_distance_percent', 100)
            
            # Support/Resistance based signals
            if nearest_support and support_distance <= 2:  # Within 2% of support
                support_strength = position_analysis.get('support_strength', 1)
                if support_strength >= 3:  # Strong support
                    signals['action'] = 'HOLD'
                    signals['reasons'].append(f"Near strong support level (${nearest_support:.6f})")
                    signals['confidence'] += 0.2
                else:  # Weak support - risk of breakdown
                    signals['action'] = 'SELL_WARNING'
                    signals['urgency'] = 'HIGH'
                    signals['reasons'].append(f"Near weak support - breakdown risk (${nearest_support:.6f})")
                    signals['confidence'] += 0.3
            
            elif nearest_resistance and resistance_distance <= 2:  # Within 2% of resistance
                resistance_strength = position_analysis.get('resistance_strength', 1)
                if resistance_strength >= 3:  # Strong resistance
                    signals['action'] = 'CONSIDER_PROFIT_TAKING'
                    signals['urgency'] = 'MEDIUM'
                    signals['reasons'].append(f"Near strong resistance (${nearest_resistance:.6f})")
                    signals['confidence'] += 0.2
            
            # Chart pattern signals
            for pattern in chart_patterns.get('patterns', []):
                if pattern['signal'] == 'bearish' and pattern['confidence'] > 0.6:
                    if signals['action'] in ['HOLD', 'CONSIDER_PROFIT_TAKING']:
                        signals['action'] = 'SELL_WARNING'
                        signals['urgency'] = 'HIGH'
                    signals['reasons'].append(f"Bearish pattern: {pattern['pattern']}")
                    signals['confidence'] += 0.15
                
                elif pattern['signal'] == 'bullish' and pattern['confidence'] > 0.6:
                    if signals['action'] == 'SELL_WARNING':
                        signals['action'] = 'HOLD'  # Cancel sell warning
                    signals['reasons'].append(f"Bullish pattern: {pattern['pattern']}")
                    signals['confidence'] += 0.1
            
            # Momentum signals
            rsi = momentum_signals.get('rsi', 50)
            momentum = momentum_signals.get('momentum', 'neutral')
            
            if momentum == 'overbought':
                signals['action'] = 'CONSIDER_PROFIT_TAKING'
                signals['reasons'].append(f"Overbought condition (RSI: {rsi:.1f})")
                signals['confidence'] += 0.1
            elif momentum == 'oversold' and signals['action'] != 'SELL_WARNING':
                signals['action'] = 'HOLD'
                signals['reasons'].append(f"Oversold - potential bounce (RSI: {rsi:.1f})")
                signals['confidence'] += 0.1
            
            # Volume confirmation
            volume_trend = volume_analysis.get('trend', 'neutral')
            volume_strength = volume_analysis.get('strength', 'weak')
            
            if volume_trend == 'decreasing' and volume_strength == 'weak':
                if signals['action'] in ['HOLD', 'CONSIDER_PROFIT_TAKING']:
                    signals['action'] = 'SELL_WARNING'
                    signals['urgency'] = 'MEDIUM'
                signals['reasons'].append("Decreasing volume - weakening interest")
                signals['confidence'] += 0.1
            
            # Overall trend consideration
            trend = chart_patterns.get('trend', 'neutral')
            if trend == 'bearish':
                if signals['action'] != 'IMMEDIATE_SELL':
                    signals['action'] = 'SELL_WARNING'
                    signals['urgency'] = 'HIGH'
                signals['reasons'].append("Overall bearish trend")
                signals['confidence'] += 0.15
            
            # Clamp confidence
            signals['confidence'] = min(signals['confidence'], 0.95)
            
            return signals
            
        except Exception as e:
            logger.error(f"Error generating trading signals: {e}")
            return {
                'action': 'HOLD',
                'urgency': 'LOW',
                'reasons': ['Technical analysis unavailable'],
                'confidence': 0.3
            }
    
    def _get_default_analysis(self) -> Dict[str, Any]:
        """Default analysis when data is insufficient"""
        return {
            'support_resistance': {'support_levels': [], 'resistance_levels': [], 'strength': 'weak'},
            'chart_patterns': {'patterns': [], 'trend': 'neutral'},
            'volume_analysis': {'trend': 'neutral', 'strength': 'weak'},
            'momentum_signals': {'rsi': 50, 'momentum': 'neutral'},
            'trend_analysis': {'structure': 'undefined', 'quality': 'poor'},
            'position_analysis': {},
            'trading_signals': {
                'action': 'HOLD',
                'urgency': 'LOW',
                'reasons': ['Insufficient data for analysis'],
                'confidence': 0.3
            },
            'analysis_timestamp': datetime.now().isoformat()
        }

# Global instance
technical_pattern_analyzer = TechnicalPatternAnalyzer()