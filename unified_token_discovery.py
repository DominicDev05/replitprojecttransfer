#!/usr/bin/env python3
"""
Unified Token Discovery

This module provides a unified approach to discovering new tokens on Solana by combining
multiple data sources (Jupiter and BirdEye) for better reliability.
"""

import os
import sys
import json
import time
import asyncio
import logging
import aiohttp
import random
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class RateLimiter:
    """Simple rate limiter to prevent API bans"""
    
    def __init__(self, calls_per_second=1):
        """
        Initialize rate limiter
        
        Parameters:
        - calls_per_second: Number of calls allowed per second (can be fractional)
        """
        self.calls_per_second = float(calls_per_second)
        self.min_interval = 1.0 / self.calls_per_second
        self.last_call_time = 0
    
    async def wait(self):
        """Wait if needed to respect rate limit"""
        current_time = time.time()
        elapsed = current_time - self.last_call_time
        
        if elapsed < self.min_interval:
            wait_time = self.min_interval - elapsed
            logger.debug(f"Rate limiting: waiting {wait_time:.2f}s")
            await asyncio.sleep(wait_time)
        
        self.last_call_time = time.time()

class BirdEyeClient:
    """Client for interacting with the BirdEye API for token pricing"""
    
    # API endpoints
    BASE_URL = "https://public-api.birdeye.so"
    TOKEN_PRICE_ENDPOINT = "/defi/price"  # Working endpoint
    
    def __init__(self, api_key=None):
        """
        Initialize the BirdEye client
        
        Parameters:
        - api_key: BirdEye API key (optional, will use env var if not provided)
        """
        self.api_key = api_key or os.environ.get("BIRDEYE_API_KEY", "")
        if not self.api_key:
            logger.warning("No BirdEye API key provided")
        
        # Use a very conservative rate limit to prevent API bans - 1 call per 2 seconds
        self.rate_limiter = RateLimiter(calls_per_second=1)
        
        # Cache for token information
        self.token_cache = {}
        self.cache_expiry = {}
        self.cache_ttl = 300  # 5 minutes
    
    def _make_headers(self):
        """Create headers for API requests"""
        return {
            "X-API-KEY": self.api_key,
            "accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Origin": "https://birdeye.so",
            "Referer": "https://birdeye.so/"
        }
    
    async def _api_get(self, endpoint, params=None):
        """
        Make a GET request to the BirdEye API
        
        Parameters:
        - endpoint: API endpoint
        - params: URL parameters
        
        Returns:
        - API response as JSON or None on error
        """
        # Wait for rate limit
        await self.rate_limiter.wait()
        
        # Build URL
        url = f"{self.BASE_URL}{endpoint}"
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=self._make_headers(), params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        return data
                    elif response.status == 429:
                        logger.warning(f"Rate limited by BirdEye API, status: {response.status}")
                        # Exponential backoff
                        backoff = random.uniform(2, 5)
                        logger.info(f"Backing off for {backoff:.2f} seconds")
                        await asyncio.sleep(backoff)
                        return None
                    else:
                        logger.error(f"BirdEye API error: {response.status}")
                        error_text = await response.text()
                        logger.error(error_text)
                        return None
        except Exception as e:
            logger.error(f"Exception in BirdEye API call: {e}")
            return None
    
    async def get_token_price(self, token_address):
        """
        Get token price and information using the working /defi/price endpoint
        
        Parameters:
        - token_address: Solana token address
        
        Returns:
        - Token information dict
        """
        # Check cache first
        if token_address in self.token_cache and time.time() < self.cache_expiry.get(token_address, 0):
            logger.debug(f"Using cached price data for {token_address}")
            return self.token_cache[token_address]
        
        # Make API request with params for the working endpoint
        params = {
            "address": token_address
        }
        
        data = await self._api_get(self.TOKEN_PRICE_ENDPOINT, params)
        
        # Handle errors
        if not data:
            logger.warning(f"Failed to get token price for {token_address} - No data returned")
            return None
            
        logger.debug(f"Token Price API Response Keys: {data.keys() if data else 'None'}")
            
        # Handle response format from the /defi/price endpoint
        if data and "data" in data and "success" in data and data["success"]:
            if "value" in data["data"] and isinstance(data["data"]["value"], (int, float)):
                # The /defi/price endpoint returns price as a numeric value
                # We need to construct other token info from available fields
                price_data = data["data"]
                
                # Basic token info with price and price change
                token_info = {
                    "address": token_address,
                    "price": price_data.get("value", 0),
                    "price_change_24h": price_data.get("priceChange24h", 0),
                    "timestamp": price_data.get("updateUnixTime", int(time.time())),
                    "source": "birdeye"
                }
                
                # Cache the result
                self.token_cache[token_address] = token_info
                self.cache_expiry[token_address] = time.time() + self.cache_ttl
                
                return token_info
        
        logger.warning(f"Failed to parse token price data for {token_address}")
        return None

