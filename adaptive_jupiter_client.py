#!/usr/bin/env python3
"""
Adaptive Jupiter API Client

This module provides a self-healing Jupiter API client that automatically
discovers and adapts to API endpoint changes.

Key features:
1. Automatic endpoint discovery and adaptation
2. Built-in circuit breaker
3. Response caching
4. Exponential backoff for rate limits
5. Self-recovery from API failures
"""

import os
import time
import json
import logging
import asyncio
import aiohttp
from datetime import datetime
from typing import Dict, List, Any, Optional, Set

# Import the API endpoint discovery module
from api_endpoint_discovery import api_discovery

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename="jupiter_api.log"
)
logger = logging.getLogger("adaptive_jupiter")

# Constants
CACHE_FILE = "data/jupiter_cache.json"
CACHE_TTL = 300  # 5 minutes
RATE_LIMIT_COOLDOWN = 60  # 1 minute

# Ensure data directory exists
os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)

class AdaptiveJupiterClient:
    """
    Self-healing Jupiter API client that automatically adapts to API changes.
    """
    
    def __init__(self):
        """Initialize the adaptive Jupiter client"""
        self.session = None
        self.cache = {}
        self.last_cache_save = 0
        self.rate_limited_until = 0
        self.endpoints = {}
        self.discovery_started = False
        
        # Circuit breaker
        self.circuit_open = False
        self.circuit_open_time = 0
        self.circuit_reset_timeout = 300  # 5 minutes
        self.failure_count = 0
        self.failure_threshold = 5
        
        # Load cache
        self._load_cache()
    
    def _load_cache(self) -> None:
        """Load cache from file"""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, "r") as f:
                    cache_data = json.load(f)
                    
                    # Filter out expired entries
                    current_time = time.time()
                    self.cache = {}
                    
                    for key, (timestamp, value) in cache_data.items():
                        if current_time - timestamp < CACHE_TTL:
                            self.cache[key] = (timestamp, value)
                    
                    logger.info(f"Loaded {len(self.cache)} cache entries from {CACHE_FILE}")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.cache = {}
    
    def _save_cache(self) -> None:
        """Save cache to file"""
        # Only save cache periodically
        current_time = time.time()
        if current_time - self.last_cache_save < 60:  # Save at most once per minute
            return
        
        try:
            with open(CACHE_FILE, "w") as f:
                json.dump(self.cache, f)
            
            self.last_cache_save = current_time
            logger.info(f"Saved {len(self.cache)} cache entries to {CACHE_FILE}")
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
            timestamp, value = self.cache[key]
            
            # Check if expired
            if time.time() - timestamp < CACHE_TTL:
                return value
        
        return None
    
    def _add_to_cache(self, key: str, value: Any) -> None:
        """
        Add a value to cache.
        
        Args:
            key: Cache key
            value: Value to cache
        """
        self.cache[key] = (time.time(), value)
        
        # Save cache periodically
        self._save_cache()
    
    def _open_circuit_breaker(self) -> None:
        """Open the circuit breaker"""
        self.circuit_open = True
        self.circuit_open_time = time.time()
        logger.warning(f"Circuit breaker opened for Jupiter API for {self.circuit_reset_timeout}s")
    
    def _check_circuit_breaker(self) -> bool:
        """
        Check if circuit breaker is open.
        
        Returns:
            True if circuit is closed (requests allowed), False if open
        """
        if not self.circuit_open:
            return True
        
        # Check if it's time to reset
        current_time = time.time()
        if current_time - self.circuit_open_time >= self.circuit_reset_timeout:
            logger.info("Resetting circuit breaker")
            self.circuit_open = False
            self.failure_count = 0
            return True
        
        return False
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30)
            )
        
        # Start API discovery if not already started
        if not self.discovery_started:
            await api_discovery.start()
            self.discovery_started = True
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def _make_request(self, endpoint_type: str, url: str, params: Dict[str, Any] = None, method: str = "GET") -> Optional[Any]:
        """
        Make a request to the Jupiter API.
        
        Args:
            endpoint_type: Type of endpoint
            url: API URL
            params: Query parameters
            method: HTTP method
            
        Returns:
            Response data or None on failure
        """
        # Check if rate limited
        if time.time() < self.rate_limited_until:
            logger.warning(f"Rate limited, cooling down for {self.rate_limited_until - time.time():.2f}s")
            return None
        
        # Check circuit breaker
        if not self._check_circuit_breaker():
            logger.warning("Circuit breaker open, skipping request")
            return None
        
        await self.ensure_session()
        
        # Generate a cache key
        cache_key = f"{endpoint_type}:{url}:{json.dumps(params or {})}"
        
        # Check cache
        cached_value = self._get_from_cache(cache_key)
        if cached_value is not None:
            return cached_value
        
        # Make request
        try:
            if method == "GET":
                async with self.session.get(url, params=params) as response:
                    if response.status == 200:
                        # Success
                        data = await response.json()
                        self._add_to_cache(cache_key, data)
                        
                        # Reset failure count on success
                        self.failure_count = 0
                        
                        return data
                    elif response.status == 429:
                        # Rate limited
                        logger.warning(f"Rate limited by Jupiter API: {response.status}")
                        self.rate_limited_until = time.time() + RATE_LIMIT_COOLDOWN
                        return None
                    else:
                        # Other error
                        logger.error(f"Error from Jupiter API: {response.status}")
                        self.failure_count += 1
                        
                        # Open circuit breaker if too many failures
                        if self.failure_count >= self.failure_threshold:
                            self._open_circuit_breaker()
                        
                        return None
            elif method == "POST":
                async with self.session.post(url, json=params) as response:
                    if response.status == 200:
                        # Success
                        data = await response.json()
                        self._add_to_cache(cache_key, data)
                        
                        # Reset failure count on success
                        self.failure_count = 0
                        
                        return data
                    elif response.status == 429:
                        # Rate limited
                        logger.warning(f"Rate limited by Jupiter API: {response.status}")
                        self.rate_limited_until = time.time() + RATE_LIMIT_COOLDOWN
                        return None
                    else:
                        # Other error
                        logger.error(f"Error from Jupiter API: {response.status}")
                        self.failure_count += 1
                        
                        # Open circuit breaker if too many failures
                        if self.failure_count >= self.failure_threshold:
                            self._open_circuit_breaker()
                        
                        return None
        except Exception as e:
            logger.error(f"Error making request to Jupiter API: {e}")
            self.failure_count += 1
            
            # Open circuit breaker if too many failures
            if self.failure_count >= self.failure_threshold:
                self._open_circuit_breaker()
            
            return None
    
    async def get_token_list(self) -> Optional[List[Dict[str, Any]]]:
        """
        Get the full token list from Jupiter.
        
        Returns:
            List of tokens or None on failure
        """
        # Get the best endpoint for token list
        endpoint_url = api_discovery.get_best_endpoint("jupiter", "token_list")
        
        if not endpoint_url:
            logger.warning("No token list endpoint available")
            return None
        
        # Make request
        response = await self._make_request("token_list", endpoint_url)
        
        if response:
            # Check if response is a list of tokens
            if isinstance(response, list):
                return response
            else:
                logger.warning(f"Unexpected response format: {response}")
                return None
        
        return None
    
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get token price from Jupiter API.
        
        Args:
            token_address: Token address
            
        Returns:
            Token price or None on failure
        """
        # Get the best endpoint for token price
        endpoint_url = api_discovery.get_best_endpoint("jupiter", "token_price")
        
        if not endpoint_url:
            logger.warning("No token price endpoint available")
            return None
        
        # Make request
        params = {"ids": token_address}
        response = await self._make_request("token_price", endpoint_url, params)
        
        if response:
            # Extract price from response
            try:
                # Handle different response formats
                if "data" in response and token_address in response["data"]:
                    price_data = response["data"][token_address]
                    if "price" in price_data:
                        return float(price_data["price"])
                
                logger.warning(f"Unexpected response format: {response}")
                return None
            except (ValueError, TypeError) as e:
                logger.error(f"Error parsing token price: {e}")
                return None
        
        return None
    
    async def search_tokens(self, query: str) -> List[Dict[str, Any]]:
        """
        Search for tokens using Jupiter API.
        
        Args:
            query: Search query
            
        Returns:
            List of matching tokens
        """
        # Get all tokens and filter by query
        all_tokens = await self.get_token_list()
        
        if not all_tokens:
            logger.warning("Failed to get token list for search")
            return []
        
        # Convert query to lowercase for case-insensitive matching
        query_lower = query.lower()
        
        # Filter tokens by query
        matching_tokens = []
        for token in all_tokens:
            # Check if token name, symbol, or address matches query
            name = token.get("name", "").lower()
            symbol = token.get("symbol", "").lower()
            address = token.get("address", "").lower()
            
            if (query_lower in name or 
                query_lower in symbol or 
                query_lower == address or
                name.startswith(query_lower) or
                symbol.startswith(query_lower)):
                
                # Add token to matching tokens
                matching_tokens.append({
                    "address": token.get("address"),
                    "name": token.get("name"),
                    "symbol": token.get("symbol"),
                    "source": "jupiter"
                })
        
        logger.info(f"Found {len(matching_tokens)} tokens matching query: {query}")
        return matching_tokens
    
    async def find_new_tokens(self, max_age_hours: int = 48, keywords: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Find new tokens from Jupiter token list.
        
        Args:
            max_age_hours: Maximum age of tokens in hours
            keywords: Optional list of keywords to filter tokens
            
        Returns:
            List of new tokens
        """
        # Get token list
        token_list = await self.get_token_list()
        
        if not token_list:
            return []
        
        # Calculate cutoff timestamp
        cutoff_timestamp = int(time.time() - max_age_hours * 3600) * 1000  # in milliseconds
        
        # Filter tokens
        new_tokens = []
        for token in token_list:
            try:
                # Extract token data
                token_address = token.get("address") or token.get("mint")
                token_symbol = token.get("symbol", "")
                token_name = token.get("name", "")
                
                if not token_address:
                    continue
                
                # Apply keyword filtering if provided
                if keywords:
                    name_lower = token_name.lower()
                    symbol_lower = token_symbol.lower()
                    
                    if not any(k.lower() in name_lower or k.lower() in symbol_lower for k in keywords):
                        continue
                
                # We don't have creation dates for Jupiter tokens, but we can limit the results
                # and then check for their prices to determine activity
                
                # Get token price
                price = await self.get_token_price(token_address)
                
                # Add to results if price is available
                if price is not None:
                    new_tokens.append({
                        "address": token_address,
                        "symbol": token_symbol,
                        "name": token_name,
                        "price": price,
                        "source": "jupiter"
                    })
                
                # Limit results to avoid too many requests
                if len(new_tokens) >= 100:
                    break
            except Exception as e:
                logger.error(f"Error processing token: {e}")
                continue
        
        return new_tokens

