"""
Test BirdEye API Connectivity

This script tests connectivity to the BirdEye API to ensure we're using the correct
API key and endpoint.
"""

import os
import json
import asyncio
import aiohttp
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('test_birdeye')

# BirdEye API Constants
BIRDEYE_API_KEY = os.environ.get('BIRDEYE_API_KEY')
BIRDEYE_BASE_URL = 'https://public-api.birdeye.so'
ALTERNATIVE_BASE_URL = 'https://api.birdeye.so'

async def test_api_url(base_url, api_key):
    """Test connectivity to a specific API URL"""
    logger.info(f"\n===== Testing BirdEye API at {base_url} =====")
    
    # Test endpoints to try
    endpoints = [
        ('/v1/chartdata/latest', {'address': 'DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263', 'chain': 'solana', 'type': 'price'}),
        ('/v1/token/info', {'address': 'DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263', 'chain': 'solana'}),
        ('/v1/chaindata/newest', {'chain': 'solana', 'limit': 5}),
        ('/v1/trending/pairs', {'chain': 'solana', 'type': 'gainers', 'time': '1d', 'limit': 5})
    ]
    
    headers = {
        'Accept': 'application/json',
        'X-API-KEY': api_key
    }
    
    success_count = 0
    
    async with aiohttp.ClientSession(headers=headers) as session:
        for endpoint, params in endpoints:
            url = f"{base_url}{endpoint}"
            logger.info(f"Testing endpoint: {url}")
            
            try:
                async with session.get(url, params=params) as response:
                    status = response.status
                    logger.info(f"Response status: {status}")
                    
                    if status == 200:
                        data = await response.json()
                        if data and 'data' in data:
                            logger.info(f"✅ Endpoint {endpoint} SUCCESS")
                            logger.info(f"Data sample: {str(data)[:200]}...")
                            success_count += 1
                        else:
                            logger.error(f"❌ Endpoint {endpoint} returned invalid data structure")
                            logger.info(f"Response: {str(data)[:200]}...")
                    else:
                        text = await response.text()
                        logger.error(f"❌ Endpoint {endpoint} failed with status {status}")
                        logger.error(f"Response: {text[:200]}...")
            except Exception as e:
                logger.error(f"❌ Error testing endpoint {endpoint}: {e}")
    
    logger.info(f"\n===== Test Summary for {base_url} =====")
    logger.info(f"Passed: {success_count}/{len(endpoints)} tests")
    
    if success_count == len(endpoints):
        logger.info("✅ All BirdEye API tests PASSED")
    else:
        logger.warning(f"⚠️ {len(endpoints) - success_count} BirdEye API tests FAILED")
    
    return success_count

async def main():
    """Main test function"""
    if not BIRDEYE_API_KEY:
        logger.error("❌ BIRDEYE_API_KEY environment variable is not set")
        return
    
    logger.info(f"Using API key: {BIRDEYE_API_KEY[:5]}...{BIRDEYE_API_KEY[-5:]}")
    
    # Test main URL
    primary_success = await test_api_url(BIRDEYE_BASE_URL, BIRDEYE_API_KEY)
    
    # If primary URL fails, try alternative URL
    if primary_success == 0:
        logger.info("\nPrimary URL failed. Trying alternative URL...")
        alternative_success = await test_api_url(ALTERNATIVE_BASE_URL, BIRDEYE_API_KEY)
        
        if alternative_success > 0:
            logger.info(f"✅ Alternative URL {ALTERNATIVE_BASE_URL} works!")
            logger.info(f"👉 Use this URL instead of {BIRDEYE_BASE_URL}")

if __name__ == "__main__":
    asyncio.run(main())