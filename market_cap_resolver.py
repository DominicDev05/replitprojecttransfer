#!/usr/bin/env python3
"""
Market Cap Resolution Module

This module provides functions to resolve missing market cap data by fetching from alternative sources.
It helps improve the token discovery process by filling in gaps in token data.
"""

import os
import logging
import asyncio
import aiohttp
import time
from typing import Dict, Any, Optional

from birdeye_api import BirdEyeAPI

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("market_cap_resolver")

# Constants
JUPITER_API_BASE_URL = "https://price.jup.ag/v4"
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY")
SOLSCAN_API_BASE_URL = "https://public-api.solscan.io"

class MarketCapResolver:
    """
    Helper class to resolve market cap data from multiple sources.
    """
    def __init__(self):
        """Initialize the market cap resolver"""
        self.birdeye_api = BirdEyeAPI()
        self.session = None
        self.market_cap_cache = {}
        self.last_api_call = 0
        self.min_call_interval = 0.2  # Minimum time between API calls (seconds)
    
    async def ensure_session(self) -> aiohttp.ClientSession:
        """
        Ensure we have an active session
        
        Returns:
            Active aiohttp ClientSession
        """
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30)
            )
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
        
        await self.birdeye_api.close()
    
    async def _rate_limit(self):
        """Apply rate limiting to API calls"""
        current_time = time.time()
        time_since_last_call = current_time - self.last_api_call
        
        if time_since_last_call < self.min_call_interval:
            # Calculate how much time to wait
            wait_time = self.min_call_interval - time_since_last_call
            logger.debug(f"Rate limiting: waiting {wait_time:.2f}s")
            await asyncio.sleep(wait_time)
        
        self.last_api_call = time.time()
    
    async def get_token_market_cap(self, token_address: str) -> Optional[float]:
        """
        Get token market cap from various sources
        
        Args:
            token_address: Token address (mint)
            
        Returns:
            Market cap in USD or None if not found
        """
        # Check cache first
        if token_address in self.market_cap_cache:
            cache_age = time.time() - self.market_cap_cache[token_address].get("updated_at", 0)
            if cache_age < 600:  # 10 minutes cache TTL
                return self.market_cap_cache[token_address].get("market_cap")
        
        # Try BirdEye first
        market_cap = await self._get_birdeye_market_cap(token_address)
        
        # If BirdEye fails, try Jupiter
        if market_cap is None or market_cap == 0:
            price = await self._get_jupiter_price(token_address)
            supply = await self._get_solscan_supply(token_address)
            
            if price is not None and price > 0 and supply is not None and supply > 0:
                market_cap = price * supply
        
        # Cache the result
        self.market_cap_cache[token_address] = {
            "market_cap": market_cap,
            "updated_at": time.time()
        }
        
        return market_cap
    
    async def _get_birdeye_market_cap(self, token_address: str) -> Optional[float]:
        """
        Get market cap from BirdEye
        
        Args:
            token_address: Token address (mint)
            
        Returns:
            Market cap in USD or None if not found
        """
        try:
            metadata = await self.birdeye_api.get_token_metadata(token_address)
            market_cap = metadata.get("mc", 0)
            if market_cap and market_cap > 0:
                logger.info(f"Found market cap for {token_address} from BirdEye: ${market_cap}")
                return float(market_cap)
            return None
        except Exception as e:
            logger.error(f"Error getting BirdEye market cap for {token_address}: {e}")
            return None
    
    async def _get_jupiter_price(self, token_address: str) -> Optional[float]:
        """
        Get token price from Jupiter
        
        Args:
            token_address: Token address (mint)
            
        Returns:
            Token price in USD or None if not found
        """
        await self._rate_limit()
        session = await self.ensure_session()
        
        try:
            url = f"{JUPITER_API_BASE_URL}/price?ids={token_address}"
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    if "data" in data and token_address in data["data"]:
                        price = data["data"][token_address]["price"]
                        if price:
                            logger.info(f"Found price for {token_address} from Jupiter: ${price}")
                            return float(price)
                return None
        except Exception as e:
            logger.error(f"Error getting Jupiter price for {token_address}: {e}")
            return None
    
    async def _get_solscan_supply(self, token_address: str) -> Optional[float]:
        """
        Get token supply from Solscan
        
        Args:
            token_address: Token address (mint)
            
        Returns:
            Token supply or None if not found
        """
        if not SOLSCAN_API_KEY:
            logger.warning("SOLSCAN_API_KEY not set, skipping Solscan supply lookup")
            return None
        
        await self._rate_limit()
        session = await self.ensure_session()
        
        try:
            headers = {
                "token": SOLSCAN_API_KEY,
                "accept": "application/json"
            }
            
            url = f"{SOLSCAN_API_BASE_URL}/token/meta?tokenAddress={token_address}"
            async with session.get(url, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    if "decimals" in data and "supply" in data:
                        decimals = int(data["decimals"])
                        supply = float(data["supply"])
                        adjusted_supply = supply / (10 ** decimals)
                        logger.info(f"Found supply for {token_address} from Solscan: {adjusted_supply}")
                        return adjusted_supply
                elif response.status != 404:
                    logger.warning(f"Error getting Solscan supply for {token_address}: {response.status}")
                return None
        except Exception as e:
            logger.error(f"Error getting Solscan supply for {token_address}: {e}")
            return None

    async def enrich_token_data(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Enrich token data by filling in missing market cap information
        
        Args:
            token: Token data dictionary
            
        Returns:
            Token data with market cap filled in if possible
        """
        # If market cap is missing or zero, try to resolve it
        if "market_cap" not in token or token["market_cap"] == 0:
            logger.info(f"Resolving missing market cap for {token.get('symbol', 'Unknown')} ({token.get('address', '')})")
            token_address = token.get("address", "")
            if token_address:
                market_cap = await self.get_token_market_cap(token_address)
                if market_cap is not None and market_cap > 0:
                    token["market_cap"] = market_cap
                    token["market_cap_source"] = "alternative"
                    logger.info(f"Resolved market cap for {token.get('symbol')}: ${market_cap}")
        
        return token

async def main():
    """Test the market cap resolver"""
    resolver = MarketCapResolver()
    
    try:
        # Test token: SOL (Wrapped SOL)
        token_address = "So11111111111111111111111111111111111111112"
        market_cap = await resolver.get_token_market_cap(token_address)
        print(f"SOL market cap: ${market_cap}")
        
        # Test with a sample token
        sample_token = {
            "address": token_address,
            "symbol": "SOL",
            "name": "Wrapped SOL",
            "price": 0,
            "market_cap": 0
        }
        
        enriched = await resolver.enrich_token_data(sample_token)
        print(f"Enriched token: {enriched}")
    finally:
        await resolver.close()

if __name__ == "__main__":
    asyncio.run(main())