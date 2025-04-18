#!/usr/bin/env python3
"""
Test the social verification module with real token data from DexScreener.
"""

import asyncio
import requests
import json
import logging
import os
import sys
import dotenv

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("social_test")

# Load environment variables
dotenv.load_dotenv()

# Check if we have a token address to test with
if len(sys.argv) > 1:
    TOKEN_ADDRESS = sys.argv[1]
else:
    # Default to a known Solana memecoin
    TOKEN_ADDRESS = "7dGEYMPsAVxJY3qQJaCHwLPkCCx9SSE52H4k1wF617uE"  # BRRR token

# Import social verification module
try:
    from social_verification import check_twitter_activity, check_telegram_presence, calculate_social_score
    logger.info("Successfully imported social verification module")
except ImportError as e:
    logger.error(f"Error importing social verification module: {str(e)}")
    sys.exit(1)

async def test_social_checks():
    """Test social verification functions with a real token"""
    logger.info(f"Testing social verification for token: {TOKEN_ADDRESS}")
    
    # Get token info from DexScreener
    try:
        pair_url = f"https://api.dexscreener.com/latest/dex/tokens/{TOKEN_ADDRESS}"
        response = requests.get(pair_url, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            pairs = data.get("pairs", [])
            
            if pairs and len(pairs) > 0:
                pair = pairs[0]
                
                # Get token name and symbol
                token_name = pair.get("baseToken", {}).get("name", "")
                token_symbol = pair.get("baseToken", {}).get("symbol", "")
                
                logger.info(f"Token info:")
                logger.info(f"  Name: {token_name}")
                logger.info(f"  Symbol: {token_symbol}")
                
                # 1. Test Twitter activity check
                logger.info("\nTesting Twitter activity check...")
                twitter_result = await check_twitter_activity(token_name, token_symbol)
                
                logger.info(f"Twitter activity result:")
                logger.info(f"  Tweet count (24h): {twitter_result.get('tweet_count_24h', 0)}")
                logger.info(f"  Unique users: {twitter_result.get('unique_users', 0)}")
                logger.info(f"  Viral coefficient: {twitter_result.get('viral_coefficient', 0)}")
                logger.info(f"  Trending: {twitter_result.get('trending', False)}")
                logger.info(f"  Sentiment score: {twitter_result.get('sentiment_score', 0)}")
                logger.info(f"  Influential mentions: {twitter_result.get('influential_mentions', 0)}")
                logger.info(f"  Source: {twitter_result.get('source', 'unknown')}")
                
                # 2. Test Telegram presence check
                logger.info("\nTesting Telegram presence check...")
                telegram_result = await check_telegram_presence(token_name, token_symbol)
                
                logger.info(f"Telegram presence result:")
                logger.info(f"  Has official channel: {telegram_result.get('has_official_channel', False)}")
                if "channel_name" in telegram_result:
                    logger.info(f"  Channel name: {telegram_result.get('channel_name', '')}")
                logger.info(f"  Channel members: {telegram_result.get('channel_members', 0)}")
                logger.info(f"  Active members: {telegram_result.get('active_members', 0)}")
                logger.info(f"  Posts (24h): {telegram_result.get('posts_24h', 0)}")
                logger.info(f"  Growth rate: {telegram_result.get('growth_rate', 0)}")
                logger.info(f"  Source: {telegram_result.get('source', 'unknown')}")
                
                # 3. Calculate social score
                logger.info("\nCalculating social score...")
                social_score = await calculate_social_score(twitter_result, telegram_result)
                
                logger.info(f"Social score: {social_score}/100")
                
                # Evaluate the results
                if social_score >= 50:
                    logger.info("Token PASSES social verification (score >= 50)")
                else:
                    logger.info("Token FAILS social verification (score < 50)")
            else:
                logger.error("No pair data found for token")
        else:
            logger.error(f"Error getting token data: {response.status_code}")
    except Exception as e:
        logger.error(f"Exception in test: {str(e)}")
    
    logger.info("\nSocial verification test completed")

if __name__ == "__main__":
    asyncio.run(test_social_checks())