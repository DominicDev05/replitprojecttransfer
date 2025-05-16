import asyncio
import json
import logging
from typing import Dict, Any, List, Optional, Tuple

from adaptive_goplus_client import AdaptiveGoPlusClient

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_goplus_api(token_address: str = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"):
    """Test the GoPlus API functionality with a specific token"""
    # Initialize client
    client = AdaptiveGoPlusClient()
    
    try:
        await client.ensure_session()
        
        # Get token security info
        logger.info(f"Getting token security for {token_address}")
        security_info = await client.get_token_security(token_address)
        
        if security_info:
            logger.info(f"Security info response: {json.dumps(security_info, indent=2)}")
        else:
            logger.error("Failed to get security info")
            
        # Get token security score
        logger.info(f"Getting security score for {token_address}")
        score = await client.get_token_security_score(token_address)
        
        if score is not None:
            logger.info(f"Security score: {score}")
        else:
            logger.error("Failed to get security score")
            
        # Verify token safety
        logger.info(f"Verifying token safety for {token_address}")
        is_safe, details = await client.verify_token_safety(token_address)
        
        if is_safe:
            logger.info(f"Token is safe: {json.dumps(details, indent=2)}")
        else:
            logger.warning(f"Token has security issues: {json.dumps(details, indent=2)}")
            
    finally:
        # Close session
        await client.close()

if __name__ == "__main__":
    # Default: Test with BONK token
    import sys
    token_to_test = sys.argv[1] if len(sys.argv) > 1 else "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
    asyncio.run(test_goplus_api(token_to_test))