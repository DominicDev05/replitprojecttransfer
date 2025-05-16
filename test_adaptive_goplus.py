import asyncio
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
    
    # Test with a known Solana token
    test_token = "4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R"  # Example SOL token
    
    logger.info(f"Getting security info for token: {test_token}")
    security_info = await client.get_token_security(test_token)
    
    success = security_info is not None
    if success:
        logger.info(f"Successfully retrieved security info: {type(security_info)}")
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