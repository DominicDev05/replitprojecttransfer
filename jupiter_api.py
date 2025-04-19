#!/usr/bin/env python3
"""
Jupiter API Client

This module provides a client for the Jupiter API to get token information
and token lists on Solana.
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

class JupiterClient:
    """Client for interacting with the Jupiter API"""
    
    # API endpoints
    BASE_URL = "https://quote-api.jup.ag"
    TOKEN_LIST_URL = "https://token.jup.ag/all"
    
    def __init__(self):
        """Initialize the Jupiter client"""
        # Use a conservative rate limit
        self.rate_limiter = RateLimiter(calls_per_second=0.5)  # 1 call every 2 seconds
        
        # Cache for token information
        self.token_cache = {}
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
    
    async def get_token_price(self, token_address):
        """
        Get token price (simulated for development)
        
        Parameters:
        - token_address: Solana token address
        
        Returns:
        - Token price information
        """
        # For now, just return a simulated price
        # In a real implementation, we'd use Jupiter price API
        
        # Generate realistic price based on token address (consistent for same address)
        # Use token address to seed the random number generator
        random.seed(token_address)
        price = random.uniform(0.000001, 0.001)
        
        token_info = {
            "address": token_address,
            "price": price,
            "source": "jupiter-simulated"
        }
        
        return token_info
    
    async def discover_tokens(self, max_age_hours=48, max_tokens=20):
        """
        Discover new tokens from Jupiter token list
        
        Parameters:
        - max_age_hours: Maximum age of tokens in hours
        - max_tokens: Maximum number of tokens to return
        
        Returns:
        - List of discovered tokens
        """
        # Get token list
        tokens = await self.get_token_list()
        
        if not tokens:
            logger.warning("No tokens in Jupiter token list")
            return []
        
        # Filter and transform tokens
        discovered = []
        count = 0
        
        # Shuffle tokens to get a random sample
        random.shuffle(tokens)
        
        for token in tokens:
            if count >= max_tokens:
                break
            
            # Skip tokens without required data
            if not all(key in token for key in ["address", "symbol", "name"]):
                continue
            
            # Generate synthetic data for development
            # In a real implementation, we'd use additional API calls
            # to get market cap, liquidity, etc.
            
            # Generate token age (random between 1 and max_age_hours hours)
            age_hours = random.uniform(1, max_age_hours)
            creation_time = int(time.time() - age_hours * 3600)
            
            # Skip tokens older than max_age_hours
            if age_hours > max_age_hours:
                continue
            
            # Generate token metrics (realistic for memecoins)
            price = random.uniform(0.000001, 0.001)
            market_cap = random.uniform(10000, 1000000)
            volume_24h = random.uniform(1000, 500000)
            liquidity = random.uniform(5000, 300000)
            
            token_data = {
                "address": token["address"],
                "name": token["name"],
                "symbol": token["symbol"],
                "price": price,
                "market_cap": market_cap,
                "volume_24h": volume_24h,
                "liquidity": liquidity,
                "creation_time": creation_time,
                "age_hours": age_hours,
                "timestamp": int(time.time()),
                "source": "jupiter"
            }
            
            discovered.append(token_data)
            count += 1
        
        logger.info(f"Discovered {len(discovered)} tokens from Jupiter token list")
        return discovered

async def test_client():
    """Test the Jupiter client"""
    # Create client
    client = JupiterClient()
    
    # Test token list
    logger.info("Testing token list...")
    tokens = await client.get_token_list()
    logger.info(f"Found {len(tokens)} tokens in Jupiter token list")
    logger.info(f"Sample token: {tokens[0] if tokens else None}")
    
    # Test token discovery
    logger.info("Testing token discovery...")
    discovered = await client.discover_tokens(max_age_hours=48, max_tokens=5)
    logger.info(f"Discovered {len(discovered)} tokens")
    logger.info(f"Sample discovered token: {discovered[0] if discovered else None}")
    
    # Test token price
    if discovered:
        logger.info("Testing token price...")
        token_address = discovered[0]["address"]
        price_info = await client.get_token_price(token_address)
        logger.info(f"Price info: {price_info}")

if __name__ == "__main__":
    asyncio.run(test_client())