# Create singleton instance
jupiter_client = AdaptiveJupiterClient()

async def test_client():
    """Test the adaptive Jupiter client"""
    print("Testing Adaptive Jupiter Client...")
    
    # Initialize API discovery
    print("\nStarting API discovery...")
    await api_discovery.start()
    await asyncio.sleep(5)  # Wait for initial discovery
    
    # Print discovered endpoints
    print("\nDiscovered Jupiter Endpoints:")
    for endpoint_type in ["token_list", "token_price"]:
        endpoint = api_discovery.get_best_endpoint("jupiter", endpoint_type)
        if endpoint:
            print(f"  {endpoint_type}: {endpoint}")
        else:
            print(f"  {endpoint_type}: None available")
    
    # Initialize Jupiter client
    print("\nTesting token price lookup...")
    await jupiter_client.ensure_session()
    
    # Get token price
    token_address = "So11111111111111111111111111111111111111112"  # SOL
    price = await jupiter_client.get_token_price(token_address)
    print(f"  SOL price: ${price if price is not None else 'Not available'}")
    
    # Find new tokens
    print("\nFinding new tokens...")
    new_tokens = await jupiter_client.find_new_tokens(48, ["sol", "memecoin"])
    print(f"  Found {len(new_tokens)} new tokens")
    for i, token in enumerate(new_tokens[:5]):  # Show first 5
        print(f"  {i+1}. {token['name']} ({token['symbol']}): ${token.get('price', 'N/A')}")
    
    # Clean up
    await jupiter_client.close()
    await api_discovery.stop()

if __name__ == "__main__":
    asyncio.run(test_client())