"""
Enhanced DexScreener API Client with Advanced Reliability Features

This module provides a more reliable DexScreener API client with:
1. Multiple fallback endpoints
2. Circuit breaker pattern to prevent hammering failing endpoints
3. Advanced retry with exponential backoff
4. Request coalescing to reduce duplicate API calls
5. Comprehensive caching with LRU eviction
6. Advanced API health monitoring
"""

import os
import time
import json
import logging
import asyncio
import random
import aiohttp
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple, Set
from collections import OrderedDict

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("enhanced_dexscreener_api")

# Constants
DEFAULT_CACHE_TTL = 300  # 5 minutes
MAX_CACHE_SIZE = 500  # Maximum number of items in the cache
MAX_RETRIES = 5
BASE_DELAY = 2  # Base delay for exponential backoff
MAX_DELAY = 30  # Maximum delay in seconds
HEALTH_CHECK_INTERVAL = 60  # Check API health every 60 seconds
DEFAULT_TIMEOUT = 10  # Default timeout in seconds
# Directory for cache and health state persistence
DATA_DIR = "data"
CACHE_FILE = os.path.join(DATA_DIR, "dexscreener_api_cache.json")
HEALTH_FILE = os.path.join(DATA_DIR, "dexscreener_api_health.json")

# Circuit breaker states
class CircuitState:
    CLOSED = "closed"  # Normal operation
    OPEN = "open"      # Failing - no requests attempted
    HALF_OPEN = "half_open"  # Testing if service is back

class LRUCache:
    """LRU Cache with size limit and TTL"""
    
    def __init__(self, max_size=MAX_CACHE_SIZE):
        """
        Initialize the LRU cache
        
        Args:
            max_size: Maximum number of items in the cache
        """
        self.max_size = max_size
        self.cache = OrderedDict()  # Main cache
        self.expiry = {}  # Expiration times
    
    def get(self, key, default=None):
        """
        Get item from cache, respecting TTL
        
        Args:
            key: Cache key
            default: Default value if key not found or expired
            
        Returns:
            Cached value or default
        """
        # Check if key exists and is not expired
        if key in self.cache and time.time() < self.expiry.get(key, 0):
            # Move to end (most recently used)
            value = self.cache.pop(key)
            self.cache[key] = value
            return value
        
        # Remove expired item if it exists
        if key in self.cache:
            self.cache.pop(key)
            self.expiry.pop(key, None)
        
        return default
    
    def set(self, key, value, ttl=DEFAULT_CACHE_TTL):
        """
        Set item in cache with TTL
        
        Args:
            key: Cache key
            value: Value to cache
            ttl: Time-to-live in seconds
            
        Returns:
            None
        """
        # If cache is full, remove oldest item (first in OrderedDict)
        if len(self.cache) >= self.max_size and key not in self.cache:
            if self.cache:
                oldest = next(iter(self.cache))
                self.cache.pop(oldest)
                self.expiry.pop(oldest, None)
        
        # Add or update item
        if key in self.cache:
            self.cache.pop(key)
        self.cache[key] = value
        self.expiry[key] = time.time() + ttl
    
    def remove(self, key):
        """
        Remove item from cache
        
        Args:
            key: Cache key
            
        Returns:
            None
        """
        if key in self.cache:
            self.cache.pop(key)
            self.expiry.pop(key, None)
    
    def clear(self):
        """Clear all items from cache"""
        self.cache.clear()
        self.expiry.clear()
    
    def get_all_valid(self):
        """
        Get all non-expired items
        
        Returns:
            Dict of valid items
        """
        now = time.time()
        valid_items = {}
        items_to_remove = []
        
        for key, value in self.cache.items():
            if now < self.expiry.get(key, 0):
                valid_items[key] = value
            else:
                items_to_remove.append(key)
        
        # Clean up expired items
        for key in items_to_remove:
            self.remove(key)
        
        return valid_items
    
    def save_to_file(self, filepath):
        """
        Save cache to file
        
        Args:
            filepath: Path to save file
            
        Returns:
            None
        """
        try:
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            valid_items = self.get_all_valid()
            with open(filepath, 'w') as f:
                json.dump({
                    "cache": {k: v for k, v in valid_items.items()},
                    "expiry": {k: self.expiry[k] for k in valid_items},
                    "timestamp": time.time(),
                    "count": len(valid_items)
                }, f)
        except Exception as e:
            logger.error(f"Error saving cache to file: {e}")
    
    def load_from_file(self, filepath):
        """
        Load cache from file
        
        Args:
            filepath: Path to load file
            
        Returns:
            None
        """
        try:
            if os.path.exists(filepath):
                with open(filepath, 'r') as f:
                    data = json.load(f)
                    
                    # Clear current cache and expiry
                    self.clear()
                    
                    # Load items with valid expiry times
                    now = time.time()
                    for key, value in data.get("cache", {}).items():
                        expiry = data.get("expiry", {}).get(key, 0)
                        if now < expiry:
                            self.cache[key] = value
                            self.expiry[key] = expiry
                    
                    logger.info(f"Loaded {len(self.cache)} items from cache file")
        except Exception as e:
            logger.error(f"Error loading cache from file: {e}")

