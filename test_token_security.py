import asyncio
import json
import logging
from typing import Dict, Any, List, Optional, Tuple

from adaptive_goplus_client import AdaptiveGoPlusClient

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_token_security():
    """Test token security functionality"""
    # BONK token address (a known legitimate token)
    bonk_token = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
    
    # Create client
    client = AdaptiveGoPlusClient()
    
    try:
        logger.info("=== Testing Token Security ===")
        
        # Get token security info
        logger.info(f"\nGetting security info for BONK token: {bonk_token}")
        security_info = await client.get_token_security(bonk_token)
        
        if security_info:
            logger.info(f"Successfully retrieved security info: {type(security_info)}")
            logger.info(f"Security info: {json.dumps(security_info, indent=2)}")
        else:
            logger.warning("Failed to retrieve security info")
        
        # Get token security score
        logger.info(f"\nGetting security score for BONK token")
        score = await client.get_token_security_score(bonk_token)
        
        if score:
            logger.info(f"Security score: {score}")
        else:
            logger.warning("Failed to retrieve security score")
        
        # Verify token safety
        logger.info(f"\nVerifying token safety for BONK token")
        is_safe, details = await client.verify_token_safety(bonk_token)
        
        logger.info(f"Is safe: {is_safe}")
        logger.info(f"Details: {json.dumps(details, indent=2) if details else None}")
        
        return is_safe and security_info is not None and score is not None
    
    finally:
        await client.close()

if __name__ == "__main__":
    result = asyncio.run(test_token_security())
    if result:
        logger.info("\n=== All token security tests PASSED ===")
    else:
        logger.error("\n=== Some token security tests FAILED ===")