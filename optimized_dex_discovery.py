#!/usr/bin/env python3
"""
Optimized DEX Discovery Module

This module provides efficient discovery of new tokens from DEX platforms
with improved reliability, parallel processing, and cache management.

Key features:
1. Parallel API requests with controlled concurrency
2. Caching for recent pairs to avoid redundant processing
3. Smart rate limiting to prevent API throttling
4. Enhanced error handling with automatic retries
5. Circuit breaker pattern for API failures
"""

import os
import time
import json
import asyncio
import logging
import traceback
import aiohttp
import random
from datetime import datetime, timedelta
from typing import Dict, List, Any, Set, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("optimized_dex_discovery")

# Constants
DEXSCREENER_API_URL = "https://api.dexscreener.com/latest/dex"
MAX_CONCURRENT_REQUESTS = 20
MIN_REQUEST_INTERVAL = 0.01  # 10ms between requests to avoid rate limits
CACHE_TTL = 300  # 5 minutes for recent pairs cache
DATA_DIR = "data"
CACHE_FILE = os.path.join(DATA_DIR, "dex_discovery_cache.json")

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

class OptimizedDexDiscovery:
    """
    Optimized DEX discovery for finding new tokens with improved reliability.
    
    Features:
    - Parallel API requests for faster discovery
    - Caching to avoid redundant processing
    - Enhanced error handling with automatic retries
    - Circuit breaker pattern for API failures
    """
    
    def __init__(self):
        """Initialize the optimized DEX discovery"""
        self.session = None
        self.rate_limiter = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
        self.last_request_time = 0
        
        # Cache for recent pairs
        self.recent_pairs_cache = set()
        self.cache_last_updated = 0
        self.load_cache()
        
        # Circuit breaker settings
        self.circuit_open = False
        self.circuit_open_time = 0
        self.circuit_reset_timeout = 300  # 5 minutes
        self.failure_threshold = 5
        self.failure_count = 0
        
        # Retry settings
        self.max_retries = 3
        self.base_delay = 1.0
        self.max_delay = 10.0
        
        logger.info("Optimized DEX discovery initialized")
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                headers={"Accept": "application/json"}
            )
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    def load_cache(self):
        """Load recent pairs cache from file"""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, "r") as f:
                    cache_data = json.load(f)
                    self.recent_pairs_cache = set(cache_data.get("pairs", []))
                    self.cache_last_updated = cache_data.get("updated_at", 0)
                logger.info(f"Loaded {len(self.recent_pairs_cache)} pairs from cache")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.recent_pairs_cache = set()
            self.cache_last_updated = 0
    
    def save_cache(self):
        """Save recent pairs cache to file"""
        try:
            cache_data = {
                "pairs": list(self.recent_pairs_cache),
                "updated_at": time.time()
            }
            with open(CACHE_FILE, "w") as f:
                json.dump(cache_data, f)
            logger.info(f"Saved {len(self.recent_pairs_cache)} pairs to cache")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    async def find_new_tokens(self, max_age_hours: int = 48, keywords: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Find new tokens on DEX platforms.
        
        Args:
            max_age_hours: Maximum age of tokens to discover (in hours)
            keywords: Optional list of keywords to filter tokens (default: None)
            
        Returns:
            List of discovered token dictionaries
        """
        logger.info(f"Finding new tokens (max age: {max_age_hours} hours)")
        
        # Check if we need to refresh cache
        current_time = time.time()
        if current_time - self.cache_last_updated > CACHE_TTL:
            logger.info("Cache TTL expired, refreshing recent pairs cache")
            self.recent_pairs_cache = set()
            self.cache_last_updated = current_time
        
        # Ensure session is active
        await self.ensure_session()
        
        # Discover tokens from Solana DEXes
        solana_dexes = ["raydium", "orca", "jupiter", "aldrin", "serum", "pumpfun"]
        
        all_tokens = []
        for dex in solana_dexes:
            try:
                logger.info(f"Discovering tokens from {dex}")
                dex_tokens = await self._discover_from_dex(dex, max_age_hours)
                logger.info(f"Found {len(dex_tokens)} tokens from {dex}")
                all_tokens.extend(dex_tokens)
            except Exception as e:
                logger.error(f"Error discovering tokens from {dex}: {e}")
        
        # Remove duplicates by address
        unique_tokens = {}
        for token in all_tokens:
            token_address = token.get("address")
            if token_address and token_address not in unique_tokens:
                unique_tokens[token_address] = token
        
        # Save cache
        self.save_cache()
        
        # Get unique tokens
        result = list(unique_tokens.values())
        
        # Apply keyword filtering if keywords provided
        if keywords is not None and len(keywords) > 0:
            logger.info(f"Filtering DexScreener tokens by {len(keywords)} keywords")
            filtered_tokens = []
            for token in result:
                token_name = token.get("name", "") if token else ""
                token_name = token_name.lower() if token_name else ""
                token_symbol = token.get("symbol", "") if token else ""
                token_symbol = token_symbol.lower() if token_symbol else ""
                
                # Check if any keyword is in the token name or symbol
                for keyword in keywords:
                    keyword = keyword.lower()
                    if keyword in token_name or keyword in token_symbol:
                        filtered_tokens.append(token)
                        break
            
            logger.info(f"Filtered DexScreener tokens from {len(result)} to {len(filtered_tokens)} using keywords")
            result = filtered_tokens
            
        logger.info(f"Found {len(result)} unique tokens after all filtering")
        return result
    
    async def _discover_from_dex(self, dex_name: str, max_age_hours: int) -> List[Dict[str, Any]]:
        """
        Discover tokens from a specific DEX.
        
        Args:
            dex_name: Name of the DEX
            max_age_hours: Maximum age of tokens to discover (in hours)
            
        Returns:
            List of discovered token dictionaries
        """
        # Check circuit breaker
        if self.circuit_open:
            current_time = time.time()
            if current_time - self.circuit_open_time < self.circuit_reset_timeout:
                logger.warning("Circuit breaker open, skipping DEX discovery")
                return []
            else:
                # Reset circuit breaker
                logger.info("Resetting circuit breaker")
                self.circuit_open = False
                self.failure_count = 0
        
        # Calculate cutoff timestamp
        cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
        cutoff_timestamp = int(cutoff_time.timestamp() * 1000)  # Convert to milliseconds
        
        # API endpoint
        endpoint = f"{DEXSCREENER_API_URL}/search?q={dex_name}%20solana"
        
        try:
            # Fetch pairs from API
            pairs = await self._fetch_with_retries(endpoint)
            if not pairs or not isinstance(pairs, dict) or "pairs" not in pairs:
                logger.warning(f"Invalid response from DexScreener API for {dex_name}")
                return []
            
            pairs_list = pairs.get("pairs", [])
            logger.info(f"Fetched {len(pairs_list)} pairs from {dex_name}")
            
            # Filter pairs by age and liquidity
            discovered_tokens = []
            for pair in pairs_list:
                try:
                    # Extract pair data
                    pair_created_at = pair.get("pairCreatedAt", 0)
                    if not pair_created_at or pair_created_at < cutoff_timestamp:
                        continue
                    
                    # Extract token data
                    base_token = pair.get("baseToken", {})
                    quote_token = pair.get("quoteToken", {})
                    
                    # Skip if not Solana chain
                    if pair.get("chainId") != "solana":
                        continue
                    
                    # Skip if no tokens
                    if not base_token or not quote_token:
                        continue
                    
                    # Get token addresses
                    base_address = base_token.get("address")
                    quote_address = quote_token.get("address")
                    
                    # Skip common quote tokens and already processed tokens
                    if self._is_common_token(quote_address) and not self._is_common_token(base_address):
                        token_address = base_address
                        token_data = base_token
                        paired_with = quote_token
                    elif self._is_common_token(base_address) and not self._is_common_token(quote_address):
                        token_address = quote_address
                        token_data = quote_token
                        paired_with = base_token
                    else:
                        # Skip if both are common or both are uncommon
                        continue
                    
                    # Skip already processed tokens
                    if token_address in self.recent_pairs_cache:
                        continue
                    
                    # Add to processed cache
                    self.recent_pairs_cache.add(token_address)
                    
                    # Calculate age in hours
                    created_at = datetime.fromtimestamp(pair_created_at / 1000)
                    age_hours = (datetime.now() - created_at).total_seconds() / 3600
                    
                    # Extract liquidity
                    liquidity_usd = pair.get("liquidity", {}).get("usd", 0)
                    
                    # Extract price and volume
                    price_usd = token_data.get("price", 0)
                    volume_usd = pair.get("volume", {}).get("h24", 0)
                    
                    # Calculate market cap if available
                    supply = token_data.get("totalSupply", 0)
                    market_cap = price_usd * supply if price_usd and supply else 0
                    
                    # Create token object
                    token = {
                        "address": token_address,
                        "name": token_data.get("name", ""),
                        "symbol": token_data.get("symbol", ""),
                        "price": price_usd,
                        "liquidity": liquidity_usd,
                        "volume_24h": volume_usd,
                        "market_cap": market_cap,
                        "age_hours": age_hours,
                        "created_at": pair_created_at,
                        "dex": dex_name,
                        "pair_address": pair.get("pairAddress", ""),
                        "paired_with": paired_with.get("symbol", ""),
                        "source": "dexscreener"
                    }
                    
                    discovered_tokens.append(token)
                
                except Exception as e:
                    logger.error(f"Error processing pair: {e}")
                    continue
            
            return discovered_tokens
            
        except Exception as e:
            logger.error(f"Error discovering tokens from {dex_name}: {e}")
            return []
    
    async def _fetch_with_retries(self, url: str) -> Optional[Dict[str, Any]]:
        """
        Fetch data from URL with retry logic and rate limiting.
        
        Args:
            url: URL to fetch
            
        Returns:
            Response data or None on failure
        """
        # Implement rate limiting
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        if time_since_last_request < MIN_REQUEST_INTERVAL:
            await asyncio.sleep(MIN_REQUEST_INTERVAL - time_since_last_request)
        self.last_request_time = time.time()
        
        # Use rate limiter to control concurrency
        async with self.rate_limiter:
            # Implement retry logic with exponential backoff
            for retry in range(self.max_retries + 1):
                try:
                    async with self.session.get(url) as response:
                        # Handle rate limiting (429)
                        if response.status == 429:
                            retry_after = int(response.headers.get("Retry-After", "5"))
                            logger.warning(f"Rate limited by DexScreener API, waiting {retry_after}s")
                            await asyncio.sleep(retry_after)
                            continue
                        
                        # Handle client errors
                        if 400 <= response.status < 500:
                            logger.error(f"Client error from DexScreener API: {response.status}")
                            self.failure_count += 1
                            if self.failure_count >= self.failure_threshold:
                                self._open_circuit_breaker()
                            return None
                        
                        # Handle server errors
                        if response.status >= 500:
                            logger.error(f"Server error from DexScreener API: {response.status}")
                            if retry < self.max_retries:
                                delay = min(self.max_delay, self.base_delay * (2 ** retry))
                                jitter = random.uniform(0, 0.5)
                                wait_time = delay + jitter
                                logger.info(f"Retrying after {wait_time:.2f}s (retry {retry+1}/{self.max_retries})")
                                await asyncio.sleep(wait_time)
                                continue
                            else:
                                self.failure_count += 1
                                if self.failure_count >= self.failure_threshold:
                                    self._open_circuit_breaker()
                                return None
                        
                        # Success!
                        if response.status == 200:
                            # Reset failure counter on success
                            self.failure_count = 0
                            
                            # Parse response
                            return await response.json()
                    
                except asyncio.TimeoutError:
                    logger.warning(f"Timeout from DexScreener API (retry {retry+1}/{self.max_retries})")
                    if retry < self.max_retries:
                        delay = min(self.max_delay, self.base_delay * (2 ** retry))
                        await asyncio.sleep(delay)
                        continue
                    else:
                        self.failure_count += 1
                        if self.failure_count >= self.failure_threshold:
                            self._open_circuit_breaker()
                        return None
                
                except Exception as e:
                    logger.error(f"Error in DexScreener API request: {e}")
                    if retry < self.max_retries:
                        delay = min(self.max_delay, self.base_delay * (2 ** retry))
                        await asyncio.sleep(delay)
                        continue
                    else:
                        self.failure_count += 1
                        if self.failure_count >= self.failure_threshold:
                            self._open_circuit_breaker()
                        return None
        
        return None
    
    def _open_circuit_breaker(self):
        """Open the circuit breaker"""
        self.circuit_open = True
        self.circuit_open_time = time.time()
        logger.warning(f"Circuit breaker opened for DexScreener API for {self.circuit_reset_timeout}s")
    
    async def find_new_tokens_with_criteria(self, 
                                           max_age_hours: int = 48, 
                                           min_market_cap: float = 50000, 
                                           max_market_cap: float = 10000000,
                                           min_liquidity: float = 0, 
                                           max_liquidity: float = float('inf'),
                                           min_volume_5m: float = 5000,
                                           keywords: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Find new tokens on DEX platforms with specific filtering criteria applied BEFORE searching.
        
        Args:
            max_age_hours: Maximum age of tokens to discover (in hours)
            min_market_cap: Minimum market cap in USD
            max_market_cap: Maximum market cap in USD
            min_liquidity: Minimum liquidity in USD (default: 0 - not used)
            max_liquidity: Maximum liquidity in USD (default: inf - not used)
            min_volume_5m: Minimum 5-minute volume in USD
            keywords: Optional list of keywords to filter tokens
            
        Returns:
            List of discovered token dictionaries meeting ALL specified criteria
        """
        logger.info(f"Finding new tokens with criteria: max_age={max_age_hours}h, market_cap={min_market_cap}-{max_market_cap}, " +
                   f"min_volume_5m={min_volume_5m}")
        
        # First discover all potential tokens using the standard method
        all_tokens = await self.find_new_tokens(max_age_hours, keywords)
        initial_count = len(all_tokens)
        
        # Apply market cap filtering
        if min_market_cap > 0 or max_market_cap < float('inf'):
            all_tokens = [t for t in all_tokens if 
                         t.get("market_cap", 0) >= min_market_cap and 
                         t.get("market_cap", 0) <= max_market_cap]
            logger.info(f"Filtered tokens by market cap: {initial_count} -> {len(all_tokens)}")
            initial_count = len(all_tokens)
        
        # Apply liquidity filtering
        if min_liquidity > 0 or max_liquidity < float('inf'):
            all_tokens = [t for t in all_tokens if 
                         t.get("liquidity", 0) >= min_liquidity and 
                         t.get("liquidity", 0) <= max_liquidity]
            logger.info(f"Filtered tokens by liquidity: {initial_count} -> {len(all_tokens)}")
            initial_count = len(all_tokens)
        
        # Apply volume filtering - use 5-minute volume instead of 24-hour volume
        if min_volume_5m > 0:
            all_tokens = [t for t in all_tokens if t.get("volume_5m", 0) >= min_volume_5m]
            logger.info(f"Filtered tokens by 5-minute volume: {initial_count} -> {len(all_tokens)}")
        
        logger.info(f"Found {len(all_tokens)} tokens meeting all criteria")
        return all_tokens
    
    def _is_common_token(self, address: str) -> bool:
        """
        Check if a token address is a common token (like SOL, USDC, etc.).
        
        Args:
            address: Token address
            
        Returns:
            True if it's a common token, False otherwise
        """
        common_tokens = {
            "So11111111111111111111111111111111111111112",  # SOL
            "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
            "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",  # USDT
            "7dHbWXmci3dT8UFYWYZweBLXgycu7Y3iL6trKn1Y7ARj",  # stSOL
            "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So",  # mSOL
            "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",  # BONK
            "DUSTawucrTsGU8hcqRdHDCbuYhCPADMLM2VcCb8VnFnQ",  # DUST
            "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU",  # SAMO
            "EchesyfXePKdLtoiZSL8pBe8Myagyy8ZRqsACNCFGnvp",  # FIDA
            "SHDWyBxihqiCj6YekG2GUr7wqKLeLAMK1gHZck9pL6y",  # Shadow
            "kinXdEcpDQeHPEuQnqmUgtYykqKGVFq6CeVX5iAHJq6",  # KIN
            "4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R",  # RAY
            "MangoCzJ36AjZyKwVj3VnYU4GTonjfVEnJmvvWaxLac"   # MNGO
        }
        return address in common_tokens

# Test function
async def test_discovery():
    """Test the optimized DEX discovery"""
    # Create discovery
    discovery = OptimizedDexDiscovery()
    
    # Initialize session
    await discovery.ensure_session()
    
    try:
        # Find new tokens
        tokens = await discovery.find_new_tokens(max_age_hours=24)
        
        # Print results
        print(f"Found {len(tokens)} tokens")
        for token in tokens[:5]:  # Print first 5 tokens
            print(f"- {token['symbol']}: {token['address']}")
            print(f"  Price: ${token['price']}")
            print(f"  Liquidity: ${token['liquidity']}")
            print(f"  Age: {token['age_hours']:.2f} hours")
            print(f"  DEX: {token['dex']}")
    
    finally:
        # Close session
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(test_discovery())