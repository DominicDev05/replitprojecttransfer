#!/usr/bin/env python3
"""
Simplified Test for Single Token Fallback

This script tests the system's ability to retrieve information for a single token
even when some APIs fail. It's a simplified version of the full test suite.
"""

import asyncio
import logging
import json
from typing import Dict, Any

from api_self_healing_manager import api_manager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("token_test.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("token_test")

# Test token - BONK
TEST_TOKEN = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"

async def main():
    """Main function"""
    logger.info("Starting single token test")
    
    # Start the API manager
    logger.info("Starting API manager...")
    await api_manager.start()
    
    try:
        logger.info("Waiting for API manager to be ready...")
        await asyncio.sleep(5)  # Give time for initialization
        
        if not api_manager.ready:
            logger.error("API manager not ready, aborting")
            return
            
        # Test token info
        logger.info(f"Getting token info for {TEST_TOKEN}...")
        token_info = await api_manager.get_token_info(TEST_TOKEN)
        
        if token_info:
            logger.info(f"✅ Successfully got token info: {json.dumps(token_info, indent=2)[:200]}...")
            logger.info(f"Token symbol: {token_info.get('symbol')}")
            logger.info(f"Token name: {token_info.get('name')}")
        else:
            logger.error("❌ Failed to get token info")
            
        # Test token price
        logger.info(f"Getting token price for {TEST_TOKEN}...")
        price = await api_manager.get_token_price(TEST_TOKEN)
        
        if price is not None:
            logger.info(f"✅ Successfully got token price: {price}")
        else:
            logger.error("❌ Failed to get token price")
            
        # Get API health status
        logger.info("Getting API health status...")
        status = api_manager.get_status()
        api_health = status.get("api_health", {})
        
        for api_name, health in api_health.items():
            logger.info(f"API {api_name}: {health['status']}")
            
    finally:
        # Stop the API manager
        logger.info("Stopping API manager...")
        await api_manager.stop()
        
        logger.info("Single token test completed")

if __name__ == "__main__":
    asyncio.run(main())