class CircuitBreaker:
    """
    Circuit breaker pattern implementation to prevent hammering failing endpoints
    """
    
    def __init__(self, name, failure_threshold=5, recovery_timeout=60):
        """
        Initialize the circuit breaker
        
        Args:
            name: Name of the protected resource
            failure_threshold: Number of failures before opening circuit
            recovery_timeout: Time in seconds to wait before testing circuit again
        """
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.last_failure_time = 0
        self.last_success_time = time.time()
    
    def record_success(self):
        """Record a successful operation"""
        self.failure_count = 0
        self.last_success_time = time.time()
        
        if self.state == CircuitState.HALF_OPEN:
            logger.info(f"Circuit {self.name} closing after successful test request")
            self.state = CircuitState.CLOSED
    
    def record_failure(self):
        """Record a failed operation"""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.state == CircuitState.CLOSED and self.failure_count >= self.failure_threshold:
            logger.warning(f"Circuit {self.name} opening after {self.failure_count} consecutive failures")
            self.state = CircuitState.OPEN
        
        if self.state == CircuitState.HALF_OPEN:
            logger.warning(f"Circuit {self.name} remaining open after failed test request")
            self.state = CircuitState.OPEN
    
    def allow_request(self):
        """
        Check if request should be allowed
        
        Returns:
            True if request should be allowed, False otherwise
        """
        if self.state == CircuitState.CLOSED:
            return True
        
        if self.state == CircuitState.OPEN:
            # Check if recovery timeout has elapsed
            if time.time() - self.last_failure_time > self.recovery_timeout:
                logger.info(f"Circuit {self.name} transitioning to half-open after {self.recovery_timeout}s timeout")
                self.state = CircuitState.HALF_OPEN
                return True
            return False
        
        # HALF_OPEN - allow a test request
        return True
    
    @property
    def is_closed(self):
        """Check if circuit is closed (healthy)"""
        return self.state == CircuitState.CLOSED

