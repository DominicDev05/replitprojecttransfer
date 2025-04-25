#!/usr/bin/env python3
"""
Direct BirdEye API Test

This script tests the BirdEye API directly to find the correct endpoints.
"""

import os
import asyncio
import logging
import aiohttp
import json

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def test_birdeye_endpoint(base_url, endpoint, params=None):
    """Test a BirdEye API endpoint directly"""
    api_key = os.environ.get("BIRDEYE_API_KEY", "")
    if not api_key:
        logger.error("No BirdEye API key found in environment")
        return False
        
    url = f"{base_url}{endpoint}"
    headers = {
        "X-API-KEY": api_key,
        "accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Origin": "https://birdeye.so",
        "Referer": "https://birdeye.so/"
    }
    
    logger.info(f"Testing endpoint: {url}")
    logger.info(f"Params: {params}")
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, params=params) as response:
                status = response.status
                logger.info(f"Status: {status}")
                
                if status == 200:
                    data = await response.json()
                    logger.info(f"Response keys: {data.keys() if data else 'None'}")
                    logger.info(f"Sample response: {json.dumps(data, indent=2)[:500]}...")
                    return True
                else:
                    text = await response.text()
                    logger.error(f"Error response: {text}")
                    return False
    except Exception as e:
        logger.error(f"Exception: {e}")
        return False

async def main():
    """Test various BirdEye API endpoints"""
    base_url = "https://public-api.birdeye.so"
    
    # List of endpoints to test with their parameters
    endpoints = [
        # Core price endpoints - already tested and working
        ("/defi/price", {"address": "So11111111111111111111111111111111111111112"}),  # SOL token address

        # List and discovery endpoints to test
        ("/defi/tokenlist", {"offset": 0, "limit": 5}),
        ("/defi/token_list", {"offset": 0, "limit": 5}),
        ("/v2/defi/tokenlist", {"offset": 0, "limit": 5}),
        ("/v2/defi/token_list", {"offset": 0, "limit": 5}),
        ("/defi/top_tokens", {"offset": 0, "limit": 5}),
        ("/v2/defi/top_tokens", {"offset": 0, "limit": 5}),
        ("/defi/top_sol_tokens", {"offset": 0, "limit": 5}),
        ("/v2/defi/top_sol_tokens", {"offset": 0, "limit": 5}),
        ("/defi/gainers", {"offset": 0, "limit": 5}),
        ("/v2/defi/gainers", {"offset": 0, "limit": 5}),
        ("/defi/losers", {"offset": 0, "limit": 5}),
        ("/v2/defi/losers", {"offset": 0, "limit": 5}),
        ("/defi/new", {"offset": 0, "limit": 5}),
        ("/v2/defi/new", {"offset": 0, "limit": 5}),
        ("/defi/new_listings", {"offset": 0, "limit": 5}),
        ("/v2/defi/new_listings", {"offset": 0, "limit": 5}),
        ("/v2/defi/newListings", {"offset": 0, "limit": 5}),
        
        # Additional trending endpoints
        ("/defi/trending", {"limit": 5}),
        ("/v2/defi/trending", {"limit": 5})
    ]
    
    for endpoint, params in endpoints:
        logger.info(f"\n\n==== Testing: {endpoint} ====")
        success = await test_birdeye_endpoint(base_url, endpoint, params)
        if success:
            logger.info(f"✅ SUCCESS: {endpoint}")
        else:
            logger.info(f"❌ FAILED: {endpoint}")

if __name__ == "__main__":
    asyncio.run(main())