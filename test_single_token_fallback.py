#!/usr/bin/env python3
"""
Test the SolScan fallback with a single token
"""

import asyncio
import logging
from adaptive_solscan_client import AdaptiveSolScanClient

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("single_token_test")

# BONK token address
TEST_TOKEN = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"

async def test_fallback():
    """Test the fallback with a single token"""
    client = AdaptiveSolScanClient()
    await client.ensure_session()
    
    try:
        logger.info(f"Testing token info for {TEST_TOKEN}")
        
        # Intentionally break the API URL to force fallback
        original_url = client.current_api_url
        client.current_api_url = "https://nonexistent-api.solscan.notreal"
        
        # Try to get token info which should fail and trigger fallback
        result = await client.get_token_info(TEST_TOKEN)
        
        if result:
            logger.info(f"✅ FALLBACK SUCCESSFUL! Got token info: {result}")
        else:
            logger.error("❌ Fallback failed, no result returned")
            
        # Restore original URL
        client.current_api_url = original_url
        
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(test_fallback())