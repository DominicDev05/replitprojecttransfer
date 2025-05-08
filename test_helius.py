"""
Helius API Test Script

This script tests the Helius API client with enhanced error handling.
"""

import asyncio
import logging

from helius_api import HeliusAPI

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Test token (Wrapped SOL)
TEST_TOKEN = "So11111111111111111111111111111111111111112"

async def main():
    """Test Helius API client"""
    logger.info(f"Testing Helius API with token {TEST_TOKEN}")
    
    # Initialize client
    client = HeliusAPI()
    
    try:
        # Test token metadata
        logger.info("Testing get_token_metadata...")
        metadata = await client.get_token_metadata(TEST_TOKEN)
        if metadata:
            logger.info(f"Success! Token: {metadata.get('symbol', 'Unknown')} ({metadata.get('name', 'Unknown')})")
        else:
            logger.error("Failed to get token metadata")
        
        # Test token holders
        logger.info("Testing get_token_largest_holders...")
        holders = await client.get_token_largest_holders(TEST_TOKEN)
        if holders and len(holders) > 0:
            logger.info(f"Success! Found {len(holders)} holders")
            logger.info(f"Top holder: {holders[0].get('address', 'Unknown')} with {holders[0].get('percentage', 0)}%")
        else:
            logger.error("Failed to get token holders")
            
        # Test token info
        logger.info("Testing get_token_info...")
        info = await client.get_token_info(TEST_TOKEN)
        if info:
            logger.info(f"Success! Found token info with {len(info.keys())} fields")
        else:
            logger.error("Failed to get token info")
            
    finally:
        # Close the client session
        await client.close()
    
    logger.info("Test completed")

if __name__ == "__main__":
    asyncio.run(main())