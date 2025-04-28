"""
Quick test for BirdEye API with enhanced error handling
"""

import os
import asyncio
import logging
import json

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import our modules
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    logger.warning("dotenv not installed, using environment variables as is")

from unified_token_discovery import BirdEyeClient

async def test_birdeye_api():
    """Test BirdEye API with enhanced error handling and fallbacks"""
    logger.info("=== Testing BirdEye API ===")
    
    # Get API key from environment
    birdeye_api_key = os.environ.get("BIRDEYE_API_KEY")
    if not birdeye_api_key:
        logger.warning("BIRDEYE_API_KEY not found in environment variables")
    
    # Initialize client
    client = BirdEyeClient(api_key=birdeye_api_key)
    
    # Test with a known token (Wrapped SOL)
    token_address = "So11111111111111111111111111111111111111112"
    
    # Test token price endpoint
    logger.info(f"Getting price data for {token_address}")
    token_info = await client.get_token_price(token_address)
    
    if token_info:
        logger.info(f"Successfully got token price: ${token_info.get('price', 0)}")
        logger.info(f"Token info: {json.dumps(token_info, indent=2)}")
        return True
    else:
        logger.error("Failed to get token price from BirdEye API")
        return False

if __name__ == "__main__":
    asyncio.run(test_birdeye_api())