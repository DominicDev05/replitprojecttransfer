#!/usr/bin/env python3
"""
TweetScout API Test Script

This script tests the TweetScout API connection and fallback mechanism.
"""

import os
import sys
import json
import time
import logging
import asyncio
import requests
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("tweetscout_test")

# TweetScout API key from environment variable
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY")
if not TWEETSCOUT_API_KEY:
    logger.error("TWEETSCOUT_API_KEY environment variable not set")
    sys.exit(1)

logger.info(f"Using TweetScout API key: {TWEETSCOUT_API_KEY[:6]}...")

# TweetScout API endpoints
BASE_URL = "https://api.tweetscout.io"
MENTIONS_ENDPOINT = f"{BASE_URL}/v1/mentions"

async def test_tweetscout_api():
    """Test the TweetScout API connection"""
    token_name = "Woolly"  # Example token name
    days_back = 7
    
    # Calculate start and end dates
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=days_back)
    start_iso = start_date.isoformat() + "Z"
    end_iso = end_date.isoformat() + "Z"
    
    # Set up parameters
    params = {
        "search_term": token_name,
        "start_date": start_iso,
        "end_date": end_iso,
        "limit": 100
    }
    
    headers = {
        "X-API-KEY": TWEETSCOUT_API_KEY,
        "Accept": "application/json",
        "User-Agent": "SolanaDiscoveryPlatform/1.0"
    }
    
    logger.info(f"Testing TweetScout API for token: {token_name}")
    logger.info(f"Request parameters: {params}")
    
    try:
        # Make request with exponential backoff
        for attempt in range(3):  # Try 3 times
            try:
                start_time = time.time()
                response = requests.get(
                    MENTIONS_ENDPOINT,
                    params=params,
                    headers=headers,
                    timeout=10  # 10 second timeout
                )
                elapsed = time.time() - start_time
                
                logger.info(f"API response status: {response.status_code}, time: {elapsed:.2f}s")
                
                if response.status_code == 200:
                    data = response.json()
                    mention_count = len(data.get("mentions", []))
                    logger.info(f"Success! Found {mention_count} mentions for {token_name}")
                    return True
                elif response.status_code == 429:  # Rate limit
                    logger.warning("Rate limit hit, waiting before retry")
                    wait_time = int(response.headers.get("Retry-After", 60))
                    logger.info(f"Waiting {wait_time} seconds before retrying")
                    await asyncio.sleep(wait_time)
                elif response.status_code >= 500:  # Server error
                    logger.error(f"Server error: {response.status_code}, retrying in {2**attempt} seconds")
                    await asyncio.sleep(2**attempt)  # Exponential backoff
                else:
                    logger.error(f"API error: {response.status_code}, {response.text}")
                    return False
            except requests.RequestException as e:
                logger.error(f"Request failed: {e}")
                await asyncio.sleep(2**attempt)  # Exponential backoff
        
        # If we get here, all attempts failed
        logger.error("All API attempts failed, would fall back to simulation")
        return False
    
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        return False

async def main():
    """Main test function"""
    result = await test_tweetscout_api()
    if result:
        logger.info("✅ TweetScout API is working!")
    else:
        logger.warning("❌ TweetScout API is NOT working, would fall back to simulation")

if __name__ == "__main__":
    asyncio.run(main())