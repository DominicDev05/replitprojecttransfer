#!/usr/bin/env python3
"""
Test BirdEye API Connection

This script tests connectivity to the BirdEye API directly, outside of the main pipeline.
"""

import os
import asyncio
import logging
from birdeye_api import BirdEyeClient

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,  # Set to DEBUG for more verbose output
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def test_birdeye_api():
    """Test BirdEye API connectivity"""
    logger.info("Testing BirdEye API connectivity...")
    
    # Get API key
    api_key = os.environ.get("BIRDEYE_API_KEY", "")
    if not api_key:
        logger.error("No BirdEye API key found in environment")
        return False
    
    logger.info(f"Using API key: {api_key[:5]}...{api_key[-5:]} (redacted middle)")
    
    # Create client
    client = BirdEyeClient(api_key=api_key)
    
    # Test token discovery
    logger.info("Testing token discovery...")
    try:
        tokens = await client.discover_tokens(max_age_hours=48, max_tokens=5)
        if tokens:
            logger.info(f"Successfully discovered {len(tokens)} tokens from BirdEye API")
            logger.info(f"First token: {tokens[0]}")
            
            # Test token price lookup
            if tokens:
                logger.info("Testing token price lookup...")
                token_address = tokens[0]["address"]
                token_info = await client.get_token_price(token_address)
                if token_info:
                    logger.info(f"Successfully got token info for {token_address}")
                    logger.info(f"Token info: {token_info}")
                    return True
                else:
                    logger.error(f"Failed to get token info for {token_address}")
        else:
            logger.error("No tokens discovered from BirdEye API")
    except Exception as e:
        logger.error(f"Error testing BirdEye API: {e}")
    
    return False

if __name__ == "__main__":
    result = asyncio.run(test_birdeye_api())
    if result:
        logger.info("BirdEye API test successful!")
    else:
        logger.error("BirdEye API test failed!")