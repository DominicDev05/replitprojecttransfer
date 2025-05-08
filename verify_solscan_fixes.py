"""
Solscan API Verification Test

This script tests the Solscan API integration with improved error handling.
"""

import asyncio
import logging
import time
import json
from solscan_api import SolscanClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Known test token (Wrapped SOL)
TEST_TOKEN = "So11111111111111111111111111111111111111112"

async def test_solscan_api():
    """Test Solscan API with enhanced error handling"""
    logger.info(f"Testing Solscan API with token {TEST_TOKEN}")
    
    # Initialize client
    client = SolscanClient()
    
    try:
        # Test getting token info
        logger.info("Testing get_token_info...")
        start_time = time.time()
        info = await client.get_token_info(TEST_TOKEN)
        elapsed = time.time() - start_time
        
        if info:
            logger.info(f"Success! Got token info in {elapsed:.2f}s")
            logger.info(f"Token: {info.get('symbol', 'Unknown')} ({info.get('name', 'Unknown')})")
            logger.info(f"Found {len(info.keys())} fields in response")
            
            # Print a few key fields for verification
            key_fields = ['symbol', 'name', 'address', 'decimals']
            for field in key_fields:
                logger.info(f"  {field}: {info.get(field, 'Not found')}")
        else:
            logger.error("Failed to get token info")
        
        # Test getting token holders
        logger.info("\nTesting get_token_holders...")
        start_time = time.time()
        holders = await client.get_token_holders(TEST_TOKEN)
        elapsed = time.time() - start_time
        
        if holders and len(holders) > 0:
            logger.info(f"Success! Got {len(holders)} holders in {elapsed:.2f}s")
            
            # Show top 3 holders
            for i, holder in enumerate(holders[:3]):
                logger.info(f"Holder #{i+1}: {holder.get('address', 'Unknown')} with {holder.get('percentage', 0)}%")
        else:
            logger.error("Failed to get token holders")
        
        # Test token verification
        logger.info("\nTesting verify_token...")
        start_time = time.time()
        verification = await client.verify_token(TEST_TOKEN)
        elapsed = time.time() - start_time
        
        if verification:
            logger.info(f"Success! Verified token in {elapsed:.2f}s")
            logger.info(f"Verification result: {json.dumps(verification, indent=2)}")
        else:
            logger.error("Failed to verify token")
    
    except Exception as e:
        logger.error(f"Error during testing: {str(e)}")
    
    logger.info("Test completed")

if __name__ == "__main__":
    asyncio.run(test_solscan_api())