#!/usr/bin/env python3
"""
Test Enhanced API Clients

This script tests the enhanced API clients for BirdEye and TweetScout
to verify that they provide better reliability and fallback mechanisms.
"""

import asyncio
import logging
import sys
import time
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("api_test")

# Import our enhanced clients
from enhanced_birdeye import EnhancedBirdEyeClient
from enhanced_tweetscout import EnhancedTweetScoutClient

async def test_birdeye_discovery():
    """Test token discovery with enhanced BirdEye client"""
    logger.info("\n==== Testing Enhanced BirdEye Discovery ====")
    
    # Create client instance
    async with EnhancedBirdEyeClient() as client:
        # Try to discover tokens
        start_time = time.time()
        tokens = await client.discover_tokens(limit=10, max_age_hours=48)
        elapsed = time.time() - start_time
        
        # Log results
        if tokens:
            logger.info(f"✅ Successfully discovered {len(tokens)} tokens in {elapsed:.2f} seconds")
            for i, token in enumerate(tokens[:3]):  # Show first 3 tokens
                logger.info(f"Token {i+1}: {token.get('name')} ({token.get('symbol')}) - Address: {token.get('address')[:8]}...")
        else:
            logger.error("❌ Failed to discover any tokens")
            
        # Try to get token details
        if tokens and len(tokens) > 0:
            logger.info("\nTesting token details:")
            token_address = tokens[0]["address"]
            
            start_time = time.time()
            details = await client.get_token_details(token_address)
            elapsed = time.time() - start_time
            
            if details:
                logger.info(f"✅ Successfully retrieved token details in {elapsed:.2f} seconds")
                logger.info(f"Name: {details.get('name')}")
                logger.info(f"Symbol: {details.get('symbol')}")
                logger.info(f"Price: ${details.get('price')}")
                logger.info(f"Market Cap: ${details.get('market_cap')}")
            else:
                logger.error(f"❌ Failed to get token details for {token_address}")
                
        # Try token safety check
        if tokens and len(tokens) > 0:
            logger.info("\nTesting token safety check:")
            token_address = tokens[0]["address"]
            
            start_time = time.time()
            safety = await client.check_token_safety(token_address)
            elapsed = time.time() - start_time
            
            if safety:
                logger.info(f"✅ Successfully performed safety check in {elapsed:.2f} seconds")
                logger.info(f"Passed: {safety.get('passed')}")
                logger.info(f"Risk Level: {safety.get('risk_level')}/5")
                logger.info(f"Risk Score: {safety.get('risk_score')}/100")
            else:
                logger.error(f"❌ Failed to perform safety check for {token_address}")

async def test_tweetscout_social():
    """Test social signal detection with enhanced TweetScout client"""
    logger.info("\n==== Testing Enhanced TweetScout Social Analysis ====")
    
    # Create client instance
    async with EnhancedTweetScoutClient() as client:
        # Try to search for social mentions
        search_term = "Solana"
        
        start_time = time.time()
        mentions = await client.search_social_mentions(search_term)
        elapsed = time.time() - start_time
        
        # Log results
        if mentions and not mentions.get("error"):
            logger.info(f"✅ Successfully searched for '{search_term}' mentions in {elapsed:.2f} seconds")
            logger.info(f"Total mentions: {mentions.get('total_mentions', 0)}")
            logger.info(f"Highest engagement: {mentions.get('highest_engagement', 0)}")
            
            viral_posts = mentions.get("viral_posts", [])
            if viral_posts:
                logger.info(f"Found {len(viral_posts)} viral posts")
                for i, post in enumerate(viral_posts[:2]):  # Show first 2 viral posts
                    logger.info(f"Viral Post {i+1}: {post.get('text', '')[:50]}... ({post.get('engagement')} engagement)")
        else:
            logger.warning(f"⚠️ Search returned with issues: {mentions.get('error')}")
            
        # Try trending analysis
        trend_term = "Bonk"
        
        start_time = time.time()
        trending = await client.get_trending_analysis(trend_term)
        elapsed = time.time() - start_time
        
        if trending and not trending.get("error"):
            logger.info(f"\n✅ Successfully got trending analysis for '{trend_term}' in {elapsed:.2f} seconds")
            logger.info(f"Is trending: {trending.get('is_trending')}")
            logger.info(f"Trend score: {trending.get('trend_score')}")
            logger.info(f"24h change: {trending.get('trend_change_24h')}")
        else:
            logger.warning(f"⚠️ Trending analysis returned with issues: {trending.get('error')}")

async def main():
    """Run all API tests"""
    logger.info("Starting enhanced API clients test\n")
    
    try:
        # Test BirdEye API
        await test_birdeye_discovery()
        
        # Test TweetScout API
        await test_tweetscout_social()
        
        logger.info("\n==== Test Summary ====")
        logger.info("Enhanced API clients test completed")
        logger.info("These clients provide better reliability through:")
        logger.info("- Multiple alternative endpoints")
        logger.info("- Automatic fallback mechanisms")
        logger.info("- Intelligent retry logic")
        logger.info("- Comprehensive error handling")
        
    except Exception as e:
        logger.error(f"Error in tests: {e}")
        
if __name__ == "__main__":
    asyncio.run(main())