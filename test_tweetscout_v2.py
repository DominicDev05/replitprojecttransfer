"""
Test script for TweetScout API v2

This script tests various endpoints and parameters for the TweetScout API v2
to identify the correct integration approach.
"""

import os
import json
import aiohttp
import asyncio
import logging
from typing import Dict, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("tweetscout_test")

# Get API key from environment
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY", "")
BASE_URL = "https://api.tweetscout.io/v2"

# Test tokens
TEST_TOKENS = [
    "bonk",    # Popular Solana token
    "sol",     # Solana
    "jup",     # Jupiter
    "wif",     # Dogwifhat
    "woolly",  # Newer token
]

async def test_endpoint(endpoint: str, params: Dict[str, Any], headers: Dict[str, str]) -> Optional[Dict[str, Any]]:
    """
    Test a specific TweetScout API endpoint with parameters
    
    Args:
        endpoint: API endpoint path
        params: Query parameters
        headers: Request headers
        
    Returns:
        Response data or None on failure
    """
    url = f"{BASE_URL}/{endpoint}"
    
    try:
        timeout = aiohttp.ClientTimeout(total=15)
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, headers=headers, timeout=timeout) as response:
                status = response.status
                logger.info(f"Endpoint: {url}, Status: {status}")
                
                if status == 200:
                    data = await response.json()
                    logger.info(f"Success! Data structure: {list(data.keys()) if isinstance(data, dict) else 'not a dict'}")
                    return data
                else:
                    text = await response.text()
                    logger.warning(f"Failed with status {status}: {text[:200]}...")
                    return None
    except Exception as e:
        logger.error(f"Error testing endpoint {endpoint}: {str(e)}")
        return None

async def test_search_endpoint(token: str) -> None:
    """
    Test the search endpoint
    
    Args:
        token: Token to search for
    """
    logger.info(f"\n----- Testing search for token: {token} -----")
    
    # Headers
    headers = {
        "ApiKey": TWEETSCOUT_API_KEY,
        "Accept": "application/json"
    }
    
    # Test search endpoint
    params = {
        "q": token,
        "count": 10
    }
    
    data = await test_endpoint("search", params, headers)
    if data:
        tweet_count = len(data.get("tweets", []))
        logger.info(f"Found {tweet_count} tweets for {token}")
        
        # Show sample of first tweet if available
        if tweet_count > 0:
            first_tweet = data.get("tweets", [])[0]
            logger.info(f"Sample tweet: {json.dumps(first_tweet, indent=2)[:500]}...")

async def test_list_tweets_endpoint(token: str) -> None:
    """
    Test the list-tweets endpoint with token as list_id
    
    Args:
        token: Token to use as list_id
    """
    logger.info(f"\n----- Testing list-tweets for token: {token} -----")
    
    # Headers
    headers = {
        "ApiKey": TWEETSCOUT_API_KEY,
        "Accept": "application/json"
    }
    
    # Test list-tweets endpoint
    params = {
        "list_id": token,
        "limit": 10
    }
    
    data = await test_endpoint("list-tweets", params, headers)
    if data:
        tweet_count = len(data.get("tweets", []))
        logger.info(f"Found {tweet_count} tweets for list_id={token}")
        
        # Show sample of first tweet if available
        if tweet_count > 0:
            first_tweet = data.get("tweets", [])[0]
            logger.info(f"Sample tweet: {json.dumps(first_tweet, indent=2)[:500]}...")

async def test_info_endpoint(token: str) -> None:
    """
    Test the info endpoint with token as user_handle
    
    Args:
        token: Token to use as user_handle
    """
    logger.info(f"\n----- Testing info for token: {token} -----")
    
    # Headers
    headers = {
        "ApiKey": TWEETSCOUT_API_KEY,
        "Accept": "application/json"
    }
    
    # Test info endpoint
    data = await test_endpoint(f"info/{token}", {}, headers)
    if data:
        logger.info(f"Got profile info for {token}: {json.dumps(data, indent=2)[:500]}...")

async def main():
    """Main test function"""
    logger.info("Starting TweetScout API v2 tests")
    
    if not TWEETSCOUT_API_KEY:
        logger.error("No TweetScout API key found in environment variables")
        return
    
    for token in TEST_TOKENS:
        # Test different endpoints
        await test_search_endpoint(token)
        await test_list_tweets_endpoint(token)
        await test_info_endpoint(token)
        
        # Add delay to avoid rate limiting
        await asyncio.sleep(1)
    
    logger.info("TweetScout API v2 tests completed")

if __name__ == "__main__":
    asyncio.run(main())