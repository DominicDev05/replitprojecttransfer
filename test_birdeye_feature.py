#!/usr/bin/env python3
"""
Test Individual BirdEye Features

This script tests individual features of the BirdEye client to avoid timeout issues.
"""

import os
import sys
import asyncio
import logging
import json
from typing import Dict, List, Optional
import argparse

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Test tokens
TEST_TOKENS = [
    # BRRR token
    "7dGEYMPsAVxJY3qQJaCHwLPkCCx9SSE52H4k1wF617uE",
    # BONK
    "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
    # SAMO
    "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"
]

async def test_price_lookup():
    """Test token price lookup"""
    logger.info("Testing token price lookup...")
    
    from enhanced_birdeye_fixed import EnhancedBirdEyeClient
    
    client = EnhancedBirdEyeClient()
    results = []
    
    for i, token in enumerate(TEST_TOKENS):
        logger.info(f"Looking up price for token {i+1}/{len(TEST_TOKENS)}: {token}")
        
        try:
            price = await client.get_token_price(token)
            
            if price is not None:
                logger.info(f"✅ Token price: ${price}")
                results.append((token, True, price))
            else:
                logger.error(f"❌ Failed to get price: Price is None")
                results.append((token, False, None))
        except Exception as e:
            logger.error(f"❌ Error getting price: {e}")
            results.append((token, False, None))
    
    # Report results
    logger.info("\nResults summary:")
    success_count = sum(1 for _, success, _ in results if success)
    logger.info(f"Successfully retrieved {success_count}/{len(TEST_TOKENS)} token prices")
    
    for token, success, price in results:
        status = "✅" if success else "❌"
        price_str = f"${price}" if price else "Failed"
        logger.info(f"{status} {token}: {price_str}")
    
    return success_count == len(TEST_TOKENS)

async def test_token_details():
    """Test token details lookup"""
    logger.info("\nTesting token details lookup...")
    
    from enhanced_birdeye_fixed import EnhancedBirdEyeClient
    
    client = EnhancedBirdEyeClient()
    results = []
    
    for i, token in enumerate(TEST_TOKENS):
        logger.info(f"Looking up details for token {i+1}/{len(TEST_TOKENS)}: {token}")
        
        try:
            details = await client.get_token_details(token)
            
            if details is not None:
                logger.info(f"✅ Token details: {details.get('name')} ({details.get('symbol')})")
                results.append((token, True, details))
            else:
                logger.error(f"❌ Failed to get details: Details are None")
                results.append((token, False, None))
        except Exception as e:
            logger.error(f"❌ Error getting details: {e}")
            results.append((token, False, None))
    
    # Report results
    logger.info("\nResults summary:")
    success_count = sum(1 for _, success, _ in results if success)
    logger.info(f"Successfully retrieved {success_count}/{len(TEST_TOKENS)} token details")
    
    for token, success, details in results:
        status = "✅" if success else "❌"
        details_str = f"{details.get('name')} ({details.get('symbol')})" if details else "Failed"
        logger.info(f"{status} {token}: {details_str}")
    
    return success_count == len(TEST_TOKENS)

async def test_token_discovery():
    """Test token discovery"""
    logger.info("\nTesting token discovery...")
    
    from enhanced_birdeye_fixed import EnhancedBirdEyeClient
    
    client = EnhancedBirdEyeClient()
    
    try:
        logger.info("Discovering tokens...")
        tokens = await client.discover_tokens(limit=5, max_age_hours=48)
        
        if tokens and len(tokens) > 0:
            logger.info(f"✅ Discovered {len(tokens)} tokens")
            
            # Show discovered tokens
            for i, token in enumerate(tokens):
                logger.info(f"Token {i+1}: {token.get('name')} ({token.get('symbol')}) - ${token.get('price')}")
            
            return True
        else:
            logger.error("❌ No tokens discovered")
            return False
    except Exception as e:
        logger.error(f"❌ Error discovering tokens: {e}")
        return False

async def test_token_safety():
    """Test token safety check"""
    logger.info("\nTesting token safety check...")
    
    from enhanced_birdeye_fixed import EnhancedBirdEyeClient
    
    client = EnhancedBirdEyeClient()
    results = []
    
    for i, token in enumerate(TEST_TOKENS):
        logger.info(f"Checking safety for token {i+1}/{len(TEST_TOKENS)}: {token}")
        
        try:
            safety = await client.check_token_safety(token)
            
            if safety is not None:
                safe_str = "SAFE" if safety.get("is_safe") else "UNSAFE"
                risk_level = safety.get("risk_level", 5)
                logger.info(f"✅ Token safety: {safe_str} (Risk level: {risk_level})")
                results.append((token, True, safety))
            else:
                logger.error(f"❌ Failed to check safety: Safety is None")
                results.append((token, False, None))
        except Exception as e:
            logger.error(f"❌ Error checking safety: {e}")
            results.append((token, False, None))
    
    # Report results
    logger.info("\nResults summary:")
    success_count = sum(1 for _, success, _ in results if success)
    logger.info(f"Successfully checked safety for {success_count}/{len(TEST_TOKENS)} tokens")
    
    for token, success, safety in results:
        if success:
            safe_str = "SAFE" if safety.get("is_safe") else "UNSAFE"
            risk_level = safety.get("risk_level", 5)
            status = "✅"
            safety_str = f"{safe_str} (Risk level: {risk_level})"
        else:
            status = "❌"
            safety_str = "Failed"
        
        logger.info(f"{status} {token}: {safety_str}")
    
    return success_count == len(TEST_TOKENS)

async def main():
    """Main function"""
    parser = argparse.ArgumentParser(description="Test BirdEye API features")
    parser.add_argument("--feature", choices=["price", "details", "discovery", "safety", "all"], 
                      default="all", help="Feature to test")
    
    args = parser.parse_args()
    
    logger.info(f"Testing BirdEye API feature: {args.feature}")
    
    if args.feature == "price" or args.feature == "all":
        await test_price_lookup()
        
    if args.feature == "details" or args.feature == "all":
        await test_token_details()
        
    if args.feature == "discovery" or args.feature == "all":
        await test_token_discovery()
        
    if args.feature == "safety" or args.feature == "all":
        await test_token_safety()
    
    logger.info("Testing complete!")
    return True

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)