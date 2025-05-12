#!/usr/bin/env python3
"""
Enhanced API Clients

Reliable API clients with caching, retry logic, and fallbacks for the token discovery system.
"""

import os
import sys
import json
import time
import random
import logging
import asyncio
import aiohttp
from typing import Dict, List, Any, Optional, Union

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/enhanced_api_clients.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)
os.makedirs("api_cache", exist_ok=True)

# API keys from environment
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "")
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY", "")
HELIUS_API_KEY = os.environ.get("HELIUS_API_KEY", "")
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY", "")

# Circuit breaker state
CIRCUIT_BREAKERS = {
    "birdeye": {
        "failures": 0,
        "last_failure": 0,
        "open": False
    },
    "solscan": {
        "failures": 0,
        "last_failure": 0,
        "open": False
    },
    "dexscreener": {
        "failures": 0,
        "last_failure": 0,
        "open": False
    },
    "helius": {
        "failures": 0,
        "last_failure": 0,
        "open": False
    },
    "jupiter": {
        "failures": 0,
        "last_failure": 0,
        "open": False
    }
}

# Cache settings
CACHE_TTL = {
    "birdeye_trending": 300,  # 5 minutes
    "solscan_tokens": 300,    # 5 minutes
    "dexscreener_tokens": 300,  # 5 minutes
    "helius_tokens": 600,    # 10 minutes
    "jupiter_tokens": 600     # 10 minutes
}

class CircuitBreaker:
    """
    Circuit breaker pattern implementation to prevent cascading failures
    """
    
    def __init__(self, name: str, threshold: int = 5, reset_timeout: int = 300):
        """
        Initialize the circuit breaker
        
        Args:
            name: Name of the service this circuit breaker is for
            threshold: Number of failures before opening the circuit
            reset_timeout: Time in seconds before resetting the circuit
        """
        self.name = name
        self.threshold = threshold
        self.reset_timeout = reset_timeout
        self.breaker = CIRCUIT_BREAKERS.get(name, {
            "failures": 0,
            "last_failure": 0,
            "open": False
        })
    
    def failure(self):
        """Record a failure"""
        self.breaker["failures"] += 1
        self.breaker["last_failure"] = time.time()
        
        if self.breaker["failures"] >= self.threshold:
            self.breaker["open"] = True
            logger.warning(f"Circuit breaker for {self.name} is now OPEN")
    
    def success(self):
        """Record a success"""
        if self.breaker["open"]:
            # If we've waited long enough, reset the circuit
            if time.time() - self.breaker["last_failure"] > self.reset_timeout:
                self.reset()
        else:
            # Reset failure count on success
            self.breaker["failures"] = 0
    
    def reset(self):
        """Reset the circuit breaker"""
        self.breaker["failures"] = 0
        self.breaker["open"] = False
        logger.info(f"Circuit breaker for {self.name} has been reset")
    
    def is_open(self) -> bool:
        """
        Check if the circuit is open
        
        Returns:
            Whether the circuit is open
        """
        # If we've waited long enough, attempt to reset
        if self.breaker["open"] and time.time() - self.breaker["last_failure"] > self.reset_timeout:
            self.breaker["open"] = False
            logger.info(f"Circuit breaker for {self.name} has closed after timeout")
        
        return self.breaker["open"]

