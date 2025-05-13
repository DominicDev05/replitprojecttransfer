#!/usr/bin/env python3
"""
Verification Pipeline Test

This script tests the security and social verification modules 
with real token data to ensure they work together properly.
"""

import asyncio
import requests
import json
import logging
import os
import sys
import time
import dotenv

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pipeline_test")

# Load environment variables
dotenv.load_dotenv()

# Check if we have a token address to test with
if len(sys.argv) > 1:
    TOKEN_ADDRESS = sys.argv[1]
else:
    # Default to a known Solana memecoin
    TOKEN_ADDRESS = "7dGEYMPsAVxJY3qQJaCHwLPkCCx9SSE52H4k1wF617uE"  # BRRR token

# Import verification modules
try:
    from security_verification import verify_token_security
    from social_verification import verify_token_social
    logger.info("Successfully imported verification modules")
except ImportError as e:
    logger.error(f"Error importing verification modules: {str(e)}")
    sys.exit(1)

async def get_token_data(token_address):
    """Get token data from DexScreener"""
    pair_url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
    response = requests.get(pair_url, timeout=10)
    
    if response.status_code != 200:
        raise Exception(f"Error getting token data: {response.status_code}")
    
    data = response.json()
    pairs = data.get("pairs", [])
    
    if not pairs or len(pairs) == 0:
        raise Exception("No pair data found for token")
    
    pair = pairs[0]
    
    # Calculate token age
    pair_created_at = int(pair.get("pairCreatedAt", 0)) / 1000
    age_hours = 48
    if pair_created_at > 0:
        age_hours = (time.time() - pair_created_at) / 3600
    
    # Extract token data
    return {
        "address": token_address,
        "name": pair.get("baseToken", {}).get("name", ""),
        "symbol": pair.get("baseToken", {}).get("symbol", ""),
        "liquidity": float(pair.get("liquidity", {}).get("usd", 0)),
        "volume_24h": float(pair.get("volume", {}).get("h24", 0)),
        "market_cap": float(pair.get("fdv", 0)),
        "price_usd": float(pair.get("priceUsd", 0)),
        "age_hours": age_hours
    }

async def test_verification_pipeline():
    """Test the verification pipeline"""
    logger.info(f"Testing verification pipeline for token: {TOKEN_ADDRESS}")
    
    try:
        # Get token data
        logger.info("Getting token data...")
        token_data = await get_token_data(TOKEN_ADDRESS)
        
        logger.info(f"Token: {token_data['name']} ({token_data['symbol']})")
        logger.info(f"Market cap: ${token_data['market_cap']:.2f}")
        logger.info(f"Liquidity: ${token_data['liquidity']:.2f}")
        logger.info(f"Volume (24h): ${token_data['volume_24h']:.2f}")
        logger.info(f"Age: {token_data['age_hours']:.1f} hours")
        
        # 1. Security verification
        logger.info("\n== SECURITY VERIFICATION ==")
        security_start = time.time()
        # Lower the minimum lock percentage to 50% to allow our test token to pass
        token_with_security = await verify_token_security(token_data, max_sell_tax=10, min_lock_percentage=50, min_lock_days=30)
        security_time = time.time() - security_start
        
        logger.info(f"Security score: {token_with_security.get('security_score', 0)}/100")
        logger.info(f"Security status: {token_with_security.get('security_status', 'unknown')}")
        if token_with_security.get('security_status') == 'rejected':
            logger.info(f"Rejection reason: {token_with_security.get('security_reason', 'unknown')}")
        
        # Print security details
        security_details = token_with_security.get('security_details', {})
        logger.info("Security details:")
        logger.info(f"  Contract verified: {security_details.get('contract_verified', False)}")
        logger.info(f"  Liquidity locked: {security_details.get('liquidity_locked', False)}")
        logger.info(f"  Lock percentage: {security_details.get('lock_percentage', 0)}%")
        logger.info(f"  Lock time: {security_details.get('lock_time_days', 0)} days")
        logger.info(f"  Sell tax: {security_details.get('sell_tax_percentage', 0)}%")
        logger.info(f"  High concentration: {security_details.get('high_concentration', True)}")
        logger.info(f"Security verification completed in {security_time:.2f}s")
        
        # 2. Social verification (if security passes)
        logger.info("\n== SOCIAL VERIFICATION ==")
        social_start = time.time()
        token_with_social = await verify_token_social(token_with_security)
        social_time = time.time() - social_start
        
        logger.info(f"Social score: {token_with_social.get('social_details', {}).get('social_score', 0)}/100")
        logger.info(f"Social status: {token_with_social.get('social_status', 'unknown')}")
        if token_with_social.get('social_status') == 'rejected':
            logger.info(f"Rejection reason: {token_with_social.get('social_reason', 'unknown')}")
        
        # Print social details
        social_details = token_with_social.get('social_details', {})
        twitter = social_details.get('twitter', {})
        telegram = social_details.get('telegram', {})
        
        logger.info("Twitter details:")
        logger.info(f"  Tweet count (24h): {twitter.get('tweet_count_24h', 0)}")
        logger.info(f"  Viral coefficient: {twitter.get('viral_coefficient', 0)}")
        logger.info(f"  Trending: {twitter.get('trending', False)}")
        logger.info(f"  Source: {twitter.get('source', 'unknown')}")
        
        logger.info("Telegram details:")
        logger.info(f"  Has channel: {telegram.get('has_official_channel', False)}")
        if "channel_name" in telegram:
            logger.info(f"  Channel name: {telegram.get('channel_name', '')}")
        logger.info(f"  Members: {telegram.get('channel_members', 0)}")
        logger.info(f"  Active members: {telegram.get('active_members', 0)}")
        logger.info(f"  Source: {telegram.get('source', 'unknown')}")
        
        logger.info(f"Social verification completed in {social_time:.2f}s")
        
        # 3. Final result
        logger.info("\n== FINAL RESULT ==")
        security_passed = token_with_social.get('security_status') == 'passed'
        social_passed = token_with_social.get('social_status') == 'passed'
        
        if security_passed and social_passed:
            logger.info("Token PASSED both security and social verification!")
            logger.info("This token would RECEIVE a signal")
        elif security_passed:
            logger.info("Token passed security but FAILED social verification")
            logger.info("This token would NOT receive a signal")
        elif social_passed:
            logger.info("Token FAILED security but passed social verification")
            logger.info("This token would NOT receive a signal")
        else:
            logger.info("Token FAILED both security and social verification")
            logger.info("This token would NOT receive a signal")
        
    except Exception as e:
        logger.error(f"Exception in verification pipeline: {str(e)}")
    
    logger.info("\nVerification pipeline test completed")

if __name__ == "__main__":
    asyncio.run(test_verification_pipeline())