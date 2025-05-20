#!/usr/bin/env python3
"""
Test script for TweetScout API to debug connection issues
"""

import os
import json
import asyncio
import aiohttp
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("tweetscout_test")

# API key from environment
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY")
API_BASE_URL = "https://api.tweetscout.io/v2"

# Popular crypto Twitter lists to try
CRYPTO_LISTS = [
    "1405205204938407939",  # Popular crypto list
    "1341106312784326657",  # Another crypto list
    "917756082387668992",    # Third crypto list
    "1723405467429322797"    # Crypto trending list
]

async def test_list_tweets(list_id):
    """Test the list-tweets endpoint with different header formats"""
    
    async with aiohttp.ClientSession() as session:
        url = f"{API_BASE_URL}/list-tweets"
        params = {"list_id": list_id}
        
        # Try different header formats
        headers_variations = [
            {"x-api-key": TWEETSCOUT_API_KEY},
            {"X-API-KEY": TWEETSCOUT_API_KEY},
            {"ApiKey": TWEETSCOUT_API_KEY},
            {"api-key": TWEETSCOUT_API_KEY},
            {"Authorization": f"Bearer {TWEETSCOUT_API_KEY}"}
        ]
        
        success = False
        
        for headers in headers_variations:
            header_desc = list(headers.keys())[0]
            try:
                logger.info(f"Testing list-tweets with {header_desc} header format...")
                async with session.get(url, headers=headers, params=params, timeout=20) as response:
                    status = response.status
                    if status == 200:
                        data = await response.json()
                        tweet_count = len(data.get("tweets", []))
                        logger.info(f"Success with {header_desc}! Got {tweet_count} tweets")
                        success = True
                        return {
                            "success": True, 
                            "header_format": header_desc,
                            "tweets_count": tweet_count
                        }
                    else:
                        response_text = await response.text()
                        logger.warning(f"Failed with {header_desc} header. Status: {status}, Response: {response_text[:200]}")
            except Exception as e:
                logger.error(f"Error with {header_desc} header: {e}")
        
        return {"success": False}

async def test_search_tweets(query):
    """Test the search-tweets endpoint"""
    
    async with aiohttp.ClientSession() as session:
        url = f"{API_BASE_URL}/search-tweets"
        params = {"query": query}
        headers = {"x-api-key": TWEETSCOUT_API_KEY}
        
        try:
            logger.info(f"Testing search-tweets with query '{query}'...")
            async with session.get(url, headers=headers, params=params, timeout=20) as response:
                status = response.status
                if status == 200:
                    data = await response.json()
                    tweet_count = len(data.get("tweets", []))
                    logger.info(f"Success! Got {tweet_count} tweets from search")
                    return {
                        "success": True,
                        "tweets_count": tweet_count
                    }
                else:
                    response_text = await response.text()
                    logger.warning(f"Failed search-tweets. Status: {status}, Response: {response_text[:200]}")
                    return {"success": False}
        except Exception as e:
            logger.error(f"Error with search-tweets: {e}")
            return {"success": False}

async def test_user_tweets(username):
    """Test the user-tweets endpoint"""
    
    async with aiohttp.ClientSession() as session:
        url = f"{API_BASE_URL}/user-tweets"
        params = {"username": username}
        headers = {"x-api-key": TWEETSCOUT_API_KEY}
        
        try:
            logger.info(f"Testing user-tweets with username '{username}'...")
            async with session.get(url, headers=headers, params=params, timeout=20) as response:
                status = response.status
                if status == 200:
                    data = await response.json()
                    tweet_count = len(data.get("tweets", []))
                    logger.info(f"Success! Got {tweet_count} tweets from user")
                    return {
                        "success": True,
                        "tweets_count": tweet_count
                    }
                else:
                    response_text = await response.text()
                    logger.warning(f"Failed user-tweets. Status: {status}, Response: {response_text[:200]}")
                    return {"success": False}
        except Exception as e:
            logger.error(f"Error with user-tweets: {e}")
            return {"success": False}

async def test_followers_stats(query):
    """Test the followers-stats endpoint"""
    
    async with aiohttp.ClientSession() as session:
        url = f"{API_BASE_URL}/followers-stats"
        params = {"query": query}
        headers = {"x-api-key": TWEETSCOUT_API_KEY}
        
        try:
            logger.info(f"Testing followers-stats with query '{query}'...")
            async with session.get(url, headers=headers, params=params, timeout=20) as response:
                status = response.status
                if status == 200:
                    data = await response.json()
                    logger.info(f"Success! Got followers stats")
                    return {"success": True}
                else:
                    response_text = await response.text()
                    logger.warning(f"Failed followers-stats. Status: {status}, Response: {response_text[:200]}")
                    return {"success": False}
        except Exception as e:
            logger.error(f"Error with followers-stats: {e}")
            return {"success": False}

async def main():
    """Run tests to debug TweetScout API issues"""
    
    # Check if API key is set
    if not TWEETSCOUT_API_KEY:
        logger.error("TWEETSCOUT_API_KEY environment variable is not set")
        return
    
    # Masked key for logging
    masked_key = TWEETSCOUT_API_KEY[:5] + "..." + TWEETSCOUT_API_KEY[-5:] if len(TWEETSCOUT_API_KEY) > 10 else "[NOT AVAILABLE]"
    logger.info(f"Testing TweetScout API with key {masked_key}")
    
    # Test list-tweets with each list
    list_results = {}
    for list_id in CRYPTO_LISTS:
        result = await test_list_tweets(list_id)
        list_results[list_id] = result
    
    # Test search-tweets
    search_results = await test_search_tweets("solana memecoin")
    
    # Test user-tweets
    user_results = await test_user_tweets("solana")
    
    # Test followers-stats
    followers_results = await test_followers_stats("solana")
    
    # Summarize results
    logger.info("===== TEST RESULTS SUMMARY =====")
    logger.info(f"list-tweets: {json.dumps(list_results, indent=2)}")
    logger.info(f"search-tweets: {json.dumps(search_results, indent=2)}")
    logger.info(f"user-tweets: {json.dumps(user_results, indent=2)}")
    logger.info(f"followers-stats: {json.dumps(followers_results, indent=2)}")
    
    # Recommendations
    logger.info("===== RECOMMENDATIONS =====")
    working_endpoints = []
    
    # Check which endpoints are working
    for list_id, result in list_results.items():
        if result.get("success"):
            working_endpoints.append(f"list-tweets (list_id: {list_id})")
    
    if search_results.get("success"):
        working_endpoints.append("search-tweets")
    
    if user_results.get("success"):
        working_endpoints.append("user-tweets")
    
    if followers_results.get("success"):
        working_endpoints.append("followers-stats")
    
    if working_endpoints:
        logger.info(f"Working endpoints: {', '.join(working_endpoints)}")
        logger.info("Recommendation: Use these working endpoints for your implementation")
    else:
        logger.info("No endpoints are working. Possible issues:")
        logger.info("1. TweetScout API might be down")
        logger.info("2. API key might be invalid or expired")
        logger.info("3. Rate limits might be exceeded")
        logger.info("Recommendation: Implement robust caching and fallbacks")

if __name__ == "__main__":
    asyncio.run(main())