class JupiterClient:
    """Client for interacting with the Jupiter API for token discovery"""
    
    # API endpoints
    TOKEN_LIST_URL = "https://token.jup.ag/all"
    
    def __init__(self):
        """Initialize the Jupiter client"""
        # Use a conservative rate limit
        self.rate_limiter = RateLimiter(calls_per_second=1)  # Rate limited
        
        # Cache for token list
        self.token_list_cache = None
        self.token_list_expiry = 0
        self.cache_ttl = 300  # 5 minutes
    
    async def _api_get(self, url, params=None):
        """
        Make a GET request to an API
        
        Parameters:
        - url: Full URL to request
        - params: URL parameters
        
        Returns:
        - API response as JSON or None on error
        """
        # Wait for rate limit
        await self.rate_limiter.wait()
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params) as response:
                    if response.status == 200:
                        # Try to parse as JSON
                        try:
                            data = await response.json()
                            return data
                        except:
                            text = await response.text()
                            logger.error(f"Failed to parse JSON response: {text[:100]}...")
                            return None
                    elif response.status == 429:
                        logger.warning(f"Rate limited by API, status: {response.status}")
                        # Exponential backoff
                        backoff = random.uniform(2, 5)
                        logger.info(f"Backing off for {backoff:.2f} seconds")
                        await asyncio.sleep(backoff)
                        return None
                    else:
                        logger.error(f"API error: {response.status}")
                        logger.error(await response.text())
                        return None
        except Exception as e:
            logger.error(f"Exception in API call: {e}")
            return None
    
    async def get_token_list(self, force_refresh=False):
        """
        Get the list of all tokens supported by Jupiter
        
        Parameters:
        - force_refresh: Force refresh of token list
        
        Returns:
        - List of tokens
        """
        # Check cache first, unless force refresh
        if not force_refresh and self.token_list_cache and time.time() < self.token_list_expiry:
            logger.debug("Using cached token list")
            return self.token_list_cache
        
        # Fetch token list
        logger.info("Fetching Jupiter token list")
        tokens = await self._api_get(self.TOKEN_LIST_URL)
        
        if tokens:
            logger.info(f"Fetched {len(tokens)} tokens from Jupiter")
            
            # Cache the result
            self.token_list_cache = tokens
            self.token_list_expiry = time.time() + self.cache_ttl
            
            return tokens
        else:
            logger.error("Failed to fetch Jupiter token list")
            return []

