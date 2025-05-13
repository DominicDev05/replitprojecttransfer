"""
API Integration Test

This script tests the integration with the Helius and Solscan APIs
to verify that our improvements work as expected.
"""

import os
import time
import asyncio
import logging
from typing import Dict, Any, List

from helius_api import HeliusAPI
from solscan_api import SolscanClient
from enhanced_security_verification import EnhancedSecurityVerifier as SecurityVerifier

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Known test token addresses (Wrapped SOL and some other well-known tokens)
TEST_TOKENS = [
    "So11111111111111111111111111111111111111112",  # Wrapped SOL
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
    "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"   # USDT
]

async def test_helius_api():
    """Test Helius API integration with improvements"""
    logger.info("Testing Helius API integration...")
    
    helius = HeliusAPI()
    
    for token_address in TEST_TOKENS:
        logger.info(f"Testing token: {token_address}")
        
        # Test token metadata
        metadata = await helius.get_token_metadata(token_address)
        logger.info(f"Metadata found: {metadata is not None}")
        if metadata:
            logger.info(f"Symbol: {metadata.get('symbol')}, Name: {metadata.get('name')}")
        
        # Test token holders
        holders = await helius.get_token_largest_holders(token_address)
        logger.info(f"Holders found: {len(holders)}")
        if holders and len(holders) > 0:
            top_holder = holders[0]
            logger.info(f"Top holder: {top_holder.get('address')} with {top_holder.get('percentage')}%")
        
        # Brief pause to respect rate limits
        await asyncio.sleep(1)
    
    await helius.close()
    logger.info("Helius API tests completed")

async def test_solscan_api():
    """Test Solscan API integration with improvements"""
    logger.info("Testing Solscan API integration...")
    
    solscan = SolscanClient()
    
    for token_address in TEST_TOKENS:
        logger.info(f"Testing token: {token_address}")
        
        # Test token info
        token_info = await solscan.get_token_info(token_address)
        logger.info(f"Token info found: {token_info is not None}")
        if token_info:
            logger.info(f"Symbol: {token_info.get('symbol')}, Name: {token_info.get('name')}")
        
        # Test token holders
        holders = await solscan.get_token_holders(token_address)
        logger.info(f"Holders found: {len(holders)}")
        if holders and len(holders) > 0:
            top_holder = holders[0]
            logger.info(f"Top holder: {top_holder.get('address')} with {top_holder.get('percentage')}%")
        
        # Brief pause to respect rate limits
        await asyncio.sleep(1)
    
    logger.info("Solscan API tests completed")

async def test_security_verification():
    """Test integrated security verification with both APIs"""
    logger.info("Testing security verification integration...")
    
    verifier = SecurityVerifier()
    
    for token_address in TEST_TOKENS:
        logger.info(f"Verifying token: {token_address}")
        
        # Get full security verification
        start_time = time.time()
        result = await verifier.verify_token(token_address)
        elapsed = time.time() - start_time
        
        logger.info(f"Verification completed in {elapsed:.2f}s")
        logger.info(f"Security score: {result.get('security_score', 0)}/100")
        logger.info(f"Risk level: {result.get('risk_level', 5)}/5")
        
        # Brief pause to respect rate limits
        await asyncio.sleep(2)
    
    logger.info("Security verification tests completed")

async def test_batch_verification():
    """Test batch verification of multiple tokens"""
    logger.info("Testing batch verification...")
    
    from security_verification import verify_batch_tokens
    
    # Test with 3 tokens at once
    start_time = time.time()
    results = await verify_batch_tokens(TEST_TOKENS)
    elapsed = time.time() - start_time
    
    logger.info(f"Batch verification completed in {elapsed:.2f}s")
    for address, result in results.items():
        logger.info(f"Token {address}: Score {result.get('security_score', 0)}, Passed: {result.get('passed', False)}")
    
    logger.info("Batch verification tests completed")

async def main():
    """Run all tests"""
    logger.info("Starting API integration tests...")
    
    # Test each API independently
    await test_helius_api()
    await test_solscan_api()
    
    # Test security verification which uses both APIs
    await test_security_verification()
    
    # Test batch verification
    await test_batch_verification()
    
    logger.info("All tests completed!")

if __name__ == "__main__":
    asyncio.run(main())