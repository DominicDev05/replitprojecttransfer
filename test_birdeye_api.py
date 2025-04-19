#!/usr/bin/env python3
"""
Test BirdEye API

This script tests the BirdEye API with our improved rate limiting and retry logic.
"""

import os
import sys
import asyncio
import logging
import json
from typing import Dict, List, Optional

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Constants
API_KEY = os.environ.get("BIRDEYE_API_KEY", "92bffd0284fa49a183d9fbabcaa71b83")
BASE_URL = "https://public-api.birdeye.so"
ENDPOINT = "/defi/price"

# Test tokens
TEST_TOKENS = [
    # BRRR token
    "7dGEYMPsAVxJY3qQJaCHwLPkCCx9SSE52H4k1wF617uE",
    # BONK
    "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
    # SAMO
    "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"
]

async def test_price_lookup():
    """Test price lookup for multiple tokens with rate limiting"""
    logger.info("Testing token price lookup with rate limiting...")
    
    # Import our rate limited API module
    from rate_limited_api import rate_limited_request
    
    results = []
    for i, token in enumerate(TEST_TOKENS):
        logger.info(f"Looking up price for token {i+1}/{len(TEST_TOKENS)}: {token}")
        
        url = f"{BASE_URL}{ENDPOINT}"
        headers = {"x-api-key": API_KEY}
        params = {"address": token}
        
        success, data = await rate_limited_request(
            api_name="birdeye",
            url=url,
            headers=headers,
            params=params,
            cache_ttl=300,  # Cache for 5 minutes
            max_retries=3
        )
        
        if success and "data" in data:
            price = data["data"].get("value", "N/A")
            logger.info(f"✅ Token price: ${price}")
            results.append((token, True, price))
        else:
            error = data.get("error", "Unknown error")
            logger.error(f"❌ Failed to get price: {error}")
            results.append((token, False, None))
    
    # Report results
    logger.info("\nResults summary:")
    success_count = sum(1 for _, success, _ in results if success)
    logger.info(f"Successfully retrieved {success_count}/{len(TEST_TOKENS)} token prices")
    
    for token, success, price in results:
        status = "✅" if success else "❌"
        price_str = f"${price}" if price else "Failed"
        logger.info(f"{status} {token}: {price_str}")
    
    return success_count == len(TEST_TOKENS)

async def test_cached_responses():
    """Test that cached responses are being used"""
    logger.info("\nTesting cached responses...")
    
    # Import our rate limited API module
    from rate_limited_api import rate_limited_request
    
    # Use the first test token
    token = TEST_TOKENS[0]
    
    # First request to ensure it's cached
    url = f"{BASE_URL}{ENDPOINT}"
    headers = {"x-api-key": API_KEY}
    params = {"address": token}
    
    logger.info("Making initial request to cache response...")
    success1, data1 = await rate_limited_request(
        api_name="birdeye",
        url=url,
        headers=headers,
        params=params,
        cache_ttl=300  # Cache for 5 minutes
    )
    
    if not success1:
        logger.error("❌ First request failed, can't test caching")
        return False
    
    # Second request should use cache
    logger.info("Making second request which should use cache...")
    before = asyncio.get_event_loop().time()
    success2, data2 = await rate_limited_request(
        api_name="birdeye",
        url=url,
        headers=headers,
        params=params,
        cache_ttl=300
    )
    after = asyncio.get_event_loop().time()
    
    # Should be very fast if using cache
    response_time = (after - before) * 1000  # Convert to ms
    
    if success2 and response_time < 50:  # Less than 50ms means it's likely cached
        logger.info(f"✅ Response time ({response_time:.2f}ms) indicates cached response was used")
        return True
    else:
        logger.warning(f"⚠️ Response time ({response_time:.2f}ms) is longer than expected for a cached response")
        return False

async def main():
    """Main function"""
    logger.info("Starting BirdEye API test with improved rate limiting...")
    
    # Test price lookup with rate limiting
    price_success = await test_price_lookup()
    
    # Test cached responses
    cache_success = await test_cached_responses()
    
    # Overall success
    if price_success and cache_success:
        logger.info("\n✅ All tests passed!")
        return True
    else:
        failed_tests = []
        if not price_success:
            failed_tests.append("price lookup")
        if not cache_success:
            failed_tests.append("caching")
            
        logger.error(f"\n❌ Some tests failed: {', '.join(failed_tests)}")
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)