class EnhancedDexScreenerClient:
    """
    Enhanced DexScreener API client with advanced reliability features
    """
    
    # Primary API endpoint
    PRIMARY_BASE_URL = "https://api.dexscreener.com/latest/dex"
    
    # Alternative endpoints (if we have any)
    ALTERNATIVE_BASE_URLS = [
        "https://api.dexscreener.io/latest/dex",  # Hypothetical alt domain
        "https://api2.dexscreener.com/latest/dex"  # Hypothetical secondary endpoint
    ]
    
    # API endpoints
    SEARCH_ENDPOINT = "/search"
    TOKENS_ENDPOINT = "/tokens"
    PAIRS_ENDPOINT = "/pairs"
    RECENT_ENDPOINT = "/pairs/solana/recent"
    
    # Test endpoints for health checks
    HEALTH_CHECK_ENDPOINTS = [
        "/pairs/solana/recent?limit=1",  # Light version of recent pairs
        "/search?q=solana&limit=1"       # Light search query
    ]
    
    def __init__(self):
        """Initialize the enhanced DexScreener client"""
        # Set up caching
        self.cache = LRUCache(max_size=MAX_CACHE_SIZE)
        
        # Set up circuit breakers for different endpoints
        self.circuit_breakers = {
            "search": CircuitBreaker("dexscreener_search"),
            "tokens": CircuitBreaker("dexscreener_tokens"),
            "pairs": CircuitBreaker("dexscreener_pairs"),
            "recent": CircuitBreaker("dexscreener_recent")
        }
        
        # Current active base URL
        self.active_base_url = self.PRIMARY_BASE_URL
        
        # In-flight requests tracker to enable request coalescing
        self.in_flight_requests = {}
        
        # API health state
        self.api_health = {
            "status": "unknown",  # overall status: healthy, degraded, down
            "endpoints": {
                "search": {"healthy": True, "last_checked": 0, "failures": 0},
                "tokens": {"healthy": True, "last_checked": 0, "failures": 0},
                "pairs": {"healthy": True, "last_checked": 0, "failures": 0},
                "recent": {"healthy": True, "last_checked": 0, "failures": 0}
            },
            "last_updated": time.time()
        }
        
        # Load cached data
        self._load_cache()
        self._load_health_state()
        
        # Start health check in the background
        self._start_health_check()
    
    def _save_cache(self):
        """Save cache to file"""
        try:
            self.cache.save_to_file(CACHE_FILE)
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    def _load_cache(self):
        """Load cache from file"""
        try:
            self.cache.load_from_file(CACHE_FILE)
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
    
    def _save_health_state(self):
        """Save API health state to file"""
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(HEALTH_FILE, 'w') as f:
                json.dump(self.api_health, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving health state: {e}")
    
    def _load_health_state(self):
        """Load API health state from file"""
        try:
            if os.path.exists(HEALTH_FILE):
                with open(HEALTH_FILE, 'r') as f:
                    data = json.load(f)
                    # Only update if the saved data isn't too old (< 15 min)
                    if time.time() - data.get("last_updated", 0) < 900:
                        self.api_health = data
                        logger.info("Loaded API health state from file")
        except Exception as e:
            logger.error(f"Error loading health state: {e}")
    
    def _start_health_check(self):
        """Start background health check task"""
        asyncio.create_task(self._health_check_loop())
    
    async def _health_check_loop(self):
        """Background task to periodically check API health"""
        while True:
            try:
                await self._check_api_health()
                self._save_health_state()
                self._save_cache()  # Also periodically save cache
            except Exception as e:
                logger.error(f"Error in health check loop: {e}")
            
            # Sleep for the health check interval
            await asyncio.sleep(HEALTH_CHECK_INTERVAL)
    
    async def _check_api_health(self):
        """Check health of all API endpoints"""
        endpoints_statuses = {}
        
        # Check each test endpoint
        for endpoint in self.HEALTH_CHECK_ENDPOINTS:
            endpoint_type = "search" if "search" in endpoint else "recent"
            healthy = await self._check_endpoint_health(endpoint)
            
            # Update endpoint status
            if healthy:
                self.api_health["endpoints"][endpoint_type]["healthy"] = True
                self.api_health["endpoints"][endpoint_type]["failures"] = 0
            else:
                self.api_health["endpoints"][endpoint_type]["failures"] += 1
                if self.api_health["endpoints"][endpoint_type]["failures"] > 2:
                    self.api_health["endpoints"][endpoint_type]["healthy"] = False
            
            self.api_health["endpoints"][endpoint_type]["last_checked"] = time.time()
            endpoints_statuses[endpoint_type] = self.api_health["endpoints"][endpoint_type]["healthy"]
        
        # Update overall status
        healthy_count = sum(1 for status in endpoints_statuses.values() if status)
        total_count = len(endpoints_statuses)
        
        if healthy_count == 0:
            self.api_health["status"] = "down"
        elif healthy_count < total_count:
            self.api_health["status"] = "degraded"
        else:
            self.api_health["status"] = "healthy"
        
        self.api_health["last_updated"] = time.time()
        
        # Report health status
        logger.info(f"DexScreener API health: {self.api_health['status']} " + 
                   f"({healthy_count}/{total_count} endpoints healthy)")
    
    async def _check_endpoint_health(self, endpoint):
        """
        Check health of a specific endpoint
        
        Args:
            endpoint: API endpoint to check
            
        Returns:
            True if endpoint is healthy, False otherwise
        """
        url = f"{self.active_base_url}{endpoint}"
        timeout = aiohttp.ClientTimeout(total=5)  # Short timeout for health checks
        
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url) as response:
                    if response.status == 200:
                        # Try to parse response to confirm it's valid
                        try:
                            data = await response.json()
                            if isinstance(data, dict):
                                return True
                        except:
                            pass
            return False
        except:
            return False
    
    async def _fallback_base_url(self):
        """Try alternative base URLs if primary is failing"""
        if self.active_base_url != self.PRIMARY_BASE_URL:
            # Try going back to primary first
            self.active_base_url = self.PRIMARY_BASE_URL
            logger.info(f"Trying primary API endpoint: {self.active_base_url}")
            return
        
        # Try alternatives
        for url in self.ALTERNATIVE_BASE_URLS:
            logger.info(f"Trying alternative API endpoint: {url}")
            self.active_base_url = url
            
            # Test this endpoint
            if await self._check_endpoint_health("/pairs/solana/recent?limit=1"):
                logger.info(f"Alternative endpoint {url} is working")
                return
        
        # If all alternatives failed, go back to primary
        self.active_base_url = self.PRIMARY_BASE_URL
        logger.warning("All API endpoints failing, reverting to primary")
    
    async def _api_request(self, endpoint_type, endpoint, params=None, circuit_necessary=True):
        """
        Make API request with full reliability features
        
        Args:
            endpoint_type: Type of endpoint (search, tokens, pairs, recent)
            endpoint: Full API endpoint path
            params: URL parameters
            circuit_necessary: Whether circuit breaker should block requests
            
        Returns:
            API response or None
        """
        # Check circuit breaker
        circuit = self.circuit_breakers.get(endpoint_type)
        if circuit_necessary and circuit and not circuit.allow_request():
            logger.warning(f"Circuit open for {endpoint_type}, skipping request")
            return None
        
        # Build cache key
        cache_key = f"{endpoint}:{json.dumps(params or {})}"
        
        # Check cache first
        cached_response = self.cache.get(cache_key)
        if cached_response is not None:
            logger.debug(f"Cache hit for {endpoint}")
            return cached_response
        
        # Check for in-flight requests (request coalescing)
        if cache_key in self.in_flight_requests:
            logger.debug(f"Coalescing with in-flight request for {endpoint}")
            try:
                # Wait for the in-flight request to complete
                return await self.in_flight_requests[cache_key]
            except Exception as e:
                logger.error(f"Error waiting for in-flight request: {e}")
                return None
        
        # Create future for this request
        future = asyncio.Future()
        self.in_flight_requests[cache_key] = future
        
        # Full URL
        url = f"{self.active_base_url}{endpoint}"
        
        # Prepare request
        timeout = aiohttp.ClientTimeout(total=DEFAULT_TIMEOUT)
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://dexscreener.com/",
            "Origin": "https://dexscreener.com"
        }
        
        # Retry logic with exponential backoff
        max_retries = MAX_RETRIES
        retry_count = 0
        last_exception = None
        
        while retry_count < max_retries:
            try:
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    start_time = time.time()
                    
                    async with session.get(url, params=params, headers=headers) as response:
                        elapsed = time.time() - start_time
                        
                        # Handle rate limiting
                        if response.status == 429:
                            # Parse retry-after header or use exponential backoff
                            retry_after = response.headers.get('retry-after')
                            wait_time = int(retry_after) if retry_after else BASE_DELAY * (2 ** retry_count)
                            wait_time = min(wait_time, MAX_DELAY)
                            
                            logger.warning(f"Rate limited for {endpoint_type}, waiting {wait_time}s")
                            await asyncio.sleep(wait_time)
                            retry_count += 1
                            continue
                        
                        # Handle successful response
                        if response.status == 200:
                            try:
                                data = await response.json()
                                
                                # Record success in circuit breaker
                                if circuit:
                                    circuit.record_success()
                                
                                # Cache the response
                                ttl = DEFAULT_CACHE_TTL
                                self.cache.set(cache_key, data, ttl=ttl)
                                
                                # Complete the future
                                if not future.done():
                                    future.set_result(data)
                                
                                return data
                            except json.JSONDecodeError:
                                logger.error(f"Invalid JSON response for {endpoint}")
                                last_exception = "Invalid JSON"
                        
                        # Server errors - retry with backoff
                        elif response.status >= 500:
                            retry_count += 1
                            wait_time = BASE_DELAY * (2 ** retry_count)
                            wait_time = min(wait_time, MAX_DELAY)
                            logger.warning(f"Server error {response.status} for {endpoint}, retry {retry_count}/{max_retries} after {wait_time}s")
                            await asyncio.sleep(wait_time)
                            continue
                        
                        # Client errors - don't retry
                        else:
                            error_text = await response.text()
                            logger.error(f"API error {response.status} for {endpoint}: {error_text[:100]}")
                            
                            # Record failure in circuit breaker
                            if circuit:
                                circuit.record_failure()
                            
                            # Try alternative URL on next request if this is a configuration issue
                            if response.status == 403 or response.status == 404:
                                asyncio.create_task(self._fallback_base_url())
                            
                            # Complete the future with an exception
                            if not future.done():
                                future.set_exception(Exception(f"API error: {response.status}"))
                            
                            return None
                
            except asyncio.TimeoutError:
                logger.warning(f"Timeout for {endpoint} after {DEFAULT_TIMEOUT}s")
                last_exception = "Timeout"
                retry_count += 1
                
                if retry_count < max_retries:
                    wait_time = BASE_DELAY * (2 ** retry_count)
                    wait_time = min(wait_time, MAX_DELAY)
                    logger.info(f"Retrying after timeout ({retry_count}/{max_retries}) in {wait_time}s")
                    await asyncio.sleep(wait_time)
            
            except Exception as e:
                logger.error(f"Error requesting {endpoint}: {e}")
                last_exception = str(e)
                retry_count += 1
                
                if retry_count < max_retries:
                    wait_time = BASE_DELAY * (2 ** retry_count)
                    wait_time = min(wait_time, MAX_DELAY)
                    logger.info(f"Retrying after error ({retry_count}/{max_retries}) in {wait_time}s")
                    await asyncio.sleep(wait_time)
        
        # All retries failed
        if circuit:
            circuit.record_failure()
        
        # Complete the future with an exception if not already done
        if not future.done():
            future.set_exception(Exception(f"All retries failed: {last_exception}"))
        
        # Remove from in-flight requests
        self.in_flight_requests.pop(cache_key, None)
        
        return None
    
    async def search_tokens(self, query):
        """
        Search for tokens by name or symbol
        
        Args:
            query: Search query
            
        Returns:
            List of token data or None
        """
        endpoint = self.SEARCH_ENDPOINT
        params = {"q": query}
        
        data = await self._api_request("search", endpoint, params)
        
        if not data or not isinstance(data, dict) or "pairs" not in data:
            return None
        
        # Extract token data from pairs
        tokens = []
        for pair in data.get("pairs", []):
            if pair.get("chainId") == "solana":  # Only Solana tokens
                base_token = {
                    "address": pair.get("baseToken", {}).get("address"),
                    "name": pair.get("baseToken", {}).get("name"),
                    "symbol": pair.get("baseToken", {}).get("symbol"),
                    "price": pair.get("priceUsd"),
                    "price_change_24h": pair.get("priceChange", {}).get("h24"),
                    "liquidity": pair.get("liquidity", {}).get("usd"),
                    "volume_24h": pair.get("volume", {}).get("h24"),
                    "created_at": pair.get("createAt"),
                    "dex_id": pair.get("dexId"),
                    "pair_address": pair.get("pairAddress"),
                    "source": "dexscreener"
                }
                tokens.append(base_token)
        
        return tokens
    
    async def get_token_by_address(self, address):
        """
        Get token by address
        
        Args:
            address: Token address
            
        Returns:
            Token data or None
        """
        endpoint = f"{self.TOKENS_ENDPOINT}/{address}"
        
        data = await self._api_request("tokens", endpoint)
        
        if not data or not isinstance(data, dict) or "pairs" not in data:
            return None
        
        # Get most liquid pair
        pairs = sorted(
            data.get("pairs", []),
            key=lambda x: x.get("liquidity", {}).get("usd", 0) or 0,
            reverse=True
        )
        
        if not pairs:
            return None
        
        pair = pairs[0]
        
        # Get token from pair
        if pair.get("baseToken", {}).get("address") == address:
            token = pair.get("baseToken", {})
        else:
            token = pair.get("quoteToken", {})
        
        token_data = {
            "address": token.get("address"),
            "name": token.get("name"),
            "symbol": token.get("symbol"),
            "price": pair.get("priceUsd"),
            "price_change_24h": pair.get("priceChange", {}).get("h24"),
            "liquidity": pair.get("liquidity", {}).get("usd"),
            "volume_24h": pair.get("volume", {}).get("h24"),
            "market_cap": pair.get("fdv"),  # Fully Diluted Valuation
            "created_at": pair.get("createAt"),
            "dex_id": pair.get("dexId"),
            "pair_address": pair.get("pairAddress"),
            "source": "dexscreener"
        }
        
        return token_data
    
    async def get_recent_pairs(self, limit=100):
        """
        Get recent pairs
        
        Args:
            limit: Maximum number of pairs
            
        Returns:
            List of pairs or None
        """
        endpoint = f"{self.RECENT_ENDPOINT}"
        params = {"limit": limit} if limit != 100 else None
        
        data = await self._api_request("recent", endpoint, params)
        
        if not data or not isinstance(data, dict) or "pairs" not in data:
            return None
        
        return data.get("pairs", [])
    
    def get_health_status(self):
        """
        Get health status of the API
        
        Returns:
            Health status dict
        """
        return self.api_health
    
    def clear_cache(self, cache_key=None):
        """
        Clear cache
        
        Args:
            cache_key: Specific cache key to clear, or None for all
            
        Returns:
            None
        """
        if cache_key:
            self.cache.remove(cache_key)
        else:
            self.cache.clear()

