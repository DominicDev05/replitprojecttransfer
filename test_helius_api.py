"""
Test Helius API Integration

This script tests the Helius API integration to ensure it can replace SolScan
for token security verification.
"""

import os
import asyncio
import logging
import json
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import Helius API client
try:
    from helius_api import HeliusAPI
except ImportError:
    logger.error("helius_api.py not found. Please make sure it exists in the same directory.")
    exit(1)

async def test_get_token_info():
    """Test getting token information from Helius"""
    helius = HeliusAPI()
    
    try:
        # Test with a known token (Wrapped SOL)
        sol_address = "So11111111111111111111111111111111111111112"
        logger.info(f"Testing get_token_info with token: {sol_address}")
        
        # Get token info
        token_info = await helius.get_token_info(sol_address)
        
        if token_info:
            logger.info("✅ Successfully retrieved token info")
            logger.info(f"Token name: {token_info.get('name', 'Unknown')}")
            logger.info(f"Token symbol: {token_info.get('symbol', 'Unknown')}")
            logger.info(f"Token type: {token_info.get('tokenType', 'Unknown')}")
            
            # Save the response for inspection
            with open("helius_token_info.json", "w") as f:
                json.dump(token_info, f, indent=2)
            logger.info("Saved token info to helius_token_info.json")
            
            return True
        else:
            logger.error("❌ Failed to retrieve token info")
            return False
    except Exception as e:
        logger.error(f"❌ Error during get_token_info test: {str(e)}")
        return False
    finally:
        await helius.close()

async def test_get_token_holders():
    """Test getting token holders from Helius"""
    helius = HeliusAPI()
    
    try:
        # Test with a known token (Bonk)
        bonk_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        logger.info(f"Testing get_token_holders with token: {bonk_address}")
        
        # Get token holders
        holders = await helius.get_token_holders(bonk_address, limit=10)
        
        if holders and len(holders) > 0:
            logger.info(f"✅ Successfully retrieved {len(holders)} token holders")
            
            # Save the response for inspection
            with open("helius_token_holders.json", "w") as f:
                json.dump(holders, f, indent=2)
            logger.info("Saved token holders to helius_token_holders.json")
            
            return True
        else:
            logger.error("❌ Failed to retrieve token holders")
            return False
    except Exception as e:
        logger.error(f"❌ Error during get_token_holders test: {str(e)}")
        return False
    finally:
        await helius.close()

async def test_security_verification():
    """Test token security verification using Helius API"""
    helius = HeliusAPI()
    
    try:
        # Test with a known token (Bonk)
        bonk_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        logger.info(f"Testing check_token_security with token: {bonk_address}")
        
        # Check security
        security = await helius.check_token_security(bonk_address)
        
        if security:
            logger.info("✅ Successfully verified token security")
            logger.info(f"Security score: {security.get('security_score', 0)}")
            logger.info(f"Is verified: {security.get('is_verified', False)}")
            logger.info(f"Top holder percentage: {security.get('top_holder_percentage', 0):.2f}%")
            logger.info(f"Holder count: {security.get('holder_count', 0)}")
            
            # Save the response for inspection
            with open("helius_security_verification.json", "w") as f:
                # Convert to JSON-serializable format (remove any non-serializable objects)
                serializable_security = {k: v for k, v in security.items() if k != "top_holders"}
                if "top_holders" in security and security["top_holders"]:
                    serializable_security["top_holders"] = [
                        {k: str(v) if not isinstance(v, (int, float, bool, str, type(None))) else v 
                         for k, v in holder.items()}
                        for holder in security["top_holders"]
                    ]
                json.dump(serializable_security, f, indent=2)
            logger.info("Saved security verification to helius_security_verification.json")
            
            return True
        else:
            logger.error("❌ Failed to verify token security")
            return False
    except Exception as e:
        logger.error(f"❌ Error during security verification test: {str(e)}")
        return False
    finally:
        await helius.close()

async def test_security_module_integration():
    """Test integration with security verification module"""
    try:
        # Import the security verification module
        from security_verification import SecurityVerifier
        
        logger.info("Testing integration with security verification module")
        
        # Create a verifier instance
        verifier = SecurityVerifier()
        
        # Test with a known token (Bonk)
        bonk_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        
        # Verify the token
        result = await verifier.verify_token(bonk_address)
        
        logger.info("⚙️ Security verification complete")
        logger.info(f"Security score: {result.get('security_score', 0)}")
        logger.info(f"Risk level: {result.get('risk_level', 0)}")
        logger.info(f"Is verified: {result.get('is_verified', False)}")
        logger.info(f"Data sources: {', '.join(result.get('data_sources', []))}")
        
        # Save the result for inspection
        with open("security_verification_result.json", "w") as f:
            json.dump(result, f, indent=2)
        logger.info("Saved verification result to security_verification_result.json")
        
        return True
    except ImportError:
        logger.error("❌ Could not import security verification module")
        return False
    except Exception as e:
        logger.error(f"❌ Error during security module integration test: {str(e)}")
        return False

async def run_all_tests():
    """Run all tests"""
    logger.info("=== Starting Helius API Integration Tests ===")
    logger.info(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Track test results
    results = {}
    
    # Test token info retrieval
    results["token_info"] = await test_get_token_info()
    
    # Test token holders retrieval
    results["token_holders"] = await test_get_token_holders()
    
    # Test security verification
    results["security_verification"] = await test_security_verification()
    
    # Test integration with security module
    results["security_module"] = await test_security_module_integration()
    
    # Print summary
    logger.info("\n=== Test Results Summary ===")
    all_passed = True
    for test, passed in results.items():
        status = "✅ PASSED" if passed else "❌ FAILED"
        logger.info(f"{test}: {status}")
        if not passed:
            all_passed = False
    
    # Final verdict
    if all_passed:
        logger.info("\n🎉 All tests passed! Helius API integration is working correctly")
    else:
        logger.info("\n⚠️ Some tests failed. Check the logs for details")
    
    logger.info("=== Tests completed ===")

if __name__ == "__main__":
    # Run all tests
    asyncio.run(run_all_tests())