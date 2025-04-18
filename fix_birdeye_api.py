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

# API keys
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "")

# Test token
TEST_TOKEN_ADDRESS = "7dGEYMPsAVxJY3qQJaCHwLPkCCx9SSE52H4k1wF617uE"  # BRRR token

def test_birdeye_endpoints():
    """Test different BirdEye API endpoints to find a working configuration"""
    
    if not BIRDEYE_API_KEY:
        logger.error("BirdEye API key not set")
        return None
    
    # Test variations of the API
    base_urls = [
        "https://public-api.birdeye.so",
        "https://api.birdeye.so", 
        "https://public-api.birdeye.so/public",
        "https://pro-api.birdeye.so"
    ]
    
    endpoints = [
        "/tokenList",
        "/tokenlist",
        "/token_list",
        "/tokens",
        "/defi/tokens",
        "/recently_added"
    ]
    
    headers_variations = [
        {"X-API-KEY": BIRDEYE_API_KEY},
        {"x-api-key": BIRDEYE_API_KEY},
        {"x-api-token": BIRDEYE_API_KEY},
        {"apikey": BIRDEYE_API_KEY},
        {"api_key": BIRDEYE_API_KEY},
        {"Authorization": f"Bearer {BIRDEYE_API_KEY}"}
    ]
    
    working_config = None
    
    # Try different combinations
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
        f"https://api.birdeye.so/defi/token_info?address={TEST_TOKEN_ADDRESS}"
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