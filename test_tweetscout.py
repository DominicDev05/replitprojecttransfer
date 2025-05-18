#!/usr/bin/env python3
"""
Test TweetScout API integration
"""

import os
import asyncio
import logging
from enhanced_social_verification import EnhancedSocialVerifier

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_tweetscout")

async def main():
    """Main test function"""
    # Log API key (first 6 chars only for security)
    api_key = os.environ.get("TWEETSCOUT_API_KEY", "")
    api_key_preview = api_key[:6] + "..." if api_key and len(api_key) > 6 else "not set"
    logger.info(f"Using TweetScout API key: {api_key_preview}")
    
    # Initialize verifier
    verifier = EnhancedSocialVerifier()
    
    # Test tokens
    test_tokens = [
        {"symbol": "Woolly", "name": "New X Crypto Account"},
        {"symbol": "Solana", "name": "Solana"},
        {"symbol": "BTC", "name": "Bitcoin"}
    ]
    
    # Test each token
    for token in test_tokens:
        try:
            logger.info(f"Testing social verification for {token['symbol']}")
            result = await verifier._verify_token_social(token)
            
            if result.get("passed", False):
                logger.info(f"{token['symbol']} PASSED social verification!")
                logger.info(f"Social info: {result.get('social_info', {})}")
            else:
                logger.info(f"{token['symbol']} FAILED social verification: {result.get('reason', 'Unknown reason')}")
            
            logger.info("-" * 80)
        except Exception as e:
            logger.error(f"Error testing {token['symbol']}: {e}")
    
    # Clean up
    await verifier.close()

if __name__ == "__main__":
    asyncio.run(main())