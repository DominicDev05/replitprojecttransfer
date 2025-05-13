"""
Test GoPlus Security Integration

This script tests the GoPlus security integration to ensure it's working correctly.
Run this script after obtaining your GoPlus API key.
"""

import os
import asyncio
import logging
import json
from goplus_security_api import GoPlusSecurityAPI
from enhanced_security_verification import EnhancedSecurityVerifier

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("goplus_test.log")
    ]
)
logger = logging.getLogger("goplus_test")

async def test_security_api():
    """Test the GoPlus Security API integration"""
    # Known Solana tokens for testing
    tokens = {
        "BONK": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",  # BONK Token (legitimate)
        "WIF": "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm"    # WIF Token (legitimate)
    }
    
    # Check if API key is set
    api_key = os.environ.get("GOPLUS_API_KEY")
    if not api_key:
        logger.error("""
GOPLUS_API_KEY not found in environment variables!
Please obtain a key from https://gopluslabs.io/ and add it to your .env file:
GOPLUS_API_KEY=your_api_key_here
""")
        return
    
    logger.info(f"Testing with GoPlus API Key: {'*' * 5}{api_key[-4:] if len(api_key) > 4 else ''}")
    
    # Initialize GoPlus API client
    api = GoPlusSecurityAPI()
    verifier = EnhancedSecurityVerifier()
    
    try:
        # Test direct API client
        logger.info("Testing direct API client...")
        for name, token_address in tokens.items():
            logger.info(f"Verifying {name} token ({token_address})...")
            result = await api.verify_token_security(token_address)
            
            if result.get("error"):
                logger.error(f"Error verifying {name}: {result.get('error')}")
            else:
                logger.info(f"{name} verification results:")
                logger.info(f"  Security score: {result.get('security_score', 0)}/100")
                logger.info(f"  Risk level: {result.get('risk_level', 5)}/5")
                logger.info(f"  Passed: {result.get('passed', False)}")
                if not result.get("passed", False):
                    logger.info(f"  Issues: {', '.join(result.get('issues', ['Unknown']))}")
                logger.info(f"  Details: {json.dumps(result.get('details', {}), indent=2)[:200]}...")
        
        # Test enhanced security verifier
        logger.info("\nTesting enhanced security verifier...")
        for name, token_address in tokens.items():
            logger.info(f"Verifying {name} token with enhanced verifier...")
            result = await verifier.verify_token(token_address)
            
            if result.get("error"):
                logger.error(f"Error verifying {name}: {result.get('error')}")
            else:
                logger.info(f"{name} verification results (via {result.get('source', 'unknown')}):")
                logger.info(f"  Security score: {result.get('security_score', 0)}/100")
                logger.info(f"  Risk level: {result.get('risk_level', 5)}/5")
                logger.info(f"  Passed: {result.get('passed', False)}")
                if not result.get("passed", False):
                    logger.info(f"  Issues: {', '.join(result.get('issues', ['Unknown']))}")
        
        # Test batch verification
        logger.info("\nTesting batch verification...")
        results = await verifier.verify_batch_tokens(list(tokens.values()))
        logger.info(f"Batch verification processed {len(results)} tokens")
        
        logger.info("\nGoPlus security integration test completed successfully!")
        
    except Exception as e:
        logger.error(f"Error testing GoPlus security: {str(e)}")
    finally:
        # Clean up resources
        await api.close()
        await verifier.close()

if __name__ == "__main__":
    asyncio.run(test_security_api())