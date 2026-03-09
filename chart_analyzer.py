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
    
    async def get_1m_candle_history(self, token_address: str, limit: int = 60) -> Optional[List[Dict[str, Any]]]:
        """
        🆕 Jan 2, 2026 UPDATE: Fetch REAL 1-minute OHLCV candle data
        
        Priority (updated for cost savings):
        1. DexPaprika OHLCV API (100% FREE - no API key needed!)
        2. Birdeye OHLCV API (paid fallback if DexPaprika fails)
        3. Fallback: Interpolated data from DexScreener percentage changes
        
        Args:
            token_address: Token contract address
            limit: Number of candles to fetch (default 60 = 1 hour of 1m data)
                   Optimized for fair use: 60 candles is sufficient for:
                   - RSI calculation (needs 14)
                   - Wyckoff structure (needs 5+)
                   - Pattern detection (needs 15+)
                   - Diagonal trendlines (needs 20+)
                   Exit monitoring can request 120 for deeper analysis.
            
        Returns:
            List of OHLCV candle data or None if not available
        """
        import os
        
        cache_key = f"candles_1m_{token_address}"
        cached_data = self._get_from_cache(cache_key)
        if cached_data:
            logger.info(f"Using cached 1m candles for {token_address[:8]}...: {len(cached_data)} candles")
            return cached_data
        
        await self.ensure_session()
        
        # === PRIORITY 1: DexPaprika OHLCV API (100% FREE) ===
        try:
            from dexpaprika_adapter import dexpaprika
            
            logger.info(f"📊 DEXPAPRIKA (FREE): Fetching 1m OHLCV for {token_address[:8]}...")
            candles = await dexpaprika.get_ohlcv(token_address, "1m", limit)
            
            if candles and len(candles) >= 20:
                self._add_to_cache(cache_key, candles)
                logger.info(f"📊 DEXPAPRIKA SUCCESS: Got {len(candles)} REAL 1m candles for {token_address[:8]}... (FREE)")
                return candles
            else:
                candle_count = len(candles) if candles else 0
                logger.warning(f"📊 DEXPAPRIKA: Only {candle_count} candles returned, trying Birdeye fallback")
                
        except ImportError:
            logger.warning(f"📊 DEXPAPRIKA: Module not available, trying Birdeye fallback")
        except Exception as e:
            logger.warning(f"📊 DEXPAPRIKA failed: {e}, trying Birdeye fallback")
        
        # === PRIORITY 2: Birdeye OHLCV API (paid fallback) ===
        birdeye_api_key = os.environ.get("BIRDEYE_API_KEY", "")
        if birdeye_api_key:
            try:
                await asyncio.sleep(0.2)
                
                birdeye_url = "https://public-api.birdeye.so/defi/ohlcv"
                params = {
                    "address": token_address,
                    "type": "1m",
                    "time_from": int((datetime.utcnow() - timedelta(hours=2)).timestamp()),
                    "time_to": int(datetime.utcnow().timestamp())
                }
                headers = {
                    "X-API-KEY": birdeye_api_key,
                    "x-chain": "solana"
                }
                
                logger.info(f"📊 BIRDEYE (fallback): Fetching 1m OHLCV for {token_address[:8]}...")
                
                async with self.session.get(birdeye_url, params=params, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        items = data.get('data', {}).get('items', [])
                        
                        if items and len(items) >= 20:
                            candles = []
                            for item in items:
                                candles.append({
                                    'timestamp': datetime.fromtimestamp(item.get('unixTime', 0)).isoformat(),
                                    'open': float(item.get('o', 0)),
                                    'high': float(item.get('h', 0)),
                                    'low': float(item.get('l', 0)),
                                    'close': float(item.get('c', 0)),
                                    'volume': float(item.get('v', 0))
                                })
                            
                            candles = sorted(candles, key=lambda x: x['timestamp'])
                            self._add_to_cache(cache_key, candles)
                            logger.info(f"📊 BIRDEYE OHLCV: Got {len(candles)} REAL 1m candles for {token_address[:8]}...")
                            return candles
                        else:
                            logger.warning(f"📊 BIRDEYE: Only {len(items) if items else 0} candles returned, trying DexScreener fallback")
                    else:
                        resp_text = await response.text()
                        logger.warning(f"📊 BIRDEYE OHLCV returned {response.status}: {resp_text[:200]}, trying DexScreener fallback")
                        
            except Exception as e:
                logger.warning(f"📊 BIRDEYE OHLCV failed: {e}, trying DexScreener fallback")
        else:
            logger.warning(f"📊 BIRDEYE: No API key found, using DexScreener fallback")
        
        # === PRIORITY 3: Fallback to interpolated DexScreener data ===
        try:
            await asyncio.sleep(0.3)
            
            # Get pair data from DexScreener
            search_url = f"{self.base_url}/search/?q={token_address}"
            
            if self.session is None:
                logger.error("Session is None in get_1m_candle_history")
                return None
            
            async with self.session.get(search_url) as response:
                if response.status != 200:
                    logger.warning(f"Error searching for pair: {response.status}")
                    return None
                
                data = await response.json()
                pairs = data.get('pairs', [])
                
                if not pairs:
                    logger.warning(f"No pairs found for candle history: {token_address[:8]}...")
                    return None
                
                # Find the best Solana pair
                solana_pairs = [p for p in pairs if p and p.get('chainId') == 'solana']
                if not solana_pairs:
                    return None
                
                best_pair = max(solana_pairs, key=lambda x: float((x.get('liquidity') or {}).get('usd', 0)))
                
                current_price = float(best_pair.get('priceUsd', 0))
                if current_price == 0:
                    return None
                
                price_changes = best_pair.get('priceChange', {})
                volume_data = best_pair.get('volume', {})
                
                # Get change percentages
                m5_change = float(price_changes.get('m5', 0))
                h1_change = float(price_changes.get('h1', 0))
                
                # Calculate historical prices
                price_5m_ago = current_price / (1 + m5_change / 100) if m5_change != -100 else current_price * 2
                price_1h_ago = current_price / (1 + h1_change / 100) if h1_change != -100 else current_price * 2
                
                # Generate interpolated candles with better noise pattern
                now = datetime.utcnow()
                candles = []
                volatility = max(abs(h1_change) / 100, 0.01)
                
                # Generate with more realistic price movements
                for minute in range(60, -1, -1):
                    # Interpolate base price
                    if minute == 0:
                        base_price = current_price
                    elif minute <= 5:
                        ratio = minute / 5
                        base_price = current_price + ratio * (price_5m_ago - current_price)
                    else:
                        ratio = (minute - 5) / (60 - 5)
                        base_price = price_5m_ago + ratio * (price_1h_ago - price_5m_ago)
                    
                    # Add realistic price variation with high/low
                    noise = (np.random.random() - 0.5) * volatility * 0.15
                    close_price = base_price * (1 + noise)
                    
                    # Generate OHLC with realistic variation
                    candle_volatility = volatility * 0.05
                    high_price = close_price * (1 + abs(np.random.random()) * candle_volatility)
                    low_price = close_price * (1 - abs(np.random.random()) * candle_volatility)
                    open_price = low_price + np.random.random() * (high_price - low_price)
                    
                    candles.append({
                        'timestamp': (now - timedelta(minutes=minute)).isoformat(),
                        'minutes_ago': minute,
                        'open': open_price,
                        'high': high_price,
                        'low': low_price,
                        'close': close_price,
                        'volume': float(volume_data.get('h1', 0)) / 60
                    })
                
                # Sort oldest to newest
                candles = sorted(candles, key=lambda x: x['minutes_ago'], reverse=True)
                
                if len(candles) >= 20:
                    self._add_to_cache(cache_key, candles)
                    logger.info(f"📊 INTERPOLATED: Generated {len(candles)} pseudo-candles for {token_address[:8]}... "
                               f"(5m: {m5_change:+.1f}%, 1h: {h1_change:+.1f}%) - diagonal detection may be limited")
                else:
                    logger.warning(f"⚠️ INSUFFICIENT_CANDLE_DATA: Only {len(candles)} points for {token_address[:8]}...")
                
                return candles
                
        except Exception as e:
            logger.error(f"Error getting 1m candle history for {token_address}: {e}")
            return None

    async def get_5m_candle_history(self, token_address: str, limit: int = 60) -> Optional[List[Dict[str, Any]]]:
        """
        T005 (Mar 2026): Fetch 5-minute OHLCV candle data for macro trend detection.

        Provides 5 hours of macro structure (60 candles × 5 min each).
        Used by detect_macro_trend() every 5 minutes per active position.

        Priority:
        1. DexPaprika OHLCV API (FREE — 5m explicitly supported)
        2. BirdEye OHLCV API (paid fallback)
        Returns None if both fail — caller treats missing data as NEUTRAL macro trend.

        Args:
            token_address: Token contract address
            limit: Number of 5m candles (default 60 = 5 hours)

        Returns:
            List of {timestamp, open, high, low, close, volume} dicts, or None
        """
        import os

        cache_key = f"candles_5m_{token_address}"
        cached_data = self._get_from_cache(cache_key)
        if cached_data:
            logger.info(f"Using cached 5m candles for {token_address[:8]}...: {len(cached_data)} candles")
            return cached_data

        await self.ensure_session()

        # === PRIORITY 1: DexPaprika (FREE, 5m explicitly supported) ===
        try:
            from dexpaprika_adapter import dexpaprika

            logger.info(f"📊 DEXPAPRIKA (FREE): Fetching 5m OHLCV for {token_address[:8]}...")
            candles = await dexpaprika.get_ohlcv(token_address, "5m", limit)

            if candles and len(candles) >= 10:
                self._add_to_cache(cache_key, candles)
                logger.info(f"📊 DEXPAPRIKA SUCCESS: Got {len(candles)} 5m candles for {token_address[:8]}... (FREE)")
                return candles
            else:
                candle_count = len(candles) if candles else 0
                logger.warning(f"📊 DEXPAPRIKA 5m: Only {candle_count} candles, trying BirdEye fallback")

        except ImportError:
            logger.warning(f"📊 DEXPAPRIKA: Module not available for 5m fetch")
        except Exception as e:
            logger.warning(f"📊 DEXPAPRIKA 5m failed: {e}, trying BirdEye fallback")

        # === PRIORITY 2: BirdEye (paid fallback) ===
        birdeye_api_key = os.environ.get("BIRDEYE_API_KEY", "")
        if birdeye_api_key:
            try:
                await asyncio.sleep(0.2)

                birdeye_url = "https://public-api.birdeye.so/defi/ohlcv"
                params = {
                    "address": token_address,
                    "type": "5m",
                    "time_from": int((datetime.utcnow() - timedelta(hours=6)).timestamp()),
                    "time_to": int(datetime.utcnow().timestamp())
                }
                headers = {
                    "X-API-KEY": birdeye_api_key,
                    "x-chain": "solana"
                }

                logger.info(f"📊 BIRDEYE (fallback): Fetching 5m OHLCV for {token_address[:8]}...")

                async with self.session.get(birdeye_url, params=params, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        items = data.get('data', {}).get('items', [])

                        if items and len(items) >= 10:
                            candles = []
                            for item in items:
                                candles.append({
                                    'timestamp': datetime.fromtimestamp(item.get('unixTime', 0)).isoformat(),
                                    'open': float(item.get('o', 0)),
                                    'high': float(item.get('h', 0)),
                                    'low': float(item.get('l', 0)),
                                    'close': float(item.get('c', 0)),
                                    'volume': float(item.get('v', 0))
                                })

                            candles = sorted(candles, key=lambda x: x['timestamp'])
                            self._add_to_cache(cache_key, candles)
                            logger.info(f"📊 BIRDEYE 5m: Got {len(candles)} candles for {token_address[:8]}...")
                            return candles
                        else:
                            logger.warning(f"📊 BIRDEYE 5m: Only {len(items) if items else 0} candles returned")
                    else:
                        resp_text = await response.text()
                        logger.warning(f"📊 BIRDEYE 5m returned {response.status}: {resp_text[:100]}")

            except Exception as e:
                logger.warning(f"📊 BIRDEYE 5m failed: {e}")
        else:
            logger.debug(f"📊 BIRDEYE: No API key for 5m fallback")

        logger.warning(f"📊 5m candles unavailable for {token_address[:8]}... — macro trend will stay NEUTRAL")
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
            
            # EXPERT: Entry timing analysis - detect if overextended (post-pump)
            entry_timing = self._analyze_entry_timing(indicators, prices, current_price)
            indicators.update(entry_timing)
            
            # 🆕 Dec 9, 2025: Calculate price velocity (rate of change per hour)
            # Price velocity = % change / hours elapsed
            h1_change = indicators.get('change_h1', 0)
            h6_change = indicators.get('change_h6', 0)
            
            # Velocity H1: 1-hour rate of price change
            indicators['price_velocity_h1'] = h1_change  # % change in 1 hour
            
            # Velocity H6: Average hourly rate over 6 hours
            indicators['price_velocity_h6'] = h6_change / 6.0 if h6_change else 0
            
            logger.info(f"EXPERT Indicators: RSI={indicators.get('rsi', 'N/A')}, "
                       f"slope={indicators.get('price_slope', 0):.6f}, "
                       f"peak_distance={peak_distance:.1f}%, "
                       f"h1_change={indicators.get('change_h1', 0):.1f}%, "
                       f"velocity_h1={indicators.get('price_velocity_h1', 0):.2f}%/hr, "
                       f"entry_signal={indicators.get('entry_signal', 'NEUTRAL')}")
            
        except Exception as e:
            logger.error(f"Error calculating indicators: {e}")
            
        return indicators
    
    def calculate_trend_indicators_from_candles(self, candle_data: List[Dict[str, Any]]) -> Dict[str, float]:
        """
        🆕 Jan 22, 2026: Calculate trend indicators from REAL 1m candle data
        
        This replaces the old method that used only 4-5 synthetic DexScreener data points.
        Real candle data provides much more accurate trend detection.
        
        Args:
            candle_data: List of 1m OHLCV candles with 'close', 'open', 'high', 'low', 'volume', 'time'
            
        Returns:
            Dictionary of calculated indicators
        """
        if not candle_data or len(candle_data) < 5:
            logger.warning(f"Insufficient candle data: {len(candle_data) if candle_data else 0} candles")
            return {}
        
        indicators = {}
        
        try:
            # Extract close prices (newest last for calculations)
            prices = [c.get('close', 0) for c in candle_data if c.get('close', 0) > 0]
            if not prices:
                return {}
            
            current_price = prices[-1]
            
            # Price slope over full history
            if len(prices) >= 2:
                price_slope = (prices[-1] - prices[0]) / max(len(prices) - 1, 1)
                indicators['price_slope'] = price_slope
                
                # Short-term momentum (last 10 candles = 10 minutes)
                if len(prices) >= 10:
                    short_slope = (prices[-1] - prices[-10]) / 9
                    indicators['short_momentum'] = short_slope
                elif len(prices) >= 3:
                    short_slope = (prices[-1] - prices[-3]) / 2
                    indicators['short_momentum'] = short_slope
            
            # RSI calculation with real data
            if len(prices) >= 14:
                rsi = self._calculate_rsi(prices, period=14)
                indicators['rsi'] = rsi
                indicators['rsi_overbought'] = rsi > 70 if rsi else False
                indicators['rsi_oversold'] = rsi < 30 if rsi else False
            elif len(prices) >= 6:
                rsi = self._calculate_rsi(prices, period=min(6, len(prices)))
                indicators['rsi'] = rsi
                indicators['rsi_overbought'] = rsi > 70 if rsi else False
                indicators['rsi_oversold'] = rsi < 30 if rsi else False
            
            # Price volatility from real data
            if len(prices) >= 3:
                price_changes = [prices[i] - prices[i-1] for i in range(1, len(prices))]
                volatility = np.std(price_changes) if price_changes else 0
                indicators['volatility'] = volatility
            
            # Peak distance (how far from recent high)
            max_historical_price = max(prices) if prices else current_price
            peak_distance = ((max_historical_price - current_price) / max_historical_price * 100) if max_historical_price > 0 else 0
            indicators['peak_distance_pct'] = peak_distance
            
            # 🆕 Calculate change_h1 from 1m candles (60 candles = 1 hour)
            if len(prices) >= 60:
                price_1h_ago = prices[-60]
                change_h1 = ((current_price - price_1h_ago) / price_1h_ago * 100) if price_1h_ago > 0 else 0
                indicators['change_h1'] = change_h1
                indicators['price_velocity_h1'] = change_h1
            elif len(prices) >= 30:
                # Use 30 min change * 2 as proxy for 1h
                price_30m_ago = prices[-30]
                change_30m = ((current_price - price_30m_ago) / price_30m_ago * 100) if price_30m_ago > 0 else 0
                indicators['change_h1'] = change_30m * 2  # Extrapolate
                indicators['price_velocity_h1'] = change_30m * 2
            else:
                # Use available data
                oldest_price = prices[0]
                change_available = ((current_price - oldest_price) / oldest_price * 100) if oldest_price > 0 else 0
                indicators['change_h1'] = change_available
                indicators['price_velocity_h1'] = change_available
            
            # 5-minute change for short-term momentum
            if len(prices) >= 5:
                price_5m_ago = prices[-5]
                change_m5 = ((current_price - price_5m_ago) / price_5m_ago * 100) if price_5m_ago > 0 else 0
                indicators['change_m5'] = change_m5
            
            # Entry timing analysis
            entry_timing = self._analyze_entry_timing(indicators, prices, current_price)
            indicators.update(entry_timing)
            
            logger.info(f"📊 CANDLE Indicators ({len(prices)} candles): RSI={indicators.get('rsi', 'N/A')}, "
                       f"slope={indicators.get('price_slope', 0):.8f}, "
                       f"peak_distance={peak_distance:.1f}%, "
                       f"h1_change={indicators.get('change_h1', 0):.1f}%, "
                       f"m5_change={indicators.get('change_m5', 0):.1f}%")
            
        except Exception as e:
            logger.error(f"Error calculating candle indicators: {e}")
            
        return indicators
    
    def _calculate_rsi(self, prices: List[float], period: int = 14) -> Optional[float]:
        """
        EXPERT: Calculate Relative Strength Index (RSI)
        
        🔥 PHASE 3A FIX (Jan 3, 2026): Return None when data insufficient
        Expert diagnosis: RSI always returned 50.0 (default), never blocked overbought entries.
        Now returns None so entry gate can fail-closed.
        
        Returns: RSI value between 0-100, or None if insufficient data
        """
        try:
            if len(prices) < period:
                period = len(prices)
            
            if period < 2:
                # 🔥 FIX: Return None, not 50.0 - let entry gate fail-closed
                logger.warning(f"RSI calculation: insufficient data ({len(prices)} prices, need 2+)")
                return None
            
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
                return 100.0 if avg_gain > 0 else None  # 🔥 FIX: None instead of 50.0
            
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
            
            return round(rsi, 2)
            
        except Exception as e:
            logger.error(f"Error calculating RSI: {e}")
            return None  # 🔥 FIX: Return None on error
    
    def calculate_support_resistance(self, prices: List[float], current_price: float, candle_data: List[Dict] = None) -> Dict[str, Any]:
        """
        EXPERT: Calculate explicit support and resistance levels from price history
        
        Uses pivot point methodology + historical price clusters to identify key levels.
        These levels are passed to the AI Exit Engine for smarter exit decisions.
        
        Args:
            prices: List of historical prices (oldest to newest)
            current_price: Current token price
            
        Returns:
            Dictionary with support/resistance levels and proximity analysis
        """
        try:
            if not prices or len(prices) < 3:
                return {
                    'support_level': 0,
                    'resistance_level': 0,
                    'support_strength': 'unknown',
                    'resistance_strength': 'unknown',
                    'distance_to_support_pct': 0,
                    'distance_to_resistance_pct': 0,
                    'support_resistance_available': False
                }
            
            result = {}

            # T004 (Mar 2026): Extract actual candle lows/highs when available.
            # Previously both swing_lows and swing_highs used close prices, missing
            # the wick-based levels where buyers and sellers actually participated.
            _sr_lows  = prices   # fallback = closes
            _sr_highs = prices   # fallback = closes
            if candle_data and len(candle_data) >= 3:
                _cl = [float(c.get('low',  c.get('close', 0)) or 0) for c in candle_data if c.get('close', 0) > 0]
                _ch = [float(c.get('high', c.get('close', 0)) or 0) for c in candle_data if c.get('close', 0) > 0]
                if len(_cl) == len(prices) and len(_ch) == len(prices):
                    _sr_lows  = _cl
                    _sr_highs = _ch

            # Calculate basic statistics
            high = max(_sr_highs)
            low  = min(_sr_lows)
            avg_price = np.mean(prices)
            
            # === VOLATILITY-ADAPTIVE BOUNCE THRESHOLD (Feb 20, 2026) ===
            # Expert requirement: fixed % thresholds fail across volatility regimes
            # Use ATR-based threshold that scales with each token's actual volatility
            atr_values = []
            for i in range(1, len(prices)):
                atr_values.append(abs(prices[i] - prices[i-1]))
            avg_true_range_pct = 0.0
            if atr_values and avg_price > 0:
                avg_true_range_pct = (np.mean(atr_values[-10:] if len(atr_values) >= 10 else atr_values) / avg_price) * 100
            bounce_threshold = max(2.0, avg_true_range_pct * 0.6)
            
            # === SUPPORT LEVELS ===
            # Method 1: Recent swing lows (local minima) WITH bounce validation
            # T004 (Mar 2026): Use actual candle lows (_sr_lows) for local-minima detection.
            # The recorded price is the candle low — that is the level buyers defended.
            swing_lows = []
            swing_lows_with_bounce = []
            for i in range(1, len(_sr_lows) - 1):
                if _sr_lows[i] < _sr_lows[i-1] and _sr_lows[i] < _sr_lows[i+1]:
                    swing_lows.append(_sr_lows[i])
                    lookahead = min(i + 6, len(prices))
                    if lookahead > i + 1:
                        max_after = max(prices[i+1:lookahead])
                        bounce_displacement = ((max_after - _sr_lows[i]) / _sr_lows[i]) * 100 if _sr_lows[i] > 0 else 0
                        if bounce_displacement >= bounce_threshold:
                            swing_lows_with_bounce.append(_sr_lows[i])
            
            # Method 2: Fibonacci retracement levels (common support zones)
            price_range = high - low
            fib_382 = high - (price_range * 0.382)  # 38.2% retracement
            fib_500 = high - (price_range * 0.500)  # 50% retracement  
            fib_618 = high - (price_range * 0.618)  # 61.8% retracement
            
            # Identify strongest support (closest level below current price)
            # Prioritize validated (bounced) swing lows over raw swing lows
            potential_supports = [low]  # Absolute low is always support
            if swing_lows_with_bounce:
                valid_bounce_lows = [s for s in swing_lows_with_bounce if s < current_price]
                if valid_bounce_lows:
                    potential_supports.append(max(valid_bounce_lows))
            elif swing_lows:
                valid_swing_lows = [s for s in swing_lows if s < current_price]
                if valid_swing_lows:
                    potential_supports.append(max(valid_swing_lows))
            
            # Add Fib levels if below current price
            for fib in [fib_382, fib_500, fib_618]:
                if fib < current_price and fib > low:
                    potential_supports.append(fib)
            
            # Primary support = closest level below current price
            supports_below = [s for s in potential_supports if s < current_price]
            primary_support = max(supports_below) if supports_below else low
            
            # Calculate support strength based on how many times price bounced near it
            support_touches = sum(1 for p in prices if abs(p - primary_support) / primary_support < 0.05)
            if support_touches >= 3:
                support_strength = 'strong'
            elif support_touches >= 2:
                support_strength = 'moderate'
            else:
                support_strength = 'weak'
            
            result['support_level'] = primary_support
            result['support_strength'] = support_strength
            
            # 🆕 Jan 2, 2026: Build comprehensive SUPPORT LADDER with classifications
            # Sort all supports from nearest (highest) to farthest (lowest)
            all_supports_sorted = sorted(set(supports_below), reverse=True)[:5]  # Up to 5 support levels
            
            # Add ALL swing lows below current price (not just nearest)
            all_valid_swing_lows = sorted([s for s in swing_lows if s < current_price], reverse=True)
            for sl in all_valid_swing_lows:
                if sl not in all_supports_sorted and len(all_supports_sorted) < 5:
                    all_supports_sorted.append(sl)
            all_supports_sorted = sorted(set(all_supports_sorted), reverse=True)[:5]
            
            # Build support ladder with distance classification and strength scoring
            support_ladder = []
            for i, sup_price in enumerate(all_supports_sorted):
                if sup_price <= 0:
                    continue
                    
                # Calculate distance from current price
                distance_pct = ((current_price - sup_price) / current_price) * 100 if current_price > 0 else 0
                
                # Classify distance: near (<5%), mid (5-15%), far (>15%)
                if distance_pct < 5:
                    distance_class = 'near'
                elif distance_pct < 15:
                    distance_class = 'mid'
                else:
                    distance_class = 'far'
                
                # Calculate touch count for this level
                touches = sum(1 for p in prices if abs(p - sup_price) / sup_price < 0.05)
                
                # Determine source type
                is_swing_low = sup_price in swing_lows
                is_fib = sup_price in [fib_382, fib_500, fib_618]
                is_absolute_low = sup_price == low
                
                if is_absolute_low:
                    source = 'absolute_low'
                elif is_swing_low:
                    source = 'swing_low'
                elif is_fib:
                    source = 'fibonacci'
                else:
                    source = 'unknown'
                
                # Strength scoring: touches + source bonus
                strength_score = touches * 2  # 2 points per touch
                if is_absolute_low:
                    strength_score += 3  # Absolute low is always important
                if is_swing_low:
                    strength_score += 2  # Swing lows are proven
                if is_fib:
                    strength_score += 1  # Fib levels add confluence
                
                # Strength label
                if strength_score >= 6:
                    strength_label = 'strong'
                elif strength_score >= 3:
                    strength_label = 'moderate'
                else:
                    strength_label = 'weak'
                
                support_ladder.append({
                    'price': sup_price,
                    'distance_pct': round(distance_pct, 2),
                    'distance_class': distance_class,
                    'touches': touches,
                    'source': source,
                    'strength_score': strength_score,
                    'strength_label': strength_label
                })
            
            result['support_ladder'] = support_ladder
            result['all_support_levels'] = all_supports_sorted
            
            # === RESISTANCE LEVELS (ENHANCED Dec 19, 2025) ===
            # Problem: When price is pumping, there are no swing highs above it!
            # Solution: Use Fibonacci EXTENSIONS + psychological levels for forward-looking resistance
            
            # Method 1: Recent swing highs (local maxima) WITH rejection validation
            # T004 (Mar 2026): Use actual candle highs (_sr_highs) for local-maxima detection.
            # The recorded price is the candle high — that is the level sellers rejected.
            swing_highs = []
            swing_highs_with_rejection = []
            for i in range(1, len(_sr_highs) - 1):
                if _sr_highs[i] > _sr_highs[i-1] and _sr_highs[i] > _sr_highs[i+1]:
                    swing_highs.append(_sr_highs[i])
                    lookahead = min(i + 6, len(prices))
                    if lookahead > i + 1:
                        min_after = min(prices[i+1:lookahead])
                        rejection_displacement = ((_sr_highs[i] - min_after) / _sr_highs[i]) * 100 if _sr_highs[i] > 0 else 0
                        if rejection_displacement >= bounce_threshold:
                            swing_highs_with_rejection.append(_sr_highs[i])
            
            # Method 2: Fibonacci EXTENSIONS (above ATH for forward-looking resistance)
            # These project where price MIGHT find resistance when pumping into new highs
            fib_ext_1272 = low + (price_range * 1.272)  # 127.2% extension
            fib_ext_1618 = low + (price_range * 1.618)  # 161.8% extension (golden ratio)
            fib_ext_2000 = low + (price_range * 2.000)  # 200% extension (2x move)
            fib_ext_2618 = low + (price_range * 2.618)  # 261.8% extension (mega pump)
            
            # Method 3: Psychological round number resistance
            # Memecoins respect round market cap levels: $100K, $150K, $200K, $250K, $300K, $500K, $1M
            # 🔧 FIX (Dec 25, 2025): Start at 5% not 2% - artificial 2% level always triggered "at_resistance"
            # Psychological levels are FALLBACK only, not primary resistance indicators
            psychological_levels = []
            if current_price > 0:
                # Start at 5% to avoid artificial "at_resistance" - real resistance should come from historical/fib
                for multiplier in [1.05, 1.10, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0]:
                    psych_level = current_price * multiplier
                    if psych_level > current_price:
                        psychological_levels.append(psych_level)
            
            # Identify strongest resistance (closest level above current price)
            potential_resistances = [high]  # ATH is always resistance
            
            # Add swing highs above current price (PRIORITY - these are real tested levels)
            valid_swing_highs = []
            if swing_highs:
                valid_swing_highs = [s for s in swing_highs if s > current_price]
                for sh in valid_swing_highs[:3]:  # Top 3 nearest swing highs
                    potential_resistances.append(sh)
            
            # Add Fibonacci extensions if above current price
            valid_fib_extensions = [f for f in [fib_ext_1272, fib_ext_1618, fib_ext_2000, fib_ext_2618] if f > current_price]
            for fib_ext in valid_fib_extensions:
                potential_resistances.append(fib_ext)
            
            # 🔧 FIX (Dec 25, 2025): Only add psychological levels as FALLBACK
            # If we have real resistance (swing highs or fib extensions), don't pollute with artificial levels
            has_real_resistance = len(valid_swing_highs) > 0 or len(valid_fib_extensions) > 0
            if not has_real_resistance:
                # No real resistance found - use psychological levels as fallback
                for psych in psychological_levels[:2]:
                    potential_resistances.append(psych)
                logger.debug(f"📊 Using psychological fallback resistance (no swing highs/fib above price)")
            
            # Primary resistance = closest level above current price
            resistances_above = [r for r in potential_resistances if r > current_price]
            primary_resistance = min(resistances_above) if resistances_above else high
            
            # Calculate resistance strength based on multiple factors
            resistance_touches = sum(1 for p in prices if abs(p - primary_resistance) / primary_resistance < 0.05)
            
            # Determine resistance type for smarter strength assessment
            is_historical = primary_resistance in swing_highs or primary_resistance == high
            is_fib_extension = primary_resistance in [fib_ext_1272, fib_ext_1618, fib_ext_2000, fib_ext_2618]
            is_psychological = primary_resistance in psychological_levels
            
            # Strength scoring (historical levels are stronger than projections)
            if is_historical:
                if resistance_touches >= 3:
                    resistance_strength = 'strong'
                elif resistance_touches >= 2:
                    resistance_strength = 'moderate'
                else:
                    resistance_strength = 'weak'
            elif is_fib_extension:
                # Fib extensions are projected, not proven - start weaker
                if primary_resistance == fib_ext_1618:
                    resistance_strength = 'moderate'  # Golden ratio is respected
                else:
                    resistance_strength = 'weak'
            elif is_psychological:
                resistance_strength = 'moderate'  # Round numbers often hold
            else:
                resistance_strength = 'weak'
            
            result['resistance_level'] = primary_resistance
            resistance_type_str = 'historical' if is_historical else ('fib_extension' if is_fib_extension else ('psychological' if is_psychological else 'unknown'))
            result['resistance_strength'] = resistance_strength
            result['resistance_type'] = resistance_type_str
            
            # 🆕 Jan 2, 2026: Build comprehensive RESISTANCE LADDER with classifications
            all_resistances_sorted = sorted(set(resistances_above))[:5]  # Up to 5 levels, nearest first
            
            resistance_ladder = []
            for res_price in all_resistances_sorted:
                if res_price <= 0:
                    continue
                    
                # Calculate distance from current price
                distance_pct = ((res_price - current_price) / current_price) * 100 if current_price > 0 else 0
                
                # Classify distance: near (<5%), mid (5-15%), far (>15%)
                if distance_pct < 5:
                    distance_class = 'near'
                elif distance_pct < 15:
                    distance_class = 'mid'
                else:
                    distance_class = 'far'
                
                # Calculate touch count for this level
                touches = sum(1 for p in prices if abs(p - res_price) / res_price < 0.05)
                
                # Determine source type
                is_swing_high = res_price in swing_highs
                is_fib_ext = res_price in [fib_ext_1272, fib_ext_1618, fib_ext_2000, fib_ext_2618]
                is_ath = res_price == high
                is_psych = res_price in psychological_levels
                
                if is_ath:
                    source = 'ath'
                elif is_swing_high:
                    source = 'swing_high'
                elif is_fib_ext:
                    if res_price == fib_ext_1618:
                        source = 'fib_golden'  # 1.618 is special
                    else:
                        source = 'fib_extension'
                elif is_psych:
                    source = 'psychological'
                else:
                    source = 'unknown'
                
                # Strength scoring
                strength_score = touches * 2
                if is_ath:
                    strength_score += 3
                if is_swing_high:
                    strength_score += 2
                if is_fib_ext and res_price == fib_ext_1618:
                    strength_score += 2  # Golden ratio is respected
                if is_fib_ext:
                    strength_score += 1
                
                if strength_score >= 6:
                    strength_label = 'strong'
                elif strength_score >= 3:
                    strength_label = 'moderate'
                else:
                    strength_label = 'weak'
                
                resistance_ladder.append({
                    'price': res_price,
                    'distance_pct': round(distance_pct, 2),
                    'distance_class': distance_class,
                    'touches': touches,
                    'source': source,
                    'strength_score': strength_score,
                    'strength_label': strength_label
                })
            
            result['resistance_ladder'] = resistance_ladder
            result['all_resistance_levels'] = all_resistances_sorted
            
            # 🎯 MULTI-FACTOR SCORING (Dec 19, 2025)
            # Calculate strength scores for primary support and resistance
            support_score_data = self.calculate_sr_level_score(
                level_price=primary_support,
                prices=prices,
                volumes=None,  # Volume data not available in this context
                trend_direction='neutral',  # Will be overridden by exit engine
                level_type='historical'
            )
            result['support_score'] = support_score_data.get('total_score', 0)
            result['support_strength_label'] = support_score_data.get('strength_label', 'unknown')
            
            resistance_score_data = self.calculate_sr_level_score(
                level_price=primary_resistance,
                prices=prices,
                volumes=None,
                trend_direction='neutral',
                level_type=resistance_type_str
            )
            result['resistance_score'] = resistance_score_data.get('total_score', 0)
            result['resistance_strength_label'] = resistance_score_data.get('strength_label', 'unknown')
            
            # Log multi-factor scores
            logger.debug(f"   S/R Scores: Support={support_score_data.get('total_score', 0):.1f} ({support_score_data.get('strength_label', 'unknown')}), "
                        f"Resistance={resistance_score_data.get('total_score', 0):.1f} ({resistance_score_data.get('strength_label', 'unknown')})")
            
            # Store Fib extensions for reference
            result['fib_extensions'] = {
                'ext_1272': round(fib_ext_1272, 8),
                'ext_1618': round(fib_ext_1618, 8),
                'ext_2000': round(fib_ext_2000, 8),
                'ext_2618': round(fib_ext_2618, 8)
            }
            
            # === LEVEL VALIDATION FLAGS (Feb 20, 2026) ===
            # Tells downstream systems whether levels have confirmed reactions
            result['support_validated'] = len(swing_lows_with_bounce) > 0
            result['resistance_validated'] = len(swing_highs_with_rejection) > 0
            result['bounce_threshold_pct'] = round(bounce_threshold, 2)
            
            # === PROXIMITY ANALYSIS ===
            # How close is current price to support/resistance?
            if primary_support > 0:
                distance_to_support = ((current_price - primary_support) / current_price) * 100
                result['distance_to_support_pct'] = round(distance_to_support, 2)
                
                # Classify proximity
                if distance_to_support < 3:
                    result['support_proximity'] = 'at_support'
                elif distance_to_support < 10:
                    result['support_proximity'] = 'near_support'
                else:
                    result['support_proximity'] = 'far_from_support'
            else:
                result['distance_to_support_pct'] = 0
                result['support_proximity'] = 'unknown'
            
            if primary_resistance > 0 and current_price > 0:
                distance_to_resistance = ((primary_resistance - current_price) / current_price) * 100
                result['distance_to_resistance_pct'] = round(distance_to_resistance, 2)
                
                # Classify proximity
                if distance_to_resistance < 3:
                    result['resistance_proximity'] = 'at_resistance'
                elif distance_to_resistance < 10:
                    result['resistance_proximity'] = 'near_resistance'
                else:
                    result['resistance_proximity'] = 'far_from_resistance'
            else:
                result['distance_to_resistance_pct'] = 0
                result['resistance_proximity'] = 'unknown'
            
            # === FIBONACCI LEVELS ===
            result['fib_levels'] = {
                'fib_382': round(fib_382, 8),
                'fib_500': round(fib_500, 8),
                'fib_618': round(fib_618, 8)
            }
            
            result['support_resistance_available'] = True
            
            # 🆕 Jan 2, 2026: Enhanced logging showing ALL support/resistance levels with classifications
            resistance_type = result.get('resistance_type', 'unknown')
            logger.info(f"📊 S/R Analysis: Primary Support=${primary_support:.8f} ({support_strength}), "
                       f"Primary Resistance=${primary_resistance:.8f} ({resistance_strength}, {resistance_type})")
            
            # Log SUPPORT LADDER with classifications
            if support_ladder:
                sup_parts = []
                for sup in support_ladder[:4]:  # Show up to 4 levels
                    dist_emoji = '🟢' if sup['distance_class'] == 'near' else ('🟡' if sup['distance_class'] == 'mid' else '🔴')
                    sup_parts.append(f"{dist_emoji}${sup['price']:.8f} ({sup['distance_class']}, {sup['strength_label']}, {sup['distance_pct']:.1f}%)")
                logger.info(f"   📉 Support Ladder: {len(support_ladder)} levels")
                for part in sup_parts:
                    logger.info(f"      {part}")
            
            # Log RESISTANCE LADDER with classifications
            if resistance_ladder:
                res_parts = []
                for res in resistance_ladder[:4]:  # Show up to 4 levels
                    dist_emoji = '🟢' if res['distance_class'] == 'near' else ('🟡' if res['distance_class'] == 'mid' else '🔴')
                    res_parts.append(f"{dist_emoji}${res['price']:.8f} ({res['distance_class']}, {res['strength_label']}, +{res['distance_pct']:.1f}%)")
                logger.info(f"   📈 Resistance Ladder: {len(resistance_ladder)} levels")
                for part in res_parts:
                    logger.info(f"      {part}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error calculating support/resistance: {e}")
            return {
                'support_level': 0,
                'resistance_level': 0,
                'support_strength': 'unknown',
                'resistance_strength': 'unknown',
                'distance_to_support_pct': 0,
                'distance_to_resistance_pct': 0,
                'support_resistance_available': False,
                'error': str(e)
            }
    
    def calculate_sr_level_score(self, level_price: float, prices: List[float], 
                                  volumes: Optional[List[float]] = None,
                                  trend_direction: str = 'neutral',
                                  level_type: str = 'historical') -> Dict[str, Any]:
        """
        Calculate multi-factor strength score for a S/R level.
        
        Score = touches × volume_factor × freshness × trend_alignment × confluence
        
        Args:
            level_price: The support or resistance price level
            prices: Historical price data
            volumes: Optional volume data at each price point
            trend_direction: 'bullish', 'bearish', or 'neutral'
            level_type: 'historical', 'fib_extension', 'psychological'
            
        Returns:
            Dictionary with score breakdown and total score
        """
        try:
            if not prices or level_price <= 0:
                return {'total_score': 0, 'components': {}}
            
            # Component 1: Touch count (0.2 - 1.0)
            # More touches = stronger level (up to 5 touches)
            # Minimum 0.2 for forward-looking levels that haven't been tested
            tolerance = 0.05  # 5% tolerance for "touching" the level
            touches = sum(1 for p in prices if abs(p - level_price) / level_price < tolerance)
            if touches > 0:
                touch_score = min(touches / 5.0, 1.0)  # Cap at 5 touches = 1.0
            else:
                # No historical touches - provide base score based on level type
                # Fib extensions and psychological levels are theoretical but respected
                if level_type in ['fib_extension', 'psychological']:
                    touch_score = 0.3  # Base score for untested theoretical levels
                else:
                    touch_score = 0.2  # Historical levels with no touches = weak
            
            # Component 2: Volume factor (0.5 - 1.5)
            # Higher volume at tests = stronger level
            volume_factor = 1.0
            if volumes and len(volumes) == len(prices):
                avg_volume = sum(volumes) / len(volumes) if volumes else 1
                # Find average volume when price was near this level
                level_volumes = [volumes[i] for i, p in enumerate(prices) 
                                if abs(p - level_price) / level_price < tolerance]
                if level_volumes:
                    level_avg_volume = sum(level_volumes) / len(level_volumes)
                    if avg_volume > 0:
                        volume_ratio = level_avg_volume / avg_volume
                        volume_factor = max(0.5, min(1.5, volume_ratio))  # Clamp 0.5-1.5
            
            # Component 3: Freshness (0.5 - 1.0)
            # Recent levels are more relevant
            freshness_score = 1.0
            if touches > 0:
                # Find most recent touch
                for i in range(len(prices) - 1, -1, -1):
                    if abs(prices[i] - level_price) / level_price < tolerance:
                        recency = (i + 1) / len(prices)  # How recent (0=old, 1=new)
                        freshness_score = 0.5 + (recency * 0.5)  # 0.5-1.0 range
                        break
            
            # Component 4: Trend alignment (0.7 - 1.3)
            # Support in uptrend = stronger, Resistance in downtrend = stronger
            trend_alignment = 1.0
            is_support = level_price < prices[-1] if prices else True
            if trend_direction == 'bullish':
                trend_alignment = 1.2 if is_support else 0.8  # Support stronger in uptrend
            elif trend_direction == 'bearish':
                trend_alignment = 0.8 if is_support else 1.2  # Resistance stronger in downtrend
            
            # Component 5: Level type confidence (0.5 - 1.0)
            # Historical levels > Fib extensions > Psychological
            type_confidence = {
                'historical': 1.0,
                'fib_extension': 0.7,
                'psychological': 0.8
            }.get(level_type, 0.6)
            
            # Calculate total score (0-10 scale)
            raw_score = touch_score * volume_factor * freshness_score * trend_alignment * type_confidence
            total_score = round(raw_score * 10, 2)  # Scale to 0-10
            
            return {
                'total_score': total_score,
                'components': {
                    'touches': touches,
                    'touch_score': round(touch_score, 3),
                    'volume_factor': round(volume_factor, 3),
                    'freshness_score': round(freshness_score, 3),
                    'trend_alignment': round(trend_alignment, 3),
                    'type_confidence': round(type_confidence, 3)
                },
                # 🔧 FIX (Dec 24, 2025): Aligned thresholds with ai_exit_decision_engine.py
                # Lowered thresholds for memecoins - typical scores are 1-3
                'strength_label': 'strong' if total_score >= 3.0 else ('moderate' if total_score >= 1.5 else 'weak')
            }
            
        except Exception as e:
            logger.error(f"Error calculating S/R level score: {e}")
            return {'total_score': 0, 'components': {}, 'error': str(e)}
    
    async def save_sr_level_to_db(self, token_address: str, level_price: float,
                                   level_type: str, score_data: Dict[str, Any],
                                   role_state: str = 'active') -> bool:
        """
        Save S/R level to database for learning.
        
        Args:
            token_address: Token contract address
            level_price: The price level
            level_type: 'support', 'resistance', or 'trendline'
            score_data: Output from calculate_sr_level_score
            role_state: 'active', 'broken', or 'flipped'
            
        Returns:
            True if saved successfully
        """
        try:
            from app import db
            from sqlalchemy import text
            import json
            
            components = score_data.get('components', {})
            
            query = text("""
                INSERT INTO sr_levels (
                    token_address, level_type, price, timeframe, 
                    score_components, touch_count, avg_volume_at_tests,
                    freshness_score, confluence_flags, role_state,
                    first_observed_at, last_updated_at
                ) VALUES (
                    :token_address, :level_type, :price, :timeframe,
                    :score_components, :touch_count, :avg_volume,
                    :freshness, :confluence, :role_state,
                    NOW(), NOW()
                )
                ON CONFLICT (token_address, level_type, price) 
                DO UPDATE SET
                    touch_count = sr_levels.touch_count + 1,
                    score_components = :score_components,
                    last_updated_at = NOW()
            """)
            
            db.session.execute(query, {
                'token_address': token_address,
                'level_type': level_type,
                'price': level_price,
                'timeframe': '1m',
                'score_components': json.dumps(components),
                'touch_count': components.get('touches', 1),
                'avg_volume': components.get('volume_factor', 1.0),
                'freshness': components.get('freshness_score', 1.0),
                'confluence': json.dumps({}),
                'role_state': role_state
            })
            db.session.commit()
            
            logger.debug(f"📊 Saved S/R level to DB: {level_type}=${level_price:.8f}")
            return True
            
        except Exception as e:
            logger.error(f"Error saving S/R level to DB: {e}")
            return False
    
    def detect_accumulation_zone(self, prices: List[float], current_price: float,
                                  support_level: float, resistance_level: float) -> Dict[str, Any]:
        """
        🆕 Dec 28, 2025: Accumulation Zone Detection
        
        Detects when price is range-bound between support and resistance with higher lows
        forming - a classic accumulation pattern that precedes breakouts.
        
        Key indicators of accumulation:
        1. Price oscillating between defined S/R levels (range-bound)
        2. Higher lows forming (buyers stepping in earlier each dip)
        3. Volume declining during consolidation (coiling before breakout)
        4. RSI divergence (price flat but RSI making higher lows)
        
        This is CRITICAL to avoid premature TPs like Blue Whale/Duve where the AI
        sold during healthy consolidation instead of waiting for the breakout.
        
        Args:
            prices: List of historical prices (oldest to newest)
            current_price: Current token price
            support_level: Identified support price
            resistance_level: Identified resistance price
            
        Returns:
            Dictionary with accumulation analysis:
            - is_accumulating: bool - True if in accumulation zone
            - confidence: float - 0-1 confidence in pattern
            - higher_lows_count: int - Number of higher lows detected
            - range_width_pct: float - Width of range as % of price
            - breakout_imminent: bool - Price near resistance after higher lows
        """
        try:
            result = {
                'is_accumulating': False,
                'confidence': 0.0,
                'higher_lows_count': 0,
                'range_width_pct': 0.0,
                'breakout_imminent': False,
                'trend_within_range': 'unknown',
                'analysis_available': False
            }
            
            if not prices or len(prices) < 5:
                return result
            
            if support_level <= 0 or resistance_level <= 0 or resistance_level <= support_level:
                return result
            
            result['analysis_available'] = True
            
            # Calculate range width
            range_width = resistance_level - support_level
            range_width_pct = (range_width / support_level) * 100
            result['range_width_pct'] = round(range_width_pct, 2)
            
            # Check if current price is within the range (with 5% tolerance)
            tolerance = range_width * 0.1  # 10% tolerance outside range
            is_in_range = (current_price >= support_level - tolerance and 
                          current_price <= resistance_level + tolerance)
            
            if not is_in_range:
                # Price is outside the range - not accumulating
                if current_price > resistance_level + tolerance:
                    result['trend_within_range'] = 'breakout_above'
                else:
                    result['trend_within_range'] = 'breakdown_below'
                return result
            
            # Detect swing lows (local minima)
            swing_lows = []
            swing_low_indices = []
            for i in range(1, len(prices) - 1):
                if prices[i] < prices[i-1] and prices[i] < prices[i+1]:
                    swing_lows.append(prices[i])
                    swing_low_indices.append(i)
            
            # Check for higher lows pattern (each swing low higher than the previous)
            higher_lows_count = 0
            if len(swing_lows) >= 2:
                for i in range(1, len(swing_lows)):
                    if swing_lows[i] > swing_lows[i-1]:
                        higher_lows_count += 1
            
            result['higher_lows_count'] = higher_lows_count
            
            # Detect swing highs (local maxima)
            swing_highs = []
            for i in range(1, len(prices) - 1):
                if prices[i] > prices[i-1] and prices[i] > prices[i+1]:
                    swing_highs.append(prices[i])
            
            # Check for lower highs (distribution) vs flat highs (consolidation)
            lower_highs_count = 0
            if len(swing_highs) >= 2:
                for i in range(1, len(swing_highs)):
                    if swing_highs[i] < swing_highs[i-1]:
                        lower_highs_count += 1
            
            # Determine trend within range
            if higher_lows_count >= 2 and lower_highs_count == 0:
                result['trend_within_range'] = 'accumulation'  # Higher lows, flat highs = bullish
            elif higher_lows_count >= 2 and lower_highs_count >= 2:
                result['trend_within_range'] = 'ascending_triangle'  # Higher lows + lower highs = compression
            elif lower_highs_count >= 2 and higher_lows_count == 0:
                result['trend_within_range'] = 'distribution'  # Lower highs, flat lows = bearish
            else:
                result['trend_within_range'] = 'consolidation'  # Flat range
            
            # Calculate accumulation confidence
            confidence = 0.0
            
            # Factor 1: Higher lows (+30% max)
            if higher_lows_count >= 3:
                confidence += 0.30
            elif higher_lows_count >= 2:
                confidence += 0.20
            elif higher_lows_count >= 1:
                confidence += 0.10
            
            # Factor 2: Range width - tighter range = stronger pattern (+20% max)
            # Ideal range: 10-30% width - too tight or too wide is weaker
            if 10 <= range_width_pct <= 30:
                confidence += 0.20
            elif 5 <= range_width_pct < 10 or 30 < range_width_pct <= 50:
                confidence += 0.10
            
            # Factor 3: Current position in range (+20% max)
            # Near support = accumulation opportunity, near resistance = breakout imminent
            range_position = (current_price - support_level) / range_width if range_width > 0 else 0.5
            if range_position > 0.8:
                confidence += 0.15  # Near resistance - potential breakout
                result['breakout_imminent'] = True
            elif range_position < 0.3:
                confidence += 0.20  # Near support - good accumulation zone
            else:
                confidence += 0.10  # Mid-range
            
            # Factor 4: Pattern type bonus (+20% max)
            if result['trend_within_range'] == 'accumulation':
                confidence += 0.20  # Classic accumulation
            elif result['trend_within_range'] == 'ascending_triangle':
                confidence += 0.15  # Compression pattern (can break either way but often bullish)
            elif result['trend_within_range'] == 'consolidation':
                confidence += 0.10  # Neutral consolidation
            # distribution gets no bonus
            
            result['confidence'] = round(min(confidence, 1.0), 2)
            
            # Is accumulating if confidence > 50% and in bullish pattern
            result['is_accumulating'] = (confidence >= 0.50 and 
                                         result['trend_within_range'] in ['accumulation', 'ascending_triangle', 'consolidation'])
            
            # Log detection
            if result['is_accumulating']:
                logger.info(f"📈 ACCUMULATION ZONE DETECTED: {result['trend_within_range']} pattern")
                logger.info(f"   Higher lows: {higher_lows_count}, Range: {range_width_pct:.1f}%, Confidence: {confidence:.0%}")
                if result['breakout_imminent']:
                    logger.info(f"   ⚡ BREAKOUT IMMINENT: Price near resistance after accumulation")
            
            return result
            
        except Exception as e:
            logger.error(f"Error detecting accumulation zone: {e}")
            return {
                'is_accumulating': False,
                'confidence': 0.0,
                'higher_lows_count': 0,
                'range_width_pct': 0.0,
                'breakout_imminent': False,
                'trend_within_range': 'error',
                'analysis_available': False,
                'error': str(e)
            }
    
    def detect_rsi_divergence(self, prices: List[float], rsi_values: Optional[List[float]] = None) -> Dict[str, Any]:
        """
        🆕 Dec 28, 2025: RSI Divergence Detection
        
        Detects bearish and bullish RSI divergence - powerful early warning signals
        for momentum weakening or strengthening.
        
        Bearish divergence: Price makes higher high, RSI makes lower high
        - Early warning that momentum is fading despite price increase
        - Often precedes dumps - good signal for partial profit-taking
        
        Bullish divergence: Price makes lower low, RSI makes higher low  
        - Early warning that selling pressure is weakening
        - Often precedes pumps - good signal to HOLD
        
        Args:
            prices: List of historical prices (oldest to newest)
            rsi_values: Optional pre-calculated RSI values (if None, will calculate)
            
        Returns:
            Dictionary with divergence analysis:
            - has_bearish_divergence: bool - Momentum weakening
            - has_bullish_divergence: bool - Selling pressure weakening  
            - divergence_strength: str - 'weak', 'moderate', 'strong'
            - divergence_type: str - 'bearish', 'bullish', 'none'
        """
        try:
            result = {
                'has_bearish_divergence': False,
                'has_bullish_divergence': False,
                'divergence_strength': 'none',
                'divergence_type': 'none',
                'price_trend': 'unknown',
                'rsi_trend': 'unknown',
                'analysis_available': False
            }
            
            if not prices or len(prices) < 14:  # Need minimum data for RSI calculation
                return result
            
            # Calculate RSI if not provided
            if rsi_values is None or len(rsi_values) < 5:
                # Calculate rolling RSI for each window
                rsi_values = []
                for i in range(14, len(prices) + 1):
                    window = prices[:i]
                    rsi = self._calculate_rsi(window, period=14)
                    rsi_values.append(rsi)
            
            if len(rsi_values) < 5:
                return result
            
            result['analysis_available'] = True
            
            # Find recent swing highs and lows in PRICE
            price_swing_highs = []
            price_swing_highs_idx = []
            price_swing_lows = []
            price_swing_lows_idx = []
            
            recent_prices = prices[-min(len(prices), 20):]  # Last 20 candles
            
            for i in range(1, len(recent_prices) - 1):
                if recent_prices[i] > recent_prices[i-1] and recent_prices[i] > recent_prices[i+1]:
                    price_swing_highs.append(recent_prices[i])
                    price_swing_highs_idx.append(i)
                if recent_prices[i] < recent_prices[i-1] and recent_prices[i] < recent_prices[i+1]:
                    price_swing_lows.append(recent_prices[i])
                    price_swing_lows_idx.append(i)
            
            # Find corresponding RSI values at those swing points
            # Adjust index for RSI array which starts at position 14
            rsi_offset = len(prices) - len(rsi_values)
            recent_rsi = rsi_values[-min(len(rsi_values), 20):]
            
            # Check for BEARISH divergence (price higher high, RSI lower high)
            if len(price_swing_highs) >= 2 and len(recent_rsi) >= max(price_swing_highs_idx[-1], price_swing_highs_idx[-2]) + 1:
                # Compare last two swing highs
                if price_swing_highs[-1] > price_swing_highs[-2]:  # Price made higher high
                    idx1 = min(price_swing_highs_idx[-2], len(recent_rsi) - 1)
                    idx2 = min(price_swing_highs_idx[-1], len(recent_rsi) - 1)
                    if idx2 < len(recent_rsi) and idx1 < len(recent_rsi):
                        rsi_at_first = recent_rsi[idx1]
                        rsi_at_second = recent_rsi[idx2]
                        if rsi_at_second < rsi_at_first:  # RSI made lower high
                            result['has_bearish_divergence'] = True
                            result['divergence_type'] = 'bearish'
                            result['price_trend'] = 'higher_high'
                            result['rsi_trend'] = 'lower_high'
                            
                            # Calculate strength based on RSI difference
                            rsi_diff = rsi_at_first - rsi_at_second
                            if rsi_diff >= 15:
                                result['divergence_strength'] = 'strong'
                            elif rsi_diff >= 8:
                                result['divergence_strength'] = 'moderate'
                            else:
                                result['divergence_strength'] = 'weak'
            
            # Check for BULLISH divergence (price lower low, RSI higher low)
            if len(price_swing_lows) >= 2 and not result['has_bearish_divergence']:
                if len(recent_rsi) >= max(price_swing_lows_idx[-1], price_swing_lows_idx[-2]) + 1:
                    # Compare last two swing lows
                    if price_swing_lows[-1] < price_swing_lows[-2]:  # Price made lower low
                        idx1 = min(price_swing_lows_idx[-2], len(recent_rsi) - 1)
                        idx2 = min(price_swing_lows_idx[-1], len(recent_rsi) - 1)
                        if idx2 < len(recent_rsi) and idx1 < len(recent_rsi):
                            rsi_at_first = recent_rsi[idx1]
                            rsi_at_second = recent_rsi[idx2]
                            if rsi_at_second > rsi_at_first:  # RSI made higher low
                                result['has_bullish_divergence'] = True
                                result['divergence_type'] = 'bullish'
                                result['price_trend'] = 'lower_low'
                                result['rsi_trend'] = 'higher_low'
                                
                                # Calculate strength based on RSI difference
                                rsi_diff = rsi_at_second - rsi_at_first
                                if rsi_diff >= 15:
                                    result['divergence_strength'] = 'strong'
                                elif rsi_diff >= 8:
                                    result['divergence_strength'] = 'moderate'
                                else:
                                    result['divergence_strength'] = 'weak'
            
            # Log detection
            if result['has_bearish_divergence']:
                logger.warning(f"⚠️ BEARISH RSI DIVERGENCE: Price {result['price_trend']}, RSI {result['rsi_trend']} ({result['divergence_strength']})")
            elif result['has_bullish_divergence']:
                logger.info(f"📈 BULLISH RSI DIVERGENCE: Price {result['price_trend']}, RSI {result['rsi_trend']} ({result['divergence_strength']})")
            
            return result
            
        except Exception as e:
            logger.error(f"Error detecting RSI divergence: {e}")
            return {
                'has_bearish_divergence': False,
                'has_bullish_divergence': False,
                'divergence_strength': 'none',
                'divergence_type': 'none',
                'analysis_available': False,
                'error': str(e)
            }
    
    def analyze_volume_trend(self, volumes: List[float], prices: List[float]) -> Dict[str, Any]:
        """
        🆕 Dec 28, 2025: Volume Trend Analysis for Distribution Detection
        
        Detects declining volume during price rallies - a classic distribution signal
        indicating that buying pressure is weakening and a reversal may be imminent.
        
        Key patterns:
        1. Rising price + falling volume = Distribution (bearish)
        2. Falling price + falling volume = Consolidation (neutral)
        3. Rising price + rising volume = Accumulation (bullish)
        4. Falling price + rising volume = Capitulation/Panic (bearish)
        
        Args:
            volumes: List of volume data (oldest to newest)
            prices: List of corresponding prices
            
        Returns:
            Dictionary with volume analysis:
            - volume_trend: 'increasing', 'decreasing', 'flat'
            - price_volume_divergence: bool - Price up but volume down
            - distribution_warning: bool - Classic distribution pattern
            - accumulation_signal: bool - Classic accumulation pattern
        """
        try:
            result = {
                'volume_trend': 'unknown',
                'price_trend': 'unknown',
                'price_volume_divergence': False,
                'distribution_warning': False,
                'accumulation_signal': False,
                'volume_change_pct': 0.0,
                'analysis_available': False
            }
            
            if not volumes or not prices or len(volumes) < 5 or len(prices) < 5:
                return result
            
            # Ensure same length
            min_len = min(len(volumes), len(prices))
            volumes = volumes[-min_len:]
            prices = prices[-min_len:]
            
            result['analysis_available'] = True
            
            # Calculate price trend (using last 5 vs previous 5)
            if len(prices) >= 10:
                recent_price_avg = sum(prices[-5:]) / 5
                previous_price_avg = sum(prices[-10:-5]) / 5
                price_change_pct = ((recent_price_avg - previous_price_avg) / previous_price_avg) * 100
            else:
                price_change_pct = ((prices[-1] - prices[0]) / prices[0]) * 100 if prices[0] > 0 else 0
            
            result['price_change_pct'] = round(price_change_pct, 2)
            
            if price_change_pct > 5:
                result['price_trend'] = 'rising'
            elif price_change_pct < -5:
                result['price_trend'] = 'falling'
            else:
                result['price_trend'] = 'flat'
            
            # Calculate volume trend (using last 5 vs previous 5)
            if len(volumes) >= 10:
                recent_vol_avg = sum(volumes[-5:]) / 5
                previous_vol_avg = sum(volumes[-10:-5]) / 5
                vol_change_pct = ((recent_vol_avg - previous_vol_avg) / previous_vol_avg) * 100 if previous_vol_avg > 0 else 0
            else:
                vol_change_pct = ((volumes[-1] - volumes[0]) / volumes[0]) * 100 if volumes[0] > 0 else 0
            
            result['volume_change_pct'] = round(vol_change_pct, 2)
            
            if vol_change_pct > 20:
                result['volume_trend'] = 'increasing'
            elif vol_change_pct < -20:
                result['volume_trend'] = 'decreasing'
            else:
                result['volume_trend'] = 'flat'
            
            # Detect price-volume divergence patterns
            # Distribution: Price rising but volume falling (sellers stepping out)
            if result['price_trend'] == 'rising' and result['volume_trend'] == 'decreasing':
                result['price_volume_divergence'] = True
                result['distribution_warning'] = True
                logger.warning(f"⚠️ DISTRIBUTION WARNING: Price rising but volume declining ({vol_change_pct:.1f}%)")
            
            # Accumulation: Price falling but volume also falling (sellers exhausted)
            # Or price rising with rising volume (healthy rally)
            elif result['price_trend'] == 'rising' and result['volume_trend'] == 'increasing':
                result['accumulation_signal'] = True
                logger.info(f"📈 HEALTHY RALLY: Price and volume both rising ({vol_change_pct:.1f}%)")
            
            # Panic selling: Price falling with rising volume
            elif result['price_trend'] == 'falling' and result['volume_trend'] == 'increasing':
                result['price_volume_divergence'] = True
                logger.warning(f"📉 CAPITULATION: Price falling with increasing volume - potential bottom forming")
            
            return result
            
        except Exception as e:
            logger.error(f"Error analyzing volume trend: {e}")
            return {
                'volume_trend': 'unknown',
                'price_trend': 'unknown',
                'price_volume_divergence': False,
                'distribution_warning': False,
                'accumulation_signal': False,
                'analysis_available': False,
                'error': str(e)
            }
    
    def detect_volume_exhaustion(self, volumes: List[float], prices: List[float], 
                                  current_price: float, resistance_level: float = 0) -> Dict[str, Any]:
        """
        🆕 Dec 29, 2025: Volume Exhaustion Detection for Confluence Exit Scorer
        
        Detects when volume is declining during a rally approaching resistance.
        This is a key warning sign that the move is losing steam and a reversal is likely.
        
        Args:
            volumes: List of volume data (oldest to newest)
            prices: List of corresponding prices
            current_price: Current token price
            resistance_level: Nearby resistance level (if known)
            
        Returns:
            Dictionary with exhaustion analysis:
            - exhaustion_score: 0-1 score (higher = more exhausted)
            - is_exhausted: bool - True if significant exhaustion detected
            - rally_avg_volume: Average volume during the rally
            - current_volume_ratio: Current volume / rally average
        """
        try:
            result = {
                'exhaustion_score': 0.0,
                'is_exhausted': False,
                'rally_avg_volume': 0,
                'current_volume_ratio': 1.0,
                'approaching_resistance': False,
                'analysis_available': False
            }
            
            if not volumes or not prices or len(volumes) < 5:
                return result
            
            # Ensure same length
            min_len = min(len(volumes), len(prices))
            volumes = volumes[-min_len:]
            prices = prices[-min_len:]
            
            result['analysis_available'] = True
            
            # Find rally start (where price started going up)
            rally_start_idx = 0
            for i in range(len(prices) - 2, -1, -1):
                if prices[i] < prices[i + 1]:
                    rally_start_idx = i
                else:
                    break
            
            # Calculate rally volume average
            rally_volumes = volumes[rally_start_idx:]
            if not rally_volumes:
                return result
            
            rally_avg = sum(rally_volumes) / len(rally_volumes)
            result['rally_avg_volume'] = rally_avg
            
            # Current volume (last 2-3 bars average)
            recent_volumes = volumes[-3:] if len(volumes) >= 3 else volumes
            current_avg = sum(recent_volumes) / len(recent_volumes)
            
            # Calculate volume ratio
            if rally_avg > 0:
                volume_ratio = current_avg / rally_avg
                result['current_volume_ratio'] = round(volume_ratio, 2)
                
                # Exhaustion scoring:
                # Volume < 60% of rally avg = moderate exhaustion
                # Volume < 40% of rally avg = severe exhaustion
                if volume_ratio < 0.40:
                    exhaustion_score = 1.0
                elif volume_ratio < 0.60:
                    exhaustion_score = 0.7
                elif volume_ratio < 0.80:
                    exhaustion_score = 0.4
                else:
                    exhaustion_score = 0.0
                
                result['exhaustion_score'] = exhaustion_score
                result['is_exhausted'] = exhaustion_score >= 0.4
            
            # Check if approaching resistance
            if resistance_level > 0 and current_price > 0:
                distance_to_resistance = abs(current_price - resistance_level) / resistance_level * 100
                if distance_to_resistance <= 5:  # Within 5% of resistance
                    result['approaching_resistance'] = True
                    # Boost exhaustion score if approaching resistance with low volume
                    if result['is_exhausted']:
                        result['exhaustion_score'] = min(1.0, result['exhaustion_score'] * 1.3)
            
            if result['is_exhausted']:
                logger.warning(f"⚠️ VOLUME EXHAUSTION: ratio={result['current_volume_ratio']:.2f}, "
                             f"score={result['exhaustion_score']:.2f}, at_resistance={result['approaching_resistance']}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error detecting volume exhaustion: {e}")
            return {
                'exhaustion_score': 0.0,
                'is_exhausted': False,
                'analysis_available': False,
                'error': str(e)
            }
    
    def detect_continuation_pattern(self, prices: List[float], volumes: Optional[List[float]] = None) -> Dict[str, Any]:
        """
        🆕 Dec 29, 2025: Continuation Pattern Detection (Pennants, Flags, Triangles)
        
        Detects bullish continuation patterns that signal HOLD during consolidation.
        These patterns often precede breakouts and should NOT trigger exit signals.
        
        Pattern types:
        - Bullish Pennant: Converging trendlines after strong move (flagpole)
        - Bull Flag: Parallel channel sloping against trend after strong move
        - Ascending Triangle: Flat top, rising bottoms (bullish)
        
        Args:
            prices: List of historical prices (oldest to newest)
            volumes: Optional volume data
            
        Returns:
            Dictionary with pattern analysis:
            - pattern_type: 'pennant', 'flag', 'ascending_triangle', 'none'
            - is_forming: bool - True if pattern is currently forming
            - is_bullish: bool - True if pattern suggests continuation up
            - measured_move_target: Price target after breakout (flagpole projection)
            - pattern_confidence: 0-1 confidence in pattern detection
        """
        try:
            result = {
                'pattern_type': 'none',
                'is_forming': False,
                'is_bullish': False,
                'breakout_detected': False,
                'measured_move_target': 0.0,
                'flagpole_height': 0.0,
                'pattern_confidence': 0.0,
                'analysis_available': False
            }
            
            if not prices or len(prices) < 15:
                return result
            
            result['analysis_available'] = True
            
            # === STEP 1: Detect Flagpole (Strong move before consolidation) ===
            # Look for a sharp move in the first 1/3 of the data
            lookback = len(prices)
            flagpole_end = lookback // 3
            
            if flagpole_end < 3:
                return result
            
            # Find the flagpole (strong upward move)
            flagpole_start_price = prices[0]
            flagpole_end_price = max(prices[:flagpole_end + 1])
            flagpole_end_idx = prices[:flagpole_end + 1].index(flagpole_end_price)
            
            if flagpole_start_price <= 0:
                return result
            
            flagpole_change_pct = (flagpole_end_price - flagpole_start_price) / flagpole_start_price * 100
            
            # Need at least 20% move for a valid flagpole
            if flagpole_change_pct < 20:
                return result
            
            flagpole_height = flagpole_end_price - flagpole_start_price
            result['flagpole_height'] = flagpole_height
            
            # === STEP 2: Analyze Consolidation Phase ===
            consolidation_prices = prices[flagpole_end_idx:]
            
            if len(consolidation_prices) < 5:
                return result
            
            # Find swing highs and lows in consolidation
            highs = []
            lows = []
            highs_idx = []
            lows_idx = []
            
            for i in range(1, len(consolidation_prices) - 1):
                if consolidation_prices[i] > consolidation_prices[i-1] and consolidation_prices[i] > consolidation_prices[i+1]:
                    highs.append(consolidation_prices[i])
                    highs_idx.append(i)
                if consolidation_prices[i] < consolidation_prices[i-1] and consolidation_prices[i] < consolidation_prices[i+1]:
                    lows.append(consolidation_prices[i])
                    lows_idx.append(i)
            
            if len(highs) < 2 or len(lows) < 2:
                return result
            
            # === STEP 3: Classify Pattern Type ===
            # Calculate trendlines through highs and lows
            highs_slope = (highs[-1] - highs[0]) / max(1, highs_idx[-1] - highs_idx[0]) if len(highs) >= 2 else 0
            lows_slope = (lows[-1] - lows[0]) / max(1, lows_idx[-1] - lows_idx[0]) if len(lows) >= 2 else 0
            
            # Pennant: Both slopes converging (highs falling, lows rising)
            if highs_slope < 0 and lows_slope > 0:
                result['pattern_type'] = 'pennant'
                result['is_bullish'] = True
                result['is_forming'] = True
                result['pattern_confidence'] = 0.7
                logger.info(f"📐 BULLISH PENNANT detected: highs_slope={highs_slope:.4f}, lows_slope={lows_slope:.4f}")
            
            # Flag: Both slopes parallel and slightly down (against uptrend)
            elif highs_slope < 0 and lows_slope < 0 and abs(highs_slope - lows_slope) < abs(highs_slope) * 0.5:
                result['pattern_type'] = 'flag'
                result['is_bullish'] = True
                result['is_forming'] = True
                result['pattern_confidence'] = 0.6
                logger.info(f"🚩 BULL FLAG detected: parallel declining channel")
            
            # Ascending Triangle: Flat highs, rising lows
            elif abs(highs_slope) < 0.0001 and lows_slope > 0:
                result['pattern_type'] = 'ascending_triangle'
                result['is_bullish'] = True
                result['is_forming'] = True
                result['pattern_confidence'] = 0.65
                logger.info(f"📈 ASCENDING TRIANGLE detected: flat top, rising lows")
            
            # Check for breakout (price above last high)
            current_price = prices[-1]
            if result['is_forming'] and highs:
                last_high = highs[-1]
                if current_price > last_high * 1.02:  # 2% above last swing high
                    result['breakout_detected'] = True
                    result['is_forming'] = False
                    result['pattern_confidence'] = min(1.0, result['pattern_confidence'] + 0.2)
                    logger.info(f"🚀 BREAKOUT DETECTED: Price ${current_price:.8f} > last high ${last_high:.8f}")
            
            # === STEP 4: Calculate Measured Move Target ===
            if result['pattern_type'] != 'none' and flagpole_height > 0:
                # Measured move = flagpole height projected from breakout point
                breakout_level = flagpole_end_price  # Conservative: from flagpole top
                result['measured_move_target'] = breakout_level + flagpole_height
                logger.info(f"🎯 Measured move target: ${result['measured_move_target']:.8f}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error detecting continuation pattern: {e}")
            return {
                'pattern_type': 'none',
                'is_forming': False,
                'is_bullish': False,
                'breakout_detected': False,
                'measured_move_target': 0.0,
                'pattern_confidence': 0.0,
                'analysis_available': False,
                'error': str(e)
            }
    
    def detect_candlestick_patterns(self, candle_data: List[Dict], support_level: float = 0, resistance_level: float = 0) -> Dict[str, Any]:
        """
        T006 (Mar 2026): Detect bullish candlestick patterns at structural levels.
        Expert guidance: Only bullish patterns in memecoin context.
        Bearish patterns (shooting star, bearish engulfing) are excluded — memecoins
        frequently form these then pump +200% in bull markets, making them unreliable.

        Returns dict with detected patterns and gate_bonus value.
        """
        result = {'patterns': [], 'gate_bonus': 0.0}
        try:
            if not candle_data or len(candle_data) < 2:
                return result

            last_c = candle_data[-1]
            prev_c = candle_data[-2]

            lc_open  = float(last_c.get('open', 0) or 0)
            lc_close = float(last_c.get('close', 0) or 0)
            lc_high  = float(last_c.get('high', lc_close) or lc_close)
            lc_low   = float(last_c.get('low', lc_close) or lc_close)

            if lc_open <= 0 or lc_close <= 0:
                return result

            body        = abs(lc_close - lc_open)
            lower_wick  = (lc_open if lc_close >= lc_open else lc_close) - lc_low
            upper_wick  = lc_high - (lc_close if lc_close >= lc_open else lc_open)

            # Hammer / Pin Bar at support
            # Long lower wick (≥ 2× body), small upper wick (< body), candle low within 5% of support
            if (body > 0
                    and lower_wick >= 2 * body
                    and upper_wick < body
                    and support_level > 0
                    and lc_low <= support_level * 1.05):
                result['patterns'].append('HAMMER_AT_SUPPORT')
                result['gate_bonus'] += 0.7  # Expert: slightly reduced to avoid overweighting single candle

            # Bullish Engulfing
            # Current candle is green AND its body fully covers previous candle's body
            prev_open  = float(prev_c.get('open', 0) or 0)
            prev_close = float(prev_c.get('close', 0) or 0)
            if (lc_close > lc_open         # Current is green
                    and prev_close < prev_open  # Previous was red
                    and lc_open <= prev_close   # Current open ≤ prev close (engulfs)
                    and lc_close >= prev_open): # Current close ≥ prev open (engulfs)
                result['patterns'].append('BULLISH_ENGULFING')
                result['gate_bonus'] += 0.4  # Expert: slightly reduced

        except Exception as e:
            logger.debug(f"Candlestick pattern detection error: {e}")
        return result

    def detect_diagonal_trendlines(self, prices: List[float], current_price: float,
                                    lookback: int = 5, min_touches: int = 2,
                                    highs_data: List[float] = None, lows_data: List[float] = None) -> Dict[str, Any]:
        """
        🆕 PHASE 1: Diagonal Trendline Detection (Dec 26, 2025)
        
        Detects ascending/descending trendlines by fitting regression lines through
        pivot highs (for resistance) and pivot lows (for support).
        
        This is CRITICAL for detecting patterns like:
        - COLLA: Descending diagonal resistance (price compressed under falling ceiling)
        - Krill: Diagonal trendline flip (break above = pump signal)
        
        Args:
            prices: List of historical prices (oldest to newest)
            current_price: Current token price
            lookback: Number of candles to look back for pivot detection
            min_touches: Minimum touches required to validate a trendline
            
        Returns:
            Dictionary with diagonal trendline analysis:
            - descending_resistance: Detected falling resistance line
            - ascending_support: Detected rising support line
            - diagonal_pressure: Overall pressure from diagonals (-1 to +1)
            - breakout_detected: True if price broke above/below diagonal
        """
        try:
            if not prices or len(prices) < 5:
                return {
                    'descending_resistance': None,
                    'ascending_support': None,
                    'diagonal_pressure': 0,
                    'breakout_detected': False,
                    'trendlines_available': False
                }
            
            result = {
                'descending_resistance': None,
                'ascending_support': None,
                'diagonal_pressure': 0,
                'breakout_detected': False,
                'breakout_type': None,
                'trendlines_available': True
            }
            
            # === STEP 1: Extract Pivot Highs and Lows ===
            # T004 (Mar 2026): Use candle highs for resistance pivot detection and candle lows
            # for support pivot detection when caller supplies them. Previously both used close prices,
            # which missed wick-based structural levels that buyers/sellers actually defended.
            _pivot_high_src = highs_data if (highs_data and len(highs_data) >= 5) else prices
            _pivot_low_src  = lows_data  if (lows_data  and len(lows_data)  >= 5) else prices
            pivot_highs = self._extract_pivot_points(_pivot_high_src, 'high', lookback=min(lookback, len(_pivot_high_src)//3))
            pivot_lows  = self._extract_pivot_points(_pivot_low_src,  'low',  lookback=min(lookback, len(_pivot_low_src)//3))

            # === STEP 2: Fit Descending Resistance (through pivot highs) ===
            if len(pivot_highs) >= min_touches:
                desc_resistance = self._fit_trendline(pivot_highs, 'descending')
                if desc_resistance and desc_resistance['slope'] < 0:
                    result['descending_resistance'] = desc_resistance
                    
                    # Calculate current distance to descending resistance
                    current_idx = len(_pivot_high_src) - 1
                    expected_resistance = desc_resistance['intercept'] + desc_resistance['slope'] * current_idx
                    distance_pct = ((expected_resistance - current_price) / current_price) * 100 if current_price > 0 else 0
                    
                    result['descending_resistance']['expected_level'] = expected_resistance
                    result['descending_resistance']['distance_pct'] = distance_pct
                    
                    # Breakout detection: Price broke ABOVE descending resistance
                    if current_price > expected_resistance * 1.02:  # 2% margin for confirmation
                        result['breakout_detected'] = True
                        result['breakout_type'] = 'bullish_diagonal_break'
                        logger.info(f"🚀 DIAGONAL_RESISTANCE_DETECTED: BULLISH BREAKOUT! "
                                   f"Price ${current_price:.8f} > Diagonal ${expected_resistance:.8f}")
                    elif distance_pct < 3:
                        logger.info(f"⚠️ DIAGONAL_RESISTANCE_DETECTED: AT diagonal resistance "
                                   f"(distance: {distance_pct:.1f}%, slope: {desc_resistance['slope']:.6f})")
            
            # === STEP 3: Fit Ascending Support (through pivot lows) ===
            if len(pivot_lows) >= min_touches:
                asc_support = self._fit_trendline(pivot_lows, 'ascending')
                if asc_support and asc_support['slope'] > 0:
                    result['ascending_support'] = asc_support
                    
                    # Calculate current distance to ascending support
                    current_idx = len(_pivot_low_src) - 1
                    expected_support = asc_support['intercept'] + asc_support['slope'] * current_idx
                    distance_pct = ((current_price - expected_support) / current_price) * 100 if current_price > 0 else 0
                    
                    result['ascending_support']['expected_level'] = expected_support
                    result['ascending_support']['distance_pct'] = distance_pct
                    
                    # Breakout detection: Price broke BELOW ascending support
                    # Feb 26, 2026: ATR-adaptive threshold — memecoins have 3-8% candle ATR,
                    # fixed 2% is too tight and invalidates trendlines during healthy retests
                    _tl_atr_diffs = []
                    if len(prices) >= 3:
                        for _i in range(1, min(len(prices), 11)):
                            if prices[-_i] > 0 and prices[-_i-1] > 0:
                                _tl_atr_diffs.append(abs(prices[-_i] - prices[-_i-1]) / prices[-_i-1])
                    _recent_atr_pct = (sum(_tl_atr_diffs) / len(_tl_atr_diffs)) if _tl_atr_diffs else 0.02
                    _tl_break_threshold = max(0.025, 1.5 * _recent_atr_pct)  # Min 2.5%, scales with volatility
                    result['ascending_support']['tl_break_threshold'] = _tl_break_threshold
                    if current_price < expected_support * (1.0 - _tl_break_threshold):
                        result['breakout_detected'] = True
                        result['breakout_type'] = 'bearish_diagonal_break'
                        logger.info(f"⚠️ DIAGONAL_RESISTANCE_DETECTED: BEARISH BREAKDOWN! "
                                   f"Price ${current_price:.8f} < Diagonal Support ${expected_support:.8f} "
                                   f"(threshold={_tl_break_threshold*100:.1f}%)")
                    elif distance_pct < 3:
                        logger.info(f"🛡️ DIAGONAL_RESISTANCE_DETECTED: AT diagonal support "
                                   f"(distance: {distance_pct:.1f}%, slope: {asc_support['slope']:.6f})")

                    # T005 (Mar 2026): ATR-fuzzy near-touch validation
                    # Bug: exact pivot detection loses valid trendlines when one pivot shifts
                    # to a nearby candle between analysis cycles (common on volatile 1-min charts).
                    # Fix: count candle prices within ATR*1.5 of the projected line as near-touches.
                    # If near-touch count < min_touches, remove the trendline — it's not structural.
                    # T004 (Mar 2026): Use lows_data for near-touch validation (not closes)
                    # — ascending support is anchored to candle lows, not closes.
                    _atr_tol = _recent_atr_pct * 1.5  # 1.5x ATR tolerance
                    _near_touch_count = 0
                    for _ni in range(len(_pivot_low_src)):
                        _projected = asc_support['intercept'] + asc_support['slope'] * _ni
                        if _projected > 0 and _pivot_low_src[_ni] > 0:
                            _dist_to_tl = abs(_pivot_low_src[_ni] - _projected) / _projected
                            if _dist_to_tl <= _atr_tol:
                                _near_touch_count += 1
                    if _near_touch_count < min_touches:
                        result['ascending_support'] = None
                        logger.debug(
                            f"   TL fuzzy: {_near_touch_count} near-touches < {min_touches} required "
                            f"(ATR tol={_atr_tol*100:.1f}%) — trendline removed"
                        )
                    else:
                        asc_support['near_touch_count'] = _near_touch_count
                        asc_support['atr_tolerance_pct'] = round(_atr_tol * 100, 2)
                        logger.debug(
                            f"   TL fuzzy: {_near_touch_count} near-touches within {_atr_tol*100:.1f}% ATR — trendline persists"
                        )

            # === STEP 4: Calculate Diagonal Pressure ===
            # Pressure ranges from -1 (bearish) to +1 (bullish)
            pressure = 0
            
            if result['descending_resistance']:
                desc_dist = result['descending_resistance'].get('distance_pct', 100)
                # Near descending resistance = bearish pressure (unless breaking out)
                if result['breakout_type'] == 'bullish_diagonal_break':
                    pressure += 0.5  # Breakout is bullish
                elif desc_dist < 5:
                    pressure -= 0.4  # At resistance = bearish pressure
                elif desc_dist < 10:
                    pressure -= 0.2  # Near resistance = mild bearish
            
            if result['ascending_support']:
                asc_dist = result['ascending_support'].get('distance_pct', 100)
                # Near ascending support = bullish (it's holding)
                if result['breakout_type'] == 'bearish_diagonal_break':
                    pressure -= 0.5  # Breakdown is bearish
                elif asc_dist < 5:
                    pressure += 0.3  # At support = bullish (holding)
                elif asc_dist < 10:
                    pressure += 0.15  # Near support = mild bullish
            
            result['diagonal_pressure'] = round(max(-1, min(1, pressure)), 2)
            
            # Log summary
            if result['descending_resistance'] or result['ascending_support']:
                logger.info(f"📐 Diagonal Analysis: pressure={result['diagonal_pressure']}, "
                           f"desc_res={result['descending_resistance'] is not None}, "
                           f"asc_sup={result['ascending_support'] is not None}, "
                           f"breakout={result['breakout_type']}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error detecting diagonal trendlines: {e}")
            return {
                'descending_resistance': None,
                'ascending_support': None,
                'diagonal_pressure': 0,
                'breakout_detected': False,
                'trendlines_available': False,
                'error': str(e)
            }
    
    def detect_emerging_bearish_trendline(self, candles: list, current_price: float) -> dict:
        """
        🔥 Feb 6, 2026: Detect bearish trendline forming with only 2 connection points.
        Catches Jerry/Black Trout patterns where 3rd touch is about to form.
        
        Uses 2 swing highs that form a descending line and projects where
        the trendline would be NOW. If price is approaching → flag as emerging.
        """
        result = {
            'emerging_bearish': False,
            'confidence': 0.0,
            'projected_resistance': 0.0,
            'distance_to_resistance_pct': 100.0,
            'touch_points': 0
        }
        
        if len(candles) < 10 or current_price <= 0:
            return result
        
        try:
            highs = [c.get('high', 0) for c in candles if isinstance(c, dict)]
            if len(highs) < 10:
                return result
            
            swing_highs = []
            for i in range(2, len(highs) - 2):
                if (highs[i] > highs[i-1] and highs[i] > highs[i-2] and 
                    highs[i] > highs[i+1] and highs[i] > highs[i+2]):
                    swing_highs.append((i, highs[i]))
            
            if len(swing_highs) < 2:
                return result
            
            last_two = swing_highs[-2:]
            if last_two[1][1] >= last_two[0][1]:
                return result
            
            idx1, val1 = last_two[0]
            idx2, val2 = last_two[1]
            slope = (val2 - val1) / (idx2 - idx1) if idx2 != idx1 else 0
            current_idx = len(candles) - 1
            projected_resistance = val2 + slope * (current_idx - idx2)
            
            if projected_resistance <= 0:
                return result
            
            distance_pct = ((projected_resistance - current_price) / current_price) * 100
            
            price_direction_up = current_price > candles[-3].get('close', 0) if len(candles) >= 3 else False
            
            confidence = 0.0
            if distance_pct < 5:
                confidence = 0.9 if price_direction_up else 0.7
            elif distance_pct < 10:
                confidence = 0.7 if price_direction_up else 0.5
            elif distance_pct < 15:
                confidence = 0.5 if price_direction_up else 0.3
            
            result['emerging_bearish'] = distance_pct < 15 and confidence >= 0.5
            result['confidence'] = confidence
            result['projected_resistance'] = projected_resistance
            result['distance_to_resistance_pct'] = distance_pct
            result['touch_points'] = 2
            
            if result['emerging_bearish']:
                logger.info(f"⚠️ EMERGING BEARISH TL: {distance_pct:.1f}% from projected resistance, conf={confidence:.0%}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error detecting emerging bearish trendline: {e}")
            return result
    
    def _extract_pivot_points(self, prices: List[float], pivot_type: str = 'high', 
                               lookback: int = 3) -> List[Tuple[int, float]]:
        """
        Extract pivot highs or lows from price data.
        
        A pivot high is a local maximum (higher than neighbors).
        A pivot low is a local minimum (lower than neighbors).
        
        Args:
            prices: List of prices
            pivot_type: 'high' for pivot highs, 'low' for pivot lows
            lookback: Number of candles on each side to compare
            
        Returns:
            List of (index, price) tuples for each pivot point
        """
        pivots = []
        if len(prices) < (2 * lookback + 1):
            return pivots
        
        for i in range(lookback, len(prices) - lookback):
            is_pivot = True
            current = prices[i]
            
            # Check if this is a local extremum
            for j in range(1, lookback + 1):
                if pivot_type == 'high':
                    # Pivot high: must be >= neighbors
                    if prices[i - j] > current or prices[i + j] > current:
                        is_pivot = False
                        break
                else:  # 'low'
                    # Pivot low: must be <= neighbors
                    if prices[i - j] < current or prices[i + j] < current:
                        is_pivot = False
                        break
            
            if is_pivot:
                pivots.append((i, current))
        
        return pivots
    
    def _fit_trendline(self, pivots: List[Tuple[int, float]], expected_direction: str = 'any') -> Optional[Dict[str, Any]]:
        """
        Fit a regression line through pivot points.
        
        Args:
            pivots: List of (index, price) tuples
            expected_direction: 'ascending', 'descending', or 'any'
            
        Returns:
            Dictionary with slope, intercept, R², and touch count, or None if invalid
        """
        if len(pivots) < 2:
            return None
        
        try:
            # Extract x (indices) and y (prices)
            x = np.array([p[0] for p in pivots])
            y = np.array([p[1] for p in pivots])
            
            # Fit linear regression: y = slope * x + intercept
            # Using numpy's polyfit for simplicity
            coefficients = np.polyfit(x, y, 1)
            slope = coefficients[0]
            intercept = coefficients[1]
            
            # Check direction matches expected
            if expected_direction == 'ascending' and slope <= 0:
                return None
            if expected_direction == 'descending' and slope >= 0:
                return None
            
            # Calculate R² (coefficient of determination)
            y_pred = slope * x + intercept
            ss_res = np.sum((y - y_pred) ** 2)
            ss_tot = np.sum((y - np.mean(y)) ** 2)
            r_squared = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0
            
            # Count how many pivots are "touched" by the trendline (within 3% tolerance)
            tolerance = 0.03
            touches = sum(1 for px, py in pivots 
                         if abs(py - (slope * px + intercept)) / py < tolerance if py > 0)
            
            return {
                'slope': round(slope, 10),
                'intercept': round(intercept, 10),
                'r_squared': round(r_squared, 4),
                'touch_count': touches,
                'pivot_count': len(pivots),
                'direction': 'ascending' if slope > 0 else 'descending'
            }
            
        except Exception as e:
            logger.error(f"Error fitting trendline: {e}")
            return None
    
    def _analyze_entry_timing(self, indicators: Dict[str, Any], prices: List[float], current_price: float) -> Dict[str, Any]:
        """
        EXPERT: Analyze if this is a good entry point or if token is overextended (post-pump)
        """
        try:
            timing_analysis = {}
            
            # Get key indicators
            # 🔥 Jan 3, 2026 FIX: Don't default RSI to 50 - let it be None if unavailable
            # Previously defaulted to 50 which poisoned RSI gate (50 = "no data" detection)
            rsi = indicators.get('rsi')  # Returns None if not set
            change_m5 = indicators.get('change_m5', 0)
            change_h1 = indicators.get('change_h1', 0)
            peak_distance = indicators.get('peak_distance_pct', 0)
            
            # Detect overextension signals
            overextended_signals = 0
            
            # Signal 1: RSI overbought (>70) - only if RSI is available
            if rsi is not None and rsi > 70:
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
            
            # Determine entry signal - handle RSI being None
            if overextended_signals >= 4:
                entry_signal = "AVOID_OVEREXTENDED"
                timing_analysis['entry_quality'] = "POOR"
                timing_analysis['reason'] = "Token is overextended - likely post-pump, high risk"
            elif overextended_signals >= 2:
                entry_signal = "CAUTION_EXTENDED"
                timing_analysis['entry_quality'] = "FAIR"
                timing_analysis['reason'] = "Some overextension signals - exercise caution"
            elif rsi is not None and rsi < 30:
                entry_signal = "GOOD_OVERSOLD"
                timing_analysis['entry_quality'] = "GOOD"
                timing_analysis['reason'] = "Token oversold - potential bounce opportunity"
            elif rsi is not None and 40 <= rsi <= 60 and change_h1 > 0:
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
            # 🆕 Jan 22, 2026: Fetch 1m candle data FIRST for accurate trend detection
            # Previously used DexScreener percentages (only 4-5 data points) - now use real candles
            candle_data = await self.get_1m_candle_history(token_address)
            candle_prices = []
            current_price = 0
            indicators = {}
            
            # Use real candle data for indicators if available (preferred method)
            if candle_data and len(candle_data) >= 10:
                candle_prices = [c.get('close', 0) for c in candle_data if c.get('close', 0) > 0]
                if candle_prices:
                    current_price = candle_prices[-1]
                    # 🆕 Use new candle-based indicators (much more accurate!)
                    indicators = self.calculate_trend_indicators_from_candles(candle_data)
                    logger.info(f"📊 TREND ANALYSIS: Using {len(candle_prices)} REAL 1m candles for trend detection")
            
            # Fallback: Use DexScreener percentage changes if candles unavailable
            if not indicators:
                price_history = await self.get_price_history(token_address)
                if not price_history:
                    logger.warning(f"No price data available for {token_address}")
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
                
                # Fallback to old method (only 4-5 synthetic data points)
                logger.warning(f"📊 TREND ANALYSIS: Falling back to DexScreener percentages (limited data)")
                indicators = self.calculate_trend_indicators(price_history)
                
                # Extract prices from old format for S/R fallback
                for point in price_history:
                    if 'price' in point:
                        candle_prices.append(point['price'])
                    if 'current_price' in point and point['current_price'] > 0:
                        current_price = point['current_price']
                
                if not current_price and candle_prices:
                    current_price = candle_prices[-1] if candle_prices else 0
            
            # Detect trend and lifecycle using indicators (now from real candles!)
            trend_direction = self.detect_trend_direction(indicators)
            lifecycle_stage = self.classify_lifecycle_stage(indicators)
            
            # Calculate final score
            trend_score = self.calculate_trend_score(trend_direction, lifecycle_stage, indicators)
            
            # S/R and diagonal analysis using candle data
            if candle_prices and len(candle_prices) >= 20:
                # T004 (Mar 2026): Extract candle highs/lows for wick-based structure detection
                _diag_highs = [c.get('high', c.get('close', 0)) for c in candle_data if c.get('close', 0) > 0] if candle_data else None
                _diag_lows  = [c.get('low',  c.get('close', 0)) for c in candle_data if c.get('close', 0) > 0] if candle_data else None
                sr_analysis = self.calculate_support_resistance(candle_prices, current_price, candle_data=candle_data)
                logger.info(f"📊 S/R Analysis: Using {len(candle_prices)} candles for accurate S/R detection (wick-based)")
                
                # Diagonal detection with same candle data
                logger.info(f"📐 Diagonal: Using {len(candle_prices)} candles for trendline detection (wick-based highs/lows)")
                diagonal_analysis = self.detect_diagonal_trendlines(candle_prices, current_price, highs_data=_diag_highs, lows_data=_diag_lows)
            else:
                # Fallback: Limited data - use what we have for S/R, skip diagonal
                candle_count = len(candle_prices) if candle_prices else 0
                logger.warning(f"📐 Limited data: {candle_count} candles (need ≥20) - using limited S/R, skipping diagonal")
                
                # Try S/R with whatever data we have
                if candle_prices and len(candle_prices) >= 3:
                    sr_analysis = self.calculate_support_resistance(candle_prices, current_price)
                else:
                    sr_analysis = {'support_level': 0, 'resistance_level': 0}
                
                diagonal_analysis = {
                    'descending_resistance': None,
                    'ascending_support': None,
                    'diagonal_pressure': 0,
                    'breakout_detected': False,
                    'breakout_type': None,
                    'trendlines_available': False,
                    'insufficient_data': True
                }
            
            # Log summary for debugging
            desc_res = diagonal_analysis.get('descending_resistance') is not None
            asc_sup = diagonal_analysis.get('ascending_support') is not None
            logger.info(f"📐 Diagonal: pressure={diagonal_analysis.get('diagonal_pressure', 0):.2f} "
                       f"desc_res={desc_res} asc_sup={asc_sup} "
                       f"breakout={diagonal_analysis.get('breakout_type', 'none')}")
            
            # 🔄 Jan 22, 2026: RSI override - ensure we have RSI even if fallback path was used
            # The new calculate_trend_indicators_from_candles already calculates RSI,
            # but this ensures RSI is set even when using the old DexScreener fallback
            if 'rsi' not in indicators and candle_data and len(candle_prices) >= 14:
                # Calculate RSI from REAL candle data
                candle_rsi = self._calculate_rsi(candle_prices, period=14)
                if candle_rsi is not None:
                    indicators['rsi'] = candle_rsi
                    indicators['rsi_overbought'] = candle_rsi > 70
                    indicators['rsi_oversold'] = candle_rsi < 30
                    logger.info(f"📊 RSI calculated from {len(candle_prices)} real 1m candles: RSI={candle_rsi:.1f}")
                else:
                    logger.warning(f"⚠️ RSI calculation failed despite {len(candle_prices)} candles")
            elif candle_data and len(candle_prices) >= 6:
                # Fallback: Shortened RSI for fewer candles
                candle_rsi = self._calculate_rsi(candle_prices, period=min(6, len(candle_prices)))
                if candle_rsi is not None:
                    indicators['rsi'] = candle_rsi
                    indicators['rsi_overbought'] = candle_rsi > 70
                    indicators['rsi_oversold'] = candle_rsi < 30
                    logger.info(f"📊 RSI (shortened) from {len(candle_prices)} candles: RSI={candle_rsi:.1f}")
            
            # 🆕 Dec 29, 2025: RSI Divergence Detection for Confluence Exit Scorer
            rsi_divergence = {}
            if candle_data and len(candle_prices) >= 14:
                rsi_divergence = self.detect_rsi_divergence(candle_prices)
                if rsi_divergence.get('has_bearish_divergence'):
                    logger.info(f"⚠️ RSI Divergence: BEARISH {rsi_divergence.get('divergence_strength', 'unknown')}")
            
            # 🆕 Dec 29, 2025: Volume Exhaustion Detection for Confluence Exit Scorer
            volume_exhaustion = {}
            if candle_data:
                candle_volumes = [c.get('volume', 0) for c in candle_data if c.get('volume', 0) > 0]
                resistance_level = sr_analysis.get('resistance_level', 0)
                if len(candle_volumes) >= 5:
                    volume_exhaustion = self.detect_volume_exhaustion(
                        candle_volumes, candle_prices, current_price, resistance_level
                    )
            
            # 🆕 Dec 29, 2025: Continuation Pattern Detection (Pennants, Flags, Triangles)
            pattern_detection = {}
            if candle_data and len(candle_prices) >= 15:
                pattern_detection = self.detect_continuation_pattern(candle_prices)
                if pattern_detection.get('is_forming'):
                    logger.info(f"📐 Pattern: {pattern_detection.get('pattern_type', 'unknown')} forming "
                               f"(confidence: {pattern_detection.get('pattern_confidence', 0):.0%})")
            
            # 🆕 Feb 20, 2026: Dominant Structure Scan (FIX 3)
            dominant_structure = self.detect_dominant_structure(candle_data if candle_data else [], current_price)
            
            # 🔥 FIX Dec 4, 2025: Calculate momentum_score from short_momentum for AI learning
            # short_momentum is a slope value, normalize to 0-100 scale
            short_momentum = indicators.get('short_momentum', 0)
            price_slope = indicators.get('price_slope', 0)
            # Momentum score: positive momentum = higher score (50 = neutral, 100 = strong up, 0 = strong down)
            momentum_score = 50 + min(50, max(-50, short_momentum * 1000))  # Scale small floats to meaningful range
            
            analysis_result = {
                'trend_direction': trend_direction,
                'lifecycle_stage': lifecycle_stage,
                'trend_score': trend_score,
                'indicators': indicators,
                'analysis_available': True,
                'peak_distance_pct': indicators.get('peak_distance_pct', 0),
                'h1_change': indicators.get('change_h1', 0),
                'h4_change': indicators.get('change_h4', 0),
                'h24_change': indicators.get('change_h24', 0),
                # 🔥 FIX Dec 4, 2025: Add momentum fields for AI learning
                'momentum_score': momentum_score,
                'price_momentum': short_momentum,
                'price_slope': price_slope,
                # 🆕 Dec 9, 2025: Price velocity for AI learning (rate of change)
                'price_velocity_h1': indicators.get('price_velocity_h1', 0),
                'price_velocity_h6': indicators.get('price_velocity_h6', 0),
                # 🔥 NEW: Explicit support/resistance data for AI Exit Engine
                'support_level': sr_analysis.get('support_level', 0),
                'resistance_level': sr_analysis.get('resistance_level', 0),
                'support_strength': sr_analysis.get('support_strength', 'unknown'),
                'resistance_strength': sr_analysis.get('resistance_strength', 'unknown'),
                'resistance_type': sr_analysis.get('resistance_type', 'unknown'),  # historical/fib_extension/psychological
                'support_proximity': sr_analysis.get('support_proximity', 'unknown'),
                'resistance_proximity': sr_analysis.get('resistance_proximity', 'unknown'),
                'distance_to_support_pct': sr_analysis.get('distance_to_support_pct', 0),
                'distance_to_resistance_pct': sr_analysis.get('distance_to_resistance_pct', 0),
                'all_support_levels': sr_analysis.get('all_support_levels', []),
                'all_resistance_levels': sr_analysis.get('all_resistance_levels', []),
                # 🆕 Jan 2, 2026: Support/Resistance ladders with full classification
                'support_ladder': sr_analysis.get('support_ladder', []),
                'resistance_ladder': sr_analysis.get('resistance_ladder', []),
                'fib_levels': sr_analysis.get('fib_levels', {}),
                'fib_extensions': sr_analysis.get('fib_extensions', {}),  # Forward-looking resistance
                'support_score': sr_analysis.get('support_score', 0),  # Multi-factor score (0-10)
                'resistance_score': sr_analysis.get('resistance_score', 0),  # Multi-factor score (0-10)
                'support_strength_label': sr_analysis.get('support_strength_label', 'unknown'),
                'resistance_strength_label': sr_analysis.get('resistance_strength_label', 'unknown'),
                'support_resistance_available': sr_analysis.get('support_resistance_available', False),
                # 🆕 Feb 20, 2026: Bounce/rejection validation flags + dominant structure
                'support_validated': sr_analysis.get('support_validated', False),
                'resistance_validated': sr_analysis.get('resistance_validated', False),
                'bounce_threshold_pct': sr_analysis.get('bounce_threshold_pct', 2.0),
                'dominant_structure': dominant_structure,
                # 🆕 PHASE 1 (Dec 26, 2025): Diagonal trendline analysis
                'diagonal_pressure': diagonal_analysis.get('diagonal_pressure', 0),
                'descending_resistance': diagonal_analysis.get('descending_resistance'),
                'ascending_support': diagonal_analysis.get('ascending_support'),
                'diagonal_breakout': diagonal_analysis.get('breakout_detected', False),
                'diagonal_breakout_type': diagonal_analysis.get('breakout_type'),
                'trendlines_available': diagonal_analysis.get('trendlines_available', False),
                # 🆕 Dec 29, 2025: Confluence Exit Scorer Data
                'rsi_divergence': rsi_divergence,
                'volume_exhaustion': volume_exhaustion,
                'pattern_detection': pattern_detection,
                'diagonal_analysis': diagonal_analysis,
                # Quick access fields for confluence scoring
                'has_bearish_divergence': rsi_divergence.get('has_bearish_divergence', False),
                'divergence_strength': rsi_divergence.get('divergence_strength', 'none'),
                'volume_exhaustion_score': volume_exhaustion.get('exhaustion_score', 0),
                'is_volume_exhausted': volume_exhaustion.get('is_exhausted', False),
                'continuation_pattern_type': pattern_detection.get('pattern_type', 'none'),
                'continuation_pattern_forming': pattern_detection.get('is_forming', False),
                'continuation_pattern_bullish': pattern_detection.get('is_bullish', False),
                'measured_move_target': pattern_detection.get('measured_move_target', 0),
                # 🆕 Jan 1, 2026: Pass candle_data for Structure Gate (Wyckoff-lite pump-dump detection)
                'candle_data': candle_data if candle_data else [],
                # 🆕 Jan 1, 2026: Pass RSI for entry gate overbought check
                # 🔥 Jan 3, 2026 FIX: Don't default RSI to 50 - let it be None if unavailable
                # Previously defaulted to 50 which the RSI gate detected as "no data" and blocked
                'rsi': indicators.get('rsi'),  # Returns None if not set (no default!)
                'rsi_overbought': indicators.get('rsi_overbought', False),
                'rsi_oversold': indicators.get('rsi_oversold', False),
            }
            
            logger.info(f"✅ Chart analysis complete: {trend_direction} trend, {lifecycle_stage} stage, score={trend_score}")
            logger.info(f"   S/R: Support={sr_analysis.get('support_proximity', 'unknown')}, Resistance={sr_analysis.get('resistance_proximity', 'unknown')}")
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
    
    def detect_dominant_structure(self, candle_data: List[Dict], current_price: float) -> Dict[str, Any]:
        """
        FIX 3 (Feb 20, 2026): Multi-timeframe dominant structure scan.
        Scans full candle history to find THE most important structure level,
        not just local swing points. Prevents misclassification like GROKIUS
        where a minor swing was treated as primary support.
        
        Returns the single most dominant structure level (support or resistance)
        and its characteristics.
        """
        try:
            if not candle_data or len(candle_data) < 15:
                return {'dominant_structure_available': False}
            
            prices = [c.get('close', 0) for c in candle_data if c.get('close', 0) > 0]
            volumes = [c.get('volume', 0) for c in candle_data]
            if len(prices) < 15:
                return {'dominant_structure_available': False}

            # T004 (Mar 2026): Use actual candle lows/highs for swing point detection.
            # Buyers defend candle lows; sellers reject at candle highs. Using closes alone
            # means the algorithm misses wick-based structural levels entirely.
            _ds_lows  = [float(c.get('low',  c.get('close', 0)) or 0) for c in candle_data if c.get('close', 0) > 0]
            _ds_highs = [float(c.get('high', c.get('close', 0)) or 0) for c in candle_data if c.get('close', 0) > 0]
            if len(_ds_lows) != len(prices):
                _ds_lows  = prices
                _ds_highs = prices

            avg_price = np.mean(prices)
            atr_values = [abs(prices[i] - prices[i-1]) for i in range(1, len(prices))]
            atr = np.mean(atr_values[-10:] if len(atr_values) >= 10 else atr_values) if atr_values else 0
            cluster_threshold = max(atr * 1.5, avg_price * 0.02) if avg_price > 0 else 0
            
            swing_points = []
            for i in range(2, len(prices) - 2):
                # Swing low: use candle lows for comparison; record candle low as the support price
                if _ds_lows[i] <= _ds_lows[i-1] and _ds_lows[i] <= _ds_lows[i-2] and _ds_lows[i] <= _ds_lows[i+1] and _ds_lows[i] <= _ds_lows[i+2]:
                    lookahead = min(i + 8, len(prices))
                    bounce = ((max(prices[i+1:lookahead]) - _ds_lows[i]) / _ds_lows[i] * 100) if _ds_lows[i] > 0 and lookahead > i+1 else 0
                    vol_at_point = volumes[i] if i < len(volumes) else 0
                    swing_points.append({'price': _ds_lows[i], 'type': 'low', 'index': i, 'bounce': bounce, 'volume': vol_at_point})

                # Swing high: use candle highs for comparison; record candle high as the resistance price
                if _ds_highs[i] >= _ds_highs[i-1] and _ds_highs[i] >= _ds_highs[i-2] and _ds_highs[i] >= _ds_highs[i+1] and _ds_highs[i] >= _ds_highs[i+2]:
                    lookahead = min(i + 8, len(prices))
                    rejection = ((_ds_highs[i] - min(prices[i+1:lookahead])) / _ds_highs[i] * 100) if _ds_highs[i] > 0 and lookahead > i+1 else 0
                    vol_at_point = volumes[i] if i < len(volumes) else 0
                    swing_points.append({'price': _ds_highs[i], 'type': 'high', 'index': i, 'bounce': rejection, 'volume': vol_at_point})
            
            if not swing_points:
                return {'dominant_structure_available': False}
            
            clusters = []
            used = set()
            for i, sp in enumerate(swing_points):
                if i in used:
                    continue
                cluster = [sp]
                used.add(i)
                for j, sp2 in enumerate(swing_points):
                    if j in used:
                        continue
                    if abs(sp['price'] - sp2['price']) <= cluster_threshold:
                        cluster.append(sp2)
                        used.add(j)
                
                cluster_price = np.mean([c['price'] for c in cluster])
                touch_count = len(cluster)
                avg_reaction = np.mean([c['bounce'] for c in cluster])
                avg_vol = np.mean([c['volume'] for c in cluster]) if any(c['volume'] > 0 for c in cluster) else 0
                avg_volume_all = np.mean([v for v in volumes if v > 0]) if any(v > 0 for v in volumes) else 1
                vol_ratio = avg_vol / avg_volume_all if avg_volume_all > 0 else 1.0
                
                # T004 (Mar 2026): Dominant support score reform
                # Old formula: (touch*25) + (reaction*2) + (vol*15) — single-touch bounce beat multi-touch structural
                # Example: 1-touch 20% bounce 3xvol = 110; 3-touch 5% bounce 1xvol = 100 (wrong winner)
                # New formula raises touch_count multiplier, adds time_spacing, reduces single-bounce sensitivity
                # Example: 1-touch 20% bounce 3xvol = 90; 3-touch 5% bounce 1xvol spread=15 = 182.5 (correct winner)
                dominance_score = (
                    (touch_count * 40)              # Primary: market memory raised (was 25)
                    + (avg_reaction * 1.5)          # Bounce magnitude reduced (was 2.0)
                    + (min(vol_ratio, 2.0) * 10)    # Volume capped/reduced (was min(3.0)*15)
                    + (time_spacing_score * 15)     # Time persistence: new component
                )
                
                is_support = cluster_price < current_price
                is_resistance = cluster_price > current_price

                # =====================================================================
                # T001 (Mar 2026): SUPPORT STRENGTH SCORING
                # Replaces simplistic touch_count with a composite memory score:
                #   touch_count        — base market memory
                #   rejection_size     — larger bounces = stronger absorption
                #   volume_spike       — did buyers show up on touch? (+1 if vol >= 1.5x avg)
                #   time_spacing       — levels tested over longer windows are more significant
                #   failed_break_bonus — price broke below then immediately reclaimed = absorption
                # ATR-adaptive threshold prevents high-volatility tokens from over-triggering
                # =====================================================================
                volume_spike_bonus = 1.0 if vol_ratio >= 1.5 else 0.0

                # Time spacing: how spread out are the touches? (in candle indices)
                indices = [c['index'] for c in cluster]
                if len(indices) >= 2:
                    time_spread = (max(indices) - min(indices))
                    time_spacing_bonus = 0.5 if time_spread >= 10 else 0.0
                    # Continuous score for dominance_score (capped at 3.0 — 30 candle spread = max)
                    time_spacing_score = min(time_spread / 10.0, 3.0)
                else:
                    time_spacing_bonus = 0.0
                    time_spacing_score = 0.0

                # Failed break attempts: count instances where price briefly broke below
                # cluster level but immediately closed back above (absorption behavior)
                failed_break_bonus = 0.0
                break_margin = cluster_price * 0.015  # 1.5% tolerance for a "false break"
                for idx in indices:
                    lookahead_end = min(idx + 5, len(prices))
                    look_slice = prices[idx:lookahead_end]
                    if len(look_slice) >= 2:
                        min_price = min(look_slice)
                        if min_price < cluster_price - break_margin:
                            # Price dipped below — did it recover quickly?
                            recovery_end = min(idx + 4, len(prices))
                            if recovery_end > idx + 1 and prices[min(idx + 2, len(prices) - 1)] > cluster_price:
                                failed_break_bonus += 0.5

                support_strength = (
                    touch_count
                    + (avg_reaction * 0.15)      # weighted reaction size contribution
                    + volume_spike_bonus
                    + time_spacing_bonus
                    + min(failed_break_bonus, 1.0)
                )

                # ATR-adaptive minimum strength threshold
                recent_atr_pcts = [abs(prices[i] - prices[i-1]) / prices[i-1]
                                   for i in range(1, min(len(prices), 11))
                                   if prices[i-1] > 0]
                recent_atr_pct = (sum(recent_atr_pcts) / len(recent_atr_pcts)) if recent_atr_pcts else 0.03
                rolling_atr_baseline = 0.03  # 3% baseline for memecoins
                volatility_factor = max(0.7, min(1.8, recent_atr_pct / rolling_atr_baseline))
                base_strength_threshold = 2.0
                required_strength = base_strength_threshold * volatility_factor

                clusters.append({
                    'price': round(cluster_price, 10),
                    'touch_count': touch_count,
                    'avg_reaction_pct': round(avg_reaction, 2),
                    'volume_ratio': round(vol_ratio, 2),
                    'dominance_score': round(dominance_score, 1),
                    'support_strength': round(support_strength, 2),
                    'required_strength': round(required_strength, 2),
                    'is_strong_enough': support_strength >= required_strength,
                    'is_support': is_support,
                    'is_resistance': is_resistance,
                    'type': 'support' if is_support else 'resistance'
                })
            
            clusters.sort(key=lambda x: x['dominance_score'], reverse=True)
            
            dominant = clusters[0] if clusters else None
            dominant_support = next((c for c in clusters if c['is_support']), None)
            dominant_resistance = next((c for c in clusters if c['is_resistance']), None)
            
            result = {
                'dominant_structure_available': True,
                'dominant_level': dominant,
                'dominant_support': dominant_support,
                'dominant_resistance': dominant_resistance,
                'all_clusters': clusters[:6],
                'cluster_threshold_pct': round((cluster_threshold / avg_price * 100) if avg_price > 0 else 0, 2)
            }
            
            if dominant:
                logger.info(f"🏗️ Dominant Structure: ${dominant['price']:.8f} ({dominant['type']}) "
                           f"score={dominant['dominance_score']:.0f} touches={dominant['touch_count']} "
                           f"reaction={dominant['avg_reaction_pct']:.1f}%")
            
            return result
            
        except Exception as e:
            logger.error(f"Error in dominant structure detection: {e}")
            return {'dominant_structure_available': False, 'error': str(e)}

    def should_block_signal(self, analysis: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Determine if a signal should be blocked based on chart analysis
        
        Args:
            analysis: Chart analysis results
            
        Returns:
            Tuple of (should_block, reason)
            
        🔥 Nov 27, 2025 - NYAN Cat Fix:
        REMOVED "overextended" blocking - memecoins are volatile by nature!
        NYAN looked "overextended" at $352K but went to $1M (3x).
        User's insight: "The overextended filter blocks more winners than losers"
        
        Only block truly dead tokens (death spiral, crashed 80%+, death stage).
        """
        if not analysis.get('analysis_available', False):
            return False, "No chart data available"
        
        trend_direction = analysis.get('trend_direction', 'neutral')
        trend_score = analysis.get('trend_score', 0)
        lifecycle_stage = analysis.get('lifecycle_stage', 'unknown')
        peak_distance = analysis.get('peak_distance_pct', 0)
        h1_change = analysis.get('h1_change', 0)
        
        # 🔥 REMOVED: Overextended/blow-off top detection (Nov 27, 2025)
        # This was blocking winners like NYAN that looked "pumpy" but kept running
        # Memecoins are SUPPOSED to be volatile - vertical moves are normal, not warning signs
        
        # Hard blocks for death spiral ONLY
        if trend_direction == 'death_spiral':
            return True, f"Death spiral detected (trend_score={trend_score})"
        
        # Block extreme crashes (80%+ from peak = truly dead)
        if peak_distance > 80:
            return True, f"Token crashed {peak_distance:.1f}% from peak"
        
        # Block massive recent drops (40%+ in 1hr = active dump)
        if h1_change < -40:
            return True, f"Massive 1h drop: {h1_change:.1f}%"
        
        # Block if trend score is extremely negative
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