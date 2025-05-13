#!/usr/bin/env python3
"""
Test the complete self-healing API system

This script tests the complete self-healing API system, including 
the API manager, universal API integration, health monitoring, and
automatic fallback mechanisms.
"""

import asyncio
import logging
import json
from typing import Dict, List, Any, Optional

from api_self_healing_manager import api_manager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("self_healing_test")

# Test tokens
TEST_TOKENS = [
    # BONK - a popular Solana memecoin
    "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
    # WIF - a newer Solana memecoin
    "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm",
]

async def test_token_info():
    """Test getting token info"""
    logger.info("Testing token info...")
    
    for token_address in TEST_TOKENS:
        logger.info(f"Getting info for token {token_address}")
        token_info = await api_manager.get_token_info(token_address)
        
        if token_info:
            logger.info(f"✅ Successfully got token info: {json.dumps(token_info, indent=2)[:200]}...")
        else:
            logger.error(f"❌ Failed to get token info for {token_address}")

async def test_token_price():
    """Test getting token price"""
    logger.info("Testing token price...")
    
    for token_address in TEST_TOKENS:
        logger.info(f"Getting price for token {token_address}")
        price = await api_manager.get_token_price(token_address)
        
        if price is not None:
            logger.info(f"✅ Successfully got token price: {price}")
        else:
            logger.error(f"❌ Failed to get token price for {token_address}")

async def test_token_holders():
    """Test getting token holders"""
    logger.info("Testing token holders...")
    
    for token_address in TEST_TOKENS:
        logger.info(f"Getting holders for token {token_address}")
        holders = await api_manager.get_token_holders(token_address, limit=5)
        
        if holders:
            logger.info(f"✅ Successfully got {len(holders)} token holders")
            for holder in holders[:3]:  # Show first 3 holders
                logger.info(f"  - {holder}")
        else:
            logger.error(f"❌ Failed to get token holders for {token_address}")

async def test_new_tokens():
    """Test finding new tokens"""
    logger.info("Testing find new tokens...")
    
    max_age_hours = 48
    logger.info(f"Finding tokens created in the last {max_age_hours} hours")
    tokens = await api_manager.find_new_tokens(max_age_hours=max_age_hours)
    
    if tokens:
        logger.info(f"✅ Successfully found {len(tokens)} new tokens")
        for token in tokens[:3]:  # Show first 3 tokens
            logger.info(f"  - {token}")
    else:
        logger.error("❌ Failed to find new tokens")

async def test_status():
    """Test getting API manager status"""
    logger.info("Testing API manager status...")
    
    status = api_manager.get_status()
    logger.info(f"API Manager Status: {json.dumps(status, indent=2)}")

async def run_tests():
    """Run all tests"""
    logger.info("Starting API Self-Healing System tests")
    
    # Start the API manager
    logger.info("Starting API Manager...")
    await api_manager.start()
    
    try:
        # Wait for manager to be ready
        logger.info("Waiting for API Manager to be ready...")
        
        retries = 10
        while not api_manager.ready and retries > 0:
            await asyncio.sleep(2)
            retries -= 1
            
        if not api_manager.ready:
            logger.error("API Manager failed to become ready")
            return
            
        logger.info("API Manager is ready, running tests...")
        
        # Test getting API manager status
        await test_status()
        
        # Test getting token info
        await test_token_info()
        
        # Test getting token price
        await test_token_price()
        
        # Test getting token holders
        await test_token_holders()
        
        # Test finding new tokens
        await test_new_tokens()
        
        # Test API manager status again to see changes
        await test_status()
        
        logger.info("All tests completed")
        
    finally:
        # Stop the API manager
        logger.info("Stopping API Manager...")
        await api_manager.stop()
        
        logger.info("API Self-Healing System tests completed")

if __name__ == "__main__":
    try:
        asyncio.run(run_tests())
    except KeyboardInterrupt:
        logger.info("Tests interrupted by user")