#!/usr/bin/env python3
"""
Test BirdEye API Fix

This script tests the BirdEye API after applying the fixes to ensure it works properly.
"""

import logging
import asyncio
import json
import sys

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def test_birdeye_api():
    """Test BirdEye API after fixes"""
    
    try:
        # Import the enhanced BirdEye client
        from enhanced_birdeye_fixed import EnhancedBirdEyeClient
        
        logger.info("Testing BirdEye API client with confirmed working API key and endpoints")
        
        # Initialize the client
        client = EnhancedBirdEyeClient()
        
        # Test token price lookup for a well-known token first as a simple test
        logger.info("\nTesting token price lookup...")
        test_token = "7dGEYMPsAVxJY3qQJaCHwLPkCCx9SSE52H4k1wF617uE"  # BRRR token
        price_info = await client.get_token_price(test_token)
        
        if price_info is not None:
            logger.info(f"✅ Successfully got price for token {test_token}!")
            logger.info(f"Current price: ${price_info:,.8f}")
            
            # Now try more comprehensive tests
            
            # Test token details
            logger.info("\nTesting token details...")
            token_details = await client.get_token_details(test_token)
            
            if token_details:
                logger.info(f"✅ Successfully got details for token {test_token}!")
                logger.info("Token details:")
                if isinstance(token_details, dict):
                    for key, value in list(token_details.items())[:5]:  # Show first 5 items only
                        logger.info(f"{key}: {value}")
                else:
                    logger.info(f"Unexpected token details format: {type(token_details)}")
                    
                # Test token discovery
                logger.info("\nTesting token discovery...")
                tokens = await client.discover_tokens(limit=5)
                
                if tokens and len(tokens) > 0:
                    logger.info(f"✅ Successfully discovered {len(tokens)} tokens!")
                    logger.info("Sample token data:")
                    for i, token in enumerate(tokens[:3], 1):
                        logger.info(f"{i}. {token.get('name')} ({token.get('symbol')}): ${token.get('price'):,.8f}")
                    return True
                else:
                    logger.error("❌ Token discovery failed - no tokens returned")
                    return False
            else:
                logger.error(f"❌ Failed to get details for token {test_token}")
                return False
        else:
            logger.error(f"❌ Failed to get price for token {test_token}")
            return False
                
    except ImportError as e:
        logger.error(f"Import error: {e}")
        logger.error("Make sure enhanced_birdeye_fixed.py exists and all requirements are installed")
        return False
    except Exception as e:
        logger.error(f"Error testing BirdEye API: {e}")
        return False

async def main():
    """Main function"""
    success = await test_birdeye_api()
    
    if success:
        logger.info("\n==== BirdEye API Fix Test Results ====")
        logger.info("✅ BirdEye API is now working correctly!")
        logger.info("✅ API key and endpoints are properly configured")
        logger.info("✅ All implemented methods are working as expected")
        return True
    else:
        logger.error("\n==== BirdEye API Fix Test Results ====")
        logger.error("❌ BirdEye API is still not working properly")
        logger.error("❌ Check logs above for specific failures")
        return False

if __name__ == "__main__":
    if asyncio.run(main()):
        sys.exit(0)
    else:
        sys.exit(1)