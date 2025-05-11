"""
Enhanced DexScreener API Client

This module provides an enhanced DexScreener API client with:
1. Circuit breaker pattern for API reliability
2. Advanced retry logic with exponential backoff
3. Request coalescing to reduce API calls
4. LRU cache with TTL for efficient caching
5. Detailed API health monitoring
"""

import os
import json
import time
import logging
import aiohttp
import asyncio
from typing import Dict, List, Any, Optional, Set, Tuple
from datetime import datetime, timedelta
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from collections import OrderedDict

from api_health_monitor import get_api_health_monitor, ApiStatus

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('enhanced_dexscreener_api.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Constants
MAX_CACHE_SIZE = 500
CACHE_TTL = 600  # 10 minutes in seconds
CIRCUIT_BREAKER_THRESHOLD = 3
CIRCUIT_BREAKER_TIMEOUT = 300  # 5 minutes in seconds
RETRY_MAX_ATTEMPTS = 5
RETRY_WAIT_MIN = 1
RETRY_WAIT_MAX = 15
DEFAULT_RATE_LIMIT = 2  # Max requests per second
DEFAULT_BURST_LIMIT = 5  # Max burst requests

class EnhancedDexScreenerClient:
    """
    Enhanced DexScreener API client with circuit breaker pattern
    and advanced caching.
    """
    
    def __init__(self):
        """Initialize the enhanced DexScreener API client"""
        self.base_url = "https://api.dexscreener.com/latest/dex"
        self.session = None
        
        # Cache with TTL implementation using OrderedDict
        self.cache = OrderedDict()
        self.cache_ttl = {}
        
        # Circuit breaker state (closed = working, open = failing)
        self.circuit_state = "closed"
        self.failure_count = 0
        self.last_failure_time = 0
        
        # Rate limiting
        self.last_request_time = 0
        self.request_times = []
        self.rate_limit = DEFAULT_RATE_LIMIT
        self.burst_limit = DEFAULT_BURST_LIMIT
        
        # API Health Monitoring
        self.api_monitor = get_api_health_monitor()
        
        # Call ID for request coalescing
        self.current_calls = {}
        self.call_results = {}
        
        # Load cache from file if it exists
        self._load_cache()
        
        # Import circuit breaker state if it exists
        self._load_circuit_state()
        
        logger.info(f"DexScreener API health: {self._get_api_status()}")
    
    def _load_cache(self):
        """Load cache from file"""
        try:
            cache_file = "data/dexscreener_cache.json"
            if os.path.exists(cache_file):
                with open(cache_file, "r") as f:
                    cache_data = json.load(f)
                
                # Convert to OrderedDict
                for key, value in cache_data.items():
                    # Skip expired entries
                    if time.time() - value["timestamp"] > CACHE_TTL:
                        continue
                    
                    self.cache[key] = value["data"]
                    self.cache_ttl[key] = value["timestamp"]
                
                logger.info(f"Loaded {len(self.cache)} items from cache file")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
    
    def _save_cache(self):
        """Save cache to file"""
        try:
            # Create data directory if it doesn't exist
            os.makedirs("data", exist_ok=True)
            
            # Create cache data with TTL
            cache_data = {}
            for key, value in self.cache.items():
                cache_data[key] = {
                    "data": value,
                    "timestamp": self.cache_ttl.get(key, time.time())
                }
            
            # Save to file
            with open("data/dexscreener_cache.json", "w") as f:
                json.dump(cache_data, f)
            
            logger.debug(f"Saved {len(cache_data)} items to cache file")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    def _load_circuit_state(self):
        """Load circuit breaker state from file"""
        try:
            state_file = "data/dexscreener_circuit.json"
            if os.path.exists(state_file):
                with open(state_file, "r") as f:
                    state_data = json.load(f)
                
                self.circuit_state = state_data.get("state", "closed")
                self.failure_count = state_data.get("failures", 0)
                self.last_failure_time = state_data.get("last_failure", 0)
                
                # Auto-reset circuit if timeout has passed
                if self.circuit_state == "open" and time.time() - self.last_failure_time > CIRCUIT_BREAKER_TIMEOUT:
                    logger.info("Circuit breaker timeout expired, resetting to half-open")
                    self.circuit_state = "half-open"
                
                logger.info(f"Loaded API health state from file")
        except Exception as e:
            logger.error(f"Error loading circuit state: {e}")
    
    def _save_circuit_state(self):
        """Save circuit breaker state to file"""
        try:
            # Create data directory if it doesn't exist
            os.makedirs("data", exist_ok=True)
            
            # Save circuit state
            state_data = {
                "state": self.circuit_state,
                "failures": self.failure_count,
                "last_failure": self.last_failure_time
            }
            
            # Save to file
            with open("data/dexscreener_circuit.json", "w") as f:
                json.dump(state_data, f)
            
            logger.debug("Saved circuit breaker state to file")
        except Exception as e:
            logger.error(f"Error saving circuit state: {e}")
    
    def _get_api_status(self) -> str:
        """Get API status as string for logging"""
        api_health = self.api_monitor.get_api_health("dexscreener")
        healthy_endpoints = api_health.get("healthy_endpoints", 0)
        total_endpoints = api_health.get("total_endpoints", 0)
        status = api_health.get("status", "unknown")
        
        return f"{status} ({healthy_endpoints}/{total_endpoints} endpoints healthy)"
    
    def _update_circuit_breaker(self, success: bool):
        """Update circuit breaker state based on request success/failure"""
        if success:
            # Reset failure count on success
            if self.circuit_state == "half-open":
                logger.info("Request succeeded in half-open state, closing circuit")
                self.circuit_state = "closed"
            
            self.failure_count = 0
        else:
            # Increment failure count on failure
            self.failure_count += 1
            self.last_failure_time = time.time()
            
            # Open circuit if threshold reached
            if self.circuit_state == "closed" and self.failure_count >= CIRCUIT_BREAKER_THRESHOLD:
                logger.warning(f"Circuit breaker threshold reached ({self.failure_count} failures), opening circuit")
                self.circuit_state = "open"
            
            # Keep circuit open on failure in half-open state
            elif self.circuit_state == "half-open":
                logger.warning("Request failed in half-open state, keeping circuit open")
                self.circuit_state = "open"
        
        # Save circuit state
        self._save_circuit_state()
    
    def _is_circuit_closed(self) -> bool:
        """Check if circuit is closed (requests allowed)"""
        # Auto-reset circuit if timeout has passed
        if self.circuit_state == "open" and time.time() - self.last_failure_time > CIRCUIT_BREAKER_TIMEOUT:
            logger.info("Circuit breaker timeout expired, resetting to half-open")
            self.circuit_state = "half-open"
            self._save_circuit_state()
        
        # Allow requests if circuit is closed or half-open
        return self.circuit_state in ["closed", "half-open"]
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """Get value from cache with TTL check"""
        # Check if key exists in cache
        if key not in self.cache:
            return None
        
        # Check if item has expired
        if key in self.cache_ttl:
            if time.time() - self.cache_ttl[key] > CACHE_TTL:
                # Remove expired item
                del self.cache[key]
                del self.cache_ttl[key]
                return None
        
        # Move to end of OrderedDict to mark as recently used
        value = self.cache.pop(key)
        self.cache[key] = value
        
        return value
    
    def _set_in_cache(self, key: str, value: Any):
        """Set value in cache with TTL"""
        # Enforce cache size limit (LRU eviction)
        while len(self.cache) >= MAX_CACHE_SIZE:
            # Remove oldest item (first in OrderedDict)
            oldest = next(iter(self.cache))
            del self.cache[oldest]
            if oldest in self.cache_ttl:
                del self.cache_ttl[oldest]
        
        # Set value and timestamp
        self.cache[key] = value
        self.cache_ttl[key] = time.time()
        
        # Periodically save cache to file (with low frequency)
        if len(self.cache) % 50 == 0:
            self._save_cache()
    
    async def ensure_session(self) -> aiohttp.ClientSession:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session is not None and not self.session.closed:
            await self.session.close()
        self._save_cache()
    
    async def _apply_rate_limit(self):
        """Apply rate limiting to API requests"""
        now = time.time()
        
        # Remove request times older than 1 second
        self.request_times = [t for t in self.request_times if now - t < 1.0]
        
        # Check if we've exceeded the rate limit
        if len(self.request_times) >= self.rate_limit:
            # Calculate sleep time to stay within rate limit
            oldest_request = min(self.request_times)
            sleep_time = max(0, 1.0 - (now - oldest_request))
            
            if sleep_time > 0:
                logger.debug(f"Rate limiting: sleeping for {sleep_time:.2f} seconds")
                await asyncio.sleep(sleep_time)
                now = time.time()  # Update time after sleep
        
        # Record this request time
        self.request_times.append(now)
        self.last_request_time = now
    
    @retry(
        retry=retry_if_exception_type((aiohttp.ClientError, asyncio.TimeoutError)),
        stop=stop_after_attempt(RETRY_MAX_ATTEMPTS),
        wait=wait_exponential(multiplier=1, min=RETRY_WAIT_MIN, max=RETRY_WAIT_MAX)
    )
    async def _request(self, endpoint: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Make an API request with retry logic and circuit breaker pattern
        
        Args:
            endpoint: API endpoint (without base URL)
            params: Query parameters
        
        Returns:
            API response as dictionary
        
        Raises:
            Exception: If request fails after retries or circuit is open
        """
        # Check if circuit is closed
        if not self._is_circuit_closed():
            raise Exception(f"Circuit breaker is open for DexScreener API, requests are blocked for {CIRCUIT_BREAKER_TIMEOUT} seconds")
        
        # Create cache key
        cache_key = f"{endpoint}:{json.dumps(params) if params else ''}"
        
        # Check if result is in request coalescing map
        call_key = f"{time.time():.0f}:{cache_key}"
        if cache_key in self.current_calls:
            # Wait for other request to complete
            existing_call = self.current_calls[cache_key]
            logger.debug(f"Request coalescing: waiting for result of {existing_call}")
            
            # Wait for result with timeout
            start_time = time.time()
            while existing_call in self.call_results:
                await asyncio.sleep(0.1)
                if time.time() - start_time > 10:  # 10 second timeout
                    break
            
            # Return result if available
            if existing_call in self.call_results:
                result = self.call_results[existing_call]
                del self.call_results[existing_call]
                return result
        
        # Register this call for coalescing
        self.current_calls[cache_key] = call_key
        
        # Check if result is in cache
        cached_result = self._get_from_cache(cache_key)
        if cached_result is not None:
            logger.debug(f"Cache hit for {endpoint}")
            
            # Unregister call and return result
            if cache_key in self.current_calls:
                del self.current_calls[cache_key]
            
            return cached_result
        
        # Apply rate limiting
        await self._apply_rate_limit()
        
        # Make request
        session = await self.ensure_session()
        start_time = time.time()
        success = False
        result = None
        
        try:
            async with session.get(f"{self.base_url}/{endpoint}", params=params, timeout=15) as response:
                # Check if response is successful
                response.raise_for_status()
                
                # Parse response
                result = await response.json()
                
                # Update API health monitor
                endpoint_name = "recent" if "recent" in endpoint else "search"
                self.api_monitor.update_endpoint_health(
                    api="dexscreener", 
                    endpoint=endpoint_name, 
                    healthy=True,
                    response_time=time.time() - start_time
                )
                
                # Update circuit breaker
                success = True
                self._update_circuit_breaker(success=True)
                
                # Cache result
                self._set_in_cache(cache_key, result)
                
                # Unregister call
                if cache_key in self.current_calls:
                    del self.current_calls[cache_key]
                
                return result
                
        except Exception as e:
            # Update API health monitor
            endpoint_name = "recent" if "recent" in endpoint else "search"
            self.api_monitor.update_endpoint_health(
                api="dexscreener", 
                endpoint=endpoint_name, 
                healthy=False
            )
            
            # Update circuit breaker
            self._update_circuit_breaker(success=False)
            
            # Unregister call
            if cache_key in self.current_calls:
                del self.current_calls[cache_key]
            
            logger.error(f"DexScreener API request failed ({endpoint}): {e}")
            raise
    
    async def get_recent_pairs(self, chain: str = "solana", count: int = 20) -> List[Dict[str, Any]]:
        """
        Get recent trading pairs from DexScreener
        
        Args:
            chain: Blockchain to search (default: solana)
            count: Number of pairs to return (default: 20)
        
        Returns:
            List of trading pairs
        """
        # Limit count to reasonable values
        count = max(1, min(100, count))
        
        # Make request
        response = await self._request(f"recent/{chain}")
        
        # Extract pairs data
        pairs = response.get("pairs", [])
        
        # Limit to requested count
        return pairs[:count]
    
    async def search_tokens(self, query: str, chain: str = "solana") -> List[Dict[str, Any]]:
        """
        Search for tokens by query
        
        Args:
            query: Search term
            chain: Blockchain to search (default: solana)
        
        Returns:
            List of matching tokens
        """
        # Make request
        params = {
            "q": query
        }
        response = await self._request("search", params=params)
        
        # Extract pairs data
        pairs = []
        for pair in response.get("pairs", []):
            # Filter by chain
            if pair.get("chainId") == chain:
                pairs.append(pair)
        
        return pairs