#!/usr/bin/env python3
"""
TweetScout API Fix

This script aims to fix the TweetScout API integration that's currently returning 404/403 errors.
"""

import os
import sys
import asyncio
import logging
import json
import time
import requests
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class TweetScoutClient:
    """
    TweetScout API client with improved error handling and alternative endpoints
    """
    
    def __init__(self):
        """Initialize the TweetScout client"""
        # Get API key from environment
        self.api_key = os.environ.get("TWEETSCOUT_API_KEY")
        if not self.api_key:
            logger.warning("TWEETSCOUT_API_KEY not found in environment variables")
        
        # Base URLs - try multiple potential endpoints
        self.base_urls = [
            "https://api.tweetscout.io",
            "https://api.tweetscout.io/v1",
            "https://api.tweetscout.io/v2",
            "https://tweetscout.io/api"
        ]
        
        # Default headers
        self.headers = {
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/100.0.4896.127 Safari/537.36",
            "Content-Type": "application/json"
        }
        
        # Add API key to headers if available
        if self.api_key:
            self.headers["x-api-key"] = self.api_key
            self.headers["Authorization"] = f"Bearer {self.api_key}"
    
    async def get_token_metrics(self, token_symbol: str) -> Optional[Dict]:
        """
        Get token metrics from TweetScout
        
        Parameters:
        - token_symbol: Token symbol (e.g., "SOL")
        
        Returns:
        - Token metrics or None if not found
        """
        logger.info(f"Getting metrics for {token_symbol} from TweetScout...")
        
        # Try multiple endpoint combinations
        endpoints = [
            f"/token/{token_symbol}",
            f"/tokens/{token_symbol}",
            f"/metrics/token/{token_symbol}",
            f"/search?q={token_symbol}"
        ]
        
        # Try all base URL and endpoint combinations
        for base_url in self.base_urls:
            for endpoint in endpoints:
                url = base_url + endpoint
                
                try:
                    logger.info(f"Trying endpoint: {url}")
                    
                    # Try standard GET request with API key
                    response = requests.get(
                        url,
                        headers=self.headers,
                        timeout=10
                    )
                    
                    logger.info(f"Response Status: {response.status_code}")
                    
                    if response.status_code == 200:
                        result = response.json()
                        logger.info(f"✅ Successfully got metrics from TweetScout: {url}")
                        return result
                    
                    # Log more details for debugging
                    if response.status_code == 404:
                        logger.warning(f"Endpoint not found: {url}")
                    elif response.status_code == 403:
                        logger.warning(f"Authorization failed: {url}")
                    elif response.status_code == 401:
                        logger.warning(f"Unauthorized: {url}")
                    else:
                        try:
                            error_data = response.json()
                            logger.warning(f"Error response from {url}: {error_data}")
                        except:
                            logger.warning(f"Non-JSON error response from {url}: {response.text[:200]}")
                
                except Exception as e:
                    logger.warning(f"Error with request to {url}: {e}")
        
        # Try with alternative API key format
        logger.info("Trying with alternative API key format...")
        
        alt_headers = self.headers.copy()
        if self.api_key:
            alt_headers["apiKey"] = self.api_key
            alt_headers["api-key"] = self.api_key
        
        for base_url in self.base_urls:
            for endpoint in endpoints:
                url = base_url + endpoint
                
                try:
                    logger.info(f"Trying endpoint with alternative headers: {url}")
                    
                    response = requests.get(
                        url,
                        headers=alt_headers,
                        timeout=10
                    )
                    
                    logger.info(f"Response Status: {response.status_code}")
                    
                    if response.status_code == 200:
                        result = response.json()
                        logger.info(f"✅ Successfully got metrics from TweetScout with alternative headers: {url}")
                        return result
                
                except Exception as e:
                    logger.warning(f"Error with request to {url} using alternative headers: {e}")
        
        # Try with query parameter for API key
        for base_url in self.base_urls:
            for endpoint in endpoints:
                url = base_url + endpoint
                
                try:
                    logger.info(f"Trying endpoint with API key as query parameter: {url}")
                    
                    params = {"apiKey": self.api_key} if self.api_key else {}
                    
                    response = requests.get(
                        url,
                        headers=self.headers,
                        params=params,
                        timeout=10
                    )
                    
                    logger.info(f"Response Status: {response.status_code}")
                    
                    if response.status_code == 200:
                        result = response.json()
                        logger.info(f"✅ Successfully got metrics from TweetScout with API key as query parameter: {url}")
                        return result
                
                except Exception as e:
                    logger.warning(f"Error with request to {url} using API key as query parameter: {e}")
        
        logger.warning(f"❌ Failed to get metrics for {token_symbol} from TweetScout after trying all endpoints")
        
        # Attempt to contact root domain to check if the service is up at all
        try:
            root_url = "https://tweetscout.io"
            logger.info(f"Checking if service is available at all: {root_url}")
            root_response = requests.get(root_url, timeout=10)
            logger.info(f"Root service response status: {root_response.status_code}")
            
            if root_response.status_code == 200:
                logger.info("✅ Root service is available, but API endpoints are not accessible")
            else:
                logger.warning("❌ Root service is also unavailable")
        
        except Exception as e:
            logger.warning(f"Error checking root service: {e}")
        
        return None

async def test_tweetscout_api():
    """Test the improved TweetScout API client"""
    client = TweetScoutClient()
    
    # Test with well-known tokens
    tokens = ["SOL", "BONK", "WIF", "DOGS"]
    
    success = False
    
    for token in tokens:
        logger.info(f"\nTesting metrics for {token}...")
        metrics = await client.get_token_metrics(token)
        
        if metrics:
            logger.info(f"✅ Successfully got metrics for {token}:")
            logger.info(f"  - Data: {json.dumps(metrics, indent=2)[:200]}...")
            success = True
            break
        else:
            logger.warning(f"❌ Failed to get metrics for {token}")
    
    return success

async def main():
    """Main function"""
    logger.info("Testing TweetScout API with improved client...")
    success = await test_tweetscout_api()
    logger.info(f"TweetScout API test {'succeeded' if success else 'failed'}")
    return success

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)