#!/usr/bin/env python3
"""
API Proxy Module

This module provides a proxy layer for API requests to help overcome
Cloudflare protection and other API access restrictions from Replit.
"""

import os
import sys
import asyncio
import logging
import json
import time
import requests
import base64
from typing import Dict, List, Optional, Any, Tuple
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ApiProxy:
    """
    API Proxy to help overcome Cloudflare protection and other API limitations
    """
    
    def __init__(self):
        """Initialize the API proxy"""
        # Load API keys
        self.solscan_api_key = os.environ.get("SOLSCAN_API_KEY")
        self.tweetscout_api_key = os.environ.get("TWEETSCOUT_API_KEY")
        self.birdeye_api_key = os.environ.get("BIRDEYE_API_KEY")
        
        # Enhanced headers that mimic a real browser
        self.browser_headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
            "DNT": "1",
            "Connection": "keep-alive",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Upgrade-Insecure-Requests": "1"
        }
    
    async def solscan_request(self, endpoint: str, params: Dict = None, use_v2: bool = True) -> Tuple[bool, Optional[Dict]]:
        """
        Make a request to SolScan API with enhanced headers to bypass Cloudflare
        
        Parameters:
        - endpoint: API endpoint (without base URL)
        - params: Request parameters
        - use_v2: Whether to use V2 API
        
        Returns:
        - Tuple of (success, response_data)
        """
        logger.info(f"Making SolScan API request to {endpoint} (V{'2' if use_v2 else '1'})...")
        
        # Determine base URL and parameter key based on API version
        if use_v2:
            base_url = "https://api.solscan.io/v2"
            token_param = "token"
        else:
            base_url = "https://public-api.solscan.io"
            token_param = "tokenAddress"
        
        url = f"{base_url}/{endpoint}"
        
        # Create custom headers for SolScan
        headers = self.browser_headers.copy()
        
        # Add API key in different formats
        if self.solscan_api_key:
            if use_v2:
                headers["Authorization"] = f"Bearer {self.solscan_api_key}"
            else:
                headers["token"] = self.solscan_api_key
        
        # Add specific headers to help bypass Cloudflare
        headers["Origin"] = "https://solscan.io"
        headers["Referer"] = "https://solscan.io/"
        
        try:
            # First attempt: Standard request with enhanced headers
            response = requests.get(url, headers=headers, params=params, timeout=10)
            
            if response.status_code == 200:
                logger.info(f"✅ Successful SolScan API request (status 200)")
                return True, response.json()
            
            # If blocked by Cloudflare (403), try alternative approach
            if response.status_code == 403:
                logger.warning(f"⚠️ Request blocked by Cloudflare (status 403), trying alternative approach")
                
                # Replace some headers to appear more like a browser
                headers["User-Agent"] = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36"
                headers["Accept"] = "application/json, text/plain, */*"
                
                # Add cookies from a previous browser session (simulated)
                headers["Cookie"] = "cf_clearance=simulated_clearance_token; _ga=GA1.1.123456789.1234567890"
                
                # Try again with modified headers
                response = requests.get(url, headers=headers, params=params, timeout=10)
                
                if response.status_code == 200:
                    logger.info(f"✅ Successful SolScan API request with alternative headers (status 200)")
                    return True, response.json()
            
            # Log error details
            logger.warning(f"❌ SolScan API request failed with status {response.status_code}")
            try:
                error_data = response.json()
                logger.warning(f"Error response: {json.dumps(error_data)[:200]}...")
            except:
                logger.warning(f"Error response: {response.text[:200]}...")
            
            return False, None
            
        except Exception as e:
            logger.error(f"❌ Error making SolScan API request: {e}")
            return False, None
    
    async def tweetscout_request(self, endpoint: str, params: Dict = None) -> Tuple[bool, Optional[Dict]]:
        """
        Make a request to TweetScout API with enhanced headers
        
        Parameters:
        - endpoint: API endpoint (without base URL)
        - params: Request parameters
        
        Returns:
        - Tuple of (success, response_data)
        """
        logger.info(f"Making TweetScout API request to {endpoint}...")
        
        # Try different base URLs
        base_urls = [
            "https://api.tweetscout.io",
            "https://api.tweetscout.io/v1",
            "https://api.tweetscout.io/v2",
            "https://tweetscout.io/api"
        ]
        
        # Try different authentication methods
        auth_methods = [
            {
                "name": "x-api-key header",
                "headers": {"x-api-key": self.tweetscout_api_key}
            },
            {
                "name": "Authorization header",
                "headers": {"Authorization": f"Bearer {self.tweetscout_api_key}"}
            },
            {
                "name": "apiKey header",
                "headers": {"apiKey": self.tweetscout_api_key}
            },
            {
                "name": "api-key header",
                "headers": {"api-key": self.tweetscout_api_key}
            },
            {
                "name": "apiKey query param",
                "params": {"apiKey": self.tweetscout_api_key}
            }
        ]
        
        for base_url in base_urls:
            url = f"{base_url}/{endpoint.lstrip('/')}"
            
            for auth in auth_methods:
                # Create custom headers
                headers = self.browser_headers.copy()
                headers.update(auth.get("headers", {}))
                
                # Combine params
                combined_params = params.copy() if params else {}
                combined_params.update(auth.get("params", {}))
                
                logger.info(f"Trying {url} with {auth['name']}...")
                
                try:
                    response = requests.get(url, headers=headers, params=combined_params, timeout=10)
                    
                    if response.status_code == 200:
                        logger.info(f"✅ Successful TweetScout API request with {auth['name']} (status 200)")
                        return True, response.json()
                    
                    # Log error details
                    logger.info(f"TweetScout API request with {auth['name']} failed with status {response.status_code}")
                
                except Exception as e:
                    logger.warning(f"Error making TweetScout API request with {auth['name']}: {e}")
        
        logger.warning(f"❌ All TweetScout API request attempts failed")
        return False, None
    
    async def get_solscan_token_info(self, token_address: str) -> Optional[Dict]:
        """
        Get token info from SolScan
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - Token info or None if not found
        """
        logger.info(f"Getting token info for {token_address} from SolScan via proxy...")
        
        # Try V2 API first
        success, data = await self.solscan_request(
            endpoint="token/meta",
            params={"token": token_address},
            use_v2=True
        )
        
        if success and data:
            logger.info(f"✅ Got token info from SolScan V2 API")
            return data
        
        # Fall back to V1 API
        success, data = await self.solscan_request(
            endpoint="token/meta",
            params={"tokenAddress": token_address},
            use_v2=False
        )
        
        if success and data:
            logger.info(f"✅ Got token info from SolScan V1 API")
            return data
        
        logger.warning(f"❌ Failed to get token info from SolScan for {token_address}")
        return None
    
    async def get_tweetscout_metrics(self, token_symbol: str) -> Optional[Dict]:
        """
        Get Twitter metrics from TweetScout
        
        Parameters:
        - token_symbol: Token symbol (e.g., "SOL")
        
        Returns:
        - Twitter metrics or None if not found
        """
        logger.info(f"Getting Twitter metrics for {token_symbol} from TweetScout via proxy...")
        
        # Try multiple endpoints
        endpoints = [
            f"token/{token_symbol}",
            f"tokens/{token_symbol}",
            f"metrics/token/{token_symbol}",
            f"search?q={token_symbol}"
        ]
        
        for endpoint in endpoints:
            success, data = await self.tweetscout_request(endpoint=endpoint)
            
            if success and data:
                logger.info(f"✅ Got Twitter metrics from TweetScout API endpoint {endpoint}")
                return data
        
        logger.warning(f"❌ Failed to get Twitter metrics from TweetScout for {token_symbol}")
        return None

async def test_api_proxy():
    """Test the API proxy"""
    proxy = ApiProxy()
    
    # Test SolScan token info
    logger.info("\nTesting SolScan token info...")
    token_address = "So11111111111111111111111111111111111111112"  # Wrapped SOL
    token_info = await proxy.get_solscan_token_info(token_address)
    
    if token_info:
        logger.info(f"✅ Successfully got token info from SolScan:")
        logger.info(f"  - Data: {json.dumps(token_info)[:200]}...")
    else:
        logger.warning("❌ Failed to get token info from SolScan")
    
    # Test TweetScout metrics
    logger.info("\nTesting TweetScout metrics...")
    token_symbol = "SOL"
    metrics = await proxy.get_tweetscout_metrics(token_symbol)
    
    if metrics:
        logger.info(f"✅ Successfully got Twitter metrics from TweetScout:")
        logger.info(f"  - Data: {json.dumps(metrics)[:200]}...")
    else:
        logger.warning("❌ Failed to get Twitter metrics from TweetScout")

async def main():
    """Main function"""
    logger.info("Testing API proxy...")
    await test_api_proxy()
    logger.info("API proxy test completed")

if __name__ == "__main__":
    asyncio.run(main())