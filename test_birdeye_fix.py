#!/usr/bin/env python3
"""
BirdEye API Fix Tester

This script tests the improved BirdEye API client with fallback endpoints
and circuit breaker pattern to verify it works correctly.
"""

import asyncio
import logging
import sys
from birdeye_api_v2 import BirdEyeClientV2

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("birdeye_test")

async def test_api_health():
    """Test API endpoint health checking"""
    client = BirdEyeClientV2()
    
    # Test endpoint health checking
    logger.info("Testing endpoint health checking...")
    await client.check_endpoint_health()
    
    # Print current endpoint status
    logger.info("Current endpoint health status:")
    for endpoint, status in client.endpoint_health.items():
        health = "Healthy" if status["healthy"] else "Unhealthy"
        logger.info(f"  {endpoint}: {health} (failures: {status['failures']})")
    
    logger.info(f"Active endpoint: {client.active_endpoint}")
    
    await client.close()

async def test_api_requests():
    """Test API requests with fallback logic"""
    client = BirdEyeClientV2()
    
    # Test getting trending tokens
    logger.info("Testing API request for trending tokens...")
    try:
        # Try to get some trending pairs from different DEXes
        dexes = ["raydium", "orca", "lifinity"]
        found_pairs = False
        
        for dex in dexes:
            logger.info(f"Trying to get pairs from {dex}...")
            pairs = await client.get_pairs(dex=dex)
            
            if pairs:
                found_pairs = True
                logger.info(f"Successfully retrieved {len(pairs)} pairs from {dex}")
                # Show a few example pairs
                for i, pair in enumerate(pairs[:3]):
                    logger.info(f"Pair {i+1}: {pair.get('name', 'Unknown')} - {pair.get('address', 'No address')}")
                break
        
        if not found_pairs:
            logger.warning("Could not get any pairs from any DEX")
    except Exception as e:
        logger.error(f"Error testing API requests: {e}")
    
    await client.close()

async def test_token_discovery():
    """Test token discovery with the improved client"""
    client = BirdEyeClientV2()
    
    logger.info("Testing recent token discovery...")
    try:
        # Try to discover recent tokens
        tokens = await client.get_recent_tokens(max_age_hours=48)
        
        if tokens:
            logger.info(f"Successfully discovered {len(tokens)} recent tokens")
            # Show a few example tokens
            for i, token in enumerate(tokens[:5]):
                logger.info(f"Token {i+1}: {token.get('name', 'Unknown')} - {token.get('address', 'No address')}")
        else:
            logger.warning("No recent tokens discovered")
    except Exception as e:
        logger.error(f"Error in token discovery: {e}")
    
    await client.close()

async def main():
    """Run all tests"""
    logger.info("=== Starting BirdEye API Fix Tests ===")
    
    # Test API health
    await test_api_health()
    
    # Test API requests
    await test_api_requests()
    
    # Test token discovery
    await test_token_discovery()
    
    logger.info("=== BirdEye API Fix Tests Completed ===")

if __name__ == "__main__":
    asyncio.run(main())