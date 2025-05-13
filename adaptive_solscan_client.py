#!/usr/bin/env python3
"""
Adaptive SolScan API Client

This module provides a self-healing SolScan API client that automatically
discovers and adapts to API endpoint changes and Cloudflare restrictions.

Key features:
1. Automatic endpoint discovery and adaptation
2. Built-in circuit breaker pattern
3. Response caching
4. Exponential backoff for rate limits
5. Self-recovering from API failures
6. Cloudflare bypass techniques
7. Multiple alternative endpoints for SolScan data
"""

import os
import json
import time
import logging
import asyncio
import aiohttp
import random
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("solscan_client.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("adaptive_solscan_client")

# Constants
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY", "")
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "")
HELIUS_API_KEY = os.environ.get("HELIUS_API_KEY", "")
CACHE_DIR = "solscan_cache"
CACHE_FILE = os.path.join(CACHE_DIR, "solscan_cache.json")
CACHE_TTL = 3600  # 1 hour in seconds
MAX_RETRIES = 5
RETRY_DELAY = 2  # Initial retry delay in seconds
CIRCUIT_BREAKER_WINDOW = 600  # 10 minutes in seconds
CIRCUIT_BREAKER_THRESHOLD = 5  # Number of failures before opening circuit
CIRCUIT_BREAKER_RESET_TIMEOUT = 300  # 5 minutes in seconds
USE_ALTERNATIVE_SOURCES = True  # Enable alternative data sources when primary fails

# API Base URLs and Endpoints
PRIMARY_API_URL = "https://api.solscan.io"
ALTERNATIVE_API_URLS = [
    "https://public-api.solscan.io",
    "https://solscan.io/api",
    "https://api.solscan.io/v1",
    "https://pro-api.solscan.io",
    "https://pro-api.solscan.io/v1"
]

# Alternative data sources for SolScan data
ALTERNATIVE_DATA_SOURCES = {
    "token_info": "https://api.helius.xyz/v0/tokens-metadata?api-key={api_key}", 
    "token_holders": "https://api.birdeye.so/api/v2/defi/token_holders?address={token_address}&offset=0&limit=20",
    "token_price": "https://api.birdeye.so/api/v2/defi/price?address={token_address}"
}

# Ensure cache directory exists
os.makedirs(CACHE_DIR, exist_ok=True)

