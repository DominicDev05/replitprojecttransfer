"""
Check Token Types

This script analyzes a batch of tokens to identify potential type conversion issues.
"""

import asyncio
import logging
import sys
import os
from typing import List, Dict, Any

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('token_types')

# Import security verifier
from security_verification import SecurityVerifier

# Sample token addresses to test
TEST_TOKENS = [
    'FfCMECrcJu23fAdhCfriGWw2mTKARkAGe5isxKzQpump',  # Known problematic token
    'So11111111111111111111111111111111111111112',   # SOL
    'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v',  # USDC
    'Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB',  # USDT
    'DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263',  # BONK
    '7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU'   # SAMO
]

async def check_token_types():
    """Check token types and log any conversion issues"""
    verifier = SecurityVerifier()
    
    for token_address in TEST_TOKENS:
        logger.info(f"Testing token: {token_address}")
        try:
            result = await verifier.verify_token(token_address)
            # Log success
            if result.get('is_verified', False):
                logger.info(f"Token {token_address} passed verification with score {result.get('security_score', 0)}")
            else:
                logger.info(f"Token {token_address} failed verification: {result.get('security_verification_status', 'unknown')}")
        except Exception as e:
            logger.error(f"Error verifying token {token_address}: {str(e)}")
    
    # Log verification stats
    stats = verifier.get_stats()
    logger.info(f"Verification stats: {stats}")

async def main():
    """Main function"""
    await check_token_types()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Process interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Unhandled exception: {str(e)}")
        sys.exit(1)