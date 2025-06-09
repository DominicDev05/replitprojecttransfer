#!/usr/bin/env python3
"""
Birdeye API Integration for Token Discovery

This module provides Birdeye API integration as an alternative to DexScreener
for token validation and market data retrieval.
"""

import os
import time
import logging
import aiohttp
import asyncio
from typing import Dict, List, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class BirdeyeAPI:
    """
    Birdeye API client for token validation and market data
    """
    
    def __init__(self):
        """Initialize Birdeye API client"""
        self.base_url = "https://public-api.birdeye.so/public"
        self.api_key = os.getenv("BIRDEYE_API_KEY")
        self.session = None
        self.rate_limit_delay = 0.2  # 200ms between requests
        self.last_request_time = 0
        
        if not self.api_key:
            logger.warning("BIRDEYE_API_KEY not found - using public endpoints only")
        
        self.headers = {
            "Accept": "application/json",
            "X-API-KEY": self.api_key or ""
        }
    
    async def ensure_session(self) -> aiohttp.ClientSession:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                headers=self.headers,
                timeout=aiohttp.ClientTimeout(total=30)
            )
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def _rate_limit(self):
        """Apply rate limiting between requests"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < self.rate_limit_delay:
            await asyncio.sleep(self.rate_limit_delay - time_since_last)
        
        self.last_request_time = time.time()
    
    async def get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token information from Birdeye API
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token information or None if failed
        """
        try:
            await self._rate_limit()
            session = await self.ensure_session()
            
            url = f"{self.base_url}/token/{token_address}"
            
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get("data")
                elif response.status == 429:
                    logger.warning(f"Birdeye rate limit hit for {token_address}")
                    await asyncio.sleep(1)
                    return None
                else:
                    logger.warning(f"Birdeye API error {response.status} for {token_address}")
                    return None
                    
        except Exception as e:
            logger.error(f"Error fetching token info from Birdeye: {e}")
            return None
    
    async def get_token_price(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get current token price from Birdeye API
        
        Args:
            token_address: Token mint address
            
        Returns:
            Price information or None if failed
        """
        try:
            await self._rate_limit()
            session = await self.ensure_session()
            
            url = f"{self.base_url}/price"
            params = {"address": token_address}
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get("data")
                elif response.status == 429:
                    logger.warning(f"Birdeye rate limit hit for price {token_address}")
                    await asyncio.sleep(1)
                    return None
                else:
                    logger.warning(f"Birdeye price API error {response.status} for {token_address}")
                    return None
                    
        except Exception as e:
            logger.error(f"Error fetching price from Birdeye: {e}")
            return None
    
    async def validate_token_market_data(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Validate token and get market data from Birdeye
        
        Args:
            token_address: Token mint address
            
        Returns:
            Validation result with market data
        """
        try:
            # Get both token info and price
            token_info = await self.get_token_info(token_address)
            price_info = await self.get_token_price(token_address)
            
            if not token_info:
                return None
            
            # Extract market data
            market_data = {
                "address": token_address,
                "name": token_info.get("name", "Unknown"),
                "symbol": token_info.get("symbol", "Unknown"),
                "market_cap": token_info.get("mc", 0),
                "liquidity": token_info.get("liquidity", 0),
                "volume_24h": token_info.get("v24hUSD", 0),
                "price": price_info.get("value", 0) if price_info else 0,
                "decimals": token_info.get("decimals", 9),
                "source": "birdeye"
            }
            
            logger.info(f"Birdeye validation for {token_info.get('symbol', 'Unknown')}: "
                       f"MC=${market_data['market_cap']:,.0f}, "
                       f"Liquidity=${market_data['liquidity']:,.0f}")
            
            return market_data
            
        except Exception as e:
            logger.error(f"Error validating token {token_address} with Birdeye: {e}")
            return None

async def test_birdeye_api():
    """Test the Birdeye API integration"""
    api = BirdeyeAPI()
    
    # Test with a known token (e.g., SOL)
    test_token = "So11111111111111111111111111111111111111112"  # Wrapped SOL
    
    print("Testing Birdeye API...")
    
    result = await api.validate_token_market_data(test_token)
    
    if result:
        print(f"Success! Token: {result['symbol']}")
        print(f"Market Cap: ${result['market_cap']:,.2f}")
        print(f"Liquidity: ${result['liquidity']:,.2f}")
        print(f"Price: ${result['price']:,.6f}")
    else:
        print("Failed to get token data")
    
    await api.close()

if __name__ == "__main__":
    asyncio.run(test_birdeye_api())