import asyncio
import json
import logging
from adaptive_goplus_client import AdaptiveGoPlusClient

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_session():
    """Test session handling"""
    logger.info("Testing session handling...")
    client = AdaptiveGoPlusClient()
    await client.ensure_session()
    success = client.session is not None
    logger.info(f"Session created successfully: {success}")
    await client.close()
    logger.info("Session closed successfully")
    return success

async def test_token_security():
    """Test token security functionality"""
    logger.info("Testing token security functionality...")
    client = AdaptiveGoPlusClient()
    
    # Test with a known Solana token - using BONK
    test_token = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"  # BONK token
    
    logger.info(f"Getting security info for token: {test_token}")
    
    # Log endpoint information
    chain_id = "solana"  # Using default Solana chain
    # Check chain id mapping 
    solana_chain_id = client.solana_chain_id
    logger.info(f"Solana chain ID for GoPlus API: {solana_chain_id}")
    
    # Construct the endpoint - for debugging
    endpoint = client.endpoints["token_security"].format(
        chain_id=solana_chain_id,
        token_address=test_token
    )
    full_url = f"{client.base_url}{endpoint}"
    logger.info(f"Making request to URL: {full_url}")
    
    # Make the actual request
    security_info = await client.get_token_security(test_token)
    
    success = security_info is not None
    if success:
        logger.info(f"Successfully retrieved security info: {type(security_info)}")
        logger.info(f"Security info: {json.dumps(security_info, indent=2)}")
    else:
        logger.warning("Failed to retrieve security info")
        
    await client.close()
    return success

async def main():
    """Run all tests"""
    tests = [
        ("Session Handling", test_session),
        ("Token Security", test_token_security),
    ]
    
    results = []
    for name, test_func in tests:
        logger.info(f"\n=== Testing {name} ===")
        try:
            success = await test_func()
            results.append((name, success))
        except Exception as e:
            logger.error(f"Test {name} failed with error: {e}")
            results.append((name, False))
    
    logger.info("\n=== Test Results ===")
    all_passed = True
    for name, success in results:
        status = "PASSED" if success else "FAILED"
        logger.info(f"{name}: {status}")
        if not success:
            all_passed = False
    
    logger.info(f"\nOverall: {'ALL TESTS PASSED' if all_passed else 'SOME TESTS FAILED'}")

if __name__ == "__main__":
    asyncio.run(main())