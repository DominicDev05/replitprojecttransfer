#!/usr/bin/env python3
"""
Test Enhanced BirdEye Client

This script tests the enhanced BirdEye client for token price and recent token functionality.
"""

import os
import asyncio
import logging
from enhanced_birdeye_fixed import EnhancedBirdEyeClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def test_token_price():
    """Test token price functionality"""
    logger.info("Testing token price functionality...")
    
    client = EnhancedBirdEyeClient()
    
    # Test with BONK token
    bonk_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
    price = await client.get_token_price(bonk_address)
    
    if price:
        logger.info(f"✅ Successfully retrieved BONK price: ${price}")
        return True
    else:
        logger.error("❌ Failed to get BONK price")
        return False

async def test_recent_tokens():
    """Test recent tokens functionality"""
    logger.info("Testing recent tokens functionality...")
    
    client = EnhancedBirdEyeClient()
    
    # Get recent tokens from the last 24 hours, limit to 10 for testing
    tokens = await client.get_recent_tokens(max_age_hours=24, max_tokens=10)
    
    if tokens and len(tokens) > 0:
        logger.info(f"✅ Successfully retrieved {len(tokens)} recent tokens")
        
        # Display the first few tokens
        for i, token in enumerate(tokens[:3]):
            logger.info(f"Token {i+1}: {token.get('symbol', 'Unknown')} - {token.get('address', 'Unknown')}")
            logger.info(f"  Age: {token.get('age_hours', 'Unknown'):.2f}h, Price: ${token.get('price', 'Unknown')}")
            logger.info(f"  Market Cap: ${token.get('market_cap', 'Unknown')}, Volume 24h: ${token.get('volume_24h', 'Unknown')}")
            
        return True
    else:
        logger.error("❌ Failed to get recent tokens")
        return False

async def main():
    """Main function"""
    logger.info("Starting enhanced BirdEye client tests...")
    
    # Ensure we have an API key
    if not os.environ.get("BIRDEYE_API_KEY"):
        logger.error("BIRDEYE_API_KEY environment variable not set")
        return False
    
    # Test token price functionality
    price_success = await test_token_price()
    
    # Test recent tokens functionality
    tokens_success = await test_recent_tokens()
    
    # Overall result
    if price_success and tokens_success:
        logger.info("🎉 All enhanced BirdEye client tests passed!")
        return True
    else:
        logger.error("⚠️ Some enhanced BirdEye client tests failed")
        return False

if __name__ == "__main__":
    asyncio.run(main())