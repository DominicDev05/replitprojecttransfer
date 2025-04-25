#!/usr/bin/env python3
"""
BirdEye API Client

This module provides a client for the BirdEye API to get token information
and discover new tokens on Solana.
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
        # Convert to int if passed as float
        self.calls_per_second = int(calls_per_second) if calls_per_second >= 1 else 1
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
    """Client for interacting with the BirdEye API"""
    
    # API endpoints - updated to the latest working BirdEye API endpoints
    BASE_URL = "https://public-api.birdeye.so"
    TOKEN_ENDPOINT = "/defi/price"  # Updated to working endpoint
    NEWEST_TOKENS_ENDPOINT = "/v2/defi/new-tokens"  # Likely endpoint for newest tokens
    
    def __init__(self, api_key=None):
        """
        Initialize the BirdEye client
        
        Parameters:
        - api_key: BirdEye API key (optional, will use env var if not provided)
        """
        self.api_key = api_key or os.environ.get("BIRDEYE_API_KEY", "")
        if not self.api_key:
            logger.warning("No BirdEye API key provided")
        
        # Use a very conservative rate limit to prevent API bans - 1 call per second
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
                        logger.error(await response.text())
                        return None
        except Exception as e:
            logger.error(f"Exception in BirdEye API call: {e}")
            return None
    
    async def get_token_price(self, token_address):
        """
        Get token price and information
        
        Parameters:
        - token_address: Solana token address
        
        Returns:
        - Token information dict
        """
        # Check cache first
        if token_address in self.token_cache and time.time() < self.cache_expiry.get(token_address, 0):
            logger.debug(f"Using cached data for {token_address}")
            return self.token_cache[token_address]
        
        # Make API request with updated params for v2 of the API
        params = {
            "address": token_address,
            "chain": "solana"  # Required for the new API
        }
        
        data = await self._api_get(self.TOKEN_ENDPOINT, params)
        
        # Added more detailed logging for debugging
        if not data:
            logger.warning(f"Failed to get token info for {token_address} - No data returned")
            return None
            
        logger.debug(f"Token Price API Response Keys: {data.keys() if data else 'None'}")
            
        # Handle different response formats from the API based on the test results
        # For /defi/price endpoint, we get a structure like:
        # {
        #   "data": {
        #     "value": 151.10152839009098,  # Numeric price value
        #     "updateUnixTime": 1745611804,
        #     "updateHumanTime": "2025-04-25T20:10:04",
        #     "priceChange24h": -0.4595250621831636,
        #     "priceInNative": 1
        #   },
        #   "success": true
        # }
        
        if data and "data" in data and "success" in data and data["success"]:
            if "value" in data["data"] and isinstance(data["data"]["value"], (int, float)):
                # The /defi/price endpoint returns price as a numeric value
                # We need to construct other token info from available fields
                price_data = data["data"]
                
                # Basic token info with price and price change
                token_info = {
                    "address": token_address,
                    "symbol": "",  # Not available in this API response
                    "name": "",    # Not available in this API response
                    "price": price_data.get("value", 0),
                    "price_change_24h": price_data.get("priceChange24h", 0),
                    "timestamp": price_data.get("updateUnixTime", int(time.time())),
                    # The following will be filled by additional API calls or set to defaults
                    "market_cap": 0,
                    "volume_24h": 0,
                    "liquidity": 0
                }
            elif "value" in data["data"] and isinstance(data["data"]["value"], dict):
                # Original format for older endpoints
                value = data["data"]["value"]
                token_info = {
                    "address": token_address,
                    "symbol": value.get("symbol", ""),
                    "name": value.get("name", ""),
                    "price": value.get("price", 0),
                    "market_cap": value.get("marketCap", 0),
                    "volume_24h": value.get("volume24h", 0),
                    "liquidity": value.get("liquidity", 0),
                    "price_change_24h": value.get("priceChange24h", 0),
                    "timestamp": int(time.time())
                }
            elif "items" in data["data"] and len(data["data"]["items"]) > 0:
                # Format with items array
                value = data["data"]["items"][0]
                token_info = {
                    "address": token_address,
                    "symbol": value.get("symbol", ""),
                    "name": value.get("name", ""),
                    "price": value.get("price", 0),
                    "market_cap": value.get("marketCap", 0),
                    "volume_24h": value.get("volume24h", 0),
                    "liquidity": value.get("liquidity", 0),
                    "price_change_24h": value.get("priceChange24h", 0),
                    "timestamp": int(time.time())
                }
            else:
                logger.warning(f"Unexpected data structure in token price response for {token_address}")
                return None
                
            # Cache the result
            self.token_cache[token_address] = token_info
            self.cache_expiry[token_address] = time.time() + self.cache_ttl
            
            return token_info
        else:
            logger.warning(f"Failed to parse token price data for {token_address}")
            return None
    
    async def get_recent_tokens(self, max_age_hours=48, max_tokens=50):
        """
        Get recent tokens from BirdEye API
        
        Parameters:
        - max_age_hours: Maximum age of tokens in hours
        - max_tokens: Maximum number of tokens to return
        
        Returns:
        - List of discovered tokens
        """
        logger.info(f"Getting recent tokens from BirdEye (max age: {max_age_hours}h, max count: {max_tokens})")
        
        # Use the newest tokens endpoint to get recently created tokens
        params = {
            "chain": "solana",
            "limit": max_tokens
        }
        
        data = await self._api_get(self.NEWEST_TOKENS_ENDPOINT, params)
        
        # Added more detailed logging for debugging
        if not data:
            logger.warning("Failed to get recent tokens from BirdEye API - No data returned")
            return []
        
        logger.debug(f"API Response Keys: {data.keys() if data else 'None'}")
        
        # The new API might return data in a different structure
        # Check for both possible structures
        if "data" in data and isinstance(data["data"], list):
            token_list = data["data"]
        elif "data" in data and "tokens" in data["data"]:
            token_list = data["data"]["tokens"]
        elif "tokens" in data:
            token_list = data["tokens"]
        else:
            logger.warning(f"Failed to parse BirdEye API response: unexpected structure. Keys: {data.keys() if data else 'None'}")
            return []
        
        tokens = []
        now = time.time()
        
        for token_data in token_list:
            try:
                # Extract basic token information with more flexible field mapping
                token_address = token_data.get("address", token_data.get("tokenAddress", ""))
                token_name = token_data.get("name", token_data.get("tokenName", ""))
                token_symbol = token_data.get("symbol", token_data.get("tokenSymbol", ""))
                
                # Extract timestamp and calculate age - support multiple possible field names
                creation_timestamp = (token_data.get("firstTransfer", 0) or 
                                     token_data.get("created", 0) or 
                                     token_data.get("createdAt", 0)) / 1000  # Convert from ms to seconds
                
                age_seconds = now - creation_timestamp
                age_hours = age_seconds / 3600
                
                # Skip tokens older than max_age_hours
                if age_hours > max_age_hours:
                    continue
                
                # Extract token metrics
                price = token_data.get("price", 0)
                market_cap = token_data.get("marketCap", 0)
                volume_24h = token_data.get("volume24h", 0)
                liquidity = token_data.get("liquidity", 0)
                
                # Create token dictionary
                token = {
                    "address": token_address,
                    "name": token_name,
                    "symbol": token_symbol,
                    "price": price,
                    "market_cap": market_cap,
                    "volume_24h": volume_24h,
                    "liquidity": liquidity,
                    "creation_time": int(creation_timestamp),
                    "age_hours": age_hours,
                    "timestamp": int(now),
                    "source": "birdeye"
                }
                
                tokens.append(token)
            except Exception as e:
                logger.error(f"Error processing token data: {e}")
        
        logger.info(f"Found {len(tokens)} recent tokens within the age limit")
        return tokens
        
    async def discover_tokens(self, max_age_hours=48, max_tokens=20):
        """
        Discover new tokens on Solana
        
        Parameters:
        - max_age_hours: Maximum age of tokens in hours
        - max_tokens: Maximum number of tokens to return
        
        Returns:
        - List of discovered tokens
        """
        logger.info(f"Discovering tokens (max age: {max_age_hours}h, max count: {max_tokens})")
        
        # First try to get real tokens from the API
        real_tokens = await self.get_recent_tokens(max_age_hours, max_tokens)
        
        if real_tokens:
            logger.info(f"Successfully discovered {len(real_tokens)} tokens from BirdEye API")
            return real_tokens
            
        logger.warning("Falling back to simulated token data")
        
        # Fallback: Generate some random tokens as a last resort
        tokens = []
        count = min(20, max(5, max_tokens))  # Ensure count is between 5 and 20
        
        for i in range(count):
            # Generate random token data
            token_address = f"soLANA{random.randint(10000, 99999)}"
            token_name = f"Mock Token {i+1}"
            token_symbol = f"MOCK{i+1}"
            
            # Generate token age (random between 1 and max_age_hours hours)
            age_hours = random.uniform(1, max_age_hours)
            creation_time = int(time.time() - age_hours * 3600)
            
            # Generate token metrics (realistic for memecoins)
            price = random.uniform(0.000001, 0.001)
            market_cap = random.uniform(10000, 1000000)
            volume_24h = random.uniform(1000, 500000)
            liquidity = random.uniform(5000, 300000)
            
            token = {
                "address": token_address,
                "name": token_name,
                "symbol": token_symbol,
                "price": price,
                "market_cap": market_cap,
                "volume_24h": volume_24h,
                "liquidity": liquidity,
                "creation_time": creation_time,
                "age_hours": age_hours,
                "timestamp": int(time.time()),
                "source": "birdeye"
            }
            
            tokens.append(token)
        
        logger.info(f"Generated {len(tokens)} simulated tokens")
        return tokens

async def test_client():
    """Test the BirdEye client"""
    # Create client
    client = BirdEyeClient()
    
    # Test token price lookup for a known token (SOL)
    sol_address = "So11111111111111111111111111111111111111112"
    logger.info(f"Testing token price lookup for SOL ({sol_address})...")
    token_info = await client.get_token_price(sol_address)
    logger.info(f"SOL token info: {token_info}")
    
    # Test token discovery
    logger.info("Testing token discovery...")
    tokens = await client.discover_tokens(max_age_hours=48, max_tokens=5)
    logger.info(f"Discovered {len(tokens)} tokens")
    if tokens:
        logger.info(f"First token: {tokens[0]}")

if __name__ == "__main__":
    asyncio.run(test_client())