"""
Enhanced BirdEye API Test Script

This script tests the enhanced BirdEye API functionality with rate limiting,
retries, and improved error handling.
"""

import asyncio
import logging
import json
from datetime import datetime, timedelta
from birdeye_api import get_recent_tokens, get_newest_tokens, get_token_details
from rate_limited_api import clear_cache

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("enhanced_birdeye_test")

async def test_token_discovery():
    """Test token discovery using enhanced BirdEye API with rate limiting"""
    logger.info("Testing enhanced BirdEye API with rate limiting...")
    
    # Clear any existing cache first
    clear_cache()
    logger.info("Cache cleared")
    
    # Get recent tokens
    logger.info("\n1. Getting recent tokens...")
    recent_tokens = await get_recent_tokens(limit=10)
    
    if not recent_tokens:
        logger.error("❌ Failed to get recent tokens")
    else:
        logger.info(f"✅ Found {len(recent_tokens)} recent tokens")
        for i, token in enumerate(recent_tokens[:3]):  # Show top 3 tokens
            logger.info(f"Token {i+1}: {token.get('name')} ({token.get('symbol')}) - ${token.get('price')}")
    
    # Wait a moment to demonstrate rate limiting
    logger.info("\nWaiting 2 seconds before next API call...")
    await asyncio.sleep(2)
    
    # Get newest tokens (should use cache for the first call, but then filter results)
    logger.info("\n2. Getting newest tokens (last 48 hours)...")
    newest_tokens = await get_newest_tokens(max_age_hours=48, limit=5)
    
    if not newest_tokens:
        logger.error("❌ Failed to get newest tokens")
    else:
        logger.info(f"✅ Found {len(newest_tokens)} newest tokens")
        for i, token in enumerate(newest_tokens):
            last_trade_time = token.get('last_trade_time', 0)
            if last_trade_time:
                last_trade = datetime.fromtimestamp(last_trade_time).strftime('%Y-%m-%d %H:%M:%S')
            else:
                last_trade = "Unknown"
                
            logger.info(f"Token {i+1}: {token.get('name')} ({token.get('symbol')}) - Last trade: {last_trade}")
    
    # Make multiple similar requests to demonstrate caching
    if recent_tokens:
        first_token = recent_tokens[0]
        token_address = first_token.get('address')
        token_symbol = first_token.get('symbol')
        
        logger.info(f"\n3. Testing caching with multiple requests for {token_symbol}...")
        
        # First request (should hit API)
        logger.info("  Making first request (should hit API)...")
        start_time = datetime.now()
        result1 = await get_token_details(token_address)
        elapsed1 = (datetime.now() - start_time).total_seconds()
        
        # Wait a moment
        await asyncio.sleep(1)
        
        # Second request (should hit cache)
        logger.info("  Making second request (should hit cache)...")
        start_time = datetime.now()
        result2 = await get_token_details(token_address)
        elapsed2 = (datetime.now() - start_time).total_seconds()
        
        # Compare timings
        logger.info(f"  First request took {elapsed1:.3f} seconds")
        logger.info(f"  Second request took {elapsed2:.3f} seconds")
        logger.info(f"  Speed improvement: {(elapsed1/elapsed2 if elapsed2 > 0 else 'infinite')}x faster")
        
        # Verify both results are the same
        if result1 == result2:
            logger.info("  ✅ Cached results match original results")
        else:
            logger.error("  ❌ Cached results differ from original results")

async def test_concurrent_requests():
    """Test multiple concurrent requests with rate limiting"""
    logger.info("\n4. Testing concurrent requests with rate limiting...")
    
    # Clear cache first
    clear_cache()
    
    # Make multiple concurrent requests
    request_count = 5
    logger.info(f"  Making {request_count} concurrent requests...")
    
    # Create tasks
    start_time = datetime.now()
    tasks = [get_recent_tokens(limit=10) for _ in range(request_count)]
    results = await asyncio.gather(*tasks)
    elapsed = (datetime.now() - start_time).total_seconds()
    
    # Count successful results
    successful = sum(1 for result in results if result)
    
    logger.info(f"  ✅ {successful}/{request_count} concurrent requests completed successfully")
    logger.info(f"  Total time for all requests: {elapsed:.3f} seconds")
    logger.info(f"  Average time per request: {elapsed/request_count:.3f} seconds")

async def main():
    """Main function"""
    await test_token_discovery()
    await test_concurrent_requests()
    
    logger.info("\nAll tests completed!")

if __name__ == "__main__":
    asyncio.run(main())