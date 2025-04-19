#!/usr/bin/env python3
"""
Simplified API Test

This script tests our API fixes with simpler error handling.
"""

import os
import sys
import asyncio
import logging
import json
import time
import random
from typing import Dict, List, Any, Optional, Tuple
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# BirdEye API key from environment
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "92bffd0284fa49a183d9fbabcaa71b83")

# Cache for API responses
API_CACHE = {}
LAST_REQUEST_TIME = {}

# API rate limiting settings
RATE_LIMIT_TIMERS = {
    "birdeye": 1.5,  # 1.5 seconds between requests
    "default": 0.5   # Default for other APIs
}

async def rate_limited_request(
    api_name: str,
    url: str,
    headers: Optional[Dict] = None,
    params: Optional[Dict] = None,
    method: str = "GET"
) -> Tuple[bool, Any]:
    """Make a rate-limited API request"""
    headers = headers or {}
    params = params or {}
    
    # Apply rate limiting
    rate_limit = RATE_LIMIT_TIMERS.get(api_name, RATE_LIMIT_TIMERS["default"])
    last_time = LAST_REQUEST_TIME.get(api_name, 0)
    current_time = time.time()
    time_since_last = current_time - last_time
    
    if time_since_last < rate_limit:
        sleep_time = rate_limit + random.uniform(0, 0.2)  # Add jitter
        logger.info(f"Rate limiting {api_name} API: waiting {sleep_time:.2f} seconds")
        await asyncio.sleep(sleep_time)
    
    LAST_REQUEST_TIME[api_name] = time.time()
    
    # Make the request
    try:
        import aiohttp
        async with aiohttp.ClientSession() as session:
            async with session.request(
                method=method,
                url=url,
                headers=headers,
                params=params
            ) as response:
                # Check response status
                if response.status != 200:
                    logger.warning(f"Request failed: {url} - Status: {response.status}")
                    return False, {"error": f"HTTP {response.status}", "url": url}
                
                # Parse response
                try:
                    result = await response.json()
                    return True, result
                except Exception as parse_error:
                    logger.error(f"Failed to parse response: {parse_error}")
                    return False, {"error": "Failed to parse response"}
    
    except Exception as e:
        logger.error(f"Request error: {e}")
        return False, {"error": "Request failed", "details": str(e)}

async def test_birdeye_price():
    """Test BirdEye price API"""
    logger.info("Testing BirdEye price API...")
    
    url = "https://public-api.birdeye.so/defi/price"
    headers = {"x-api-key": BIRDEYE_API_KEY}
    params = {"address": "So11111111111111111111111111111111111111112"}  # Wrapped SOL
    
    success, response = await rate_limited_request(
        api_name="birdeye",
        url=url,
        headers=headers,
        params=params
    )
    
    if success:
        if "data" in response and "value" in response["data"]:
            price = response["data"]["value"]
            logger.info(f"✅ Successfully got price for Wrapped SOL: ${price}")
            return True
        else:
            logger.error(f"❌ Unexpected response format: {response}")
            return False
    else:
        logger.error(f"❌ Failed to get price: {response}")
        return False

async def test_birdeye_discovery():
    """Test BirdEye token discovery API"""
    logger.info("Testing BirdEye token discovery API...")
    
    url = "https://public-api.birdeye.so/defi/tokenlist"
    headers = {"x-api-key": BIRDEYE_API_KEY}
    params = {"offset": 0, "limit": 5}
    
    success, response = await rate_limited_request(
        api_name="birdeye",
        url=url,
        headers=headers,
        params=params
    )
    
    if success:
        if "data" in response and "tokens" in response["data"]:
            tokens = response["data"]["tokens"]
            logger.info(f"✅ Successfully discovered {len(tokens)} tokens")
            
            # Print first 3 tokens
            for i, token in enumerate(tokens[:3]):
                logger.info(f"  {i+1}. {token.get('name', 'Unknown')} ({token.get('symbol', 'Unknown')})")
            
            return True
        else:
            logger.error(f"❌ Unexpected response format: {response}")
            return False
    else:
        logger.error(f"❌ Failed to discover tokens: {response}")
        return False

async def run_tests():
    """Run all tests"""
    logger.info("Running simplified API tests...")
    
    # Test BirdEye price API
    price_result = await test_birdeye_price()
    
    # Test BirdEye discovery API
    discovery_result = await test_birdeye_discovery()
    
    return price_result and discovery_result

if __name__ == "__main__":
    try:
        success = asyncio.run(run_tests())
        logger.info(f"Tests {'succeeded' if success else 'failed'}")
        sys.exit(0 if success else 1)
    except Exception as e:
        logger.error(f"Error running tests: {e}")
        sys.exit(1)