class AdaptiveSolScanClient:
    """
    Self-healing SolScan API client that automatically adapts to API changes
    and bypasses Cloudflare restrictions.
    """
    
    def __init__(self):
        """Initialize the adaptive SolScan client"""
        self.session = None
        self.cache = {}
        self.circuit_breaker_state = {
            "is_open": False,
            "failure_count": 0,
            "last_failure_time": 0,
            "last_success_time": 0,
            "reset_timeout": CIRCUIT_BREAKER_RESET_TIMEOUT,
        }
        self.current_api_url = PRIMARY_API_URL
        self.endpoints = {
            "token_info": "/token/meta",
            "token_holders": "/token/holders",
            "token_txs": "/token/txs",
            "account_tokens": "/account/tokens"
        }
        # Use a variety of user agents to bypass Cloudflare
        self.user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/112.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.5 Safari/605.1.15",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/113.0",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/112.0.0.0 Safari/537.36",
            "Mozilla/5.0 (iPhone; CPU iPhone OS 16_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1",
            "Mozilla/5.0 (iPad; CPU OS 16_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/112.0.0.0 Safari/537.36 Edg/112.0.1722.48",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/112.0.0.0 Safari/537.36"
        ]
        
        self.headers = {
            "User-Agent": random.choice(self.user_agents),
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Origin": "https://solscan.io",
            "Referer": "https://solscan.io/",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-site",
            "DNT": "1",
            "Connection": "keep-alive"
        }
        
        if SOLSCAN_API_KEY:
            self.headers["X-API-KEY"] = SOLSCAN_API_KEY
        
        self._load_cache()
    
    def _load_cache(self) -> None:
        """Load cache from file"""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, "r") as f:
                    cache_data = json.load(f)
                    self.cache = cache_data
                    logger.info(f"Loaded {len(self.cache)} items from cache")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.cache = {}
    
    def _save_cache(self) -> None:
        """Save cache to file"""
        try:
            with open(CACHE_FILE, "w") as f:
                json.dump(self.cache, f)
                logger.info(f"Saved {len(self.cache)} items to cache")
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
            cache_entry = self.cache[key]
            if time.time() < cache_entry["expiry"]:
                logger.debug(f"Cache hit for {key}")
                return cache_entry["value"]
        return None
    
    def _add_to_cache(self, key: str, value: Any) -> None:
        """
        Add a value to cache.
        
        Args:
            key: Cache key
            value: Value to cache
        """
        self.cache[key] = {
            "value": value,
            "expiry": time.time() + CACHE_TTL
        }
        logger.debug(f"Added {key} to cache")
        
        # Periodically save cache to disk
        if random.random() < 0.1:  # ~10% chance on each cache update
            self._save_cache()
    
    def _open_circuit_breaker(self) -> None:
        """Open the circuit breaker"""
        self.circuit_breaker_state["is_open"] = True
        self.circuit_breaker_state["last_failure_time"] = time.time()
        logger.warning("Circuit breaker opened")
    
    def _check_circuit_breaker(self) -> bool:
        """
        Check if circuit breaker is open.
        
        Returns:
            True if circuit is closed (requests allowed), False if open
        """
        # If circuit is open, check if reset timeout has elapsed
        if self.circuit_breaker_state["is_open"]:
            elapsed = time.time() - self.circuit_breaker_state["last_failure_time"]
            if elapsed > self.circuit_breaker_state["reset_timeout"]:
                logger.info("Circuit breaker reset timeout elapsed, allowing request")
                self.circuit_breaker_state["is_open"] = False
                self.circuit_breaker_state["failure_count"] = 0
                return True
            return False
        return True
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(headers=self.headers)
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def _rotate_api_url(self) -> None:
        """Rotate to a different API URL"""
        available_urls = ALTERNATIVE_API_URLS + [PRIMARY_API_URL]
        # Filter out the current URL
        available_urls = [url for url in available_urls if url != self.current_api_url]
        if available_urls:
            self.current_api_url = random.choice(available_urls)
            logger.info(f"Rotated to API URL: {self.current_api_url}")
    
    async def _try_alternative_source(self, endpoint_type: str, params: Dict[str, Any]) -> Optional[Any]:
        """
        Try to get data from alternative sources when SolScan API fails.
        
        Args:
            endpoint_type: Type of endpoint
            params: Parameters for the request
            
        Returns:
            Response data from alternative source or None on failure
        """
        if not USE_ALTERNATIVE_SOURCES:
            logger.warning("Alternative sources are disabled, not attempting fallback")
            return None
            
        try:
            logger.info(f"🔄 Trying alternative source for {endpoint_type}")
            logger.info(f"Parameters for request: {params}")
            
            # Get alternative source URL
            if endpoint_type not in ALTERNATIVE_DATA_SOURCES:
                logger.warning(f"❌ No alternative source available for {endpoint_type}")
                return None
                
            logger.info(f"Found alternative source mapping for {endpoint_type}")
                
            alt_url = ALTERNATIVE_DATA_SOURCES[endpoint_type]
            
            # For token info endpoint
            if endpoint_type == "token_info" and "token" in params:
                token_address = params["token"]
                url = alt_url.format(api_key=HELIUS_API_KEY)
                
                # Get from Helius
                await self.ensure_session()
                
                # Rotate user agent
                self.headers["User-Agent"] = random.choice(self.user_agents)
                self.session.headers.update(self.headers)
                
                alt_params = {"mintAccounts": [token_address]}
                
                async with self.session.post(url, json=alt_params, timeout=10) as response:
                    if response.status == 200:
                        result = await response.json()
                        
                        if result and len(result) > 0:
                            # Transform to SolScan format
                            token_data = result[0] if isinstance(result, list) else result
                            
                            # Create SolScan-like response
                            transformed_data = {
                                "lamports": 0,
                                "ownerProgram": token_data.get("programId", ""),
                                "rentEpoch": 0,
                                "address": token_address,
                                "name": token_data.get("name", ""),
                                "symbol": token_data.get("symbol", ""),
                                "decimals": token_data.get("decimals", 0),
                                "tokenSupply": token_data.get("supply", 0),
                                "website": token_data.get("metadataUri", ""),
                                "twitter": "",
                                "coingeckoId": "",
                                "imageUrl": token_data.get("image", ""),
                                "metadata": token_data
                            }
                            
                            logger.info(f"✅ Successfully retrieved token info from Helius alternative source")
                            return transformed_data
            
            # For token price endpoint
            elif endpoint_type == "token_price" and "token" in params:
                token_address = params["token"]
                url = alt_url.format(token_address=token_address)
                
                # Add BirdEye API key header
                if BIRDEYE_API_KEY:
                    self.headers["x-api-key"] = BIRDEYE_API_KEY
                    
                await self.ensure_session()
                self.session.headers.update(self.headers)
                
                # Make the request to BirdEye
                async with self.session.get(url, timeout=10) as response:
                    if response.status == 200:
                        result = await response.json()
                        
                        if result and "data" in result and "value" in result["data"]:
                            price = result["data"]["value"]
                            logger.info(f"✅ Successfully retrieved token price from BirdEye alternative source: {price}")
                            
                            # Create SolScan-like response
                            transformed_data = {
                                "price": price,
                                "sources": ["birdeye_alternative"],
                                "lastUpdatedAt": int(time.time())
                            }
                            
                            return transformed_data
                            
            # For token holders endpoint
            elif endpoint_type == "token_holders" and "token" in params:
                token_address = params["token"]
                url = alt_url.format(token_address=token_address)
                
                # Add BirdEye API key header
                if BIRDEYE_API_KEY:
                    self.headers["x-api-key"] = BIRDEYE_API_KEY
                    
                await self.ensure_session()
                self.session.headers.update(self.headers)
                
                # Make the request to BirdEye
                async with self.session.get(url, timeout=10) as response:
                    if response.status == 200:
                        result = await response.json()
                        
                        if result and "data" in result and "items" in result["data"]:
                            holders = result["data"]["items"]
                            logger.info(f"✅ Successfully retrieved {len(holders)} token holders from BirdEye alternative source")
                            
                            # Transform to SolScan format
                            transformed_holders = []
                            for holder in holders:
                                transformed_holder = {
                                    "address": holder.get("address", ""),
                                    "amount": holder.get("amount", 0),
                                    "percentage": holder.get("percentage", 0) * 100  # Convert decimal to percentage
                                }
                                transformed_holders.append(transformed_holder)
                            
                            return {
                                "data": transformed_holders,
                                "success": True
                            }
            
            logger.warning(f"Alternative source attempt failed for {endpoint_type}")
            return None
                
        except Exception as e:
            logger.error(f"Error trying alternative source for {endpoint_type}: {e}")
            return None
    
    async def _make_request(self, endpoint_type: str, url: str, params: Dict[str, Any] = None, method: str = "GET") -> Optional[Any]:
        """
        Make a request to the SolScan API.
        
        Args:
            endpoint_type: Type of endpoint
            url: API URL
            params: Query parameters
            method: HTTP method
            
        Returns:
            Response data or None on failure
        """
        # Check if circuit breaker is open
        if not self._check_circuit_breaker():
            logger.warning(f"Circuit breaker open, skipping request to {endpoint_type}")
            return None
        
        # Check cache first
        cache_key = f"{endpoint_type}:{url}:{json.dumps(params or {})}"
        cached_result = self._get_from_cache(cache_key)
        if cached_result is not None:
            return cached_result
        
        await self.ensure_session()
        
        # Try with multiple retries and exponential backoff
        retry_count = 0
        max_retries = MAX_RETRIES
        delay = RETRY_DELAY
        
        while retry_count < max_retries:
            try:
                # Rotate user agent for each request attempt to bypass Cloudflare
                self.headers["User-Agent"] = random.choice(self.user_agents)
                self.session.headers.update(self.headers)
                
                logger.debug(f"Making {method} request to {url} with User-Agent: {self.headers['User-Agent']}")
                
                # Different handling for GET vs POST
                if method.upper() == "GET":
                    async with self.session.get(url, params=params, timeout=10) as response:
                        # Check if we're getting a Cloudflare challenge
                        if response.status == 403 or response.status == 503:
                            logger.warning(f"Received status {response.status}, possible Cloudflare challenge")
                            
                            # Try with a different API URL
                            await self._rotate_api_url()
                            
                            # Increase delay for next retry
                            retry_count += 1
                            delay = delay * 2  # Exponential backoff
                            await asyncio.sleep(delay)
                            continue
                        
                        if response.status == 200:
                            result = await response.json()
                            
                            # Reset circuit breaker state on success
                            self.circuit_breaker_state["failure_count"] = 0
                            self.circuit_breaker_state["last_success_time"] = time.time()
                            
                            # Cache the result
                            self._add_to_cache(cache_key, result)
                            
                            return result
                        else:
                            logger.error(f"Error response from {endpoint_type}: {response.status}")
                            
                            # Increment failure count for circuit breaker
                            self.circuit_breaker_state["failure_count"] += 1
                            if self.circuit_breaker_state["failure_count"] >= CIRCUIT_BREAKER_THRESHOLD:
                                self._open_circuit_breaker()
                                return None
                            
                            # Retry with backoff
                            retry_count += 1
                            delay = delay * 2  # Exponential backoff
                            await asyncio.sleep(delay)
                            continue
                else:  # POST
                    # For POST requests, also add additional headers to mimic browser behavior
                    self.headers["Content-Type"] = "application/json"
                    self.session.headers.update(self.headers)
                    async with self.session.post(url, json=params, timeout=10) as response:
                        # Similar logic for POST requests
                        if response.status == 403 or response.status == 503:
                            logger.warning(f"Received status {response.status}, possible Cloudflare challenge")
                            await self._rotate_api_url()
                            retry_count += 1
                            delay = delay * 2
                            await asyncio.sleep(delay)
                            continue
                        
                        if response.status == 200:
                            result = await response.json()
                            self.circuit_breaker_state["failure_count"] = 0
                            self.circuit_breaker_state["last_success_time"] = time.time()
                            self._add_to_cache(cache_key, result)
                            return result
                        else:
                            logger.error(f"Error response from {endpoint_type}: {response.status}")
                            self.circuit_breaker_state["failure_count"] += 1
                            if self.circuit_breaker_state["failure_count"] >= CIRCUIT_BREAKER_THRESHOLD:
                                self._open_circuit_breaker()
                                return None
                            retry_count += 1
                            delay = delay * 2
                            await asyncio.sleep(delay)
                            continue
                            
            except asyncio.TimeoutError:
                logger.warning(f"Timeout error for {endpoint_type}, retry {retry_count+1}/{max_retries}")
                retry_count += 1
                delay = delay * 2
                await asyncio.sleep(delay)
                continue
                
            except Exception as e:
                logger.error(f"Error making request to {endpoint_type}: {e}")
                retry_count += 1
                delay = delay * 2
                await asyncio.sleep(delay)
                continue
                
        logger.error(f"❌ Failed to make request to {endpoint_type} after {max_retries} retries")
        
        # Try alternative source as a last resort
        if params:
            logger.info(f"🔄 Trying alternative source for {endpoint_type} after SolScan API failed")
            logger.info(f"Parameters: {params}")
            
            # Call the alternative source method
            alt_result = await self._try_alternative_source(endpoint_type, params)
            
            if alt_result:
                logger.info(f"✅ Successfully used alternative source for {endpoint_type}")
                logger.info(f"Alternative result: {alt_result}")
                return alt_result
            else:
                logger.error(f"❌ Alternative source for {endpoint_type} also failed")
                
        return None
    
    async def get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token information from SolScan.
        
        Args:
            token_address: Token address
            
        Returns:
            Token information or None on failure
        """
        endpoint_type = "token_info"
        endpoint = self.endpoints[endpoint_type]
        url = f"{self.current_api_url}{endpoint}"
        params = {"token": token_address}
        
        result = await self._make_request(endpoint_type, url, params)
        return result
    
    async def get_token_holders(self, token_address: str, limit: int = 20, offset: int = 0) -> Optional[List[Dict[str, Any]]]:
        """
        Get token holders from SolScan.
        
        Args:
            token_address: Token address
            limit: Maximum number of holders to return
            offset: Offset for pagination
            
        Returns:
            List of token holders or None on failure
        """
        endpoint_type = "token_holders"
        endpoint = self.endpoints[endpoint_type]
        url = f"{self.current_api_url}{endpoint}"
        params = {"token": token_address, "limit": limit, "offset": offset}
        
        result = await self._make_request(endpoint_type, url, params)
        if result and "data" in result:
            return result["data"]
        return None
    
    async def get_token_transactions(self, token_address: str, limit: int = 20, offset: int = 0) -> Optional[List[Dict[str, Any]]]:
        """
        Get token transactions from SolScan.
        
        Args:
            token_address: Token address
            limit: Maximum number of transactions to return
            offset: Offset for pagination
            
        Returns:
            List of token transactions or None on failure
        """
        endpoint_type = "token_txs"
        endpoint = self.endpoints[endpoint_type]
        url = f"{self.current_api_url}{endpoint}"
        params = {"token": token_address, "limit": limit, "offset": offset}
        
        result = await self._make_request(endpoint_type, url, params)
        if result and "data" in result:
            return result["data"]
        return None
    
    async def get_account_tokens(self, account_address: str) -> Optional[List[Dict[str, Any]]]:
        """
        Get tokens owned by an account from SolScan.
        
        Args:
            account_address: Account address
            
        Returns:
            List of tokens owned by the account or None on failure
        """
        endpoint_type = "account_tokens"
        endpoint = self.endpoints[endpoint_type]
        url = f"{self.current_api_url}{endpoint}"
        params = {"account": account_address}
        
        result = await self._make_request(endpoint_type, url, params)
        return result
    
    async def find_new_tokens(self, max_age_hours: int = 48, keywords: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Find new tokens from on-chain data.
        SolScan doesn't have a direct endpoint for this, so we'll simulate by
        querying recent transactions and extracting tokens.
        
        Args:
            max_age_hours: Maximum age of tokens in hours
            keywords: Optional list of keywords to filter tokens
            
        Returns:
            List of new tokens
        """
        # This is a placeholder implementation
        # In a real implementation, we would need to parse on-chain data
        # from transactions to identify newly created tokens
        logger.info("SolScan doesn't provide direct new token discovery, using alternative method")
        
        # For demonstration, return an empty list
        # In production, you'd implement token discovery logic here
        return []

# Global client instance for singleton pattern
solscan_client = AdaptiveSolScanClient()

async def test_client():
    """Test the adaptive SolScan client"""
    client = solscan_client
    
    # Test token info
    sol_token_address = "So11111111111111111111111111111111111111112"
    token_info = await client.get_token_info(sol_token_address)
    print(f"Token info: {json.dumps(token_info, indent=2)}")
    
    # Test token holders
    token_holders = await client.get_token_holders(sol_token_address, limit=5)
    print(f"Token holders: {json.dumps(token_holders, indent=2)}")
    
    # Test account tokens
    account_address = "Ht6Byk4tUPKiWQKJg5xWZnVtTMDQWkrFciMnHc1Jk8QH"  # Random account for testing
    account_tokens = await client.get_account_tokens(account_address)
    print(f"Account tokens: {json.dumps(account_tokens, indent=2)}")
    
    # Close the session
    await client.close()

if __name__ == "__main__":
    asyncio.run(test_client())