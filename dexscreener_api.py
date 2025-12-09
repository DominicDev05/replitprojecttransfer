"""
DexScreener API Integration

This module provides functions for retrieving token data from DexScreener,
which gives us real-time DEX trading data for Solana tokens.
"""

import os
import time
import json
import asyncio
import logging
import aiohttp
import random
from typing import Dict, List, Optional, Any, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Constants
DEFAULT_CACHE_TTL = 300  # 5 minutes

class RateLimiter:
    """Simple rate limiter to prevent API bans"""
    
    def __init__(self, calls_per_second=1):
        """
        Initialize rate limiter
        
        Parameters:
        - calls_per_second: Number of calls allowed per second (can be fractional)
        """
        # Convert to int if needed to avoid type errors, but store as float for calculations
        self._calls_per_second = float(calls_per_second)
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

class DexScreenerClient:
    """Client for interacting with the DexScreener API"""
    
    # API endpoints
    BASE_URL = "https://api.dexscreener.com/latest/dex"
    SEARCH_ENDPOINT = "/search"
    TOKENS_ENDPOINT = "/tokens"
    PAIRS_ENDPOINT = "/pairs"
    
    def __init__(self):
        """Initialize the DexScreener client"""
        # Use a conservative rate limit - 1 call every 2 seconds
        self.rate_limiter = RateLimiter(calls_per_second=0.5)
        
        # Cache for API responses
        self.cache = {}
        self.cache_expiry = {}
        self.cache_ttl = DEFAULT_CACHE_TTL
    
    async def _api_get(self, endpoint, params=None):
        """
        Make a GET request to the DexScreener API
        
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
        
        # Add browser-like headers to avoid 403 errors
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://dexscreener.com/",
            "Origin": "https://dexscreener.com"
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, headers=headers) as response:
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
                        logger.warning(f"Rate limited by DexScreener API, status: {response.status}")
                        # Exponential backoff
                        backoff = random.uniform(5, 10)  # Longer backoff
                        logger.info(f"Backing off for {backoff:.2f} seconds")
                        await asyncio.sleep(backoff)
                        return None
                    elif response.status == 403:
                        logger.warning(f"Access forbidden (403) from DexScreener API")
                        # Try alternative approach - make note in logs
                        logger.info("Will try alternative endpoint in discovery pipeline")
                        return None
                    elif response.status == 404:
                        logger.warning(f"Resource not found (404) from DexScreener API")
                        # Resource might be temporarily unavailable
                        logger.info("Will try alternative endpoint in discovery pipeline")
                        return None
                    else:
                        logger.error(f"DexScreener API error: {response.status}")
                        logger.error(await response.text())
                        return None
        except Exception as e:
            logger.error(f"Exception in DexScreener API call: {e}")
            return None
    
    async def search_tokens(self, query):
        """
        Search for tokens by name or symbol
        
        Parameters:
        - query: Search query (token name or symbol)
        
        Returns:
        - List of matching tokens
        """
        # Check cache first
        cache_key = f"search_{query}"
        if cache_key in self.cache and time.time() < self.cache_expiry.get(cache_key, 0):
            logger.debug(f"Using cached search results for '{query}'")
            return self.cache[cache_key]
        
        # Make API request
        params = {"q": query}
        data = await self._api_get(self.SEARCH_ENDPOINT, params)
        
        if not data:
            logger.warning(f"Failed to search for tokens with query '{query}'")
            return None
        
        # Extract tokens from pairs data
        tokens = []
        if "pairs" in data and isinstance(data["pairs"], list):
            # Process pairs to extract token information
            for pair in data["pairs"]:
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
        
        # Cache the result
        self.cache[cache_key] = tokens
        self.cache_expiry[cache_key] = time.time() + self.cache_ttl
        
        return tokens
    
    async def get_token_by_address(self, address):
        """
        Get token information by address
        
        Parameters:
        - address: Token address
        
        Returns:
        - Token information
        """
        # Check cache first
        cache_key = f"token_{address}"
        if cache_key in self.cache and time.time() < self.cache_expiry.get(cache_key, 0):
            logger.debug(f"Using cached token data for {address}")
            return self.cache[cache_key]
        
        # Make API request
        endpoint = f"{self.TOKENS_ENDPOINT}/{address}"
        data = await self._api_get(endpoint)
        
        if not data:
            logger.warning(f"Failed to get token data for {address}")
            return None
        
        # Extract token information from pairs
        token_info = None
        if "pairs" in data and isinstance(data["pairs"], list) and len(data["pairs"]) > 0:
            # Use the first pair with the highest liquidity
            pairs = sorted(data["pairs"], key=lambda x: x.get("liquidity", {}).get("usd", 0) or 0, reverse=True)
            pair = pairs[0]
            
            # 🆕 Dec 9, 2025: Count total DEX pairs for this token (AI learning sub-factor)
            dex_pair_count = len(data["pairs"])
            
            if pair.get("baseToken", {}).get("address") == address:
                token = pair.get("baseToken", {})
            else:
                token = pair.get("quoteToken", {})
            
            token_info = {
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
                "dex_pair_count": dex_pair_count,  # 🆕 Dec 9, 2025: Number of trading pairs
                "source": "dexscreener"
            }
        
        # Cache the result
        if token_info:
            self.cache[cache_key] = token_info
            self.cache_expiry[cache_key] = time.time() + self.cache_ttl
        
        return token_info
    
    async def discover_new_tokens(self, max_tokens=20):
        """
        Discover recent new tokens by checking recent pairs
        
        Parameters:
        - max_tokens: Maximum number of tokens to return
        
        Returns:
        - List of discovered tokens
        """
        # First try 'meme', 'solana', 'sol' searches to find recent tokens
        search_queries = ["meme", "solana", "sol", "dog", "cat", "pepe"]
        all_tokens = []
        
        for query in search_queries:
            tokens = await self.search_tokens(query)
            if tokens:
                all_tokens.extend(tokens)
            
            # Small delay between searches
            await asyncio.sleep(0.5)
        
        # Deduplicate by token address
        unique_tokens = {}
        for token in all_tokens:
            if token and token.get("address") and token.get("address") not in unique_tokens:
                unique_tokens[token["address"]] = token
        
        # Convert to list and sort by creation time (most recent first)
        # If creation time isn't available, sort by timestamp
        token_list = list(unique_tokens.values())
        token_list.sort(key=lambda x: x.get("created_at", 0) or 0, reverse=True)
        
        return token_list[:max_tokens]

async def test_dexscreener():
    """Test the DexScreener API client"""
    client = DexScreenerClient()
    
    # Test token discovery
    logger.info("Testing token discovery...")
    tokens = await client.discover_new_tokens(max_tokens=5)
    
    logger.info(f"Discovered {len(tokens)} tokens")
    if tokens:
        for token in tokens:
            logger.info(f"Token: {token.get('symbol')} ({token.get('name')}) - ${token.get('price', 0)}")
    
    # Test token lookup by address
    if tokens and len(tokens) > 0:
        address = tokens[0]['address']
        logger.info(f"Looking up token by address: {address}")
        token_info = await client.get_token_by_address(address)
        
        if token_info:
            logger.info(f"Found token: {token_info.get('symbol')} (${token_info.get('price', 0)})")
            logger.info(f"Liquidity: ${token_info.get('liquidity', 0)}")
            logger.info(f"24h Volume: ${token_info.get('volume_24h', 0)}")

if __name__ == "__main__":
    asyncio.run(test_dexscreener())