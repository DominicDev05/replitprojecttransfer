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
        Calculate technical indicators for trend analysis
        
        Args:
            price_history: List of historical price data
            
        Returns:
            Dictionary of calculated indicators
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
            
            logger.info(f"Calculated indicators: slope={indicators.get('price_slope', 0):.6f}, "
                       f"peak_distance={peak_distance:.1f}%, "
                       f"h1_change={indicators.get('change_h1', 0):.1f}%")
            
        except Exception as e:
            logger.error(f"Error calculating indicators: {e}")
            
        return indicators
    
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
                    'trend_direction': 'neutral',
                    'lifecycle_stage': 'unknown',
                    'trend_score': 0,
                    'indicators': {},
                    'analysis_available': False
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
                'trend_direction': 'neutral',
                'lifecycle_stage': 'unknown',
                'trend_score': 0,
                'indicators': {},
                'analysis_available': False,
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