class ApiCache:
    """
    API response cache with TTL
    """
    
    def __init__(self, cache_dir: str = "api_cache"):
        """
        Initialize the API cache
        
        Args:
            cache_dir: Directory to store cache files
        """
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)
    
    def get(self, key: str) -> Optional[Any]:
        """
        Get a value from the cache
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        filepath = os.path.join(self.cache_dir, f"{key}.json")
        
        if not os.path.exists(filepath):
            return None
        
        try:
            with open(filepath, "r") as f:
                data = json.load(f)
            
            # Check if expired
            if "timestamp" in data and "ttl" in data:
                if time.time() - data["timestamp"] > data["ttl"]:
                    logger.debug(f"Cache for {key} has expired")
                    return None
            
            logger.debug(f"Cache hit for {key}")
            return data.get("value")
        except Exception as e:
            logger.error(f"Error reading from cache: {str(e)}")
            return None
    
    def set(self, key: str, value: Any, ttl: int = 300):
        """
        Set a value in the cache
        
        Args:
            key: Cache key
            value: Value to cache
            ttl: Time-to-live in seconds
        """
        filepath = os.path.join(self.cache_dir, f"{key}.json")
        
        try:
            with open(filepath, "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "ttl": ttl,
                    "value": value
                }, f)
            
            logger.debug(f"Cached {key} with TTL {ttl}s")
        except Exception as e:
            logger.error(f"Error writing to cache: {str(e)}")

class EnhancedApiClient:
    """
    Base class for enhanced API clients with retry logic, caching, and circuit breaker
    """
    
    def __init__(self, name: str):
        """
        Initialize the enhanced API client
        
        Args:
            name: Name of the API service
        """
        self.name = name
        self.session = None
        self.circuit_breaker = CircuitBreaker(name)
        self.cache = ApiCache()
        
        # Generate browser-like headers
        self.browser_headers = self._get_browser_headers()
    
    def _get_browser_headers(self) -> Dict[str, str]:
        """Get headers that mimic a browser"""
        user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36 Edg/113.0.1774.50",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/113.0",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.5 Safari/605.1.15",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Mozilla/5.0 (iPad; CPU OS 16_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.5 Mobile/15E148 Safari/604.1",
            "Mozilla/5.0 (iPhone; CPU iPhone OS 16_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.5 Mobile/15E148 Safari/604.1"
        ]
        
        # Select a random user agent
        user_agent = random.choice(user_agents)
        
        return {
            "User-Agent": user_agent,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-Dest": "empty",
            "Pragma": "no-cache",
            "Cache-Control": "no-cache"
        }
    
    async def ensure_session(self) -> aiohttp.ClientSession:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            # Create a session with increased timeout and connection limit
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                connector=aiohttp.TCPConnector(limit=20, ssl=False)
            )
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    async def request(
        self,
        method: str,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        params: Optional[Dict[str, Any]] = None,
        json_data: Optional[Dict[str, Any]] = None,
        cache_key: Optional[str] = None,
        cache_ttl: int = 300,
        retries: int = 3,
        delay: float = 1.0
    ) -> Optional[Any]:
        """
        Make a request with retry logic, caching, and circuit breaker
        
        Args:
            method: HTTP method (GET, POST, etc.)
            url: URL to request
            headers: HTTP headers
            params: Query parameters
            json_data: JSON data for POST requests
            cache_key: Key to use for caching (None to disable caching)
            cache_ttl: Time-to-live for cache in seconds
            retries: Number of retries for failed requests
            delay: Delay between retries in seconds
            
        Returns:
            Parsed JSON response or None if request failed
        """
        # If circuit is open, return cached result or None
        if self.circuit_breaker.is_open():
            logger.warning(f"Circuit is open for {self.name}, using cached result or failing fast")
            
            if cache_key:
                cached = self.cache.get(cache_key)
                if cached:
                    return cached
            
            return None
        
        # Check cache first
        if cache_key:
            cached = self.cache.get(cache_key)
            if cached:
                return cached
        
        # Get active session
        session = await self.ensure_session()
        
        # Add random delay to avoid rate limiting
        await asyncio.sleep(random.uniform(0.1, 0.5))
        
        # Try the request with retries
        for attempt in range(retries):
            try:
                # Add backoff for retries
                if attempt > 0:
                    # Exponential backoff with jitter
                    backoff = delay * (2 ** attempt) + random.uniform(0, 0.5)
                    logger.debug(f"Retry attempt {attempt+1}/{retries} for {url} after {backoff:.2f}s")
                    await asyncio.sleep(backoff)
                
                async with session.request(
                    method,
                    url,
                    headers=headers,
                    params=params,
                    json=json_data,
                    timeout=aiohttp.ClientTimeout(total=20)
                ) as response:
                    # Check if the request was successful
                    if response.status == 200:
                        # Parse JSON
                        result = await response.json()
                        
                        # Update circuit breaker
                        self.circuit_breaker.success()
                        
                        # Cache result
                        if cache_key:
                            self.cache.set(cache_key, result, cache_ttl)
                        
                        return result
                    elif response.status in [429, 503, 504]:
                        # Rate limit or temporary error, increase backoff
                        logger.warning(f"{self.name} API rate limited or temporary error: {response.status}")
                        continue
                    else:
                        # Other error
                        logger.warning(f"{self.name} API error {response.status}: {await response.text()}")
                        
                        # Record failure
                        self.circuit_breaker.failure()
                        
                        # For specific error codes that indicate a permanent issue, don't retry
                        if response.status in [400, 401, 403, 404, 405]:
                            logger.error(f"{self.name} API returned permanent error {response.status}, not retrying")
                            break
            except asyncio.TimeoutError:
                logger.warning(f"{self.name} API request to {url} timed out")
                # Timeout is a good reason to retry
                continue
            except Exception as e:
                logger.error(f"Error in {self.name} API request to {url}: {str(e)}")
                # Record failure
                self.circuit_breaker.failure()
        
        # If we got here, all retries failed
        logger.error(f"All retries failed for {self.name} API request to {url}")
        
        # Update circuit breaker
        self.circuit_breaker.failure()
        
        # Return cached result as fallback if available
        if cache_key:
            cached = self.cache.get(cache_key)
            if cached:
                logger.info(f"Using stale cache for {cache_key} after all retries failed")
                return cached
        
        return None

class DexScreenerApi(EnhancedApiClient):
    """
    Enhanced DexScreener API client
    """
    
    def __init__(self):
        """Initialize the DexScreener API client"""
        super().__init__("dexscreener")
        
        # Base URL
        self.base_url = "https://api.dexscreener.com/latest/dex"
        
        # Set Referer for DexScreener
        self.browser_headers["Referer"] = "https://dexscreener.com/"
        self.browser_headers["Origin"] = "https://dexscreener.com"
    
    async def get_solana_tokens(self) -> List[Dict[str, Any]]:
        """
        Get Solana tokens from DexScreener
        
        Returns:
            List of Solana tokens
        """
        url = f"{self.base_url}/tokens/solana"
        cache_key = "dexscreener_solana_tokens"
        
        response = await self.request(
            "GET",
            url,
            headers=self.browser_headers,
            cache_key=cache_key,
            cache_ttl=CACHE_TTL["dexscreener_tokens"]
        )
        
        if response and "pairs" in response:
            return response["pairs"]
        
        return []
    
    async def search_tokens(self, keyword: str) -> List[Dict[str, Any]]:
        """
        Search tokens using DexScreener
        
        Args:
            keyword: Keyword to search for
            
        Returns:
            List of matching tokens
        """
        url = f"{self.base_url}/search"
        cache_key = f"dexscreener_search_{keyword}"
        
        response = await self.request(
            "GET",
            url,
            headers=self.browser_headers,
            params={"q": keyword},
            cache_key=cache_key,
            cache_ttl=CACHE_TTL["dexscreener_tokens"]
        )
        
        if response and "pairs" in response:
            # Filter to Solana tokens
            solana_pairs = [pair for pair in response["pairs"] if pair.get("chainId") == "solana"]
            return solana_pairs
        
        return []
    
    async def get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token information from DexScreener
        
        Args:
            token_address: Token address
            
        Returns:
            Token information or None if not found
        """
        url = f"{self.base_url}/tokens/{token_address}"
        cache_key = f"dexscreener_token_{token_address}"
        
        response = await self.request(
            "GET",
            url,
            headers=self.browser_headers,
            cache_key=cache_key,
            cache_ttl=CACHE_TTL["dexscreener_tokens"]
        )
        
        if response and "pairs" in response and response["pairs"]:
            # Get the pair with highest liquidity
            solana_pairs = [pair for pair in response["pairs"] if pair.get("chainId") == "solana"]
            
            if solana_pairs:
                # Sort by liquidity and get the best pair
                best_pair = sorted(
                    solana_pairs, 
                    key=lambda x: float(x.get("liquidity", {}).get("usd", 0) or 0), 
                    reverse=True
                )[0]
                
                return best_pair
        
        return None

