#!/usr/bin/env python3
"""
TweetScout API Test Script

This script tests different configurations for the TweetScout API to identify the correct endpoints.
"""

import os
import time
import logging
import requests
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger(__name__)

# TweetScout API key
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY")
if not TWEETSCOUT_API_KEY:
    logger.error("TWEETSCOUT_API_KEY not found in environment")
    exit(1)

# Potential base URLs to test
BASE_URLS = [
    "https://api.tweetscout.io",
    "https://tweetscout.io/api",
    "https://api.tweetscout.com",
    "https://tweetscout.com/api"
]

# Potential endpoint paths
ENDPOINT_PATHS = [
    "/mentions",
    "/v1/mentions",
    "/api/mentions",
    "/twitter/mentions"
]

# Test parameters
token_name = "Solana"  # A well-known token name that should have mentions
days_back = 7
end_date = datetime.utcnow()
start_date = end_date - timedelta(days=days_back)
start_iso = start_date.isoformat() + "Z"
end_iso = end_date.isoformat() + "Z"

# Different header configurations to try
HEADER_CONFIGS = [
    {"X-API-KEY": TWEETSCOUT_API_KEY},
    {"Authorization": f"Bearer {TWEETSCOUT_API_KEY}"},
    {"api-key": TWEETSCOUT_API_KEY},
    {"apikey": TWEETSCOUT_API_KEY},
    {"x-api-key": TWEETSCOUT_API_KEY}
]

# Different parameter configurations
PARAM_CONFIGS = [
    {"search_term": token_name, "start_date": start_iso, "end_date": end_iso, "limit": 100},
    {"query": token_name, "start": start_iso, "end": end_iso, "limit": 100},
    {"keyword": token_name, "from": start_iso, "to": end_iso, "limit": 100},
    {"term": token_name, "start_time": start_iso, "end_time": end_iso, "limit": 100}
]

def test_endpoint(base_url, endpoint_path, headers, params):
    """Test a specific TweetScout API endpoint configuration"""
    full_url = f"{base_url}{endpoint_path}"
    
    try:
        logger.info(f"Testing endpoint: {full_url}")
        logger.info(f"Headers: {headers}")
        logger.info(f"Parameters: {params}")
        
        response = requests.get(
            full_url,
            headers=headers,
            params=params,
            timeout=10
        )
        
        logger.info(f"Response status: {response.status_code}")
        
        if response.status_code == 200:
            logger.info("SUCCESS! Found working configuration:")
            logger.info(f"URL: {full_url}")
            logger.info(f"Headers: {headers}")
            logger.info(f"Parameters: {params}")
            try:
                data = response.json()
                mention_count = 0
                if "mentions" in data:
                    mention_count = len(data["mentions"])
                logger.info(f"Found {mention_count} mentions")
                return True
            except:
                logger.info(f"Response not JSON: {response.text[:100]}")
        elif response.status_code == 429:
            logger.warning("Rate limited, waiting 60 seconds")
            time.sleep(60)
        else:
            if response.text:
                logger.info(f"Response body: {response.text[:100]}")
    except Exception as e:
        logger.error(f"Error testing endpoint: {e}")
    
    return False

def main():
    """Main function to test all endpoint configurations"""
    logger.info("Starting TweetScout API endpoint tests")
    logger.info(f"Testing with token: {token_name}")
    
    for base_url in BASE_URLS:
        for endpoint_path in ENDPOINT_PATHS:
            for headers in HEADER_CONFIGS:
                for params in PARAM_CONFIGS:
                    if test_endpoint(base_url, endpoint_path, headers, params):
                        logger.info("Found working configuration! Test complete.")
                        return
                    time.sleep(1)  # Small delay to avoid rate limiting
    
    logger.warning("No working configuration found for TweetScout API")

if __name__ == "__main__":
    main()