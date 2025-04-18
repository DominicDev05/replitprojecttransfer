"""
BirdEye API Test Script

This script tests the BirdEye API to verify it's working correctly.
It provides detailed testing of each endpoint and diagnostic information.
"""

import os
import requests
import json
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("birdeye_tester")

# BirdEye API Key
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY")
if not BIRDEYE_API_KEY:
    logger.error("BIRDEYE_API_KEY not found in environment variables")
    exit(1)

def test_birdeye_endpoints():
    """Test all BirdEye API endpoints"""
    logger.info("Testing BirdEye API with key: " + BIRDEYE_API_KEY[:4] + "..." + BIRDEYE_API_KEY[-4:])
    
    headers = {
        "X-API-KEY": BIRDEYE_API_KEY
    }
    
    # Test a wide variety of endpoints to find any that might be working
    endpoints = [
        # Current V2 API endpoints
        {
            "name": "token metadata",
            "url": "https://public-api.birdeye.so/v2/token/metadata",
            "method": "GET",
            "params": {"address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"}, # USDC token address
            "headers": headers
        },
        {
            "name": "token safety",
            "url": "https://public-api.birdeye.so/v2/token/safety",
            "method": "GET",
            "params": {"address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"}, # USDC token address
            "headers": headers
        },
        {
            "name": "token price",
            "url": "https://public-api.birdeye.so/v2/token/price",
            "method": "GET",
            "params": {"address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"}, # USDC token address
            "headers": headers
        },
        {
            "name": "market info",
            "url": "https://public-api.birdeye.so/v2/market/info",
            "method": "GET",
            "params": {"address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"}, # USDC token address
            "headers": headers
        },
        # 2024 endpoints
        {
            "name": "token info (v2)",
            "url": "https://public-api.birdeye.so/v2/defi/token_info",
            "method": "GET",
            "params": {"address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"}, # USDC token address
            "headers": headers
        },
        {
            "name": "screener v2", 
            "url": "https://public-api.birdeye.so/v2/defi/screener",
            "method": "GET",
            "params": {"chain": "solana", "type": "token", "offset": 0, "limit": 5},
            "headers": headers
        },
        # Try v1 endpoints
        {
            "name": "token safety v1",
            "url": "https://public-api.birdeye.so/v1/token/safety",
            "method": "GET",
            "params": {"address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"}, # USDC token address
            "headers": headers
        },
        # Public API endpoints
        {
            "name": "public token list",
            "url": "https://public-api.birdeye.so/public/tokenlist",
            "method": "GET",
            "params": {"sort_by": "v24hUSD", "sort_type": "desc", "offset": 0, "limit": 5},
            "headers": headers
        },
        # Legacy endpoints
        {
            "name": "legacy token list",
            "url": "https://api.birdeye.so/api/v1/public/tokenList",
            "method": "GET",
            "params": {"sort_by": "v24hUSD", "sort_type": "desc", "offset": 0, "limit": 5},
            "headers": headers
        },
        # Check without API key to confirm authentication is working
        {
            "name": "token metadata (no key)",
            "url": "https://public-api.birdeye.so/v2/token/metadata",
            "method": "GET",
            "params": {"address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"}, # USDC token address
            "headers": {} # No API key
        },
    ]
    
    success_count = 0
    successful_endpoints = []
    
    for endpoint in endpoints:
        try:
            logger.info(f"Testing endpoint: {endpoint['name']}")
            logger.info(f"URL: {endpoint['url']}")
            logger.info(f"Params: {endpoint['params']}")
            
            response = requests.request(
                method=endpoint["method"],
                url=endpoint["url"],
                params=endpoint["params"],
                headers=endpoint["headers"],
                timeout=10
            )
            
            if response.status_code == 200:
                logger.info(f"✅ {endpoint['name']} - Success (HTTP 200)")
                try:
                    # First, check if there's content
                    if response.text and len(response.text.strip()) > 0:
                        logger.info(f"Response Content Type: {response.headers.get('Content-Type', 'unknown')}")
                        logger.info(f"Raw response text: {response.text[:200]}...")
                        
                        # Try to parse as JSON if possible
                        if 'application/json' in response.headers.get('Content-Type', '').lower():
                            json_data = response.json()
                            logger.info(f"Sample response (JSON): {json.dumps(json_data, indent=2)[:500]}...")
                    else:
                        logger.info(f"Empty response body")
                except Exception as e:
                    logger.warning(f"Could not parse response: {str(e)}")
                    logger.info(f"Raw response text: {response.text[:200]}...")
                
                success_count += 1
                successful_endpoints.append(endpoint)
            else:
                logger.error(f"❌ {endpoint['name']} - Failed (HTTP {response.status_code})")
                logger.error(f"Error response: {response.text[:500]}")
        
        except Exception as e:
            logger.error(f"❌ {endpoint['name']} - Exception: {str(e)}")
    
    # Display summary
    logger.info("\nBirdEye API Test Summary:")
    logger.info(f"Endpoints tested: {len(endpoints)}")
    logger.info(f"Endpoints working: {success_count}")
    
    if success_count > 0:
        logger.info("\nWorking endpoints:")
        for endpoint in successful_endpoints:
            logger.info(f"- {endpoint['name']}: {endpoint['url']}")
            
        return True
    else:
        logger.error("No working endpoints found. Please check your API key and try again.")
        return False

if __name__ == "__main__":
    test_birdeye_endpoints()