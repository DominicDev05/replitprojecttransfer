#!/usr/bin/env python3
"""
Fix BirdEye API Integration

This script attempts to fix the BirdEye API integration by trying different
API endpoints and configurations.
"""

import requests
import os
import json
import logging
import time
import dotenv
from typing import Dict, Any, List, Optional

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("birdeye_fix")

# Load environment variables
dotenv.load_dotenv()

# API keys - we have two different BirdEye keys to try
BIRDEYE_API_KEY1 = "5c7065736ea347cc930b7e5918384782"  # From .env line 14
BIRDEYE_API_KEY2 = "92bffd0284fa49a183d9fbabcaa71b83"  # From .env line 28 and .env.birdeye
BIRDEYE_API_KEYS = [BIRDEYE_API_KEY1, BIRDEYE_API_KEY2]

# Test token
TEST_TOKEN_ADDRESS = "7dGEYMPsAVxJY3qQJaCHwLPkCCx9SSE52H4k1wF617uE"  # BRRR token

def test_birdeye_endpoints():
    """Test different BirdEye API endpoints to find a working configuration"""
    
    # Test variations of the API
    base_urls = [
        "https://public-api.birdeye.so",
        "https://api.birdeye.so", 
        "https://public-api.birdeye.so/public",
        "https://pro-api.birdeye.so",
        "https://api.birdeye.io"  # Try alternative domain
    ]
    
    endpoints = [
        "/tokenList",
        "/tokenlist",
        "/token_list",
        "/tokens",
        "/defi/tokens",
        "/recently_added",
        "/v1/token/list",  # Try additional endpoint variations
        "/v2/token/list",
        "/tokens/list",
        "/markets/tokens"
    ]
    
    working_config = None
    
    # Try all API keys
    for api_key in BIRDEYE_API_KEYS:
        logger.info(f"Trying with API key: {api_key[:5]}...{api_key[-5:]}")
        
        headers_variations = [
            {"X-API-KEY": api_key},
            {"x-api-key": api_key},
            {"x-api-token": api_key},
            {"apikey": api_key},
            {"api_key": api_key},
            {"Authorization": f"Bearer {api_key}"}
        ]
        
        # Try different combinations with this API key
        for base_url in base_urls:
            for endpoint in endpoints:
                for headers in headers_variations:
                    try:
                        url = f"{base_url}{endpoint}"
                        logger.info(f"Trying: {url} with headers {headers}")
                        
                        response = requests.get(
                            url,
                            params={"offset": 0, "limit": 10},
                            headers=headers,
                            timeout=10
                        )
                    
                    # Check if response is valid
                    if response.status_code == 200:
                        try:
                            data = response.json()
                            if isinstance(data, dict) and ("data" in data or "success" in data):
                                logger.info(f"Success! Found working configuration: {url} with {headers}")
                                print(f"Response sample: {str(data)[:100]}...")
                                working_config = {
                                    "base_url": base_url,
                                    "endpoint": endpoint,
                                    "headers": headers
                                }
                                return working_config
                        except Exception as e:
                            logger.warning(f"Error parsing response: {str(e)}")
                except Exception as e:
                    logger.warning(f"Error with {base_url}{endpoint}: {str(e)}")
    
    # Try token info with a different style
    token_urls = [
        f"https://public-api.birdeye.so/public/tokenInfo?address={TEST_TOKEN_ADDRESS}",
        f"https://api.birdeye.so/public/tokenInfo?address={TEST_TOKEN_ADDRESS}",
        f"https://public-api.birdeye.so/defi/token_info?address={TEST_TOKEN_ADDRESS}",
        f"https://api.birdeye.so/defi/token_info?address={TEST_TOKEN_ADDRESS}",
        f"https://api.birdeye.io/token?address={TEST_TOKEN_ADDRESS}",
        f"https://public-api.birdeye.so/token?address={TEST_TOKEN_ADDRESS}"
    ]
    
    # Try both API keys for token info endpoints
    for api_key in BIRDEYE_API_KEYS:
        headers_variations = [
            {"X-API-KEY": api_key},
            {"x-api-key": api_key},
            {"x-api-token": api_key},
            {"apikey": api_key},
            {"api_key": api_key},
            {"Authorization": f"Bearer {api_key}"}
        ]
        
        for token_url in token_urls:
            for headers in headers_variations:
                try:
                    logger.info(f"Trying token URL: {token_url} with headers {headers}")
                    response = requests.get(token_url, headers=headers, timeout=10)
                    
                    if response.status_code == 200:
                        try:
                            data = response.json()
                            if data:
                                logger.info(f"Success! Found working token info configuration: {token_url} with {headers}")
                                print(f"Response sample: {str(data)[:100]}...")
                                base_url, path = token_url.split("?")[0].rsplit("/", 1)
                                working_config = {
                                    "base_url": base_url,
                                    "endpoint": f"/{path}",
                                    "headers": headers
                                }
                                return working_config
                        except Exception as e:
                            logger.warning(f"Error parsing token response: {str(e)}")
                except Exception as e:
                    logger.warning(f"Error with token URL {token_url}: {str(e)}")
    
    logger.warning("All BirdEye API tests failed")
    return None

def update_enhanced_birdeye(config):
    """Update enhanced_birdeye.py with new configuration"""
    try:
        with open("enhanced_birdeye.py", "r") as f:
            original_content = f.read()
        
        # Create a backup
        with open("enhanced_birdeye.py.bak", "w") as f:
            f.write(original_content)
        
        # Perform replacements
        content = original_content
        
        # Replace base URL
        if "public-api.birdeye.so" in content and "public-api.birdeye.so" not in config["base_url"]:
            content = content.replace("public-api.birdeye.so", config["base_url"].replace("https://", ""))
        
        # Replace headers
        headers_str = str(config["headers"]).replace("{", "{\n    ").replace(", ", ",\n    ").replace("}", "\n}")
        if "headers = {" in content:
            # Find the headers section
            start_idx = content.find("headers = {")
            end_idx = content.find("}", start_idx)
            
            if start_idx >= 0 and end_idx > start_idx:
                old_headers = content[start_idx:end_idx+1]
                content = content.replace(old_headers, f"headers = {headers_str}")
        
        # Replace endpoint if used directly in URLs
        if config["endpoint"] != "/public/tokenInfo":
            content = content.replace("/public/tokenInfo", config["endpoint"])
        
        # Write updated file
        with open("enhanced_birdeye.py", "w") as f:
            f.write(content)
        
        logger.info("Updated enhanced_birdeye.py with new configuration")
        return True
    except Exception as e:
        logger.error(f"Error updating enhanced_birdeye.py: {str(e)}")
        return False

def main():
    """Main function to fix BirdEye API integration"""
    logger.info("Testing BirdEye API endpoints...")
    
    working_config = test_birdeye_endpoints()
    
    if working_config:
        logger.info(f"Found working BirdEye API configuration: {working_config}")
        
        # Update enhanced_birdeye.py
        if update_enhanced_birdeye(working_config):
            logger.info("BirdEye API integration fixed!")
            return True
    else:
        logger.warning("Could not find working BirdEye API configuration")
        return False

if __name__ == "__main__":
    main()