# Test function
async def test_enhanced_client():
    """Test the enhanced DexScreener client"""
    client = EnhancedDexScreenerClient()
    
    # Check health
    logger.info("DexScreener API health status:")
    logger.info(json.dumps(client.get_health_status(), indent=2))
    
    # Search for a token
    logger.info("Searching for 'sol'...")
    tokens = await client.search_tokens("sol")
    if tokens:
        logger.info(f"Found {len(tokens)} tokens")
        for i, token in enumerate(tokens[:3]):
            logger.info(f"{i+1}. {token.get('symbol')} - {token.get('name')} - ${token.get('price')}")
    
    # Get recent pairs
    logger.info("Getting recent pairs...")
    pairs = await client.get_recent_pairs(limit=5)
    if pairs:
        logger.info(f"Found {len(pairs)} recent pairs")
        for i, pair in enumerate(pairs[:3]):
            base_symbol = pair.get("baseToken", {}).get("symbol")
            quote_symbol = pair.get("quoteToken", {}).get("symbol")
            dex = pair.get("dexId")
            logger.info(f"{i+1}. {base_symbol}/{quote_symbol} on {dex}")
    
    await asyncio.sleep(1)  # Let background tasks complete

if __name__ == "__main__":
    asyncio.run(test_enhanced_client())