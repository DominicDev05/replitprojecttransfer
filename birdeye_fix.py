#!/usr/bin/env python3
"""
Simple BirdEye API fix script
"""

import requests
import logging
import time
import os

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("birdeye_fix")

# BirdEye API key from the screenshot
BIRDEYE_API_KEY = "92bffd0284fa49a183d9fbabcaa71b83"

# Test token
TEST_TOKEN_ADDRESS = "7dGEYMPsAVxJY3qQJaCHwLPkCCx9SSE52H4k1wF617uE"  # BRRR token

def test_birdeye_configurations():
    """Test different BirdEye API configurations"""
    
    # Test configurations to try
    configs = [
        {
            "url": f"https://public-api.birdeye.so/public/token_list?offset=0&limit=10",
            "headers": {"x-api-key": BIRDEYE_API_KEY}
        },
        {
            "url": f"https://public-api.birdeye.so/public/tokenList?offset=0&limit=10",
            "headers": {"x-api-key": BIRDEYE_API_KEY}
        },
        {
            "url": f"https://api.birdeye.so/public/tokenList?offset=0&limit=10",
            "headers": {"X-API-KEY": BIRDEYE_API_KEY}
        },
        {
            "url": f"https://public-api.birdeye.so/public/tokenInfo?address={TEST_TOKEN_ADDRESS}",
            "headers": {"x-api-key": BIRDEYE_API_KEY}
        },
        {
            "url": f"https://public-api.birdeye.so/defi/token_list?offset=0&limit=10",
            "headers": {"x-api-key": BIRDEYE_API_KEY}
        },
        {
            "url": f"https://public-api.birdeye.so/v1/tokenList?offset=0&limit=10",
            "headers": {"x-api-key": BIRDEYE_API_KEY}
        },
        {
            "url": f"https://api.birdeye.so/defi/token?address={TEST_TOKEN_ADDRESS}",
            "headers": {"x-api-key": BIRDEYE_API_KEY}
        },
        {
            "url": f"https://public-api.birdeye.so/defi/markets/tokens?offset=0&limit=10",
            "headers": {"x-api-key": BIRDEYE_API_KEY}
        },
        {
            "url": f"https://public-api.birdeye.so/public/tokenList?sort_by=v24hUSD&sort_type=desc&offset=0&limit=10",
            "headers": {"x-api-key": BIRDEYE_API_KEY}
        },
        {
            "url": f"https://public-api.birdeye.so/public/recently_added?offset=0&limit=10",
            "headers": {"x-api-key": BIRDEYE_API_KEY}
        }
    ]
    
    # Try each configuration
    for i, config in enumerate(configs):
        try:
            logger.info(f"Test {i+1}: Trying {config['url']}")
            response = requests.get(config['url'], headers=config['headers'], timeout=10)
            
            logger.info(f"  Status Code: {response.status_code}")
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    logger.info(f"  Response: {str(data)[:200]}...")
                    return config
                except Exception as e:
                    logger.warning(f"  Error parsing response: {e}")
            else:
                logger.warning(f"  Error: {response.text[:100]}")
                
        except Exception as e:
            logger.warning(f"  Error: {e}")
            
        time.sleep(1)  # Avoid rate limiting
    
    logger.error("All BirdEye API tests failed")
    return None

def update_env_file():
    """Update the environment file with the correct API key"""
    try:
        # Update .env file
        with open(".env", "r") as f:
            content = f.read()
        
        # Create a backup
        with open(".env.bak", "w") as f:
            f.write(content)
        
        # Replace BIRDEYE_API_KEY entries
        updated_content = content
        
        # Replace the first occurrence (line 14)
        if "BIRDEYE_API_KEY=" in updated_content:
            lines = updated_content.split("\n")
            for i, line in enumerate(lines):
                if line.startswith("BIRDEYE_API_KEY="):
                    lines[i] = f"BIRDEYE_API_KEY={BIRDEYE_API_KEY}"
                    break
            updated_content = "\n".join(lines)
        
        # Write updated content
        with open(".env", "w") as f:
            f.write(updated_content)
        
        # Update .env.birdeye file if it exists
        if os.path.exists(".env.birdeye"):
            with open(".env.birdeye", "w") as f:
                f.write(f"BIRDEYE_API_KEY={BIRDEYE_API_KEY}\n")
        
        logger.info("Updated environment files with correct BirdEye API key")
        return True
    except Exception as e:
        logger.error(f"Error updating environment files: {e}")
        return False

def update_enhanced_birdeye(config):
    """Update enhanced_birdeye.py with the working configuration"""
    try:
        # Check if the file exists
        if not os.path.exists("enhanced_birdeye.py"):
            logger.warning("enhanced_birdeye.py not found")
            return False
        
        with open("enhanced_birdeye.py", "r") as f:
            content = f.read()
        
        # Create a backup
        with open("enhanced_birdeye.py.bak", "w") as f:
            f.write(content)
        
        # Extract components from the URL
        url_parts = config["url"].split("?")[0].split("/")
        base_domain = url_parts[2]
        endpoint = "/".join(url_parts[3:])
        
        # Replace base domain if needed
        if "public-api.birdeye.so" in content and base_domain != "public-api.birdeye.so":
            content = content.replace("public-api.birdeye.so", base_domain)
        
        # Replace endpoint references if needed
        # Check for common endpoint patterns in the code
        common_endpoints = [
            "/public/tokenInfo",
            "/public/tokenList",
            "/public/token_list",
            "/defi/token_list",
            "/public/recently_added"
        ]
        
        for old_endpoint in common_endpoints:
            if old_endpoint in content and f"/{endpoint}" != old_endpoint:
                content = content.replace(old_endpoint, f"/{endpoint}")
        
        # Update headers format
        header_key = list(config["headers"].keys())[0]
        if f'headers = {{"X-API-KEY": BIRDEYE_API_KEY}}' in content and header_key != "X-API-KEY":
            content = content.replace(
                f'headers = {{"X-API-KEY": BIRDEYE_API_KEY}}',
                f'headers = {{"{header_key}": BIRDEYE_API_KEY}}'
            )
        
        # Write updated content
        with open("enhanced_birdeye.py", "w") as f:
            f.write(content)
        
        logger.info("Updated enhanced_birdeye.py with working configuration")
        return True
    except Exception as e:
        logger.error(f"Error updating enhanced_birdeye.py: {e}")
        return False

def main():
    """Main function to fix BirdEye API integration"""
    logger.info("Starting BirdEye API fix...")
    
    # First update environment files with the correct API key
    if not update_env_file():
        logger.error("Failed to update environment files")
        return False
    
    # Test different configurations to find a working one
    working_config = test_birdeye_configurations()
    
    if working_config:
        logger.info(f"Found working BirdEye API configuration: {working_config}")
        
        # Update enhanced_birdeye.py with the working configuration
        if update_enhanced_birdeye(working_config):
            logger.info("BirdEye API integration fixed successfully!")
            return True
    
    logger.error("Failed to fix BirdEye API integration")
    return False

if __name__ == "__main__":
    main()