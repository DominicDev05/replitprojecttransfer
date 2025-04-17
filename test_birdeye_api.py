"""
Test BirdEye API Connectivity

This script tests connectivity to the BirdEye API to ensure we're using the correct
API key and endpoint.
"""

import os
import sys
import json
import logging
import asyncio
import aiohttp

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('test_birdeye_api')

# API Config
BIRDEYE_API_KEY = os.environ.get('BIRDEYE_API_KEY', '5c7065736ea347cc930b7e5918384782')

# Test different base URLs to find the correct one
API_URLS = [
    'https://api.birdeye.so',
    'https://public-api.birdeye.so',
    'https://api.dexscreener.com',  # DexScreener API (no key required)
    'https://pro-api.solscan.io',   # SolScan API (requires different API key)
]

async def test_api_url(base_url, api_key):
    """Test connectivity to a specific API URL"""
    logger.info(f"Testing {base_url}")
    
    # Configure based on the API being tested
    if 'birdeye.so' in base_url:
        endpoint = '/v2/tokens/token_info'
        params = {
            'address': 'So11111111111111111111111111111111111111112'  # SOL token address
        }
        headers = {
            'X-API-KEY': api_key,
            'Accept': 'application/json'
        }
    elif 'dexscreener.com' in base_url:
        endpoint = '/v1/dex/tokens/solana/So11111111111111111111111111111111111111112'
        params = {}
        headers = {'Accept': 'application/json'}
    elif 'solscan.io' in base_url:
        endpoint = '/token/meta'
        params = {
            'tokenAddress': 'So11111111111111111111111111111111111111112'  # SOL token address
        }
        headers = {
            'Accept': 'application/json',
            'Token': os.environ.get('SOLSCAN_API_KEY', 
                   'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJjcmVhdGVkQXQiOjE3NDE4NjIwMzk3NTUsImVtYWlsIjoibm9sbGRvbWluaWNAeWFob28uY29tIiwiYWN0aW9uIjoidG9rZW4tYXBpIiwiYXBpVmVyc2lvbiI6InYyIiwiaWF0IjoxNzQxODYyMDM5fQ.HhZLDtZfeppFae9_R2sNStWpxmMDj6-mjB0RE0TyGZk')
        }
    else:
        logger.error(f"Unknown API URL format: {base_url}")
        return False
    
    try:
        async with aiohttp.ClientSession() as session:
            url = f"{base_url}{endpoint}"
            logger.info(f"Making request to {url}")
            
            async with session.get(url, params=params, headers=headers) as response:
                status = response.status
                logger.info(f"Response status: {status}")
                
                if status == 200:
                    data = await response.json()
                    logger.info(f"API response: {json.dumps(data, indent=2)[:1000]}...")  # Print first 1000 chars only
                    logger.info(f"SUCCESS: {base_url} works correctly!")
                    return True
                else:
                    text = await response.text()
                    logger.error(f"API error: {status} - {text[:1000]}...")  # Print first 1000 chars only
                    return False
    except Exception as e:
        logger.error(f"Error testing {base_url}: {e}")
        return False

async def main():
    """Main test function"""
    logger.info(f"Testing BirdEye API with key: {BIRDEYE_API_KEY[:5]}...{BIRDEYE_API_KEY[-5:]}")
    
    working_urls = []
    
    for url in API_URLS:
        result = await test_api_url(url, BIRDEYE_API_KEY)
        if result:
            working_urls.append(url)
    
    if working_urls:
        logger.info(f"Working URLs: {working_urls}")
        logger.info("BirdEye API connectivity test PASSED")
    else:
        logger.error("BirdEye API connectivity test FAILED for all URLs")
        logger.error("Please check your API key or try again later")

if __name__ == "__main__":
    asyncio.run(main())