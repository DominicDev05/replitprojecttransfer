#!/usr/bin/env python3
"""
Chart Analyzer Module

Analyzes token price charts, trends, and lifecycle patterns to prevent buy signals
during death spirals and late-stage token collapses.
"""

import asyncio
import aiohttp
import logging
import time
import numpy as np
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ChartAnalyzer:
    """
    Comprehensive chart analysis system that detects trends, lifecycle stages,
    and patterns to prevent buying tokens in death spiral phase.
    """
    
    def __init__(self):
        """Initialize the chart analyzer"""
        self.session = None
        self.base_url = "https://api.dexscreener.com/latest/dex"
        self.cache = {}
        self.cache_duration = 300  # 5 minutes cache
        
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=15),
                headers={
                    'User-Agent': 'Mozilla/5.0 (compatible; TokenBot/1.0)'
                }
            )
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    def _get_from_cache(self, key: str) -> Optional[List[Dict[str, Any]]]:
        """Get data from cache if not expired"""
        if key in self.cache:
            data, timestamp = self.cache[key]
            if time.time() - timestamp < self.cache_duration:
                return data
        return None
    
    def _add_to_cache(self, key: str, data: List[Dict[str, Any]]) -> None:
        """Add data to cache"""
        self.cache[key] = (data, time.time())
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=0.5, max=2),
        retry=retry_if_exception_type((aiohttp.ClientError, asyncio.TimeoutError))
    )
    async def get_price_history(self, token_address: str) -> Optional[List[Dict[str, Any]]]:
        """
        Get historical price data for trend analysis with API throttling and retry logic
        
        Args:
            token_address: Token contract address
            
        Returns:
            List of price data points or None if not available
        """
        # Check cache first
        cache_key = f"history_{token_address}"
        cached_data = self._get_from_cache(cache_key)
        if cached_data:
            logger.info(f"Using cached price history for {token_address}")
            return cached_data
        
        await self.ensure_session()
        
        # Add throttling delay to prevent 429 errors
        await asyncio.sleep(0.4)  # 400ms throttle between requests
        
        try:
            # Get token pairs for price history
            url = f"{self.base_url}/search/?q={token_address}"
            
            if self.session is None:
                logger.error("Session is None in get_price_history")
                return None
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    pairs = data.get('pairs', [])
                    
                    if not pairs:
                        logger.warning(f"No pairs found for price history: {token_address}")
                        return None
                    
                    # Find the best Solana pair
                    solana_pairs = [p for p in pairs if p and p.get('chainId') == 'solana']
                    if not solana_pairs:
                        logger.warning(f"No Solana pairs found for price history: {token_address}")
                        return None
                    
                    # Get the highest liquidity pair
                    best_pair = max(solana_pairs, key=lambda x: float((x.get('liquidity') or {}).get('usd', 0)))
                    
                    # Extract price change data across multiple timeframes
                    price_changes = best_pair.get('priceChange', {})
                    volume_data = best_pair.get('volume', {})
                    
                    # Create historical data structure
                    current_price = float(best_pair.get('priceUsd', 0))
                    history_data = []
                    
                    # Calculate historical prices from percentage changes
                    timeframes = ['m5', 'h1', 'h4', 'h6', 'h24']
                    for tf in timeframes:
                        if tf in price_changes:
                            change_pct = float(price_changes.get(tf, 0))
                            # Calculate historical price: current_price / (1 + change_pct/100)
                            historical_price = current_price / (1 + change_pct / 100) if change_pct != -100 else current_price * 2
                            
                            history_data.append({
                                'timeframe': tf,
                                'price': historical_price,
                                'current_price': current_price,
                                'change_pct': change_pct,
                                'volume': float(volume_data.get(tf, 0))
                            })
                    
                    # Cache the result
                    self._add_to_cache(cache_key, history_data)
                    
                    logger.info(f"Retrieved price history for {token_address}: {len(history_data)} data points")
                    return history_data
                    
                else:
                    logger.warning(f"Error fetching price history: {response.status}")
                    return None
                    
        except Exception as e:
            logger.error(f"Error getting price history for {token_address}: {e}")
            return None
    
    def calculate_trend_indicators(self, price_history: List[Dict[str, Any]]) -> Dict[str, float]:
        """
        EXPERT: Calculate technical indicators including RSI, momentum, and entry timing
        
        Args:
            price_history: List of historical price data
            
        Returns:
            Dictionary of calculated indicators including RSI and overextension signals
        """
        if not price_history or len(price_history) < 2:
            return {}
        
        indicators = {}
        
        # Get prices in chronological order (oldest first)
        prices = [point['price'] for point in reversed(price_history)]
        current_price = price_history[0]['current_price']
        
        try:
            # Price momentum (trend direction)
            if len(prices) >= 2:
                price_slope = (prices[-1] - prices[0]) / max(len(prices) - 1, 1)
                indicators['price_slope'] = price_slope
                
                # Short-term momentum (last 3 data points)
                if len(prices) >= 3:
                    short_slope = (prices[-1] - prices[-3]) / 2
                    indicators['short_momentum'] = short_slope
            
            # EXPERT: Calculate RSI (Relative Strength Index)
            if len(prices) >= 14:
                rsi = self._calculate_rsi(prices, period=14)
                indicators['rsi'] = rsi
                indicators['rsi_overbought'] = rsi > 70  # Overbought signal
                indicators['rsi_oversold'] = rsi < 30    # Oversold signal
            elif len(prices) >= 6:
                # Simplified RSI for shorter history
                rsi = self._calculate_rsi(prices, period=min(6, len(prices)))
                indicators['rsi'] = rsi
                indicators['rsi_overbought'] = rsi > 70
                indicators['rsi_oversold'] = rsi < 30
            
            # Price volatility
            if len(prices) >= 3:
                price_changes = [prices[i] - prices[i-1] for i in range(1, len(prices))]
                volatility = np.std(price_changes) if price_changes else 0
                indicators['volatility'] = volatility
            
            # Recent performance metrics
            for point in price_history:
                tf = point['timeframe']
                change_pct = point['change_pct']
                
                indicators[f'change_{tf}'] = change_pct
                indicators[f'volume_{tf}'] = point['volume']
            
            # Calculate peak distance (how far from recent high)
            max_historical_price = max(prices) if prices else current_price
            peak_distance = ((max_historical_price - current_price) / max_historical_price * 100) if max_historical_price > 0 else 0
            indicators['peak_distance_pct'] = peak_distance
            
            # Support/Resistance Analysis
            support_data = self._calculate_support_resistance(prices, current_price, price_history)
            indicators.update(support_data)
            
            # EXPERT: Entry timing analysis - detect if overextended (post-pump)
            entry_timing = self._analyze_entry_timing(indicators, prices, current_price)
            indicators.update(entry_timing)
            
            logger.info(f"EXPERT Indicators: RSI={indicators.get('rsi', 'N/A')}, "
                       f"slope={indicators.get('price_slope', 0):.6f}, "
                       f"peak_distance={peak_distance:.1f}%, "
                       f"h1_change={indicators.get('change_h1', 0):.1f}%, "
                       f"support_conf={indicators.get('support_confidence', 0):.2f}, "
                       f"entry_signal={indicators.get('entry_signal', 'NEUTRAL')}")
            
        except Exception as e:
            logger.error(f"Error calculating indicators: {e}")
            
        return indicators
    
    def _calculate_rsi(self, prices: List[float], period: int = 14) -> float:
        """
        EXPERT: Calculate Relative Strength Index (RSI)
        Returns: RSI value between 0-100
        """
        try:
            if len(prices) < period:
                period = len(prices)
            
            if period < 2:
                return 50.0  # Neutral if not enough data
            
            # Calculate price changes
            deltas = [prices[i] - prices[i-1] for i in range(1, len(prices))]
            
            # Separate gains and losses
            gains = [d if d > 0 else 0 for d in deltas]
            losses = [-d if d < 0 else 0 for d in deltas]
            
            # Calculate average gain and loss over the period
            avg_gain = sum(gains[-period:]) / period if gains else 0
            avg_loss = sum(losses[-period:]) / period if losses else 0
            
            # Calculate RS and RSI
            if avg_loss == 0:
                return 100.0 if avg_gain > 0 else 50.0
            
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
            
            return round(rsi, 2)
            
        except Exception as e:
            logger.error(f"Error calculating RSI: {e}")
            return 50.0  # Return neutral on error
    
    def _calculate_support_resistance(self, prices: List[float], current_price: float, price_history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calculate dynamic support and resistance levels using multiple methods:
        - VWAP bands (volume-weighted average price)
        - Anchored lows (recent swing lows)
        - Demand zones (price clustering)
        
        Returns support_confidence (0-1) indicating bounce vs breakdown
        """
        try:
            support_data = {}
            
            if len(prices) < 3:
                return {
                    'support_level': current_price * 0.95,
                    'resistance_level': current_price * 1.05,
                    'support_confidence': 0.5,
                    'support_validation': 'UNKNOWN'
                }
            
            # Method 1: Anchored Lows (recent swing lows as support)
            recent_low = min(prices[-5:]) if len(prices) >= 5 else min(prices)
            all_time_low = min(prices)
            
            # Method 2: Demand Zones (price levels with high volume clusters)
            # Group prices into bands and find high-volume zones
            price_min = min(prices)
            price_max = max(prices)
            price_range = price_max - price_min
            
            if price_range > 0:
                num_bands = min(10, len(prices))  # Create price bands
                band_width = price_range / num_bands
                
                # Calculate volume at each price level
                volume_by_band = {}
                for point in price_history:
                    price = point['price']
                    volume = point.get('volume', 0)
                    band_idx = int((price - price_min) / band_width) if band_width > 0 else 0
                    band_idx = min(band_idx, num_bands - 1)
                    volume_by_band[band_idx] = volume_by_band.get(band_idx, 0) + volume
                
                # Find strongest demand zone (highest volume band)
                if volume_by_band:
                    strongest_band = max(volume_by_band, key=volume_by_band.get)
                    demand_zone_price = price_min + (strongest_band * band_width)
                else:
                    demand_zone_price = recent_low
            else:
                demand_zone_price = recent_low
            
            # Method 3: VWAP-based support (volume-weighted moving average)
            if len(price_history) >= 3:
                total_pv = sum(point['price'] * point.get('volume', 1) for point in price_history)
                total_volume = sum(point.get('volume', 1) for point in price_history)
                vwap = total_pv / total_volume if total_volume > 0 else current_price
                
                # VWAP bands (±10% for volatile memecoins)
                vwap_support = vwap * 0.90
                vwap_resistance = vwap * 1.10
            else:
                vwap = current_price
                vwap_support = current_price * 0.90
                vwap_resistance = current_price * 1.10
            
            # Aggregate support level (weighted average of methods)
            support_level = (recent_low * 0.4) + (demand_zone_price * 0.3) + (vwap_support * 0.3)
            resistance_level = max(prices) * 0.95  # Recent high as resistance
            
            # Calculate Support Confidence (0-1)
            # Higher confidence = price holding well above support
            distance_from_support = ((current_price - support_level) / support_level * 100) if support_level > 0 else 0
            
            if distance_from_support > 15:
                # Price well above support - strong position
                support_confidence = 0.9
                support_validation = "STRONG_ABOVE_SUPPORT"
            elif distance_from_support > 5:
                # Price above support - healthy
                support_confidence = 0.7
                support_validation = "ABOVE_SUPPORT"
            elif distance_from_support > 0:
                # Price slightly above support - testing support
                support_confidence = 0.5
                support_validation = "TESTING_SUPPORT"
            elif distance_from_support > -3:
                # Price slightly below support - possible bounce or breakdown
                support_confidence = 0.3
                support_validation = "AT_SUPPORT"
            else:
                # Price well below support - breakdown
                support_confidence = 0.1
                support_validation = "SUPPORT_BREAKDOWN"
            
            support_data = {
                'support_level': support_level,
                'resistance_level': resistance_level,
                'support_confidence': support_confidence,
                'support_validation': support_validation,
                'distance_from_support_pct': distance_from_support,
                'vwap': vwap,
                'recent_low': recent_low,
                'demand_zone': demand_zone_price
            }
            
            logger.info(f"📊 Support Analysis: level=${support_level:.8f}, confidence={support_confidence:.2f}, "
                       f"validation={support_validation}, distance={distance_from_support:.1f}%")
            
            return support_data
            
        except Exception as e:
            logger.error(f"Error calculating support/resistance: {e}")
            return {
                'support_level': current_price * 0.95,
                'resistance_level': current_price * 1.05,
                'support_confidence': 0.5,
                'support_validation': 'ERROR'
            }
    
    def _analyze_entry_timing(self, indicators: Dict[str, Any], prices: List[float], current_price: float) -> Dict[str, Any]:
        """
        EXPERT: Analyze if this is a good entry point or if token is overextended (post-pump)
        """
        try:
            timing_analysis = {}
            
            # Get key indicators
            rsi = indicators.get('rsi', 50)
            change_m5 = indicators.get('change_m5', 0)
            change_h1 = indicators.get('change_h1', 0)
            peak_distance = indicators.get('peak_distance_pct', 0)
            
            # Detect overextension signals
            overextended_signals = 0
            
            # Signal 1: RSI overbought (>70)
            if rsi > 70:
                overextended_signals += 2
                timing_analysis['rsi_overextended'] = True
            
            # Signal 2: Massive recent pump (>50% in 5min or >100% in 1hr)
            if change_m5 > 50 or change_h1 > 100:
                overextended_signals += 3
                timing_analysis['recent_pump'] = True
            
            # Signal 3: At or near recent peak (<5% from peak)
            if peak_distance < 5:
                overextended_signals += 1
                timing_analysis['at_peak'] = True
            
            # Signal 4: Vertical price action (rapid acceleration)
            if len(prices) >= 3:
                recent_volatility = np.std(prices[-3:])
                avg_price = np.mean(prices[-3:])
                if avg_price > 0 and (recent_volatility / avg_price) > 0.3:  # >30% volatility
                    overextended_signals += 1
                    timing_analysis['high_volatility'] = True
            
            # Determine entry signal
            if overextended_signals >= 4:
                entry_signal = "AVOID_OVEREXTENDED"
                timing_analysis['entry_quality'] = "POOR"
                timing_analysis['reason'] = "Token is overextended - likely post-pump, high risk"
            elif overextended_signals >= 2:
                entry_signal = "CAUTION_EXTENDED"
                timing_analysis['entry_quality'] = "FAIR"
                timing_analysis['reason'] = "Some overextension signals - exercise caution"
            elif rsi < 30:
                entry_signal = "GOOD_OVERSOLD"
                timing_analysis['entry_quality'] = "GOOD"
                timing_analysis['reason'] = "Token oversold - potential bounce opportunity"
            elif 40 <= rsi <= 60 and change_h1 > 0:
                entry_signal = "GOOD_MOMENTUM"
                timing_analysis['entry_quality'] = "GOOD"
                timing_analysis['reason'] = "Healthy momentum with good RSI"
            else:
                entry_signal = "NEUTRAL"
                timing_analysis['entry_quality'] = "FAIR"
                timing_analysis['reason'] = "No clear overextension or opportunity signals"
            
            timing_analysis['entry_signal'] = entry_signal
            timing_analysis['overextended_signals'] = overextended_signals
            
            return timing_analysis
            
        except Exception as e:
            logger.error(f"Error in entry timing analysis: {e}")
            return {'entry_signal': 'NEUTRAL', 'entry_quality': 'FAIR'}
    
    def detect_trend_direction(self, indicators: Dict[str, float]) -> str:
        """
        Detect overall trend direction based on indicators
        
        Args:
            indicators: Calculated technical indicators
            
        Returns:
            Trend direction: 'bullish', 'neutral', 'bearish', 'death_spiral'
        """
        if not indicators:
            return 'neutral'
        
        # Get key metrics
        price_slope = indicators.get('price_slope', 0)
        short_momentum = indicators.get('short_momentum', 0)
        peak_distance = indicators.get('peak_distance_pct', 0)
        change_h1 = indicators.get('change_h1', 0)
        change_h4 = indicators.get('change_h4', 0)
        change_h24 = indicators.get('change_h24', 0)
        
        # Death spiral detection (highest priority) - CALIBRATED FOR MEMECOIN VOLATILITY
        death_signals = 0
        if peak_distance > 85:  # >85% down from peak (was 70%)
            death_signals += 2
        if change_h1 < -50:  # >50% drop in 1 hour (was 30%)
            death_signals += 2
        if change_h4 < -70:  # >70% drop in 4 hours (was 50%)
            death_signals += 2
        if price_slope < 0 and short_momentum < 0:  # Consistent downtrend
            death_signals += 1
        
        if death_signals >= 4:  # Require 4+ signals (was 3+)
            logger.warning(f"🚨 DEATH SPIRAL detected: peak_distance={peak_distance:.1f}%, "
                          f"h1_change={change_h1:.1f}%, death_signals={death_signals}")
            return 'death_spiral'
        
        # Bearish pattern detection - LESS AGGRESSIVE FOR MEMECOIN DISCOVERY
        bearish_signals = 0
        if peak_distance > 75:  # >75% down from peak (was 50%)
            bearish_signals += 1
        if change_h1 < -35:  # >35% drop in 1 hour (was 15%)
            bearish_signals += 1
        if change_h4 < -50:  # >50% drop in 4 hours (was 25%)
            bearish_signals += 1
        if price_slope < 0:  # Negative trend
            bearish_signals += 1
        if short_momentum < 0:  # Recent downward momentum
            bearish_signals += 1
        
        if bearish_signals >= 4:  # Require 4+ signals (was 3+)
            logger.info(f"📉 Bearish trend detected: bearish_signals={bearish_signals}")
            return 'bearish'
        
        # Bullish pattern detection
        bullish_signals = 0
        if change_h1 > 10:  # >10% gain in 1 hour
            bullish_signals += 1
        if change_h4 > 20:  # >20% gain in 4 hours
            bullish_signals += 1
        if price_slope > 0:  # Positive trend
            bullish_signals += 1
        if short_momentum > 0:  # Recent upward momentum
            bullish_signals += 1
        if peak_distance < 20:  # Close to recent highs
            bullish_signals += 1
        
        if bullish_signals >= 3:
            logger.info(f"📈 Bullish trend detected: bullish_signals={bullish_signals}")
            return 'bullish'
        
        # Default to neutral
        logger.info("➡️ Neutral trend detected")
        return 'neutral'
    
    def classify_lifecycle_stage(self, indicators: Dict[str, float]) -> str:
        """
        Classify the token's lifecycle stage
        
        Args:
            indicators: Technical indicators
            
        Returns:
            Lifecycle stage: 'birth', 'growth', 'peak', 'decline', 'death'
        """
        if not indicators:
            return 'unknown'
        
        peak_distance = indicators.get('peak_distance_pct', 0)
        change_h24 = indicators.get('change_h24', 0)
        volume_h24 = indicators.get('volume_h24', 0)
        
        # Death stage: Massive decline
        if peak_distance > 80 or change_h24 < -70:
            return 'death'
        
        # Decline stage: Significant drop
        if peak_distance > 50 or change_h24 < -40:
            return 'decline'
        
        # Peak stage: High but starting to turn
        if peak_distance > 20 and change_h24 < -10:
            return 'peak'
        
        # Growth stage: Rising with good momentum
        if change_h24 > 50 and volume_h24 > 100000:
            return 'growth'
        
        # Birth stage: Early or small movements
        if abs(change_h24) < 50:
            return 'birth'
        
        return 'unknown'
    
    def calculate_trend_score(self, trend_direction: str, lifecycle_stage: str, indicators: Dict[str, float]) -> int:
        """
        Calculate numerical trend score for conviction scoring integration
        
        Args:
            trend_direction: Detected trend direction
            lifecycle_stage: Token lifecycle stage
            indicators: Technical indicators
            
        Returns:
            Trend score: +3 to -5
        """
        base_scores = {
            'bullish': 3,
            'neutral': 0,
            'bearish': -3,
            'death_spiral': -5
        }
        
        score = base_scores.get(trend_direction, 0)
        
        # Lifecycle adjustments
        lifecycle_adjustments = {
            'death': -2,
            'decline': -1,
            'peak': -1,
            'growth': 1,
            'birth': 0
        }
        
        score += lifecycle_adjustments.get(lifecycle_stage, 0)
        
        # Additional penalties for extreme conditions
        peak_distance = indicators.get('peak_distance_pct', 0)
        if peak_distance > 90:  # Extreme crash
            score -= 1
        
        # Cap the score
        score = max(-5, min(3, score))
        
        logger.info(f"📊 Trend Score: {score} (direction={trend_direction}, stage={lifecycle_stage})")
        return score
    
    async def analyze_token_chart(self, token_address: str) -> Dict[str, Any]:
        """
        Complete chart analysis for a token
        
        Args:
            token_address: Token contract address
            
        Returns:
            Complete analysis results
        """
        logger.info(f"🔍 Starting chart analysis for {token_address}")
        
        try:
            # Get price history
            price_history = await self.get_price_history(token_address)
            if not price_history:
                logger.warning(f"No price history available for {token_address}")
                return {
                    'chart_pattern': 'unknown',
                    'trend_direction': 'neutral',
                    'lifecycle_stage': 'unknown',
                    'trend_score': 0,
                    'volume_trend': 'unknown',
                    'support_level': 0,
                    'resistance_level': 0,
                    'price_momentum': 0,
                    'indicators': {},
                    'analysis_available': False,
                    'peak_distance_pct': 0,
                    'h1_change': 0,
                    'h4_change': 0,
                    'h24_change': 0
                }
            
            # Calculate indicators
            indicators = self.calculate_trend_indicators(price_history)
            
            # Detect trend and lifecycle
            trend_direction = self.detect_trend_direction(indicators)
            lifecycle_stage = self.classify_lifecycle_stage(indicators)
            
            # Calculate final score
            trend_score = self.calculate_trend_score(trend_direction, lifecycle_stage, indicators)
            
            analysis_result = {
                'trend_direction': trend_direction,
                'lifecycle_stage': lifecycle_stage,
                'trend_score': trend_score,
                'indicators': indicators,
                'analysis_available': True,
                'peak_distance_pct': indicators.get('peak_distance_pct', 0),
                'h1_change': indicators.get('change_h1', 0),
                'h4_change': indicators.get('change_h4', 0),
                'h24_change': indicators.get('change_h24', 0)
            }
            
            logger.info(f"✅ Chart analysis complete: {trend_direction} trend, {lifecycle_stage} stage, score={trend_score}")
            return analysis_result
            
        except Exception as e:
            logger.error(f"Error in chart analysis for {token_address}: {e}")
            return {
                'chart_pattern': 'unknown',
                'trend_direction': 'neutral',
                'lifecycle_stage': 'unknown',
                'trend_score': 0,
                'volume_trend': 'unknown',
                'support_level': 0,
                'resistance_level': 0,
                'price_momentum': 0,
                'indicators': {},
                'analysis_available': False,
                'peak_distance_pct': 0,
                'h1_change': 0,
                'h4_change': 0,
                'h24_change': 0,
                'error': str(e)
            }
    
    def should_block_signal(self, analysis: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Determine if a signal should be blocked based on chart analysis
        
        Args:
            analysis: Chart analysis results
            
        Returns:
            Tuple of (should_block, reason)
        """
        if not analysis.get('analysis_available', False):
            return False, "No chart data available"
        
        trend_direction = analysis.get('trend_direction', 'neutral')
        trend_score = analysis.get('trend_score', 0)
        lifecycle_stage = analysis.get('lifecycle_stage', 'unknown')
        peak_distance = analysis.get('peak_distance_pct', 0)
        h1_change = analysis.get('h1_change', 0)
        indicators = analysis.get('indicators', {})
        
        # CRITICAL BUG FIX: Block tokens in blow-off top phase (post-pump detection)
        # This prevents entry at vertical parabolic tops like joffrey epstoon at $160K peak
        entry_signal = indicators.get('entry_signal', 'NEUTRAL')
        overextended_signals = indicators.get('overextended_signals', 0)
        
        if entry_signal == 'AVOID_OVEREXTENDED' or overextended_signals >= 4:
            return True, f"Token overextended - likely post-pump blow-off top (signals={overextended_signals})"
        
        # Hard blocks for death spiral
        if trend_direction == 'death_spiral':
            return True, f"Death spiral detected (trend_score={trend_score})"
        
        # Block extreme crashes
        if peak_distance > 80:
            return True, f"Token crashed {peak_distance:.1f}% from peak"
        
        # Block massive recent drops
        if h1_change < -40:
            return True, f"Massive 1h drop: {h1_change:.1f}%"
        
        # Block if trend score is too negative
        if trend_score <= -4:
            return True, f"Extremely bearish trend (score={trend_score})"
        
        # Block tokens in death lifecycle stage
        if lifecycle_stage == 'death':
            return True, f"Token in death lifecycle stage"
        
        return False, "Chart analysis passed"

# Global instance
chart_analyzer = ChartAnalyzer()

async def analyze_token_trend(token_address: str) -> Dict[str, Any]:
    """
    Convenience function for token trend analysis
    
    Args:
        token_address: Token contract address
        
    Returns:
        Chart analysis results
    """
    return await chart_analyzer.analyze_token_chart(token_address)

async def test_chart_analyzer():
    """Test the chart analyzer with a known token"""
    # Test with GIGAMASK address (if available)
    test_address = "DB3jdJMwUiX5dq7Gxwr8GXk1txZLCYBUw4Fudb6LZnmx"  # Example address
    
    analysis = await analyze_token_trend(test_address)
    print(f"Analysis result: {analysis}")
    
    should_block, reason = chart_analyzer.should_block_signal(analysis)
    print(f"Should block signal: {should_block}")
    print(f"Reason: {reason}")
    
    await chart_analyzer.close()

if __name__ == "__main__":
    asyncio.run(test_chart_analyzer())