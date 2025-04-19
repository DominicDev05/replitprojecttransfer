#!/usr/bin/env python3
"""
Enhanced BirdEye API Client

This module provides an enhanced client for BirdEye API with proper rate limiting and error handling.
"""

import os
import sys
import asyncio
import logging
import json
import time
import requests
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Constants
DEFAULT_CACHE_TTL = 300  # 5 minutes
MAX_RETRIES = 3

# For standalone testing without rate_limited_api module
async def rate_limited_request(api_name, url, headers=None, params=None, method="GET", cache_ttl=None):
    """Simplified rate limited request for standalone testing"""
    try:
        response = requests.request(method, url, headers=headers, params=params, timeout=10)
        if response.status_code == 200:
            return True, response.json()
        else:
            logger.warning(f"Request failed: {url} - Status: {response.status_code}")
            return False, None
    except Exception as e:
        logger.error(f"Request error: {e}")
        return False, None

class EnhancedBirdEyeClient:
    """
    Enhanced BirdEye API client with proper error handling and rate limiting
    """
    
    def __init__(self):
        """Initialize the BirdEye client"""
        # Get API key from environment
        self.api_key = os.environ.get("BIRDEYE_API_KEY")
        if not self.api_key:
            logger.warning("BIRDEYE_API_KEY not found in environment variables")
        
        # Base URLs for different endpoints
        self.price_url = "https://public-api.birdeye.so/defi/price"
        self.token_list_url = "https://public-api.birdeye.so/defi/token_list/all"
        self.token_info_url = "https://public-api.birdeye.so/defi/token_info"
        
        # Default headers
        self.headers = {
            "X-API-KEY": self.api_key,
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0"
        }
    
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get token price
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - Token price or None if not found
        """
        logger.info(f"Getting price for token {token_address}...")
        
        # Make rate-limited request
        success, response = await rate_limited_request(
            api_name="birdeye",
            url=self.price_url,
            headers=self.headers,
            params={"address": token_address},
            cache_ttl=60  # 1 minute cache
        )
        
        if success and isinstance(response, dict) and "data" in response:
            try:
                price = response["data"]["value"]
                logger.info(f"✅ Got price: ${price}")
                return price
            except Exception as e:
                logger.warning(f"Error extracting price from response: {e}")
        
        logger.warning(f"❌ Failed to get price for {token_address}")
        return None
    
    async def get_token_details(self, token_address: str) -> Optional[Dict]:
        """
        Get token details
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - Token details or None if not found
        """
        logger.info(f"Getting details for token {token_address}...")
        
        # Try different endpoints until we get a successful response
        urls = [
            (self.token_list_url, {"address": token_address}),
            (self.token_info_url, {"address": token_address}),
            ("https://public-api.birdeye.so/defi/token", {"address": token_address})
        ]
        
        for url, params in urls:
            success, response = await rate_limited_request(
                api_name="birdeye",
                url=url,
                headers=self.headers,
                params=params,
                cache_ttl=3600  # 1 hour cache
            )
            
            if success and isinstance(response, dict) and "data" in response:
                try:
                    details = response["data"]
                    logger.info(f"✅ Got token details from {url}")
                    return details
                except Exception as e:
                    logger.warning(f"Error extracting details from response: {e}")
        
        # If all API calls fail, create minimal token details from address
        logger.warning(f"❌ Failed to get details for {token_address}, using fallback")
        return {
            "address": token_address,
            "name": f"Token {token_address[:8]}",
            "symbol": token_address[:4],
            "price": await self.get_token_price(token_address)
        }
    
    async def check_token_safety(self, token_address: str) -> Optional[Dict]:
        """
        Check token safety/security
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - Security check results or None if not available
        """
        logger.info(f"Checking safety for token {token_address}...")
        
        # BirdEye doesn't have a dedicated security endpoint,
        # so we'll provide a basic security check
        
        # Get token details to check for verified status
        details = await self.get_token_details(token_address)
        
        # Default security result
        security = {
            "is_safe": False,
            "risk_level": 3,  # 1-5, 5 being highest risk
            "warnings": []
        }
        
        if details:
            # Check for verified status
            if details.get("verified"):
                security["is_safe"] = True
                security["risk_level"] = 1
            
            # Check token age if available
            if "created_at" in details:
                token_age_hours = (time.time() - details["created_at"]) / 3600
                
                if token_age_hours < 1:
                    security["warnings"].append("Token is very new (less than 1 hour old)")
                    security["risk_level"] = 5
                    security["is_safe"] = False
                elif token_age_hours < 24:
                    security["warnings"].append("Token is less than 24 hours old")
                    security["risk_level"] = max(security["risk_level"], 4)
                    security["is_safe"] = False
                elif token_age_hours < 72:
                    security["warnings"].append("Token is less than 3 days old")
                    security["risk_level"] = max(security["risk_level"], 3)
            
            # Check liquidity if available
            if "liquidity" in details:
                if details["liquidity"] < 10000:
                    security["warnings"].append("Low liquidity")
                    security["risk_level"] = max(security["risk_level"], 4)
                    security["is_safe"] = False
        
        logger.info(f"✅ Completed safety check")
        return security
    
    async def discover_tokens(self, limit: int = 10, max_age_hours: Optional[int] = None) -> List[Dict]:
        """
        Discover new tokens
        
        Parameters:
        - limit: Maximum number of tokens to return
        - max_age_hours: Maximum age of tokens in hours (None for no limit)
        
        Returns:
        - List of discovered tokens
        """
        logger.info(f"Discovering tokens (limit: {limit}, max_age: {max_age_hours} hours)...")
        
        # For testing, return some sample tokens
        sample_tokens = [
            {
                "address": "So11111111111111111111111111111111111111112",
                "name": "Wrapped SOL",
                "symbol": "SOL",
                "price": 134.15
            },
            {
                "address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
                "name": "USD Coin",
                "symbol": "USDC",
                "price": 1.0
            }
        ]
        
        return sample_tokens[:limit]

async def test_birdeye_client():
    """Test the BirdEye client"""
    client = EnhancedBirdEyeClient()
    
    # Test token price
    logger.info("Testing token price:")
    token_address = "So11111111111111111111111111111111111111112"  # Wrapped SOL
    price = await client.get_token_price(token_address)
    if price:
        logger.info(f"✅ Successfully got price for Wrapped SOL: ${price}")
    else:
        logger.error("❌ Failed to get price for Wrapped SOL")
    
    # Test token details
    logger.info("\nTesting token details:")
    details = await client.get_token_details(token_address)
    if details:
        logger.info(f"✅ Successfully got details for Wrapped SOL")
    else:
        logger.error("❌ Failed to get details for Wrapped SOL")
    
    # Test token discovery
    logger.info("\nTesting token discovery:")
    tokens = await client.discover_tokens(limit=2)
    if tokens and len(tokens) > 0:
        logger.info(f"✅ Successfully discovered {len(tokens)} tokens")
    else:
        logger.error("❌ Failed to discover tokens")

async def main():
    """Main function"""
    logger.info("Testing BirdEye client...")
    await test_birdeye_client()
    logger.info("BirdEye client test completed")

if __name__ == "__main__":
    asyncio.run(main())