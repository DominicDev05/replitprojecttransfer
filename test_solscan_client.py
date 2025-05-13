#!/usr/bin/env python3
"""
Test the adaptive SolScan client with Cloudflare bypass capabilities
"""

import os
import json
import asyncio
import logging
import time
from typing import Dict, Any

from adaptive_solscan_client import solscan_client

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("solscan_test.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("test_solscan_client")

async def test_token_info():
    """Test the token info endpoint with different tokens"""
    # Test tokens
    test_tokens = [
        "So11111111111111111111111111111111111111112",  # SOL (wrapped)
        "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
        "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",  # BONK
    ]
    
    success_count = 0
    total_count = len(test_tokens)
    
    for token in test_tokens:
        try:
            logger.info(f"Testing token info for {token}")
            result = await solscan_client.get_token_info(token)
            
            if result:
                logger.info(f"✅ Successfully retrieved token info for {token}")
                logger.debug(f"Token info: {json.dumps(result, indent=2)}")
                success_count += 1
            else:
                logger.error(f"❌ Failed to retrieve token info for {token}")
        except Exception as e:
            logger.error(f"❌ Error testing token info for {token}: {e}")
    
    success_rate = (success_count / total_count) * 100
    logger.info(f"Token info success rate: {success_rate:.2f}% ({success_count}/{total_count})")
    return success_rate

async def test_token_holders():
    """Test the token holders endpoint"""
    # Test token
    token = "So11111111111111111111111111111111111111112"  # SOL (wrapped)
    
    try:
        logger.info(f"Testing token holders for {token}")
        result = await solscan_client.get_token_holders(token, limit=5)
        
        if result:
            logger.info(f"✅ Successfully retrieved token holders for {token}")
            logger.debug(f"Token holders: {json.dumps(result, indent=2)}")
            return True
        else:
            logger.error(f"❌ Failed to retrieve token holders for {token}")
            return False
    except Exception as e:
        logger.error(f"❌ Error testing token holders for {token}: {e}")
        return False

async def test_account_tokens():
    """Test the account tokens endpoint"""
    # Test account
    account = "Ht6Byk4tUPKiWQKJg5xWZnVtTMDQWkrFciMnHc1Jk8QH"  # Random account
    
    try:
        logger.info(f"Testing account tokens for {account}")
        result = await solscan_client.get_account_tokens(account)
        
        if result:
            logger.info(f"✅ Successfully retrieved account tokens for {account}")
            logger.debug(f"Account tokens: {json.dumps(result, indent=2)}")
            return True
        else:
            logger.error(f"❌ Failed to retrieve account tokens for {account}")
            return False
    except Exception as e:
        logger.error(f"❌ Error testing account tokens for {account}: {e}")
        return False

async def test_circuit_breaker():
    """Test the circuit breaker functionality"""
    # Force a circuit breaker trip
    logger.info("Testing circuit breaker functionality")
    
    # Save original API URL
    original_url = solscan_client.current_api_url
    
    # Set to a non-existent URL to force failures
    solscan_client.current_api_url = "https://non-existent-api.solscan.io"
    
    # Try multiple requests to trip the circuit breaker
    token = "So11111111111111111111111111111111111111112"
    for i in range(6):  # More than the threshold
        logger.info(f"Making request {i+1} to trigger circuit breaker")
        result = await solscan_client.get_token_info(token)
        logger.info(f"Result: {result is not None}")
    
    # Check if circuit breaker is open
    circuit_open = solscan_client.circuit_breaker_state["is_open"]
    logger.info(f"Circuit breaker open: {circuit_open}")
    
    # Reset to original URL
    solscan_client.current_api_url = original_url
    solscan_client.circuit_breaker_state["is_open"] = False
    solscan_client.circuit_breaker_state["failure_count"] = 0
    
    return circuit_open

async def test_url_rotation():
    """Test URL rotation functionality"""
    logger.info("Testing URL rotation functionality")
    
    # Get original URL
    original_url = solscan_client.current_api_url
    logger.info(f"Original URL: {original_url}")
    
    # Force a rotation
    await solscan_client._rotate_api_url()
    
    # Get new URL
    new_url = solscan_client.current_api_url
    logger.info(f"New URL: {new_url}")
    
    # Check if URL changed
    url_changed = original_url != new_url
    logger.info(f"URL changed: {url_changed}")
    
    return url_changed

async def test_cache():
    """Test caching functionality"""
    logger.info("Testing cache functionality")
    
    # Clear cache
    solscan_client.cache = {}
    
    token = "So11111111111111111111111111111111111111112"
    
    # First request should hit the API
    start_time = time.time()
    result1 = await solscan_client.get_token_info(token)
    first_request_time = time.time() - start_time
    logger.info(f"First request time: {first_request_time:.4f}s")
    
    # Second request should hit the cache
    start_time = time.time()
    result2 = await solscan_client.get_token_info(token)
    second_request_time = time.time() - start_time
    logger.info(f"Second request time: {second_request_time:.4f}s")
    
    # Compare request times
    cache_speedup = (first_request_time / second_request_time) if second_request_time > 0 else float('inf')
    logger.info(f"Cache speedup: {cache_speedup:.2f}x")
    
    # Check if cached
    is_cached = second_request_time < first_request_time
    logger.info(f"Using cache: {is_cached}")
    
    return is_cached, cache_speedup

async def run_all_tests():
    """Run all tests and calculate overall success rate"""
    logger.info("=== Starting SolScan Client Tests ===")
    
    token_info_rate = await test_token_info()
    token_holders_success = await test_token_holders()
    account_tokens_success = await test_account_tokens()
    circuit_breaker_success = await test_circuit_breaker()
    url_rotation_success = await test_url_rotation()
    cache_success, cache_speedup = await test_cache()
    
    # Calculate overall score
    total_score = 0
    total_tests = 5  # Number of tests
    
    total_score += token_info_rate / 100
    total_score += 1 if token_holders_success else 0
    total_score += 1 if account_tokens_success else 0
    total_score += 1 if circuit_breaker_success else 0
    total_score += 1 if url_rotation_success else 0
    total_score += 1 if cache_success else 0
    
    success_rate = (total_score / total_tests) * 100
    
    logger.info("=== Test Results ===")
    logger.info(f"Token Info Success Rate: {token_info_rate:.2f}%")
    logger.info(f"Token Holders Test: {'✅ Passed' if token_holders_success else '❌ Failed'}")
    logger.info(f"Account Tokens Test: {'✅ Passed' if account_tokens_success else '❌ Failed'}")
    logger.info(f"Circuit Breaker Test: {'✅ Passed' if circuit_breaker_success else '❌ Failed'}")
    logger.info(f"URL Rotation Test: {'✅ Passed' if url_rotation_success else '❌ Failed'}")
    logger.info(f"Cache Test: {'✅ Passed' if cache_success else '❌ Failed'}")
    logger.info(f"Overall Success Rate: {success_rate:.2f}%")
    
    if success_rate >= 80:
        logger.info("✅ SolScan client is working well!")
    elif success_rate >= 60:
        logger.info("⚠️ SolScan client is partially working")
    else:
        logger.info("❌ SolScan client has significant issues")
    
    # Clean up
    await solscan_client.close()

async def main():
    """Main entry point"""
    await run_all_tests()

if __name__ == "__main__":
    asyncio.run(main())