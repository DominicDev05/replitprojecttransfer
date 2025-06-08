#!/usr/bin/env python3
"""
Adaptive DexScreener API Client

This module provides a self-healing DexScreener API client that automatically
discovers and adapts to API endpoint changes.

Key features:
1. Automatic endpoint discovery and adaptation
2. Built-in circuit breaker
3. Response caching
4. Rate limit handling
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
    filename="dexscreener_api.log"
)
logger = logging.getLogger("adaptive_dexscreener")

# Constants
CACHE_FILE = "data/dexscreener_cache.json"
CACHE_TTL = 300  # 5 minutes
RATE_LIMIT_COOLDOWN = 60  # 1 minute

# Ensure data directory exists
os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)

class AdaptiveDexScreenerClient:
    """
    Self-healing DexScreener API client that automatically adapts to API changes.
    """
    
    def __init__(self):
        """Initialize the adaptive DexScreener client"""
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
        logger.warning(f"Circuit breaker opened for DexScreener API for {self.circuit_reset_timeout}s")
    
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
        Make a request to the DexScreener API.
        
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
                        logger.warning(f"Rate limited by DexScreener API: {response.status}")
                        self.rate_limited_until = time.time() + RATE_LIMIT_COOLDOWN
                        return None
                    else:
                        # Other error
                        logger.error(f"Error from DexScreener API: {response.status}")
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
                        logger.warning(f"Rate limited by DexScreener API: {response.status}")
                        self.rate_limited_until = time.time() + RATE_LIMIT_COOLDOWN
                        return None
                    else:
                        # Other error
                        logger.error(f"Error from DexScreener API: {response.status}")
                        self.failure_count += 1
                        
                        # Open circuit breaker if too many failures
                        if self.failure_count >= self.failure_threshold:
                            self._open_circuit_breaker()
                        
                        return None
        except Exception as e:
            logger.error(f"Error making request to DexScreener API: {e}")
            self.failure_count += 1
            
            # Open circuit breaker if too many failures
            if self.failure_count >= self.failure_threshold:
                self._open_circuit_breaker()
            
            return None
    
    async def search_tokens(self, query: str) -> List[Dict[str, Any]]:
        """
        Search for tokens using DexScreener API.
        
        Args:
            query: Search query
            
        Returns:
            List of matching tokens
        """
        # Get the best endpoint for token search
        endpoint_url = api_discovery.get_best_endpoint("dexscreener", "token_search")
        
        if not endpoint_url:
            logger.warning("No token search endpoint available")
            return []
        
        # Make request
        params = {"q": query}
        response = await self._make_request("token_search", endpoint_url, params)
        
        if not response:
            return []
        
        # Extract tokens from response
        try:
            tokens = []
            
            # Get pairs from response
            pairs = response.get("pairs", [])
            
            # Process pairs
            for pair in pairs:
                try:
                    # Check if it's a Solana pair
                    if pair.get("chainId") != "solana":
                        continue
                    
                    # Extract token data
                    base_token = pair.get("baseToken", {})
                    token_address = base_token.get("address")
                    token_symbol = base_token.get("symbol", "")
                    token_name = base_token.get("name", "")
                    
                    if not token_address:
                        continue
                    
                    # Get price
                    price_usd = pair.get("priceUsd")
                    
                    # Add to results
                    tokens.append({
                        "address": token_address,
                        "symbol": token_symbol,
                        "name": token_name,
                        "price": float(price_usd) if price_usd else None,
                        "source": "dexscreener"
                    })
                except Exception as e:
                    logger.error(f"Error processing pair: {e}")
                    continue
            
            return tokens
        except Exception as e:
            logger.error(f"Error extracting tokens: {e}")
            return []
    
    async def get_recent_tokens(self) -> List[Dict[str, Any]]:
        """
        Get recently listed tokens from DexScreener.
        
        Returns:
            List of recently listed tokens
        """
        # Get the best endpoint for recent tokens
        endpoint_url = api_discovery.get_best_endpoint("dexscreener", "token_list")
        
        if not endpoint_url:
            logger.warning("No recent tokens endpoint available")
            return []
        
        # Make request
        response = await self._make_request("token_list", endpoint_url)
        
        if not response:
            return []
        
        # Extract tokens from response
        try:
            tokens = []
            
            # Get pairs from response
            pairs = response.get("pairs", [])
            
            # Process pairs
            for pair in pairs:
                try:
                    # Check if it's a Solana pair
                    if pair.get("chainId") != "solana":
                        continue
                    
                    # Extract token data
                    base_token = pair.get("baseToken", {})
                    token_address = base_token.get("address")
                    token_symbol = base_token.get("symbol", "")
                    token_name = base_token.get("name", "")
                    
                    if not token_address:
                        continue
                    
                    # Get price and volume
                    price_usd = pair.get("priceUsd")
                    volume_usd = pair.get("volume", {}).get("h24")
                    
                    # Add to results
                    tokens.append({
                        "address": token_address,
                        "symbol": token_symbol,
                        "name": token_name,
                        "price": float(price_usd) if price_usd else None,
                        "volume_24h": float(volume_usd) if volume_usd else None,
                        "source": "dexscreener"
                    })
                except Exception as e:
                    logger.error(f"Error processing pair: {e}")
                    continue
            
            return tokens
        except Exception as e:
            logger.error(f"Error extracting tokens: {e}")
            return []
    
    async def find_new_tokens(self, max_age_hours: int = 48, keywords: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Find new tokens from DexScreener.
        
        Args:
            max_age_hours: Maximum age of tokens in hours (not used for DexScreener as it returns recent tokens)
            keywords: Optional list of keywords to filter tokens
            
        Returns:
            List of new tokens
        """
        # Get recent tokens
        tokens = await self.get_recent_tokens()
        
        if not tokens:
            # Try searching for tokens if we couldn't get recent ones
            if keywords and len(keywords) > 0:
                for keyword in keywords[:5]:  # Limit to first 5 keywords to avoid too many requests
                    search_tokens = await self.search_tokens(keyword)
                    tokens.extend(search_tokens)
        
        # Apply keyword filtering if provided
        if keywords:
            filtered_tokens = []
            for token in tokens:
                name = token.get("name", "").lower()
                symbol = token.get("symbol", "").lower()
                
                if any(keyword.lower() in name or keyword.lower() in symbol for keyword in keywords):
                    filtered_tokens.append(token)
            
            return filtered_tokens
        
        return tokens

