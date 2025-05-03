"""
Test Helius API Integration

This script tests the Helius API integration to ensure it can replace SolScan
for token security verification.
"""

import asyncio
import logging
import time
from typing import Dict, Any, List, Optional

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Import our modules
from helius_api import HeliusAPI

# List of test tokens
TEST_TOKENS = [
    # Wrapped SOL - a well-established token
    "So11111111111111111111111111111111111111112",
    # Bonk - popular meme token
    "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
    # Another known token - USDC on Solana
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
]

async def test_token_info(client: HeliusAPI, tokens: List[str]) -> bool:
    """Test getting token information for multiple tokens"""
    success_count = 0
    
    for token_address in tokens:
        try:
            logger.info(f"Getting info for token: {token_address}")
            token_info = await client.get_token_info(token_address)
            
            if token_info:
                success_count += 1
                logger.info(f"✓ Successfully retrieved token info for {token_address}")
                
                # Check some common fields that should be present
                if isinstance(token_info, dict):
                    fields = []
                    if 'address' in token_info:
                        fields.append('address')
                    if 'supply' in token_info:
                        fields.append('supply')
                    logger.info(f"  Fields found: {', '.join(fields)}")
            else:
                logger.error(f"✗ Failed to retrieve token info for {token_address}")
        except Exception as e:
            logger.error(f"Error getting token info for {token_address}: {e}")
    
    success_rate = success_count / len(tokens) if tokens else 0
    logger.info(f"Token info test success rate: {success_rate * 100:.1f}%")
    
    return success_rate >= 0.5  # At least 50% success rate needed to pass

async def test_token_holders(client: HeliusAPI, tokens: List[str]) -> bool:
    """Test getting token holders for multiple tokens"""
    success_count = 0
    
    for token_address in tokens:
        try:
            logger.info(f"Getting holders for token: {token_address}")
            holders = await client.get_token_holders(token_address, limit=5)
            
            if holders and len(holders) > 0:
                success_count += 1
                logger.info(f"✓ Successfully retrieved {len(holders)} holders for {token_address}")
                
                # Show the top holder percentage
                if len(holders) > 0:
                    top_holder = holders[0]
                    logger.info(f"  Top holder: {top_holder.get('owner', 'Unknown')} with {top_holder.get('percentage', 0):.2f}%")
            else:
                logger.error(f"✗ Failed to retrieve holders for {token_address}")
        except Exception as e:
            logger.error(f"Error getting token holders for {token_address}: {e}")
    
    success_rate = success_count / len(tokens) if tokens else 0
    logger.info(f"Token holders test success rate: {success_rate * 100:.1f}%")
    
    return success_rate >= 0.5  # At least 50% success rate needed to pass

async def test_security_verification(client: HeliusAPI, tokens: List[str]) -> bool:
    """Test security verification for multiple tokens"""
    success_count = 0
    
    for token_address in tokens:
        try:
            logger.info(f"Verifying security for token: {token_address}")
            security = await client.check_token_security(token_address)
            
            if security and not security.get('error'):
                success_count += 1
                logger.info(f"✓ Successfully verified security for {token_address}")
                logger.info(f"  Security score: {security.get('security_score', 'N/A')}")
                logger.info(f"  Top holder percentage: {security.get('top_holder_percentage', 0):.2f}%")
                logger.info(f"  Holder count: {security.get('holder_count', 0)}")
                logger.info(f"  Is verified: {security.get('is_verified', False)}")
            else:
                error = security.get('error', 'Unknown error') if security else 'No result'
                logger.error(f"✗ Failed to verify security for {token_address}: {error}")
        except Exception as e:
            logger.error(f"Error verifying security for {token_address}: {e}")
    
    success_rate = success_count / len(tokens) if tokens else 0
    logger.info(f"Security verification test success rate: {success_rate * 100:.1f}%")
    
    return success_rate >= 0.5  # At least 50% success rate needed to pass

async def run_helius_tests():
    """Run all Helius API tests"""
    client = HeliusAPI()
    
    try:
        logger.info("=== Starting Helius API Testing ===")
        logger.info(f"Time: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        
        # Run the tests
        token_info_result = await test_token_info(client, TEST_TOKENS)
        # Sleep briefly to avoid rate limits
        await asyncio.sleep(1)
        
        token_holders_result = await test_token_holders(client, TEST_TOKENS)
        # Sleep briefly to avoid rate limits
        await asyncio.sleep(1)
        
        security_result = await test_security_verification(client, TEST_TOKENS)
        
        # Print summary
        logger.info("=== Test Results ===")
        logger.info(f"Token info: {'✅ PASSED' if token_info_result else '❌ FAILED'}")
        logger.info(f"Token holders: {'✅ PASSED' if token_holders_result else '❌ FAILED'}")
        logger.info(f"Security verification: {'✅ PASSED' if security_result else '❌ FAILED'}")
        
        overall_result = all([token_info_result, token_holders_result, security_result])
        logger.info(f"Overall result: {'✅ ALL TESTS PASSED' if overall_result else '❌ SOME TESTS FAILED'}")
        
        return overall_result
    finally:
        # Always close the client session
        await client.close()

async def test_single_token():
    """Test a single token to verify our implementation"""
    client = HeliusAPI()
    
    try:
        # Use BONK as a test token (it's a well-known memecoin)
        token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        logger.info(f"Testing detailed verification of token: {token_address}")
        
        # Get token info
        logger.info("Step 1: Getting token info...")
        token_info = await client.get_token_info(token_address)
        if token_info:
            logger.info(f"✓ Token info success: {token_info}")
        else:
            logger.error("✗ Failed to get token info")
        
        # Get token holders
        logger.info("Step 2: Getting token holders...")
        holders = await client.get_token_holders(token_address, limit=5)
        if holders and len(holders) > 0:
            logger.info(f"✓ Found {len(holders)} holders")
            logger.info(f"Top holder: {holders[0]}")
        else:
            logger.error("✗ Failed to get token holders")
        
        # Get security assessment
        logger.info("Step 3: Checking token security...")
        security = await client.check_token_security(token_address)
        logger.info(f"✓ Security assessment: {security}")
        
        return True
    except Exception as e:
        logger.error(f"Error in single token test: {e}")
        return False
    finally:
        await client.close()

if __name__ == "__main__":
    # Run a focused test on a single token first
    asyncio.run(test_single_token())
    
    # If needed, uncomment to run full test suite
    # asyncio.run(run_helius_tests())