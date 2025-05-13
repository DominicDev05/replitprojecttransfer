#!/usr/bin/env python3
"""
Enhanced Solscan API Client

This module provides an enhanced SolScan API client with improved reliability,
error handling, and rate limiting to prevent API errors and timeouts.

Key features:
1. Automatic retries with exponential backoff
2. Circuit breaker pattern for API failures
3. Caching for frequently accessed data
4. Request rate limiting to prevent 429 errors
5. Comprehensive error handling and logging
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
logger = logging.getLogger("enhanced_solscan")

# Constants
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY", "")
SOLSCAN_API_BASE = "https://api.solscan.io"
SOLSCAN_PUBLIC_API_BASE = "https://public-api.solscan.io"
DATA_DIR = "data"
CACHE_FILE = os.path.join(DATA_DIR, "solscan_cache.json")

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

class EnhancedSolscanClient:
    """
    Enhanced SolScan API client with improved reliability and error handling.
    
    Features:
    - Automatic retries with exponential backoff
    - Circuit breaker pattern for API failures
    - Caching for frequently accessed data
    - Request rate limiting to prevent 429 errors
    """
    
    def __init__(self):
        """Initialize the enhanced SolScan client"""
        self.session = None
        self.rate_limiter = asyncio.Semaphore(5)  # Limit to 5 concurrent requests
        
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
        
        logger.info("Enhanced SolScan client initialized")
    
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
                         use_public_api: bool = False, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        Make a request to the SolScan API with retry logic and circuit breaker.
        
        Args:
            endpoint: API endpoint (without base URL)
            params: Query parameters
            use_public_api: Whether to use the public API base URL
            force_refresh: Whether to bypass cache
            
        Returns:
            API response as dictionary or None on failure
        """
        # Check circuit breaker
        if self.circuit_open:
            current_time = time.time()
            if current_time - self.circuit_open_time < self.circuit_reset_timeout:
                logger.warning("Circuit breaker open, skipping SolScan API request")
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
        base_url = SOLSCAN_PUBLIC_API_BASE if use_public_api else SOLSCAN_API_BASE
        url = f"{base_url}{endpoint}"
        
        # Prepare headers
        headers = {}
        if SOLSCAN_API_KEY and not use_public_api:
            headers["Authorization"] = f"Bearer {SOLSCAN_API_KEY}"
        
        # Use rate limiter to control concurrency
        async with self.rate_limiter:
            # Implement retry logic with exponential backoff
            for retry in range(self.max_retries + 1):
                try:
                    async with self.session.get(url, params=params, headers=headers) as response:
                        # Handle rate limiting (429)
                        if response.status == 429:
                            retry_after = int(response.headers.get("Retry-After", "5"))
                            logger.warning(f"Rate limited by SolScan API, waiting {retry_after}s")
                            await asyncio.sleep(retry_after)
                            continue
                        
                        # Handle Cloudflare errors (522)
                        if response.status == 522:
                            logger.warning("Cloudflare timeout (522) from SolScan API")
                            delay = min(self.max_delay, self.base_delay * (2 ** retry))
                            jitter = random.uniform(0, 0.5)  # Add jitter for better distribution
                            wait_time = delay + jitter
                            logger.info(f"Retrying after {wait_time:.2f}s (retry {retry+1}/{self.max_retries})")
                            await asyncio.sleep(wait_time)
                            continue
                        
                        # Handle other client errors
                        if 400 <= response.status < 500:
                            logger.error(f"Client error from SolScan API: {response.status}")
                            self.failure_count += 1
                            if self.failure_count >= self.failure_threshold:
                                self._open_circuit_breaker()
                            return None
                        
                        # Handle server errors
                        if response.status >= 500:
                            logger.error(f"Server error from SolScan API: {response.status}")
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
                                
                                # Cache the response
                                self.cache[cache_key] = data
                                
                                # Periodically save cache
                                if random.random() < 0.1:  # 10% chance to save cache
                                    self.save_cache()
                                
                                return data
                            except Exception as e:
                                logger.error(f"Error parsing SolScan API response: {e}")
                                return None
                        
                        # Unexpected status code
                        logger.warning(f"Unexpected status code from SolScan API: {response.status}")
                        return None
                
                except asyncio.TimeoutError:
                    logger.warning(f"Timeout from SolScan API (retry {retry+1}/{self.max_retries})")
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
                    logger.error(f"Error in SolScan API request: {e}")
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
        logger.warning(f"Circuit breaker opened for SolScan API for {self.circuit_reset_timeout}s")
    
    async def get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token information from SolScan.
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token information or None on failure
        """
        logger.info(f"Getting token info for {token_address}")
        return await self.api_request(f"/token/meta?token={token_address}")
    
    async def get_token_holders(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token holders information from SolScan.
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token holders information or None on failure
        """
        logger.info(f"Getting token holders for {token_address}")
        return await self.api_request(f"/token/holders?token={token_address}")
    
    async def get_token_market(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token market information from SolScan.
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token market information or None on failure
        """
        logger.info(f"Getting token market info for {token_address}")
        return await self.api_request(f"/token/market?token={token_address}")
    
    async def get_account_transactions(self, address: str, limit: int = 10) -> Optional[List[Dict[str, Any]]]:
        """
        Get account transactions from SolScan.
        
        Args:
            address: Account address
            limit: Maximum number of transactions to return
            
        Returns:
            List of transactions or None on failure
        """
        logger.info(f"Getting account transactions for {address}")
        response = await self.api_request(f"/account/transactions", {
            "account": address,
            "limit": limit
        })
        return response.get("data", []) if response else None
    
    async def get_account_tokens(self, address: str) -> Optional[List[Dict[str, Any]]]:
        """
        Get tokens held by an account.
        
        Args:
            address: Account address
            
        Returns:
            List of tokens or None on failure
        """
        logger.info(f"Getting account tokens for {address}")
        return await self.api_request(f"/account/tokens", {"account": address})
    
    async def get_token_creation_tx(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token creation transaction from SolScan.
        
        Args:
            token_address: Token mint address
            
        Returns:
            Transaction information or None on failure
        """
        logger.info(f"Getting token creation transaction for {token_address}")
        response = await self.api_request(f"/token/txs", {
            "token": token_address,
            "offset": 0,
            "limit": 1
        }, use_public_api=True)
        
        if response and isinstance(response, list) and len(response) > 0:
            for tx in response:
                if tx.get("tokenTransferAction", {}).get("tokenMintAction"):
                    return tx
        
        return None

# Test function
async def test_client():
    """Test the enhanced SolScan client"""
    # Create client
    client = EnhancedSolscanClient()
    
    # Initialize session
    await client.ensure_session()
    
    try:
        # Test getting token info
        sol_token_address = "So11111111111111111111111111111111111111112"  # SOL address
        token_info = await client.get_token_info(sol_token_address)
        if token_info:
            print(f"Token info: {json.dumps(token_info, indent=2)}")
        
        # Test getting token holders
        holders = await client.get_token_holders(sol_token_address)
        if holders:
            print(f"Token holders: {len(holders)} holders")
        
        # Test getting token market info
        market_info = await client.get_token_market(sol_token_address)
        if market_info:
            print(f"Market info: price = {market_info.get('price', 'N/A')}")
    
    finally:
        # Close session
        await client.close()
        
        # Save cache
        client.save_cache()

if __name__ == "__main__":
    asyncio.run(test_client())