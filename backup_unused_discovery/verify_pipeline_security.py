"""
Verify Pipeline Security Integration

This script verifies that the EnhancedSecurityVerifier is correctly integrated
in the pipeline by running a simple test with a known token.
"""

import os
import asyncio
import logging
import json
from typing import Dict, Any, List

# Import our enhanced security verifier
from enhanced_security_verification import EnhancedSecurityVerifier
from goplus_security_api import GoPlusSecurityAPI

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("security_verification_test.log")
    ]
)
logger = logging.getLogger("security_verification_test")

async def verify_token_with_sources():
    """Verify a token with both direct API and enhanced verifier"""
    # Test token: BONK (a legitimate Solana memecoin)
    token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
    
    # Create sample token data structure similar to what pipeline would use
    token_data = {
        "address": token_address,
        "name": "BONK",
        "symbol": "BONK",
        "price": 0.00001823,
        "market_cap": 1075622908,
        "volume_24h": 30157722,
        "liquidity": 25000000,
        "age_hours": 10.5,
        "created_at": "2023-12-25T10:15:00Z"
    }
    
    # Initialize the GoPlus API client directly
    goplus_api = GoPlusSecurityAPI()
    
    # Initialize enhanced security verifier
    enhanced_verifier = EnhancedSecurityVerifier()
    
    try:
        # Test direct API
        logger.info("Testing direct GoPlus API...")
        direct_result = await goplus_api.verify_token_security(token_address)
        logger.info(f"Direct API result: {json.dumps(direct_result, indent=2)[:200]}...")
        
        # Test enhanced verifier with single token
        logger.info("Testing enhanced security verifier with single token...")
        enhanced_result = await enhanced_verifier.verify_token(token_address)
        logger.info(f"Enhanced verifier result: {json.dumps(enhanced_result, indent=2)[:200]}...")
        
        # Test token verification through pipeline-compatible method
        logger.info("Testing pipeline-compatible token verification...")
        token_list = [token_data]
        verified_tokens = await enhanced_verifier.verify_tokens(token_list)
        
        # Check if any tokens passed verification
        if verified_tokens:
            logger.info(f"Pipeline verification passed! {len(verified_tokens)} tokens passed verification.")
            for token in verified_tokens:
                logger.info(f"Token {token['name']} ({token['address']}) passed with:")
                logger.info(f"  Security score: {token.get('security_score', 'N/A')}")
                logger.info(f"  Risk level: {token.get('risk_level', 'N/A')}")
                logger.info(f"  Security source: {token.get('security_source', 'unknown')}")
        else:
            logger.warning("No tokens passed pipeline verification.")
        
        logger.info("Security verification test completed successfully!")
    
    finally:
        # Clean up resources
        await goplus_api.close()
        await enhanced_verifier.close()

if __name__ == "__main__":
    asyncio.run(verify_token_with_sources())