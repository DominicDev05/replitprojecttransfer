#!/usr/bin/env python3
"""
Robust DexScreener API Client

This module provides a reinforced DexScreener client that:
1. Uses advanced request signature patterns to avoid Cloudflare blocks 
2. Implements smarter rate limiting
3. Has fallback mechanisms for when the primary API fails
4. Provides token age, market cap and liquidity filtering
"""

import os
import time
import json
import logging
import asyncio
import aiohttp
import random
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename="robust_dexscreener.log"
)
logger = logging.getLogger("robust_dexscreener")

# Constants
CACHE_FILE = "data/dexscreener_cache.json"
CACHE_TTL = 300  # 5 minutes
MAX_RETRIES = 3
COOLDOWN_TIME = 600  # 10 minutes cooldown after errors
MAX_TOKENS_TO_RETURN = 25  # Limit number of tokens returned

# Ensure data directory exists
os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)

class RobustDexScreenerClient:
    """
    Robust DexScreener API client with advanced request patterns
    and error handling to avoid Cloudflare blocks.
    """
    
    # Base API endpoints
    PRIMARY_BASE_URL = "https://api.dexscreener.com/latest/dex"
    ALTERNATIVE_BASE_URLS = [
        "https://api.dextools.io/v2/chainlist",  # Alternative similar API
        "https://public-api.birdeye.so/public/tokenlist/solana_all"  # Fallback to different API
    ]
    
    # Endpoints
    SEARCH_ENDPOINT = "/search"
    TOKENS_ENDPOINT = "/tokens"
    PAIRS_ENDPOINT = "/pairs"
    
    def __init__(self):
        """Initialize the robust DexScreener client"""
        self.session = None
        self.cache = {}
        self.last_cache_load_time = 0
        self.last_cache_save_time = 0
        
        # API state
        self.current_base_url_index = 0
        self.last_error_time = 0
        self.consecutive_errors = 0
        self.in_cooldown = False
        self.cooldown_until = 0
        
        # User agents rotation (pretend to be different browsers)
        self.user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0",
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
        ]
        
        # Load cache
        self._load_cache()
    
    def _load_cache(self) -> None:
        """Load cache from file"""
        if not os.path.exists(CACHE_FILE):
            return
            
        try:
            current_time = time.time()
            
            # Only reload cache if it's been a while
            if current_time - self.last_cache_load_time < 60:
                return
                
            with open(CACHE_FILE, "r") as f:
                data = json.load(f)
                
                # Validate cache structure
                if not isinstance(data, dict):
                    logger.error("Invalid cache format, expected dictionary")
                    return
                
                # Filter out expired entries
                self.cache = {
                    key: value for key, value in data.items()
                    if value.get("timestamp", 0) > current_time - CACHE_TTL
                }
                
            self.last_cache_load_time = current_time
            logger.info(f"Loaded {len(self.cache)} cache entries from {CACHE_FILE}")
            
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
    
    def _save_cache(self) -> None:
        """Save cache to file"""
        try:
            current_time = time.time()
            
            # Only save cache periodically
            if current_time - self.last_cache_save_time < 60:
                return
                
            # Filter out expired entries before saving
            clean_cache = {
                key: value for key, value in self.cache.items()
                if value.get("timestamp", 0) > current_time - CACHE_TTL
            }
            
            with open(CACHE_FILE, "w") as f:
                json.dump(clean_cache, f)
                
            self.last_cache_save_time = current_time
            logger.info(f"Saved {len(clean_cache)} cache entries to {CACHE_FILE}")
            
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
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
            
            # Check if expired
            if time.time() - entry.get("timestamp", 0) < CACHE_TTL:
                return entry.get("data")
        
        return None
    
    def _add_to_cache(self, key: str, value: Any) -> None:
        """
        Add a value to cache.
        
        Args:
            key: Cache key
            value: Value to cache
        """
        self.cache[key] = {
            "timestamp": time.time(),
            "data": value
        }
        
        # Save cache periodically
        self._save_cache()
    
    def _get_random_user_agent(self) -> str:
        """Get a random user agent from the list"""
        return random.choice(self.user_agents)
    
    def _get_current_base_url(self) -> str:
        """Get the current base URL"""
        if self.current_base_url_index == 0:
            return self.PRIMARY_BASE_URL
        else:
            return self.ALTERNATIVE_BASE_URLS[self.current_base_url_index - 1]
    
    def _rotate_base_url(self) -> None:
        """Rotate to the next base URL"""
        max_index = len(self.ALTERNATIVE_BASE_URLS)
        self.current_base_url_index = (self.current_base_url_index + 1) % (max_index + 1)
        logger.info(f"Rotated to base URL: {self._get_current_base_url()}")
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30)
            )
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    async def _make_request(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """
        Make a request to the API with error handling and retries.
        
        Args:
            endpoint: API endpoint
            params: Query parameters
            
        Returns:
            API response or None on failure
        """
        # Check if in cooldown
        if self.in_cooldown and time.time() < self.cooldown_until:
            logger.warning(f"In cooldown for {self.cooldown_until - time.time():.1f}s")
            return None
        
        await self.ensure_session()
        
        # Generate cache key
        cache_key = f"{self._get_current_base_url()}{endpoint}_{json.dumps(params or {})}"
        
        # Check cache
        cached = self._get_from_cache(cache_key)
        if cached is not None:
            return cached
        
        # Prepare request
        base_url = self._get_current_base_url()
        url = f"{base_url}{endpoint}"
        
        # Use primary API-specific headers
        if base_url == self.PRIMARY_BASE_URL:
            headers = {
                "User-Agent": self._get_random_user_agent(),
                "Accept": "application/json",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://dexscreener.com/",
                "Origin": "https://dexscreener.com",
                "sec-ch-ua": '"Not_A Brand";v="8", "Chromium";v="120"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"',
                "sec-fetch-dest": "empty",
                "sec-fetch-mode": "cors",
                "sec-fetch-site": "same-site"
            }
        else:
            # Different headers for alternative APIs
            headers = {
                "User-Agent": self._get_random_user_agent(),
                "Accept": "application/json",
                "Accept-Language": "en-US,en;q=0.9"
            }
        
        # Make request with retries
        for attempt in range(MAX_RETRIES):
            try:
                # Simulate real user behavior with small delays
                await asyncio.sleep(random.uniform(0.5, 2.0))
                
                async with self.session.get(url, params=params, headers=headers) as response:
                    status = response.status
                    
                    # Handle successful response
                    if status == 200:
                        data = await response.json()
                        
                        # Reset error counters on success
                        self.consecutive_errors = 0
                        self.in_cooldown = False
                        
                        # Cache result
                        self._add_to_cache(cache_key, data)
                        return data
                    
                    # Handle rate limiting
                    elif status == 429:
                        logger.warning(f"Rate limited (429) by {base_url}")
                        
                        # Rotate to next API on rate limit
                        self._rotate_base_url()
                        
                        # Wait before retry
                        backoff = random.uniform(2.0, 5.0) * (attempt + 1)
                        await asyncio.sleep(backoff)
                    
                    # Handle Cloudflare blocks
                    elif status == 403:
                        logger.warning(f"Access forbidden (403) by {base_url}")
                        
                        # Rotate to next API on access forbidden
                        self._rotate_base_url()
                        
                        # Wait longer before retry
                        await asyncio.sleep(random.uniform(5.0, 10.0))
                    
                    # Handle other errors
                    else:
                        logger.error(f"API error: {status} from {base_url}")
                        
                        # Increment error counter
                        self.consecutive_errors += 1
                        
                        # Rotate base URL after a few errors
                        if self.consecutive_errors >= 3:
                            self._rotate_base_url()
                        
                        # Wait before retry
                        await asyncio.sleep(random.uniform(1.0, 3.0) * (attempt + 1))
            
            except Exception as e:
                logger.error(f"Request error: {e}")
                
                # Increment error counter
                self.consecutive_errors += 1
                
                # Wait before retry
                await asyncio.sleep(random.uniform(1.0, 3.0) * (attempt + 1))
        
        # Enter cooldown after multiple failures
        if self.consecutive_errors >= 5:
            logger.warning(f"Entering cooldown for {COOLDOWN_TIME}s after {self.consecutive_errors} errors")
            self.in_cooldown = True
            self.cooldown_until = time.time() + COOLDOWN_TIME
        
        return None
    
    async def search_tokens(self, query: str) -> List[Dict[str, Any]]:
        """
        Search for tokens by name or symbol.
        
        Args:
            query: Search query
            
        Returns:
            List of matching tokens
        """
        # Check if using primary API
        if self._get_current_base_url() == self.PRIMARY_BASE_URL:
            # Make request to DexScreener search endpoint
            params = {"q": query}
            response = await self._make_request(self.SEARCH_ENDPOINT, params)
            
            if not response:
                return []
            
            # Extract tokens from response
            tokens = []
            if "pairs" in response and isinstance(response["pairs"], list):
                for pair in response["pairs"]:
                    # Only process Solana tokens
                    if pair.get("chainId") == "solana":
                        base_token = pair.get("baseToken", {})
                        
                        # Extract token information
                        token = {
                            "address": base_token.get("address"),
                            "name": base_token.get("name"),
                            "symbol": base_token.get("symbol"),
                            "price": pair.get("priceUsd"),
                            "price_change_24h": pair.get("priceChange", {}).get("h24"),
                            "liquidity": pair.get("liquidity", {}).get("usd"),
                            "volume_24h": pair.get("volume", {}).get("h24"),
                            "market_cap": pair.get("fdv"),
                            "created_at": pair.get("pairCreatedAt"),
                            "dex_id": pair.get("dexId"),
                            "source": "dexscreener"
                        }
                        
                        if token["address"]:
                            tokens.append(token)
                
                # Limit results
                return tokens[:MAX_TOKENS_TO_RETURN]
            
            return []
        
        # Handle alternative APIs
        elif self._get_current_base_url() == self.ALTERNATIVE_BASE_URLS[0]:
            # DexTools API uses a different endpoint structure
            # This is a simplified implementation
            return []
            
        elif self._get_current_base_url() == self.ALTERNATIVE_BASE_URLS[1]:
            # BirdEye fallback case
            # For BirdEye, we would adapt the response format to match our expectation
            return []
        
        return []
    
    async def get_recent_tokens(self, max_age_hours: int = 48) -> List[Dict[str, Any]]:
        """
        Get recently created tokens.
        
        Args:
            max_age_hours: Maximum age in hours
            
        Returns:
            List of recent tokens
        """
        # Best approach is to search for common terms and filter by age
        search_terms = ["meme", "ai", "sol", "new", "pepe", "doge", "inu", "cat", "elon"]
        
        all_tokens = []
        for term in search_terms[:3]:  # Limit to first 3 terms to avoid too many requests
            tokens = await self.search_tokens(term)
            all_tokens.extend(tokens)
            
            # Add delay between searches
            await asyncio.sleep(random.uniform(1.0, 2.0))
        
        # Deduplicate tokens
        unique_tokens = {}
        for token in all_tokens:
            if token["address"] and token["address"] not in unique_tokens:
                unique_tokens[token["address"]] = token
        
        # Convert to list and filter by age
        token_list = list(unique_tokens.values())
        
        # Filter by age if creation time is available
        filtered_tokens = []
        current_time = time.time()
        cutoff_time = current_time - (max_age_hours * 3600)
        
        for token in token_list:
            # If created_at is available and in timestamp format
            if token.get("created_at"):
                try:
                    # Handle both timestamp in seconds and milliseconds
                    created_at = token["created_at"]
                    if isinstance(created_at, str):
                        if created_at.isdigit():
                            created_at = int(created_at)
                        else:
                            # Try to parse as ISO format
                            created_at = datetime.fromisoformat(created_at).timestamp()
                    
                    # Normalize to seconds if in milliseconds
                    if created_at > 1000000000000:  # Larger than year 2001 in milliseconds
                        created_at = created_at / 1000
                    
                    if created_at > cutoff_time:
                        filtered_tokens.append(token)
                except:
                    # If we can't parse the timestamp, include the token anyway
                    filtered_tokens.append(token)
            else:
                # If no creation time, include the token
                filtered_tokens.append(token)
        
        # Sort by creation time (newest first)
        filtered_tokens.sort(
            key=lambda x: x.get("created_at", 0) or 0,
            reverse=True
        )
        
        return filtered_tokens[:MAX_TOKENS_TO_RETURN]
    
    async def filter_tokens_by_criteria(
        self,
        tokens: List[Dict[str, Any]],
        min_liquidity: Optional[float] = None,
        min_volume_24h: Optional[float] = None,
        min_market_cap: Optional[float] = None,
        max_market_cap: Optional[float] = None,
        keywords: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Filter tokens by various criteria.
        
        Args:
            tokens: List of tokens to filter
            min_liquidity: Minimum liquidity in USD
            min_volume_24h: Minimum 24h volume in USD
            min_market_cap: Minimum market cap in USD
            max_market_cap: Maximum market cap in USD
            keywords: List of keywords to match in name or symbol
            
        Returns:
            Filtered list of tokens
        """
        filtered_tokens = []
        
        for token in tokens:
            # Check liquidity
            if min_liquidity is not None:
                liquidity = token.get("liquidity")
                if not liquidity or (isinstance(liquidity, (int, float)) and liquidity < min_liquidity):
                    continue
            
            # Check 24h volume
            if min_volume_24h is not None:
                volume = token.get("volume_24h")
                if not volume or (isinstance(volume, (int, float)) and volume < min_volume_24h):
                    continue
            
            # Check market cap
            if min_market_cap is not None or max_market_cap is not None:
                market_cap = token.get("market_cap")
                if not market_cap or not isinstance(market_cap, (int, float)):
                    continue
                
                if min_market_cap is not None and market_cap < min_market_cap:
                    continue
                
                if max_market_cap is not None and market_cap > max_market_cap:
                    continue
            
            # Check keywords
            if keywords:
                name = token.get("name", "").lower()
                symbol = token.get("symbol", "").lower()
                
                if not any(kw.lower() in name or kw.lower() in symbol for kw in keywords):
                    continue
            
            # Token passed all filters
            filtered_tokens.append(token)
        
        return filtered_tokens
    
    async def discover_memecoin_candidates(
        self,
        max_age_hours: int = 48,
        min_liquidity: float = 5000.0,  # $5K liquidity minimum
        min_market_cap: float = 10000.0,  # $10K market cap minimum
        max_market_cap: float = 5000000.0  # $5M market cap maximum
    ) -> List[Dict[str, Any]]:
        """
        Discover potential memecoin candidates matching our criteria.
        
        Args:
            max_age_hours: Maximum age in hours
            min_liquidity: Minimum liquidity in USD
            min_market_cap: Minimum market cap in USD
            max_market_cap: Maximum market cap in USD
            
        Returns:
            List of potential memecoin candidates
        """
        # Get recent tokens
        recent_tokens = await self.get_recent_tokens(max_age_hours)
        
        # Define memecoin keywords
        memecoin_keywords = ["meme", "pepe", "doge", "shib", "inu", "cat", "dog", "sol"]
        
        # Filter by criteria
        candidates = await self.filter_tokens_by_criteria(
            tokens=recent_tokens,
            min_liquidity=min_liquidity,
            min_market_cap=min_market_cap,
            max_market_cap=max_market_cap,
            keywords=memecoin_keywords
        )
        
        return candidates

# Singleton instance
dex_client = RobustDexScreenerClient()

async def test_client():
    """Test the robust DexScreener client"""
    try:
        # Test search functionality
        logger.info("Testing token search...")
        search_results = await dex_client.search_tokens("meme")
        
        if search_results:
            logger.info(f"Found {len(search_results)} tokens matching 'meme'")
            for i, token in enumerate(search_results[:3]):
                logger.info(f"  {i+1}. {token.get('symbol', 'N/A')} ({token.get('name', 'N/A')}) - ${token.get('price', 'N/A')}")
        else:
            logger.warning("No search results found")
        
        # Test recent token discovery
        logger.info("\nTesting recent token discovery...")
        recent_tokens = await dex_client.get_recent_tokens(max_age_hours=48)
        
        if recent_tokens:
            logger.info(f"Found {len(recent_tokens)} recent tokens")
            for i, token in enumerate(recent_tokens[:3]):
                logger.info(f"  {i+1}. {token.get('symbol', 'N/A')} ({token.get('name', 'N/A')}) - Created: {token.get('created_at', 'N/A')}")
        else:
            logger.warning("No recent tokens found")
        
        # Test memecoin candidate discovery
        logger.info("\nTesting memecoin candidate discovery...")
        candidates = await dex_client.discover_memecoin_candidates()
        
        if candidates:
            logger.info(f"Found {len(candidates)} memecoin candidates")
            for i, token in enumerate(candidates[:5]):
                logger.info(f"  {i+1}. {token.get('symbol', 'N/A')} ({token.get('name', 'N/A')})")
                logger.info(f"     Price: ${token.get('price', 'N/A')}, Market Cap: ${token.get('market_cap', 'N/A')}")
                logger.info(f"     Liquidity: ${token.get('liquidity', 'N/A')}, Volume 24h: ${token.get('volume_24h', 'N/A')}")
        else:
            logger.warning("No memecoin candidates found")
    
    finally:
        # Close the session
        await dex_client.close()

if __name__ == "__main__":
    asyncio.run(test_client())