#!/usr/bin/env python3
"""
BirdEye API Client V2

This module provides an enhanced BirdEye API client with improved reliability,
error handling, and rate limiting to prevent API errors and timeouts.

Key features:
1. Support for all BirdEye API endpoints
2. Automatic retries with exponential backoff
3. Circuit breaker pattern for API failures
4. Caching for frequently accessed data
5. Request rate limiting to prevent throttling
"""

import os
import time
import json
import asyncio
import logging
import traceback
import aiohttp
import random
from typing import Dict, List, Any, Optional, Union

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("birdeye_api_v2")

# Constants
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "")
BIRDEYE_API_BASE = "https://public-api.birdeye.so"
DATA_DIR = "data"
CACHE_FILE = os.path.join(DATA_DIR, "birdeye_cache.json")

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

class BirdEyeClientV2:
    """
    Enhanced BirdEye API client with improved reliability and error handling.
    
    Features:
    - Support for all BirdEye API endpoints
    - Automatic retries with exponential backoff
    - Circuit breaker pattern for API failures
    - Caching for frequently accessed data
    - Request rate limiting to prevent throttling
    """
    
    def __init__(self):
        """Initialize the BirdEye client V2"""
        self.session = None
        self.rate_limiter = asyncio.Semaphore(10)  # Limit to 10 concurrent requests
        self.last_request_time = 0
        self.min_request_interval = 0.01  # 10ms between requests
        
        # Cache settings
        self.cache = {}
        self.cache_ttl = 600  # 10 minutes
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
        
        logger.info("BirdEye client V2 initialized")
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30)
            )
            logger.info("Created new aiohttp session")
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("Closed aiohttp session")
    
    def load_cache(self):
        """Load cache from file"""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, "r") as f:
                    cache_data = json.load(f)
                    # Filter out expired entries
                    current_time = time.time()
                    self.cache = {
                        k: v for k, (timestamp, v) in cache_data.items()
                        if current_time - timestamp < self.cache_ttl
                    }
                logger.info(f"Loaded {len(self.cache)} cache entries from {CACHE_FILE}")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.cache = {}
    
    def save_cache(self):
        """Save cache to file"""
        try:
            # Prepare cache data with timestamps
            cache_data = {
                k: (time.time(), v) for k, v in self.cache.items()
            }
            with open(CACHE_FILE, "w") as f:
                json.dump(cache_data, f)
            logger.info(f"Saved {len(self.cache)} cache entries to {CACHE_FILE}")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    async def api_request(self, endpoint: str, params: Dict[str, Any] = None, 
                         method: str = "GET", force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        Make a request to the BirdEye API with retry logic and circuit breaker.
        
        Args:
            endpoint: API endpoint (without base URL)
            params: Query parameters
            method: HTTP method (GET or POST)
            force_refresh: Whether to bypass cache
            
        Returns:
            API response as dictionary or None on failure
        """
        # Check circuit breaker
        if self.circuit_open:
            current_time = time.time()
            if current_time - self.circuit_open_time < self.circuit_reset_timeout:
                logger.warning("Circuit breaker open, skipping BirdEye API request")
                return None
            else:
                # Reset circuit breaker
                logger.info("Resetting circuit breaker")
                self.circuit_open = False
                self.failure_count = 0
        
        # Generate cache key
        cache_key = f"{endpoint}:{json.dumps(params or {})}"
        
        # Check cache if not forcing refresh
        if not force_refresh and cache_key in self.cache:
            logger.debug(f"Using cached response for {endpoint}")
            return self.cache[cache_key]
        
        # Ensure session is active
        await self.ensure_session()
        
        # Build API URL
        url = f"{BIRDEYE_API_BASE}{endpoint}"
        
        # Prepare headers
        headers = {
            "Accept": "application/json",
            "X-API-KEY": BIRDEYE_API_KEY or "empty"  # Always include header even if empty
        }
        
        # Implement rate limiting
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        if time_since_last_request < self.min_request_interval:
            await asyncio.sleep(self.min_request_interval - time_since_last_request)
        self.last_request_time = time.time()
        
        # Use rate limiter to control concurrency
        async with self.rate_limiter:
            # Implement retry logic with exponential backoff
            for retry in range(self.max_retries + 1):
                try:
                    # Make request based on method
                    if method.upper() == "GET":
                        request_func = self.session.get(url, params=params, headers=headers)
                    elif method.upper() == "POST":
                        request_func = self.session.post(url, json=params, headers=headers)
                    else:
                        logger.error(f"Unsupported HTTP method: {method}")
                        return None
                    
                    async with request_func as response:
                        # Handle rate limiting (429)
                        if response.status == 429:
                            retry_after = int(response.headers.get("Retry-After", "5"))
                            logger.warning(f"Rate limited by BirdEye API, waiting {retry_after}s")
                            await asyncio.sleep(retry_after)
                            continue
                        
                        # Handle client errors
                        if 400 <= response.status < 500:
                            logger.error(f"Client error from BirdEye API: {response.status}")
                            self.failure_count += 1
                            if self.failure_count >= self.failure_threshold:
                                self._open_circuit_breaker()
                            return None
                        
                        # Handle server errors
                        if response.status >= 500:
                            logger.error(f"Server error from BirdEye API: {response.status}")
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
                            try:
                                data = await response.json()
                                
                                # Check for API errors in response
                                if "error" in data or "success" in data and data["success"] is False:
                                    error_msg = data.get("error", {}).get("message", "Unknown API error")
                                    logger.error(f"BirdEye API error: {error_msg}")
                                    return None
                                
                                # Cache the response
                                self.cache[cache_key] = data
                                
                                # Periodically save cache
                                if random.random() < 0.1:  # 10% chance to save cache
                                    self.save_cache()
                                
                                return data
                            except Exception as e:
                                logger.error(f"Error parsing BirdEye API response: {e}")
                                return None
                        
                        # Unexpected status code
                        logger.warning(f"Unexpected status code from BirdEye API: {response.status}")
                        return None
                
                except asyncio.TimeoutError:
                    logger.warning(f"Timeout from BirdEye API (retry {retry+1}/{self.max_retries})")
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
                    logger.error(f"Error in BirdEye API request: {e}")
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
        logger.warning(f"Circuit breaker opened for BirdEye API for {self.circuit_reset_timeout}s")
    
    async def get_token_price(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token price information from BirdEye.
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token price information or None on failure
        """
        logger.info(f"Getting token price for {token_address}")
        endpoint = "/public/price"
        params = {"address": token_address}
        return await self.api_request(endpoint, params)
    
    async def get_token_metadata(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token metadata from BirdEye.
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token metadata or None on failure
        """
        logger.info(f"Getting token metadata for {token_address}")
        endpoint = "/public/token_metadata"
        params = {"mint_address": token_address}
        return await self.api_request(endpoint, params)
    
    async def get_token_holders(self, token_address: str, limit: int = 100) -> Optional[Dict[str, Any]]:
        """
        Get token holders information from BirdEye.
        
        Args:
            token_address: Token mint address
            limit: Maximum number of holders to return
            
        Returns:
            Token holders information or None on failure
        """
        logger.info(f"Getting token holders for {token_address}")
        endpoint = "/public/token_holders"
        params = {
            "token_address": token_address,
            "page": 1,
            "limit": limit
        }
        return await self.api_request(endpoint, params)
    
    async def get_token_volume(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token volume information from BirdEye.
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token volume information or None on failure
        """
        logger.info(f"Getting token volume for {token_address}")
        endpoint = "/public/volumes"
        params = {"address": token_address}
        return await self.api_request(endpoint, params)
    
    async def get_pairs(self, dex: str = None, base_token: str = None) -> Optional[List[Dict[str, Any]]]:
        """
        Get trading pairs from BirdEye.
        
        Args:
            dex: DEX name (raydium, orca, etc.)
            base_token: Base token address
            
        Returns:
            List of pairs or None on failure
        """
        logger.info(f"Getting trading pairs: dex={dex}, base_token={base_token}")
        endpoint = "/public/pairs"
        params = {}
        
        if dex:
            params["dex"] = dex
        
        if base_token:
            params["base_address"] = base_token
        
        response = await self.api_request(endpoint, params)
        if response and "data" in response:
            return response["data"]
        return None
    
    async def get_recent_tokens(self, max_age_hours: int = 24) -> List[Dict[str, Any]]:
        """
        Get recently listed tokens from BirdEye.
        
        Args:
            max_age_hours: Maximum age of tokens to retrieve (in hours)
            
        Returns:
            List of token dictionaries or empty list on failure
        """
        logger.info(f"Getting recent tokens (max age: {max_age_hours} hours)")
        
        # Try to get pairs from multiple DEXes
        all_pairs = []
        dexes = ["raydium", "orca", "lifinity"]
        
        for dex in dexes:
            try:
                dex_pairs = await self.get_pairs(dex=dex)
                if dex_pairs:
                    all_pairs.extend(dex_pairs)
            except Exception as e:
                logger.error(f"Error getting pairs from {dex}: {e}")
        
        if not all_pairs:
            logger.warning("Failed to get any pairs from BirdEye")
            return []
        
        # Filter pairs by age
        current_time = time.time()
        max_age_seconds = max_age_hours * 3600
        
        recent_tokens = []
        processed_addresses = set()
        
        for pair in all_pairs:
            try:
                # Extract pair data
                timestamp = pair.get("timestamp", 0)
                if not timestamp:
                    continue
                
                # Skip old pairs
                age_seconds = current_time - timestamp
                if age_seconds > max_age_seconds:
                    continue
                
                # Extract token data
                base_token = pair.get("baseToken", {})
                quote_token = pair.get("quoteToken", {})
                
                # Skip if no tokens
                if not base_token or not quote_token:
                    continue
                
                # Get token addresses
                base_address = base_token.get("address")
                quote_address = quote_token.get("address")
                
                # Skip common quote tokens (like SOL, USDC)
                common_tokens = [
                    "So11111111111111111111111111111111111111112",  # SOL
                    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
                    "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"   # USDT
                ]
                
                if base_address in common_tokens and quote_address not in common_tokens:
                    token_address = quote_address
                    token_data = quote_token
                elif quote_address in common_tokens and base_address not in common_tokens:
                    token_address = base_address
                    token_data = base_token
                else:
                    # Skip if both are common or both are uncommon
                    continue
                
                # Skip already processed tokens
                if token_address in processed_addresses:
                    continue
                processed_addresses.add(token_address)
                
                # Calculate age in hours
                age_hours = age_seconds / 3600
                
                # Extract price, liquidity, and volume
                price_usd = token_data.get("price", 0)
                liquidity_usd = pair.get("liquidity", 0)
                volume_usd = pair.get("volume", {}).get("h24", 0)
                
                # Create token object
                token = {
                    "address": token_address,
                    "name": token_data.get("name", ""),
                    "symbol": token_data.get("symbol", ""),
                    "price": price_usd,
                    "liquidity": liquidity_usd,
                    "volume_24h": volume_usd,
                    "age_hours": age_hours,
                    "created_at": timestamp,
                    "dex": pair.get("dexId", "unknown"),
                    "source": "birdeye"
                }
                
                recent_tokens.append(token)
                
            except Exception as e:
                logger.error(f"Error processing pair: {e}")
                continue
        
        logger.info(f"Found {len(recent_tokens)} recent tokens")
        return recent_tokens
    
    async def find_new_tokens(self, max_age_hours: int = 48) -> List[Dict[str, Any]]:
        """
        Find new tokens using BirdEye API.
        
        Args:
            max_age_hours: Maximum age of tokens to discover (in hours)
            
        Returns:
            List of discovered token dictionaries
        """
        return await self.get_recent_tokens(max_age_hours)

# Test function
async def test_client():
    """Test the BirdEye client V2"""
    # Create client
    client = BirdEyeClientV2()
    
    # Initialize session
    await client.ensure_session()
    
    try:
        # Test getting token price
        sol_token_address = "So11111111111111111111111111111111111111112"  # SOL address
        price_info = await client.get_token_price(sol_token_address)
        if price_info:
            print(f"Token price: {json.dumps(price_info, indent=2)}")
        
        # Test getting token metadata
        metadata = await client.get_token_metadata(sol_token_address)
        if metadata:
            print(f"Token metadata: {json.dumps(metadata, indent=2)}")
        
        # Test getting recent tokens
        recent_tokens = await client.get_recent_tokens(max_age_hours=24)
        print(f"Found {len(recent_tokens)} recent tokens")
        for token in recent_tokens[:3]:  # Print first 3 tokens
            print(f"- {token['symbol']}: {token['address']}")
    
    finally:
        # Close session
        await client.close()
        
        # Save cache
        client.save_cache()

if __name__ == "__main__":
    asyncio.run(test_client())