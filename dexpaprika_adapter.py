"""
DexPaprika API Adapter
🆕 Jan 2, 2026 - FREE OHLCV Data Source

DexPaprika provides 100% FREE OHLCV candle data with:
- No API key required
- No registration needed
- Fair-use policy (no hard rate limits)
- Support for 1m, 5m, 15m, 30m, 1h, 6h, 12h, 24h intervals
- Up to 366 candles per request

This replaces Birdeye as the PRIMARY source for OHLCV data to save costs.
"""

import asyncio
import aiohttp
import logging
import time
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DexPaprikaAdapter:
    """
    DexPaprika API adapter for free OHLCV candle data.
    No API key required - completely free to use.
    """
    
    def __init__(self):
        """Initialize the DexPaprika adapter"""
        self.session = None
        self.base_url = "https://api.dexpaprika.com"
        self.cache = {}
        self.cache_duration = 120
        self.pool_cache = {}
        self.pool_cache_duration = 600
        self.last_request_time = 0
        self.min_request_interval = 0.5
        
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=20),
                headers={
                    'User-Agent': 'Mozilla/5.0 (compatible; SolanaBot/2.0)',
                    'Accept': 'application/json'
                }
            )
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    def _get_from_cache(self, key: str, duration: int = None) -> Optional[Any]:
        """Get data from cache if not expired"""
        if key in self.cache:
            data, timestamp = self.cache[key]
            cache_dur = duration or self.cache_duration
            if time.time() - timestamp < cache_dur:
                return data
        return None
    
    def _add_to_cache(self, key: str, data: Any) -> None:
        """Add data to cache"""
        self.cache[key] = (data, time.time())
    
    async def _respect_rate_limit(self) -> None:
        """Ensure we don't make requests too frequently (fair use)"""
        now = time.time()
        elapsed = now - self.last_request_time
        if elapsed < self.min_request_interval:
            await asyncio.sleep(self.min_request_interval - elapsed)
        self.last_request_time = time.time()
    
    async def get_pool_for_token(self, token_address: str) -> Optional[str]:
        """
        Get the best liquidity pool address for a token.
        DexPaprika requires a POOL address, not a token address.
        
        Args:
            token_address: Solana token contract address
            
        Returns:
            Pool address string or None
        """
        cache_key = f"pool_{token_address}"
        cached_pool = self._get_from_cache(cache_key, self.pool_cache_duration)
        if cached_pool:
            logger.debug(f"Using cached pool for {token_address[:8]}...")
            return cached_pool
        
        await self.ensure_session()
        await self._respect_rate_limit()
        
        try:
            url = f"{self.base_url}/networks/solana/tokens/{token_address}/pools"
            params = {
                "limit": 5,
                "orderBy": "volume_usd"
            }
            
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    pools = data if isinstance(data, list) else data.get('pools', [])
                    
                    if pools and len(pools) > 0:
                        best_pool = pools[0]
                        pool_address = best_pool.get('id') or best_pool.get('address')
                        
                        if pool_address:
                            self._add_to_cache(cache_key, pool_address)
                            logger.info(f"📊 DexPaprika: Found pool {pool_address[:12]}... for token {token_address[:8]}...")
                            return pool_address
                    
                    logger.warning(f"📊 DexPaprika: No pools found for token {token_address[:8]}...")
                    return None
                else:
                    resp_text = await response.text()
                    logger.warning(f"📊 DexPaprika pool lookup failed ({response.status}): {resp_text[:100]}")
                    return None
                    
        except Exception as e:
            logger.error(f"📊 DexPaprika pool lookup error: {e}")
            return None
    
    async def get_ohlcv(self, token_address: str, interval: str = "1m", 
                        limit: int = 120) -> Optional[List[Dict[str, Any]]]:
        """
        Get OHLCV candle data for a Solana token (FREE).
        
        Args:
            token_address: Solana token contract address
            interval: Candle interval (1m, 5m, 10m, 15m, 30m, 1h, 6h, 12h, 24h)
            limit: Number of candles to fetch (max 366)
            
        Returns:
            List of OHLCV candles in standardized format or None
        """
        cache_key = f"ohlcv_{token_address}_{interval}_{limit}"
        cached_data = self._get_from_cache(cache_key)
        if cached_data:
            logger.info(f"📊 DexPaprika: Using cached OHLCV for {token_address[:8]}... ({len(cached_data)} candles)")
            return cached_data
        
        pool_address = await self.get_pool_for_token(token_address)
        if not pool_address:
            logger.warning(f"📊 DexPaprika: Cannot get OHLCV - no pool found for {token_address[:8]}...")
            return None
        
        await self.ensure_session()
        await self._respect_rate_limit()
        
        try:
            if interval == "1m":
                minutes_back = limit
            elif interval == "5m":
                minutes_back = limit * 5
            elif interval == "15m":
                minutes_back = limit * 15
            elif interval == "1h":
                minutes_back = limit * 60
            else:
                minutes_back = limit * 60
            
            start_time = datetime.utcnow() - timedelta(minutes=minutes_back)
            end_time = datetime.utcnow()
            
            url = f"{self.base_url}/networks/solana/pools/{pool_address}/ohlcv"
            params = {
                "start": int(start_time.timestamp()),
                "end": int(end_time.timestamp()),
                "interval": interval,
                "limit": min(limit, 366)
            }
            
            logger.info(f"📊 DexPaprika: Fetching {interval} OHLCV for {token_address[:8]}... (pool: {pool_address[:12]}...)")
            
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    raw_candles = data if isinstance(data, list) else []
                    
                    if not raw_candles:
                        logger.warning(f"📊 DexPaprika: Empty OHLCV response for {token_address[:8]}...")
                        return None
                    
                    candles = []
                    for item in raw_candles:
                        try:
                            timestamp = item.get('time_open') or item.get('timestamp')
                            if isinstance(timestamp, str):
                                ts_str = timestamp
                            else:
                                ts_str = datetime.fromtimestamp(timestamp).isoformat() if timestamp else datetime.utcnow().isoformat()
                            
                            candle = {
                                'timestamp': ts_str,
                                'open': float(item.get('open', 0)),
                                'high': float(item.get('high', 0)),
                                'low': float(item.get('low', 0)),
                                'close': float(item.get('close', 0)),
                                'volume': float(item.get('volume', 0))
                            }
                            
                            if candle['close'] > 0:
                                candles.append(candle)
                        except (ValueError, TypeError) as e:
                            logger.debug(f"Skipping invalid candle: {e}")
                            continue
                    
                    if not candles:
                        logger.warning(f"📊 DexPaprika: No valid candles after parsing for {token_address[:8]}...")
                        return None
                    
                    candles = sorted(candles, key=lambda x: x['timestamp'])
                    
                    self._add_to_cache(cache_key, candles)
                    logger.info(f"📊 DexPaprika SUCCESS: Got {len(candles)} {interval} candles for {token_address[:8]}...")
                    return candles
                    
                elif response.status == 404:
                    logger.warning(f"📊 DexPaprika: Pool/Token not found (404) for {token_address[:8]}...")
                    return None
                else:
                    resp_text = await response.text()
                    logger.warning(f"📊 DexPaprika OHLCV failed ({response.status}): {resp_text[:150]}")
                    return None
                    
        except asyncio.TimeoutError:
            logger.error(f"📊 DexPaprika: Timeout getting OHLCV for {token_address[:8]}...")
            return None
        except Exception as e:
            logger.error(f"📊 DexPaprika OHLCV error: {e}")
            return None
    
    async def get_token_price(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get current token price and metadata (FREE).
        
        Args:
            token_address: Solana token contract address
            
        Returns:
            Token data dict with price info or None
        """
        cache_key = f"price_{token_address}"
        cached_data = self._get_from_cache(cache_key, 30)
        if cached_data:
            return cached_data
        
        await self.ensure_session()
        
        try:
            url = f"{self.base_url}/networks/solana/tokens/{token_address}"
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    summary = data.get('summary', {})
                    result = {
                        'address': token_address,
                        'name': data.get('name', 'Unknown'),
                        'symbol': data.get('symbol', 'UNK'),
                        'price_usd': float(summary.get('price_usd', 0)),
                        'price': float(summary.get('price', 0)),
                        'liquidity_usd': float(summary.get('liquidity_usd', 0)),
                        'volume_24h': float(summary.get('24h', {}).get('volume_usd', 0)),
                        'market_cap': float(summary.get('liquidity_usd', 0)) * 2
                    }
                    
                    self._add_to_cache(cache_key, result)
                    return result
                else:
                    return None
                    
        except Exception as e:
            logger.error(f"📊 DexPaprika price error: {e}")
            return None


dexpaprika = DexPaprikaAdapter()


async def get_free_ohlcv(token_address: str, interval: str = "1m", 
                         limit: int = 120) -> Optional[List[Dict[str, Any]]]:
    """
    Convenience function to get FREE OHLCV data.
    
    Args:
        token_address: Solana token address
        interval: Candle interval (1m, 5m, 15m, etc.)
        limit: Number of candles
        
    Returns:
        List of OHLCV candles or None
    """
    return await dexpaprika.get_ohlcv(token_address, interval, limit)


if __name__ == "__main__":
    import sys
    
    async def test():
        test_token = sys.argv[1] if len(sys.argv) > 1 else "So11111111111111111111111111111111111111112"
        
        print(f"\n🧪 Testing DexPaprika with token: {test_token}")
        print("=" * 60)
        
        candles = await dexpaprika.get_ohlcv(test_token, "1m", 60)
        
        if candles:
            print(f"\n✅ SUCCESS: Got {len(candles)} candles")
            print(f"\nFirst candle: {candles[0]}")
            print(f"Last candle: {candles[-1]}")
            
            closes = [c['close'] for c in candles]
            print(f"\nPrice range: ${min(closes):.6f} - ${max(closes):.6f}")
        else:
            print("\n❌ FAILED: No candles returned")
        
        await dexpaprika.close()
    
    asyncio.run(test())
