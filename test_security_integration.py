"""
Security Verification Integration Test

This script tests the integration between our enhanced HeliusAPI implementation
and the security verification module.
"""

import asyncio
import logging
import time
import json
from typing import Dict, List, Optional, Any

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Import our modules
from security_verification import SecurityVerifier
from helius_api import HeliusAPI

# Test tokens
TEST_TOKENS = {
    "wrapped_sol": "So11111111111111111111111111111111111111112",  # Wrapped SOL - well-established
    "bonk": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",       # BONK - popular memecoin
    "usdc": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"        # USDC on Solana - established stablecoin
}

async def test_helius_token_security():
    """Test token security verification directly with HeliusAPI"""
    logger.info("=== Testing HeliusAPI Token Security ===")
    
    client = HeliusAPI()
    try:
        for name, address in TEST_TOKENS.items():
            logger.info(f"\nVerifying {name.upper()} ({address})")
            start_time = time.time()
            
            # Get token security data
            security = await client.check_token_security(address)
            
            end_time = time.time()
            duration = end_time - start_time
            
            if security and not security.get('error'):
                logger.info(f"✓ Successfully verified {name.upper()} in {duration:.2f}s")
                logger.info(f"  Security score: {security.get('security_score', 'N/A')}")
                logger.info(f"  Top holder percentage: {security.get('top_holder_percentage', 0):.2f}%")
                logger.info(f"  Holder count: {security.get('holder_count', 0)}")
                logger.info(f"  Is verified: {security.get('is_verified', False)}")
            else:
                error = security.get('error', 'Unknown error') if security else 'No result'
                logger.error(f"✗ Failed to verify {name.upper()}: {error}")
    finally:
        await client.close()

async def test_security_verifier():
    """Test the SecurityVerifier integration with HeliusAPI"""
    logger.info("\n=== Testing Security Verifier Integration ===")
    
    verifier = SecurityVerifier()
    
    for name, address in TEST_TOKENS.items():
        logger.info(f"\nVerifying {name.upper()} ({address})")
        start_time = time.time()
        
        # Get security verification
        result = await verifier.verify_token(address)
        
        end_time = time.time()
        duration = end_time - start_time
        
        logger.info(f"Verification completed in {duration:.2f}s")
        logger.info(f"Security Score: {result['security_score']}/100")
        logger.info(f"Risk Level: {result['risk_level']}/5")
        logger.info(f"Verified: {result['is_verified']}")
        logger.info(f"Data Sources: {', '.join(result['data_sources'])}")
        
        if result['warnings']:
            logger.info(f"Warnings: {', '.join(result['warnings'])}")
        else:
            logger.info("Warnings: None")

async def test_batch_verification():
    """Test batch verification of multiple tokens"""
    logger.info("\n=== Testing Batch Verification ===")
    
    from security_verification import verify_batch_tokens
    
    start_time = time.time()
    
    # Get batch verification results
    results = await verify_batch_tokens(list(TEST_TOKENS.values()))
    
    end_time = time.time()
    duration = end_time - start_time
    
    logger.info(f"Batch verification of {len(TEST_TOKENS)} tokens completed in {duration:.2f}s")
    
    # Show summary of results
    for address, result in results.items():
        token_name = next((name for name, addr in TEST_TOKENS.items() if addr == address), "Unknown")
        passed = result.get("passed", False)
        score = result.get("security_score", 0)
        
        status = "✅ PASSED" if passed else "❌ FAILED"
        logger.info(f"{token_name.upper()} ({address}): {status} - Score: {score}/100")

async def main():
    """Run all tests"""
    logger.info("Starting security verification integration tests")
    
    # First test direct HeliusAPI token security
    await test_helius_token_security()
    
    # Then test the SecurityVerifier integration
    await test_security_verifier()
    
    # Finally test batch verification
    await test_batch_verification()
    
    logger.info("\nAll tests completed!")

if __name__ == "__main__":
    asyncio.run(main())