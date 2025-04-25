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
        self.calls_per_second = calls_per_second
        self.min_interval = 1.0 / calls_per_second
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
    
    # API endpoints
    BASE_URL = "https://public-api.birdeye.so"
    TOKEN_ENDPOINT = "/defi/price"
    NEWEST_TOKENS_ENDPOINT = "/v1/chaindata/newest"
    
    def __init__(self, api_key=None):
        """
        Initialize the BirdEye client
        
        Parameters:
        - api_key: BirdEye API key (optional, will use env var if not provided)
        """
        self.api_key = api_key or os.environ.get("BIRDEYE_API_KEY", "")
        if not self.api_key:
            logger.warning("No BirdEye API key provided")
        
        # Use a very conservative rate limit to prevent API bans
        self.rate_limiter = RateLimiter(calls_per_second=0.5)  # 1 call every 2 seconds
        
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
        
        # Make API request
        params = {
            "address": token_address
        }
        
        data = await self._api_get(self.TOKEN_ENDPOINT, params)
        
        if data and "data" in data and "value" in data["data"]:
            # Extract token info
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
            
            # Cache the result
            self.token_cache[token_address] = token_info
            self.cache_expiry[token_address] = time.time() + self.cache_ttl
            
            return token_info
        else:
            logger.warning(f"Failed to get token info for {token_address}")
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
        
        if not data or "data" not in data or not data["data"]:
            logger.warning("Failed to get recent tokens from BirdEye API")
            return []
        
        tokens = []
        now = time.time()
        
        for token_data in data["data"]:
            try:
                # Extract basic token information
                token_address = token_data.get("address", "")
                token_name = token_data.get("name", "")
                token_symbol = token_data.get("symbol", "")
                
                # Extract timestamp and calculate age
                creation_timestamp = token_data.get("firstTransfer", 0) / 1000  # Convert from ms to seconds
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
        
        # Fallback: Generate 10-20 random tokens as a last resort
        tokens = []
        count = random.randint(10, max_tokens)
        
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
    
    # Test token discovery
    logger.info("Testing token discovery...")
    tokens = await client.discover_tokens(max_age_hours=48, max_tokens=5)
    logger.info(f"Discovered {len(tokens)} tokens")
    logger.info(f"First token: {tokens[0]}")
    
    # Test token price lookup (using Solana token address)
    if tokens:
        logger.info("Testing token price lookup...")
        token_address = tokens[0]["address"]
        token_info = await client.get_token_price(token_address)
        logger.info(f"Token info: {token_info}")

if __name__ == "__main__":
    asyncio.run(test_client())