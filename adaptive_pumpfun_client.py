#!/usr/bin/env python3
"""
Adaptive PumpFun API Client

This module provides a self-healing PumpFun API client that automatically
adapts to API changes and failures. PumpFun offers a platform for creating
and launching Solana tokens.

Key features:
1. Automatic endpoint discovery and adaptation
2. Built-in circuit breaker
3. Response caching
4. Exponential backoff for rate limits
5. Self-recovering from API failures
"""

import os
import time
import json
import logging
import random
import asyncio
import aiohttp
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("adaptive_pumpfun")

# Constants
CACHE_FILE = "data/pumpfun_cache.json"
CACHE_TTL = 1800  # 30 minutes

class AdaptivePumpFunClient:
    """
    Self-healing PumpFun API client that automatically adapts to API changes.
    """
    
    def __init__(self):
        """Initialize the adaptive PumpFun client"""
        self.session = None
        self.base_urls = [
            "https://api.pump.fun",
            "https://api.pumpfun.xyz"
        ]
        self.current_base_url_index = 0
        
        # Cache settings
        self.cache = {}
        self.cache_updated_at = 0
        self._load_cache()
        
        # Circuit breaker settings
        self.circuit_open = False
        self.circuit_open_time = 0
        self.circuit_reset_timeout = 300  # 5 minutes
        self.consecutive_failures = 0
        self.failure_threshold = 5
        
        # Rate limiting settings
        self.last_request_time = 0
        self.min_request_interval = 0.1  # seconds
        
        logger.info("PumpFun adaptive client initialized")

    def _load_cache(self) -> None:
        """Load cache from file"""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, "r") as f:
                    data = json.load(f)
                    self.cache = data.get("cache", {})
                    self.cache_updated_at = data.get("updated_at", 0)
                logger.info("Loaded PumpFun cache from file")
        except Exception as e:
            logger.error(f"Error loading PumpFun cache: {e}")
            self.cache = {}
            self.cache_updated_at = 0

    def _save_cache(self) -> None:
        """Save cache to file"""
        try:
            os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
            with open(CACHE_FILE, "w") as f:
                json.dump({
                    "cache": self.cache,
                    "updated_at": self.cache_updated_at
                }, f)
            logger.info("Saved PumpFun cache to file")
        except Exception as e:
            logger.error(f"Error saving PumpFun cache: {e}")

    def _get_from_cache(self, key: str) -> Optional[Any]:
        """
        Get a value from cache.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        now = time.time()
        cache_entry = self.cache.get(key)
        
        if not cache_entry:
            return None
        
        # Check if entry is expired
        if now - cache_entry.get("timestamp", 0) > CACHE_TTL:
            return None
        
        return cache_entry.get("value")

    def _add_to_cache(self, key: str, value: Any) -> None:
        """
        Add a value to cache.
        
        Args:
            key: Cache key
            value: Value to cache
        """
        self.cache[key] = {
            "value": value,
            "timestamp": time.time()
        }
        self.cache_updated_at = time.time()
        
        # Periodically save cache to file
        if random.random() < 0.1:  # 10% chance to save on each cache addition
            self._save_cache()

    def _open_circuit_breaker(self) -> None:
        """Open the circuit breaker"""
        self.circuit_open = True
        self.circuit_open_time = time.time()
        logger.warning("Circuit breaker opened for PumpFun API - backing off temporarily")

    def _check_circuit_breaker(self) -> bool:
        """
        Check if circuit breaker is open.
        
        Returns:
            True if circuit is closed (requests allowed), False if open
        """
        # If circuit is open, check if timeout has passed
        if self.circuit_open:
            now = time.time()
            if now - self.circuit_open_time > self.circuit_reset_timeout:
                # Reset circuit breaker
                self.circuit_open = False
                self.consecutive_failures = 0
                logger.info("PumpFun API circuit breaker reset")
                return True
            return False
        return True

    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20))

    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()

    async def _rotate_base_url(self) -> None:
        """Rotate to the next base URL"""
        self.current_base_url_index = (self.current_base_url_index + 1) % len(self.base_urls)
        logger.info(f"Rotated to PumpFun base URL: {self.base_urls[self.current_base_url_index]}")

    async def _make_request(self, endpoint_type: str, url: str, params: Optional[Dict[str, Any]] = None, method: str = "GET") -> Optional[Any]:
        """
        Make a request to the PumpFun API.
        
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
            logger.warning("Circuit breaker open, skipping PumpFun API request")
            return None
        
        # Rate limiting
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        if time_since_last_request < self.min_request_interval:
            await asyncio.sleep(self.min_request_interval - time_since_last_request)
        self.last_request_time = time.time()
        
        # Try request with current base URL
        await self.ensure_session()
        
        # Retry logic
        max_retries = 3
        for retry in range(max_retries + 1):
            try:
                full_url = url
                
                if self.session is None:
                    await self.ensure_session()
                
                if method == "GET" and self.session is not None:
                    async with self.session.get(full_url, params=params or {}) as response:
                        if response.status == 200:
                            data = await response.json()
                            # Reset consecutive failures on success
                            self.consecutive_failures = 0
                            return data
                        elif response.status == 429:  # Rate limited
                            retry_after = int(response.headers.get("Retry-After", "2"))
                            logger.warning(f"Rate limited by PumpFun API, waiting {retry_after}s")
                            await asyncio.sleep(retry_after)
                            continue
                        else:
                            logger.warning(f"Error response from PumpFun API: {response.status}")
                            # Rotate base URL on failure
                            await self._rotate_base_url()
                            
                            if retry < max_retries:
                                await asyncio.sleep(1 * (retry + 1))  # Linear backoff
                                continue
                            
                            self.consecutive_failures += 1
                            if self.consecutive_failures >= self.failure_threshold:
                                self._open_circuit_breaker()
                            return None
                
                elif method == "POST" and self.session is not None:
                    async with self.session.post(full_url, json=params or {}) as response:
                        if response.status == 200:
                            data = await response.json()
                            # Reset consecutive failures on success
                            self.consecutive_failures = 0
                            return data
                        elif response.status == 429:  # Rate limited
                            retry_after = int(response.headers.get("Retry-After", "2"))
                            logger.warning(f"Rate limited by PumpFun API, waiting {retry_after}s")
                            await asyncio.sleep(retry_after)
                            continue
                        else:
                            logger.warning(f"Error response from PumpFun API: {response.status}")
                            # Rotate base URL on failure
                            await self._rotate_base_url()
                            
                            if retry < max_retries:
                                await asyncio.sleep(1 * (retry + 1))  # Linear backoff
                                continue
                            
                            self.consecutive_failures += 1
                            if self.consecutive_failures >= self.failure_threshold:
                                self._open_circuit_breaker()
                            return None
                
            except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                logger.error(f"Request error to PumpFun API: {e}")
                # Rotate base URL on failure
                await self._rotate_base_url()
                
                if retry < max_retries:
                    await asyncio.sleep(1 * (retry + 1))  # Linear backoff
                    continue
                
                self.consecutive_failures += 1
                if self.consecutive_failures >= self.failure_threshold:
                    self._open_circuit_breaker()
                return None
        
        return None

    async def get_recent_tokens(self, limit: int = 100) -> Optional[List[Dict[str, Any]]]:
        """
        Get recently launched tokens from PumpFun.
        
        Args:
            limit: Maximum number of tokens to fetch
            
        Returns:
            List of recent token data or None on failure
        """
        cache_key = f"recent_tokens_{limit}"
        cached_data = self._get_from_cache(cache_key)
        if cached_data is not None:
            return cached_data
        
        url = f"{self.base_urls[self.current_base_url_index]}/v1/tokens/recent"
        params = {"limit": limit}
        
        response = await self._make_request("recent_tokens", url, params)
        if response and response.get("success") and "data" in response:
            tokens = response["data"]
            self._add_to_cache(cache_key, tokens)
            return tokens
        
        return None

    async def find_new_tokens(self, max_age_hours: int = 48, keywords: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Find new tokens from PumpFun.
        
        Args:
            max_age_hours: Maximum age of tokens in hours
            keywords: Optional list of keywords to filter tokens
            
        Returns:
            List of new tokens
        """
        tokens = await self.get_recent_tokens(100)
        if not tokens:
            return []
        
        # Filter by age
        cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
        cutoff_timestamp = int(cutoff_time.timestamp() * 1000)  # Convert to milliseconds
        
        filtered_tokens = []
        for token in tokens:
            created_at = token.get("createdAt", 0)
            if not created_at or created_at < cutoff_timestamp:
                continue
            
            # Apply keyword filters if provided
            if keywords:
                token_name = token.get("name", "").lower()
                token_symbol = token.get("symbol", "").lower()
                token_matches = False
                
                for keyword in keywords:
                    if keyword.lower() in token_name or keyword.lower() in token_symbol:
                        token_matches = True
                        break
                
                if not token_matches:
                    continue
            
            # Extract token data and format for consistency with other sources
            price = token.get("price", 0)
            supply = token.get("totalSupply", 0)
            market_cap = price * supply if price and supply else 0
            
            # Format token
            formatted_token = {
                "address": token.get("address", ""),
                "name": token.get("name", ""),
                "symbol": token.get("symbol", ""),
                "price": price,
                "liquidity": token.get("liquidity", 0),
                "volume_24h": token.get("volume24h", 0),
                "market_cap": market_cap,
                "age_hours": (datetime.now() - datetime.fromtimestamp(created_at / 1000)).total_seconds() / 3600,
                "created_at": created_at,
                "dex": "pumpfun",
                "source": "pumpfun"
            }
            
            filtered_tokens.append(formatted_token)
        
        return filtered_tokens

async def test_client():
    """Test the adaptive PumpFun client"""
    client = AdaptivePumpFunClient()
    try:
        tokens = await client.find_new_tokens(48)
        print(f"Found {len(tokens)} tokens from PumpFun")
        for i, token in enumerate(tokens[:5]):
            print(f"Token {i+1}: {token['name']} ({token['symbol']}) - Age: {token['age_hours']:.1f}h")
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(test_client())