# Create singleton instance
dexscreener_client = AdaptiveDexScreenerClient()

async def test_client():
    """Test the adaptive DexScreener client"""
    print("Testing Adaptive DexScreener Client...")
    
    # Initialize API discovery
    print("\nStarting API discovery...")
    await api_discovery.start()
    await asyncio.sleep(5)  # Wait for initial discovery
    
    # Print discovered endpoints
    print("\nDiscovered DexScreener Endpoints:")
    for endpoint_type in ["token_search", "token_list"]:
        endpoint = api_discovery.get_best_endpoint("dexscreener", endpoint_type)
        if endpoint:
            print(f"  {endpoint_type}: {endpoint}")
        else:
            print(f"  {endpoint_type}: None available")
    
    # Initialize DexScreener client
    await dexscreener_client.ensure_session()
    
    # Search for tokens
    print("\nSearching for tokens...")
    search_tokens = await dexscreener_client.search_tokens("sol")
    print(f"  Found {len(search_tokens)} matching tokens")
    for i, token in enumerate(search_tokens[:5]):  # Show first 5
        print(f"  {i+1}. {token['name']} ({token['symbol']}): ${token.get('price', 'N/A')}")
    
    # Get recent tokens
    print("\nGetting recent tokens...")
    recent_tokens = await dexscreener_client.get_recent_tokens()
    print(f"  Found {len(recent_tokens)} recent tokens")
    for i, token in enumerate(recent_tokens[:5]):  # Show first 5
        print(f"  {i+1}. {token['name']} ({token['symbol']}): ${token.get('price', 'N/A')}")
    
    # Find new tokens
    print("\nFinding new tokens...")
    new_tokens = await dexscreener_client.find_new_tokens(48, ["sol", "memecoin"])
    print(f"  Found {len(new_tokens)} new tokens")
    for i, token in enumerate(new_tokens[:5]):  # Show first 5
        print(f"  {i+1}. {token['name']} ({token['symbol']}): ${token.get('price', 'N/A')}")
    
    # Clean up
    await dexscreener_client.close()
    await api_discovery.stop()

if __name__ == "__main__":
    asyncio.run(test_client())