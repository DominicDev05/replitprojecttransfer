"""
Optimized DexScreener Discovery Module

This module provides efficient token discovery through the DexScreener API,
focusing on simplicity, reliability, and performance.

Key features:
1. Direct DexScreener API integration
2. Built-in circuit breaker
3. Response caching
4. Exponential backoff for rate limits
5. Error handling and logging
"""

import os
import time
import json
import logging
import asyncio
import aiohttp
from typing import List, Dict, Any, Optional, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/optimized_dex_discovery.log", mode="a"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("optimized_dex_discovery")

class OptimizedDexDiscovery:
    """
    Optimized DexScreener token discovery component that efficiently finds
    new tokens using keyword search.
    """
    
    def __init__(self):
        """Initialize the optimized DexScreener discovery component"""
        self.session = None
        self.cache = {}
        self.cache_file = "token_cache/dexscreener_cache.json"
        self.last_cache_save = 0
        self.cache_save_interval = 300  # 5 minutes
        
        # Circuit breaker settings
        self.circuit_open = False
        self.circuit_open_time = 0
        self.circuit_reset_timeout = 300  # 5 minutes
        self.failure_count = 0
        self.failure_threshold = 5
        
        # Rate limiting
        self.rate_limited_until = 0
        self.rate_limit_delay = 60  # 1 minute
        
        # Load cache if exists
        self._load_cache()
        
        logger.info("Initialized OptimizedDexDiscovery")
    
    def _load_cache(self) -> None:
        """Load cache from file"""
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, "r") as f:
                    self.cache = json.load(f)
                logger.info(f"Loaded cache with {len(self.cache)} entries")
        except Exception as e:
            logger.error(f"Error loading cache: {str(e)}")
    
    def _save_cache(self) -> None:
        """Save cache to file"""
        try:
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(self.cache_file), exist_ok=True)
            
            with open(self.cache_file, "w") as f:
                json.dump(self.cache, f)
            self.last_cache_save = time.time()
            logger.info(f"Saved cache with {len(self.cache)} entries")
        except Exception as e:
            logger.error(f"Error saving cache: {str(e)}")
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """
        Get a value from cache.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        if key in self.cache:
            entry = self.cache[key]
            # Check if entry is expired (30 minutes)
            if time.time() - entry["timestamp"] < 1800:
                logger.debug(f"Cache hit for {key}")
                return entry["data"]
        return None
    
    def _add_to_cache(self, key: str, value: Any) -> None:
        """
        Add a value to cache.
        
        Args:
            key: Cache key
            value: Value to cache
        """
        self.cache[key] = {
            "data": value,
            "timestamp": time.time()
        }
        
        # Save cache periodically
        if time.time() - self.last_cache_save > self.cache_save_interval:
            self._save_cache()
    
    def _open_circuit_breaker(self) -> None:
        """Open the circuit breaker"""
        self.circuit_open = True
        self.circuit_open_time = time.time()
        logger.warning("Circuit breaker opened due to repeated failures")
    
    def _check_circuit_breaker(self) -> bool:
        """
        Check if circuit breaker is open.
        
        Returns:
            True if circuit is closed (requests allowed), False if open
        """
        # Check if circuit is open
        if self.circuit_open:
            # Check if reset timeout has passed
            if time.time() - self.circuit_open_time > self.circuit_reset_timeout:
                logger.info("Circuit breaker reset after timeout")
                self.circuit_open = False
                self.failure_count = 0
                return True
            else:
                logger.debug("Circuit breaker is open, skipping request")
                return False
        return True
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if not self.session or self.session.closed:
            self.session = aiohttp.ClientSession()
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def search_tokens(self, keyword: str) -> List[Dict[str, Any]]:
        """
        Search for tokens using keyword.
        
        Args:
            keyword: Search keyword
            
        Returns:
            List of token dictionaries
        """
        # Check circuit breaker
        if not self._check_circuit_breaker():
            return []
        
        # Check rate limiting
        if time.time() < self.rate_limited_until:
            logger.warning(f"Rate limited, waiting until {time.time() - self.rate_limited_until:.1f} seconds")
            return []
        
        # Check cache
        cache_key = f"search:{keyword}"
        cached_result = self._get_from_cache(cache_key)
        if cached_result:
            return cached_result
        
        # Ensure we have a session
        await self.ensure_session()
        
        tokens = []
        url = f"https://api.dexscreener.com/latest/dex/search?q={keyword}&chain=solana"
        
        try:
            async with self.session.get(url, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    pairs = data.get("pairs", [])
                    
                    logger.info(f"Found {len(pairs)} pairs for keyword '{keyword}'")
                    
                    for pair in pairs:
                        # Skip if missing base token info
                        if not pair.get("baseToken") or not pair["baseToken"].get("address"):
                            continue
                            
                        # Extract basic token info
                        token_data = {
                            "address": pair["baseToken"]["address"],
                            "name": pair["baseToken"].get("name", "Unknown"),
                            "symbol": pair["baseToken"].get("symbol", "???"),
                            "market_cap": pair.get("fdv", 0) or pair.get("marketCap", 0),
                            "price": float(pair.get("priceUsd", 0) or 0),
                            "volume_5m": float(pair.get("volume", {}).get("m5", 0) or 0),
                            "created_at": pair.get("pairCreatedAt", 0) / 1000,
                            "discovered_at": time.time(),
                            "liquidity_usd": pair.get("liquidity", {}).get("usd", 0),
                            "dex": pair.get("dexId", "Unknown"),
                            "pair_address": pair.get("pairAddress", ""),
                            "discovery_keyword": keyword
                        }
                        
                        # Apply filtering criteria
                        if self._apply_filters(token_data):
                            tokens.append(token_data)
                    
                    # Reset failure count on success
                    self.failure_count = 0
                    
                elif response.status == 429:  # Rate limit
                    logger.warning("Rate limited by DexScreener API")
                    self.rate_limited_until = time.time() + self.rate_limit_delay
                    self.rate_limit_delay *= 2  # Exponential backoff
                    
                else:
                    logger.error(f"API error: {response.status}")
                    self.failure_count += 1
                    
                    if self.failure_count >= self.failure_threshold:
                        self._open_circuit_breaker()
        
        except Exception as e:
            logger.error(f"Error in DexScreener search: {str(e)}")
            self.failure_count += 1
            
            if self.failure_count >= self.failure_threshold:
                self._open_circuit_breaker()
        
        # Add to cache if we got results
        if tokens:
            self._add_to_cache(cache_key, tokens)
        
        return tokens
    
    def _apply_filters(self, token: Dict[str, Any]) -> bool:
        """
        Apply filtering criteria to token.
        
        Args:
            token: Token dictionary
            
        Returns:
            True if token passes filters, False otherwise
        """
        # Market cap filter: $50K - $10M
        market_cap = token.get("market_cap", 0)
        if not (50000 <= market_cap <= 10000000):
            return False
        
        # 5-minute volume filter: > $2,000
        volume_5m = token.get("volume_5m", 0)
        if volume_5m < 2000:
            return False
        
        # Age filter: < 72 hours (3 days)
        created_at = token.get("created_at", 0)
        if created_at == 0:  # Skip tokens with no creation timestamp
            return False
            
        age_hours = (time.time() - created_at) / 3600
        if age_hours >= 72:
            return False
        
        return True
    
    async def discover_tokens(self, keywords: List[str]) -> List[Dict[str, Any]]:
        """
        Discover tokens using multiple keywords.
        
        Args:
            keywords: List of search keywords
            
        Returns:
            List of token dictionaries
        """
        all_tokens = []
        
        for keyword in keywords:
            tokens = await self.search_tokens(keyword)
            all_tokens.extend(tokens)
        
        # Remove duplicates based on token address
        unique_tokens = {}
        for token in all_tokens:
            address = token.get("address")
            if address and address not in unique_tokens:
                unique_tokens[address] = token
        
        return list(unique_tokens.values())

async def test_discovery():
    """Test the optimized DexScreener discovery system"""
    discovery = OptimizedDexDiscovery()
    tokens = await discovery.search_tokens("NO")
    
    logger.info(f"Found {len(tokens)} tokens for keyword 'NO'")
    
    for token in tokens:
        logger.info(f"Token: {token.get('name')} ({token.get('symbol')})")
        logger.info(f"  Address: {token.get('address')}")
        logger.info(f"  Market Cap: ${token.get('market_cap', 0):,}")
        logger.info(f"  5min Volume: ${token.get('volume_5m', 0):,.2f}")
        logger.info(f"  Age: {(time.time() - token.get('created_at', 0)) / 3600:.2f} hours")
        logger.info(f"  Liquidity: ${token.get('liquidity_usd', 0):,.2f}")
        logger.info(f"  DEX: {token.get('dex')}")
    
    await discovery.close()

if __name__ == "__main__":
    asyncio.run(test_discovery())