class UnifiedTokenDiscovery:
    """
    Unified token discovery using multiple data sources for reliability
    """
    
    def __init__(self, birdeye_api_key=None):
        """
        Initialize the unified token discovery
        
        Parameters:
        - birdeye_api_key: BirdEye API key (optional)
        """
        self.birdeye_client = BirdEyeClient(api_key=birdeye_api_key)
        self.jupiter_client = JupiterClient()
        
        # Cache for token data
        self.tokens_cache = {}
        self.cache_expiry = {}
        self.cache_ttl = 300  # 5 minutes
    
    async def discover_tokens(self, max_age_hours=48, max_tokens=20):
        """
        Discover new tokens using multiple data sources
        
        Parameters:
        - max_age_hours: Maximum age of tokens in hours (not used directly)
        - max_tokens: Maximum number of tokens to return
        
        Returns:
        - List of discovered tokens
        """
        logger.info(f"Discovering tokens using unified approach (max count: {max_tokens})")
        
        # Get token list from Jupiter
        tokens = await self.jupiter_client.get_token_list()
        
        if not tokens:
            logger.warning("No tokens in Jupiter token list")
            return []
        
        # Shuffle tokens to get a random selection each time
        random.shuffle(tokens)
        
        # We'll focus on tokens with complete metadata first
        candidate_tokens = []
        for token in tokens:
            # Skip tokens without required data
            if not all(key in token for key in ["address", "symbol", "name"]):
                continue
                
            # Skip wrapped SOL and well-known tokens
            if token.get("symbol") in ["SOL", "USDC", "USDT", "BTC", "ETH"]:
                continue
                
            # Skip tokens that don't look like memecoins (simple heuristic)
            symbol = token.get("symbol", "").upper()
            name = token.get("name", "").upper()
            
            # Simple memecoin heuristic - short symbol, possibly contains "MEME", "DOG", "CAT", etc.
            memecoin_keywords = ["MEME", "DOG", "CAT", "PEPE", "FROG", "SHIB", "APE", "MOON", "ELON", "DOGE"]
            looks_like_memecoin = len(symbol) <= 10 and (
                any(keyword in symbol for keyword in memecoin_keywords) or
                any(keyword in name for keyword in memecoin_keywords)
            )
            
            if not looks_like_memecoin:
                continue
                
            candidate_tokens.append(token)
            
            # Limit the number of candidates
            if len(candidate_tokens) >= max_tokens * 2:
                break
        
        logger.info(f"Found {len(candidate_tokens)} potential memecoin candidates")
        
        # Get price data from BirdEye for each token
        discovered_tokens = []
        for token in candidate_tokens[:max_tokens * 2]:  # Try more candidates to get enough valid ones
            token_address = token["address"]
            
            # Get price data from BirdEye
            price_data = await self.birdeye_client.get_token_price(token_address)
            
            # Even if we don't get price data, we'll still include the token with default values
            # This ensures we don't miss new tokens that might not have pricing data yet
            token_entry = {
                "address": token["address"],
                "name": token["name"],
                "symbol": token["symbol"],
                "price": 0,
                "price_change_24h": 0,
                "timestamp": int(time.time()),
                "source": "unified"
            }
            
            # Update with price data if available
            if price_data:
                token_entry.update({
                    "price": price_data.get("price", 0),
                    "price_change_24h": price_data.get("price_change_24h", 0),
                    "has_price_data": True
                })
            else:
                token_entry["has_price_data"] = False
                
            discovered_tokens.append(token_entry)
            
            # Limit to requested token count
            if len(discovered_tokens) >= max_tokens:
                break
                
            # Add small delay between requests to avoid rate limiting
            await asyncio.sleep(0.5)
        
        logger.info(f"Successfully discovered {len(discovered_tokens)} tokens with price data")
        return discovered_tokens

async def test_discovery():
    """Test the unified token discovery"""
    discovery = UnifiedTokenDiscovery()
    
    # Discover tokens
    logger.info("Testing token discovery...")
    tokens = await discovery.discover_tokens(max_age_hours=48, max_tokens=5)
    
    logger.info(f"Discovered {len(tokens)} tokens")
    if tokens:
        logger.info(f"First token: {tokens[0]}")

if __name__ == "__main__":
    asyncio.run(test_discovery())