"""
Updated BirdEye API Client

This module provides an improved implementation of the BirdEye API client with
better rate limiting, retry logic, and error handling.
"""

import os
import time
import json
import asyncio
import logging
import random
from typing import Dict, List, Any, Optional, Set
import aiohttp
from aiohttp import ClientTimeout

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("birdeye_api")

# Constants
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "")
BIRDEYE_API_URL = "https://public-api.birdeye.so"
DEFAULT_TIMEOUT = 30  # seconds
MAX_RETRIES = 3
DEFAULT_CACHE_TTL = 300  # 5 minutes
REQUEST_JITTER = 0.5  # 50% jitter for request delays

# Rate limit constants
GLOBAL_RATE_LIMIT = 15  # max requests per second
ENDPOINT_RATE_LIMITS = {
    "/defi/token_list_all": 1,  # slower for heavy endpoints
    "/defi/token_price": 10,
    "/defi/price_change": 5,
    "/nft/top_mints": 2,
    "/defi/token_metadata": 10
}
REQUEST_COOLDOWN = 0.1  # 100ms minimum between requests

class UpdatedBirdEyeClient:
    """
    Improved BirdEye API client with enhanced rate limiting and error handling
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the BirdEye API client
        
        Args:
            api_key: BirdEye API key (optional, defaults to environment variable)
        """
        self.api_key = api_key or BIRDEYE_API_KEY
        self.session = None
        
        # Rate limiting state
        self.last_request_time = 0
        self.endpoint_last_times = {}
        self.request_counts = {
            "global": {"count": 0, "reset_at": time.time() + 1},
            "endpoints": {}
        }
        
        # Cache
        self.cache = {}
        self.cache_ttl = {}
        
    async def ensure_session(self) -> aiohttp.ClientSession:
        """
        Ensure we have an active session
        
        Returns:
            Active aiohttp ClientSession
        """
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=ClientTimeout(total=DEFAULT_TIMEOUT),
                headers={
                    "X-API-KEY": self.api_key
                }
            )
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
            
    async def _update_rate_limits(self, endpoint: str):
        """
        Update rate limiting counters
        
        Args:
            endpoint: API endpoint path
        """
        now = time.time()
        
        # Update global rate limit
        if now > self.request_counts["global"]["reset_at"]:
            # Reset counter each second
            self.request_counts["global"]["count"] = 0
            self.request_counts["global"]["reset_at"] = now + 1
        self.request_counts["global"]["count"] += 1
        
        # Update endpoint-specific rate limit
        if endpoint not in self.request_counts["endpoints"]:
            self.request_counts["endpoints"][endpoint] = {
                "count": 0,
                "reset_at": now + 1
            }
        
        if now > self.request_counts["endpoints"][endpoint]["reset_at"]:
            # Reset counter each second
            self.request_counts["endpoints"][endpoint]["count"] = 0
            self.request_counts["endpoints"][endpoint]["reset_at"] = now + 1
        self.request_counts["endpoints"][endpoint]["count"] += 1
        
        # Record last request time
        self.last_request_time = now
        self.endpoint_last_times[endpoint] = now
            
    async def _enforce_rate_limits(self, endpoint: str) -> float:
        """
        Enforce rate limits and calculate delay needed
        
        Args:
            endpoint: API endpoint path
            
        Returns:
            Delay in seconds to enforce rate limits
        """
        now = time.time()
        delay = 0
        
        # Minimum cooldown between requests
        time_since_last = now - self.last_request_time
        if time_since_last < REQUEST_COOLDOWN:
            delay = max(delay, REQUEST_COOLDOWN - time_since_last)
        
        # Endpoint-specific cooldown
        endpoint_time = self.endpoint_last_times.get(endpoint, 0)
        endpoint_limit = ENDPOINT_RATE_LIMITS.get(endpoint, GLOBAL_RATE_LIMIT / 2)
        endpoint_cooldown = 1.0 / endpoint_limit
        
        time_since_endpoint = now - endpoint_time
        if time_since_endpoint < endpoint_cooldown:
            delay = max(delay, endpoint_cooldown - time_since_endpoint)
        
        # Global rate limit check
        global_count = self.request_counts["global"]["count"]
        if global_count >= GLOBAL_RATE_LIMIT:
            # We're at the limit, delay until next second
            time_to_reset = self.request_counts["global"]["reset_at"] - now
            if time_to_reset > 0:
                delay = max(delay, time_to_reset)
        
        # Add jitter to delay to prevent request clustering
        if delay > 0:
            jitter_factor = 1.0 + (random.random() * REQUEST_JITTER)
            delay *= jitter_factor
            
        return delay
        
    def _get_from_cache(self, cache_key: str) -> tuple:
        """
        Get data from cache if available and valid
        
        Args:
            cache_key: Cache key
            
        Returns:
            Tuple of (hit, data)
        """
        now = time.time()
        if cache_key in self.cache and now < self.cache_ttl.get(cache_key, 0):
            return True, self.cache[cache_key]
        return False, None
        
    def _save_to_cache(self, cache_key: str, data: Any, ttl: Optional[int] = None):
        """
        Save data to cache
        
        Args:
            cache_key: Cache key
            data: Data to cache
            ttl: Time-to-live in seconds (defaults to DEFAULT_CACHE_TTL)
        """
        if ttl is None:
            ttl = DEFAULT_CACHE_TTL
            
        now = time.time()
        self.cache[cache_key] = data
        self.cache_ttl[cache_key] = now + ttl
    
    async def _make_request(self, endpoint: str, params: Dict[str, Any] = None, method: str = "GET", 
                           retry_count: int = 0, cache_ttl: Optional[int] = None, 
                           force_refresh: bool = False) -> Dict[str, Any]:
        """
        Make a request to the BirdEye API with rate limiting and caching
        
        Args:
            endpoint: API endpoint path
            params: Query parameters
            method: HTTP method
            retry_count: Current retry count
            cache_ttl: Time-to-live for cache
            force_refresh: Force refresh cache
            
        Returns:
            API response data
        """
        url = f"{BIRDEYE_API_URL}{endpoint}"
        params = params or {}
        
        # Create cache key
        cache_key = f"{endpoint}:{json.dumps(params, sort_keys=True)}"
        
        # Check cache first unless forced refresh
        if not force_refresh:
            cache_hit, cached_data = self._get_from_cache(cache_key)
            if cache_hit:
                return cached_data
        
        # Enforce rate limits
        delay = await self._enforce_rate_limits(endpoint)
        if delay > 0:
            logger.debug(f"Rate limit enforced for {endpoint}, waiting {delay:.2f}s")
            await asyncio.sleep(delay)
        
        # Make the request
        try:
            session = await self.ensure_session()
            
            # Update rate limit tracking
            await self._update_rate_limits(endpoint)
            
            if method.upper() == "GET":
                async with session.get(url, params=params) as response:
                    if response.status == 429:  # Too Many Requests
                        if retry_count < MAX_RETRIES:
                            # Exponential backoff with jitter
                            backoff = (2 ** retry_count) + random.random()
                            logger.warning(f"Rate limited by BirdEye API, retrying in {backoff:.2f}s")
                            await asyncio.sleep(backoff)
                            return await self._make_request(endpoint, params, method, retry_count + 1, cache_ttl)
                        else:
                            logger.error(f"BirdEye API rate limit exceeded after {MAX_RETRIES} retries")
                            return {"success": False, "error": "Rate limit exceeded"}
                    
                    if response.status != 200:
                        logger.error(f"BirdEye API error: {response.status} for {endpoint}")
                        return {"success": False, "error": f"API error: {response.status}"}
                    
                    data = await response.json()
                    
                    # Cache successful responses
                    if data.get("success", False):
                        self._save_to_cache(cache_key, data, cache_ttl)
                    
                    return data
            else:
                # POST requests
                async with session.post(url, json=params) as response:
                    if response.status == 429:  # Too Many Requests
                        if retry_count < MAX_RETRIES:
                            # Exponential backoff with jitter
                            backoff = (2 ** retry_count) + random.random()
                            logger.warning(f"Rate limited by BirdEye API, retrying in {backoff:.2f}s")
                            await asyncio.sleep(backoff)
                            return await self._make_request(endpoint, params, method, retry_count + 1, cache_ttl)
                        else:
                            logger.error(f"BirdEye API rate limit exceeded after {MAX_RETRIES} retries")
                            return {"success": False, "error": "Rate limit exceeded"}
                    
                    if response.status != 200:
                        logger.error(f"BirdEye API error: {response.status} for {endpoint}")
                        return {"success": False, "error": f"API error: {response.status}"}
                    
                    data = await response.json()
                    
                    # Cache successful responses for POST requests too (only if appropriate)
                    if data.get("success", False) and endpoint in ["/defi/token_list_all"]:
                        self._save_to_cache(cache_key, data, cache_ttl)
                    
                    return data
                    
        except asyncio.TimeoutError:
            if retry_count < MAX_RETRIES:
                logger.warning(f"BirdEye API timeout, retrying {retry_count+1}/{MAX_RETRIES}")
                return await self._make_request(endpoint, params, method, retry_count + 1, cache_ttl)
            else:
                logger.error(f"BirdEye API timeout after {MAX_RETRIES} retries")
                return {"success": False, "error": "Request timeout"}
        except Exception as e:
            logger.error(f"BirdEye API request error: {e}")
            return {"success": False, "error": str(e)}
    
    async def get_token_price(self, address: str, force_refresh: bool = False) -> Dict[str, Any]:
        """
        Get token price information
        
        Args:
            address: Token address
            force_refresh: Force refresh cache
            
        Returns:
            Token price data
        """
        endpoint = "/defi/token_price"
        params = {"address": address}
        
        response = await self._make_request(endpoint, params, force_refresh=force_refresh)
        
        if not response.get("success", False):
            logger.error(f"Failed to get token price for {address}: {response.get('error', 'Unknown error')}")
            return {}
            
        try:
            data = response.get("data", {})
            value = data.get("value", {})
            
            result = {
                "address": address,
                "price": value.get("price", 0),
                "price_change_24h": value.get("priceChange24h", 0),
                "volume_24h": value.get("volume24h", 0),
                "market_cap": value.get("marketCap", 0),
                "fully_diluted_valuation": value.get("fullyDilutedValuation", 0)
            }
            
            return result
        except Exception as e:
            logger.error(f"Error parsing token price data: {e}")
            return {}
    
    async def get_trending_tokens(self, limit: int = 20, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """
        Get trending tokens
        
        Args:
            limit: Maximum number of tokens to return
            force_refresh: Force refresh cache
            
        Returns:
            List of trending token data
        """
        endpoint = "/defi/token_list_all"
        params = {
            "sort_by": "v24hUSD",
            "sort_type": "desc",
            "offset": 0,
            "limit": limit*2,  # Fetch extras, as some may be filtered
            "query_type": "LATEST_TOKENS"
        }
        
        response = await self._make_request(
            endpoint, 
            params, 
            method="POST",
            cache_ttl=600,  # 10 minutes cache
            force_refresh=force_refresh
        )
        
        if not response.get("success", False):
            logger.error(f"Failed to get trending tokens: {response.get('error', 'Unknown error')}")
            return []
            
        try:
            tokens = response.get("data", {}).get("tokens", [])
            
            # Process and standardize results
            standardized_tokens = []
            for token in tokens:
                created_at = token.get("createdAt", 0)
                if created_at == 0:
                    continue
                
                # Process token data
                standardized = {
                    "address": token.get("address", ""),
                    "symbol": token.get("symbol", ""),
                    "name": token.get("name", ""),
                    "price": token.get("price", 0),
                    "price_change_24h": token.get("priceChange24h", 0),
                    "volume_24h": token.get("volume24h", 0),
                    "market_cap": token.get("marketCap", 0),
                    "liquidity": token.get("liquidity", 0),
                    "created_at": created_at,
                    "source": "birdeye"
                }
                
                standardized_tokens.append(standardized)
                
                if len(standardized_tokens) >= limit:
                    break
            
            return standardized_tokens
        except Exception as e:
            logger.error(f"Error parsing trending tokens data: {e}")
            return []
    
    async def get_price_data(self, addresses: List[str]) -> Dict[str, Dict[str, Any]]:
        """
        Get price data for multiple tokens
        
        Args:
            addresses: List of token addresses
            
        Returns:
            Dictionary of token addresses to price data
        """
        result = {}
        
        # Lookup price data for each token
        for address in addresses:
            try:
                price_info = await self.get_token_price(address)
                if price_info:
                    result[address] = price_info
            except Exception as e:
                logger.error(f"Error getting price data for {address}: {e}")
        
        return result
        
    async def get_new_tokens(self, limit: int = 20, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """
        Get newly created tokens
        
        Args:
            limit: Maximum number of tokens to return
            force_refresh: Force refresh cache
            
        Returns:
            List of new token data
        """
        endpoint = "/defi/token_list_all"
        params = {
            "sort_by": "createdAt",
            "sort_type": "desc",
            "offset": 0,
            "limit": limit*2,  # Fetch extras, as some may be filtered
            "query_type": "LATEST_TOKENS"
        }
        
        response = await self._make_request(
            endpoint, 
            params, 
            method="POST",
            cache_ttl=300,  # 5 minutes cache
            force_refresh=force_refresh
        )
        
        if not response.get("success", False):
            logger.error(f"Failed to get new tokens: {response.get('error', 'Unknown error')}")
            return []
            
        try:
            tokens = response.get("data", {}).get("tokens", [])
            
            # Process and standardize results
            standardized_tokens = []
            for token in tokens:
                # Process token data
                standardized = {
                    "address": token.get("address", ""),
                    "symbol": token.get("symbol", ""),
                    "name": token.get("name", ""),
                    "price": token.get("price", 0),
                    "price_change_24h": token.get("priceChange24h", 0),
                    "volume_24h": token.get("volume24h", 0),
                    "market_cap": token.get("marketCap", 0),
                    "liquidity": token.get("liquidity", 0),
                    "created_at": token.get("createdAt", 0),
                    "source": "birdeye"
                }
                
                standardized_tokens.append(standardized)
                
                if len(standardized_tokens) >= limit:
                    break
            
            return standardized_tokens
        except Exception as e:
            logger.error(f"Error parsing new tokens data: {e}")
            return []
    
    async def get_token_holders(self, address: str, force_refresh: bool = False) -> Dict[str, Any]:
        """
        Get token holder information
        
        Args:
            address: Token address
            force_refresh: Force refresh cache
            
        Returns:
            Token holder data
        """
        endpoint = "/defi/token_holders"
        params = {"address": address}
        
        response = await self._make_request(
            endpoint, 
            params, 
            cache_ttl=1800,  # 30 minutes cache
            force_refresh=force_refresh
        )
        
        if not response.get("success", False):
            logger.error(f"Failed to get token holders for {address}: {response.get('error', 'Unknown error')}")
            return {}
            
        try:
            data = response.get("data", {})
            holders = data.get("items", [])
            
            result = {
                "address": address,
                "total_holders": data.get("totalHolders", 0),
                "holders": holders
            }
            
            return result
        except Exception as e:
            logger.error(f"Error parsing token holders data: {e}")
            return {}
    
    async def search_tokens_by_name(self, query: str, limit: int = 10, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """
        Search for tokens by name or symbol
        
        Args:
            query: Search query
            limit: Maximum number of results
            force_refresh: Force refresh cache
            
        Returns:
            List of matching token data
        """
        endpoint = "/defi/token_list_all"
        params = {
            "query": query,
            "offset": 0,
            "limit": limit,
            "query_type": "TOKEN_INFO"
        }
        
        response = await self._make_request(
            endpoint, 
            params, 
            method="POST",
            cache_ttl=600,  # 10 minutes cache
            force_refresh=force_refresh
        )
        
        if not response.get("success", False):
            logger.error(f"Failed to search tokens for '{query}': {response.get('error', 'Unknown error')}")
            return []
            
        try:
            tokens = response.get("data", {}).get("tokens", [])
            
            # Process and standardize results
            standardized_tokens = []
            for token in tokens:
                # Process token data
                standardized = {
                    "address": token.get("address", ""),
                    "symbol": token.get("symbol", ""),
                    "name": token.get("name", ""),
                    "price": token.get("price", 0),
                    "price_change_24h": token.get("priceChange24h", 0),
                    "volume_24h": token.get("volume24h", 0),
                    "market_cap": token.get("marketCap", 0),
                    "liquidity": token.get("liquidity", 0),
                    "created_at": token.get("createdAt", 0),
                    "source": "birdeye"
                }
                
                standardized_tokens.append(standardized)
                
                if len(standardized_tokens) >= limit:
                    break
            
            return standardized_tokens
        except Exception as e:
            logger.error(f"Error parsing token search data: {e}")
            return []

async def test_birdeye_client():
    """Test the BirdEye API client"""
    client = UpdatedBirdEyeClient()
    
    try:
        # Test token price
        address = "So11111111111111111111111111111111111111112"  # SOL
        price_data = await client.get_token_price(address)
        print(f"SOL price: ${price_data.get('price', 0):.2f}")
        
        # Test trending tokens
        trending = await client.get_trending_tokens(limit=5)
        print(f"Got {len(trending)} trending tokens")
        for i, token in enumerate(trending):
            print(f"{i+1}. {token.get('name')} ({token.get('symbol')}): ${token.get('price', 0):.6f}")
        
        # Test new tokens
        new_tokens = await client.get_new_tokens(limit=5)
        print(f"Got {len(new_tokens)} new tokens")
        for i, token in enumerate(new_tokens):
            print(f"{i+1}. {token.get('name')} ({token.get('symbol')}): ${token.get('price', 0):.6f}")
        
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(test_birdeye_client())