class BirdEyeApi(EnhancedApiClient):
    """
    Enhanced BirdEye API client
    """
    
    def __init__(self):
        """Initialize the BirdEye API client"""
        super().__init__("birdeye")
        
        # Base URL
        self.base_url = "https://public-api.birdeye.so"
        
        # Set API key
        self.api_key = BIRDEYE_API_KEY
        
        # Headers
        self.headers = {
            "X-API-KEY": self.api_key,
            **self.browser_headers
        }
    
    async def get_trending_tokens(self) -> List[Dict[str, Any]]:
        """
        Get trending tokens from BirdEye
        
        Returns:
            List of trending tokens
        """
        # First try the v2 endpoint
        url_v2 = f"{self.base_url}/public/v2/trending"
        cache_key = "birdeye_trending_tokens_v2"
        
        response_v2 = await self.request(
            "GET",
            url_v2,
            headers=self.headers,
            params={"include_buys": "true", "include_sells": "true"},
            cache_key=cache_key,
            cache_ttl=CACHE_TTL["birdeye_trending"]
        )
        
        if response_v2 and response_v2.get("success") and "data" in response_v2:
            return response_v2["data"]
        
        # Fallback to v1 endpoint
        url_v1 = f"{self.base_url}/public/tokenlist/trending_sol"
        cache_key = "birdeye_trending_tokens_v1"
        
        response_v1 = await self.request(
            "GET",
            url_v1,
            headers=self.headers,
            cache_key=cache_key,
            cache_ttl=CACHE_TTL["birdeye_trending"]
        )
        
        if response_v1 and response_v1.get("success") and "data" in response_v1:
            return response_v1["data"]
        
        # Fallback to browser-like API
        url_browser = f"{self.base_url}/defi/trending_tokens"
        cache_key = "birdeye_trending_tokens_browser"
        
        # Use browser headers with API key
        browser_headers = self.browser_headers.copy()
        browser_headers["X-API-KEY"] = self.api_key
        browser_headers["Referer"] = "https://birdeye.so/"
        browser_headers["Origin"] = "https://birdeye.so"
        
        response_browser = await self.request(
            "GET",
            url_browser,
            headers=browser_headers,
            cache_key=cache_key,
            cache_ttl=CACHE_TTL["birdeye_trending"]
        )
        
        if response_browser and isinstance(response_browser, list):
            return response_browser
        
        # If all attempts fail, return empty list
        return []
    
    async def get_token_price(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token price from BirdEye
        
        Args:
            token_address: Token address
            
        Returns:
            Token price information or None if not found
        """
        # Try the v1 price endpoint
        url = f"{self.base_url}/public/price"
        cache_key = f"birdeye_token_price_{token_address}"
        
        response = await self.request(
            "GET",
            url,
            headers=self.headers,
            params={"address": token_address},
            cache_key=cache_key,
            cache_ttl=CACHE_TTL["birdeye_trending"]
        )
        
        if response and response.get("success") and "data" in response:
            return response["data"]
        
        # Try alternate endpoint
        url_alt = f"{self.base_url}/public/token_metadata/v1/token_price/solana"
        
        response_alt = await self.request(
            "GET",
            url_alt,
            headers=self.headers,
            params={"mintAddress": token_address},
            cache_key=f"{cache_key}_alt",
            cache_ttl=CACHE_TTL["birdeye_trending"]
        )
        
        if response_alt and response_alt.get("success") and "data" in response_alt:
            return response_alt["data"]
        
        return None

class SolScanApi(EnhancedApiClient):
    """
    Enhanced SolScan API client
    """
    
    def __init__(self):
        """Initialize the SolScan API client"""
        super().__init__("solscan")
        
        # Base URL
        self.base_url = "https://api.solscan.io"
        
        # Set API key
        self.api_key = SOLSCAN_API_KEY
        
        # Set browser headers
        self.browser_headers["Referer"] = "https://solscan.io/"
        self.browser_headers["Origin"] = "https://solscan.io"
        
        # Add API key to headers if available
        if self.api_key:
            self.browser_headers["Authorization"] = f"Bearer {self.api_key}"
    
    async def get_recent_tokens(self, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Get recent tokens from SolScan
        
        Args:
            limit: Maximum number of tokens to return
            
        Returns:
            List of recent tokens
        """
        url = f"{self.base_url}/token/list"
        cache_key = f"solscan_recent_tokens_{limit}"
        
        params = {
            "sortBy": "created",
            "direction": "desc",
            "limit": limit,
            "offset": 0
        }
        
        response = await self.request(
            "GET",
            url,
            headers=self.browser_headers,
            params=params,
            cache_key=cache_key,
            cache_ttl=CACHE_TTL["solscan_tokens"]
        )
        
        if response and "data" in response:
            return response["data"]
        
        # Use alternate endpoint
        url_alt = f"{self.base_url}/tokens"
        cache_key_alt = f"solscan_tokens_alt_{limit}"
        
        response_alt = await self.request(
            "GET",
            url_alt,
            headers=self.browser_headers,
            params={"limit": limit, "offset": 0},
            cache_key=cache_key_alt,
            cache_ttl=CACHE_TTL["solscan_tokens"]
        )
        
        if response_alt and isinstance(response_alt, list):
            return response_alt
        
        return []
    
    async def get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token information from SolScan
        
        Args:
            token_address: Token address
            
        Returns:
            Token information or None if not found
        """
        url = f"{self.base_url}/token/meta"
        cache_key = f"solscan_token_{token_address}"
        
        response = await self.request(
            "GET",
            url,
            headers=self.browser_headers,
            params={"token": token_address},
            cache_key=cache_key,
            cache_ttl=CACHE_TTL["solscan_tokens"]
        )
        
        if response:
            return response
        
        # Try alternate endpoint
        url_alt = f"{self.base_url}/account/{token_address}"
        cache_key_alt = f"solscan_account_{token_address}"
        
        response_alt = await self.request(
            "GET",
            url_alt,
            headers=self.browser_headers,
            cache_key=cache_key_alt,
            cache_ttl=CACHE_TTL["solscan_tokens"]
        )
        
        if response_alt:
            return response_alt
        
        return None

class HeliusApi(EnhancedApiClient):
    """
    Enhanced Helius API client
    """
    
    def __init__(self):
        """Initialize the Helius API client"""
        super().__init__("helius")
        
        # Base URL
        self.base_url = "https://api.helius.xyz"
        
        # Set API key
        self.api_key = HELIUS_API_KEY
    
    async def get_token_activity(self, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Get token activity from Helius
        
        Args:
            limit: Maximum number of results to return
            
        Returns:
            List of token activities
        """
        if not self.api_key:
            logger.warning("Helius API key not set")
            return []
        
        url = f"{self.base_url}/v0/token-activity"
        cache_key = f"helius_token_activity_{limit}"
        
        params = {
            "api-key": self.api_key,
            "limit": limit
        }
        
        response = await self.request(
            "GET",
            url,
            headers=self.browser_headers,
            params=params,
            cache_key=cache_key,
            cache_ttl=CACHE_TTL["helius_tokens"]
        )
        
        if response and isinstance(response, list):
            return response
        
        return []
    
    async def get_token_metadata(self, token_addresses: List[str]) -> List[Dict[str, Any]]:
        """
        Get token metadata from Helius
        
        Args:
            token_addresses: List of token addresses
            
        Returns:
            List of token metadata
        """
        if not self.api_key:
            logger.warning("Helius API key not set")
            return []
        
        if not token_addresses:
            return []
        
        url = f"{self.base_url}/v0/tokens/metadata"
        cache_key = f"helius_token_metadata_{hash(tuple(sorted(token_addresses)))}"
        
        params = {
            "api-key": self.api_key,
            "mintAccounts": token_addresses
        }
        
        response = await self.request(
            "GET",
            url,
            headers=self.browser_headers,
            params=params,
            cache_key=cache_key,
            cache_ttl=CACHE_TTL["helius_tokens"]
        )
        
        if response and isinstance(response, list):
            return response
        
        return []
    
    async def get_token_balances(self, address: str) -> Optional[Dict[str, Any]]:
        """
        Get token balances for an address from Helius
        
        Args:
            address: Wallet address
            
        Returns:
            Token balances or None if not found
        """
        if not self.api_key:
            logger.warning("Helius API key not set")
            return None
        
        url = f"{self.base_url}/v0/addresses/{address}/balances"
        cache_key = f"helius_balances_{address}"
        
        params = {
            "api-key": self.api_key
        }
        
        response = await self.request(
            "GET",
            url,
            headers=self.browser_headers,
            params=params,
            cache_key=cache_key,
            cache_ttl=CACHE_TTL["helius_tokens"]
        )
        
        if response:
            return response
        
        return None

class JupiterApi(EnhancedApiClient):
    """
    Enhanced Jupiter API client
    """
    
    def __init__(self):
        """Initialize the Jupiter API client"""
        super().__init__("jupiter")
        
        # Base URLs
        self.token_url = "https://jupiter.genesysgo.net/v4/tokens"
        self.price_url = "https://price.jup.ag/v4/price"
        self.quote_url = "https://quote-api.jup.ag/v6/quote"
    
    async def get_all_tokens(self) -> List[Dict[str, Any]]:
        """
        Get all tokens from Jupiter
        
        Returns:
            List of tokens
        """
        cache_key = "jupiter_all_tokens"
        
        response = await self.request(
            "GET",
            self.token_url,
            headers=self.browser_headers,
            cache_key=cache_key,
            cache_ttl=CACHE_TTL["jupiter_tokens"]
        )
        
        if response and isinstance(response, list):
            return response
        
        return []
    
    async def get_token_price(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token price from Jupiter
        
        Args:
            token_address: Token address
            
        Returns:
            Token price information or None if not found
        """
        cache_key = f"jupiter_token_price_{token_address}"
        
        response = await self.request(
            "GET",
            self.price_url,
            headers=self.browser_headers,
            params={"ids": token_address},
            cache_key=cache_key,
            cache_ttl=CACHE_TTL["jupiter_tokens"]
        )
        
        if response and "data" in response and token_address in response["data"]:
            return response["data"][token_address]
        
        return None
    
    async def get_token_quote(
        self, 
        input_mint: str = "So11111111111111111111111111111111111111112", 
        output_mint: str = None,
        amount: str = "1000000"
    ) -> Optional[Dict[str, Any]]:
        """
        Get a quote for swapping tokens
        
        Args:
            input_mint: Input token address (default: SOL)
            output_mint: Output token address
            amount: Amount in smallest units
            
        Returns:
            Quote information or None if not found
        """
        if not output_mint:
            return None
        
        cache_key = f"jupiter_quote_{input_mint}_{output_mint}_{amount}"
        
        params = {
            "inputMint": input_mint,
            "outputMint": output_mint,
            "amount": amount
        }
        
        response = await self.request(
            "GET",
            self.quote_url,
            headers=self.browser_headers,
            params=params,
            cache_key=cache_key,
            cache_ttl=60  # Cache quotes for a shorter time
        )
        
        if response:
            return response
        
        return None

# Enhanced API manager for accessing all APIs in one place
class EnhancedApiManager:
    """
    Enhanced API manager for accessing all APIs in one place
    """
    
    def __init__(self):
        """Initialize the API manager"""
        self.dexscreener = DexScreenerApi()
        self.birdeye = BirdEyeApi()
        self.solscan = SolScanApi()
        self.helius = HeliusApi()
        self.jupiter = JupiterApi()
    
    async def close(self):
        """Close all API clients"""
        await asyncio.gather(
            self.dexscreener.close(),
            self.birdeye.close(),
            self.solscan.close(),
            self.helius.close(),
            self.jupiter.close()
        )
    
    async def health_check(self) -> Dict[str, str]:
        """
        Check the health of all APIs
        
        Returns:
            Dictionary of API health status
        """
        health = {}
        
        # Check DexScreener
        dexscreener_tokens = await self.dexscreener.get_solana_tokens()
        health["dexscreener"] = "healthy" if dexscreener_tokens else "failing"
        
        # Check BirdEye
        birdeye_tokens = await self.birdeye.get_trending_tokens()
        health["birdeye"] = "healthy" if birdeye_tokens else "failing"
        
        # Check SolScan
        solscan_tokens = await self.solscan.get_recent_tokens(limit=5)
        health["solscan"] = "healthy" if solscan_tokens else "failing"
        
        # Check Helius
        helius_activities = await self.helius.get_token_activity(limit=5)
        health["helius"] = "healthy" if helius_activities else "failing"
        
        # Check Jupiter
        jupiter_quote = await self.jupiter.get_token_quote()
        health["jupiter"] = "healthy" if jupiter_quote else "failing"
        
        return health

async def test_api_clients():
    """Test API clients"""
    # Create API manager
    api_manager = EnhancedApiManager()
    
    try:
        # Check API health
        health = await api_manager.health_check()
        
        print("\nAPI Health Check:")
        for api, status in health.items():
            status_emoji = "✅" if status == "healthy" else "❌"
            print(f"{status_emoji} {api}: {status}")
        
        # Try to get tokens from each API
        print("\nTesting API calls:")
        
        # DexScreener
        print("\nDexScreener:")
        dexscreener_tokens = await api_manager.dexscreener.get_solana_tokens()
        print(f"Found {len(dexscreener_tokens)} tokens from DexScreener")
        
        if dexscreener_tokens:
            print("Sample token:")
            print(json.dumps(dexscreener_tokens[0], indent=2))
        
        # BirdEye
        print("\nBirdEye:")
        birdeye_tokens = await api_manager.birdeye.get_trending_tokens()
        print(f"Found {len(birdeye_tokens)} trending tokens from BirdEye")
        
        if birdeye_tokens:
            print("Sample token:")
            print(json.dumps(birdeye_tokens[0], indent=2))
        
        # SolScan
        print("\nSolScan:")
        solscan_tokens = await api_manager.solscan.get_recent_tokens(limit=5)
        print(f"Found {len(solscan_tokens)} recent tokens from SolScan")
        
        if solscan_tokens:
            print("Sample token:")
            print(json.dumps(solscan_tokens[0], indent=2))
        
        # Helius
        print("\nHelius:")
        helius_activities = await api_manager.helius.get_token_activity(limit=5)
        print(f"Found {len(helius_activities)} token activities from Helius")
        
        if helius_activities:
            print("Sample activity:")
            print(json.dumps(helius_activities[0], indent=2))
        
        # Jupiter
        print("\nJupiter:")
        jupiter_tokens = await api_manager.jupiter.get_all_tokens()
        print(f"Found {len(jupiter_tokens)} tokens from Jupiter")
        
        if jupiter_tokens:
            print("Sample token:")
            print(json.dumps(jupiter_tokens[0], indent=2))
            
    finally:
        # Close all API clients
        await api_manager.close()

if __name__ == "__main__":
    asyncio.run(test_api_clients())