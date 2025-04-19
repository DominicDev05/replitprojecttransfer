#!/usr/bin/env python3
"""
Fix BirdEye API

This script tests and fixes the BirdEye API integration.
"""

import os
import sys
import asyncio
import logging
import json
from typing import Dict

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Constants
API_KEY = "92bffd0284fa49a183d9fbabcaa71b83"  # Key confirmed working
WORKING_ENDPOINT = "/defi/price"

async def test_api_with_curl() -> bool:
    """Test BirdEye API using curl to ensure the API key works"""
    logger.info("Testing BirdEye API with curl...")
    
    import subprocess
    
    # Test token address
    test_token = "7dGEYMPsAVxJY3qQJaCHwLPkCCx9SSE52H4k1wF617uE"  # BRRR token
    
    # Run curl command
    cmd = [
        "curl", "-s", "-X", "GET", 
        f"https://public-api.birdeye.so{WORKING_ENDPOINT}?address={test_token}",
        "-H", f"x-api-key: {API_KEY}"
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
        data = json.loads(result.stdout) if result.stdout else None
        
        if data and "data" in data:
            logger.info("✅ BirdEye API curl test successful!")
            price = data["data"].get("value", "N/A")
            logger.info(f"Token price: ${price}")
            return True
        else:
            logger.error(f"❌ BirdEye API curl test failed: {data}")
            return False
    except Exception as e:
        logger.error(f"❌ Error running curl test: {e}")
        return False

async def test_birdeye_api():
    """Test the enhanced BirdEye client"""
    logger.info("Testing enhanced BirdEye client...")
    
    try:
        # Import the enhanced BirdEye client
        from enhanced_birdeye_fixed import EnhancedBirdEyeClient
        
        # Initialize the client
        client = EnhancedBirdEyeClient()
        
        # Test token price lookup
        test_token = "7dGEYMPsAVxJY3qQJaCHwLPkCCx9SSE52H4k1wF617uE"  # BRRR token
        
        try:
            price_info = await client.get_token_price(test_token)
            
            if price_info is not None:
                logger.info(f"✅ Successfully got price: ${price_info:,.8f}")
                
                # Test token details
                try:
                    token_details = await client.get_token_details(test_token)
                    if token_details:
                        logger.info("✅ Successfully got token details")
                        
                        # Test token discovery
                        try:
                            tokens = await client.discover_tokens(limit=3)
                            if tokens and len(tokens) > 0:
                                logger.info(f"✅ Successfully discovered {len(tokens)} tokens")
                                return True
                            else:
                                logger.error("❌ Token discovery failed")
                                return False
                        except Exception as discovery_error:
                            logger.error(f"❌ Error during token discovery: {discovery_error}")
                            return False
                    else:
                        logger.error("❌ Token details failed")
                        return False
                except Exception as details_error:
                    logger.error(f"❌ Error getting token details: {details_error}")
                    return False
            else:
                logger.error("❌ Price lookup failed")
                return False
        except Exception as price_error:
            logger.error(f"❌ Error getting token price: {price_error}")
            return False
    except Exception as e:
        logger.error(f"❌ Error initializing BirdEye client: {e}")
        return False

def update_env_with_key():
    """Update the .env file with the working API key"""
    logger.info("Updating .env file with working API key...")
    
    updated = False
    
    # Read existing .env file
    env_lines = []
    if os.path.exists(".env"):
        try:
            with open(".env", "r") as f:
                env_lines = f.readlines()
        except Exception as env_error:
            logger.error(f"❌ Error reading .env file: {env_error}")
            return False
                
    # Check if BIRDEYE_API_KEY is already in the file
    key_exists = False
    for i, line in enumerate(env_lines):
        if line.startswith("BIRDEYE_API_KEY="):
            # Update the existing key
            env_lines[i] = f"BIRDEYE_API_KEY={API_KEY}\n"
            key_exists = True
            break
            
    # If key doesn't exist, add it
    if not key_exists:
        env_lines.append(f"\n# BirdEye API Key (confirmed working)\nBIRDEYE_API_KEY={API_KEY}\n")
        
    # Write the updated .env file
    try:
        with open(".env", "w") as f:
            f.writelines(env_lines)
        
        # Also create a dedicated .env.birdeye file
        with open(".env.birdeye", "w") as f:
            f.write(f"BIRDEYE_API_KEY={API_KEY}\n")
        
        logger.info("✅ API key updated in .env and .env.birdeye files")
        updated = True
    except Exception as write_error:
        logger.error(f"❌ Error writing .env file: {write_error}")
        updated = False
    
    return updated

def update_api_implementation():
    """Update the main BirdEye API implementation"""
    logger.info("Updating BirdEye API implementation...")
    
    try:
        # Copy enhanced_birdeye_fixed.py to birdeye_api.py
        import shutil
        shutil.copy("enhanced_birdeye_fixed.py", "birdeye_api.py")
        logger.info("✅ BirdEye API implementation updated")
        return True
    except Exception as e:
        logger.error(f"❌ Error updating API implementation: {e}")
        return False

async def fix_birdeye_api():
    """Fix BirdEye API integration"""
    logger.info("Starting BirdEye API fix process...")
    
    # Step 1: Test with curl
    curl_success = await test_api_with_curl()
    if not curl_success:
        logger.error("❌ Curl test failed - cannot proceed with fix")
        return False
        
    # Step 2: Test enhanced BirdEye client
    client_success = await test_birdeye_api()
    if not client_success:
        logger.error("❌ Enhanced BirdEye client test failed - fix incomplete")
        return False
        
    # Step 3: Update .env file
    env_success = update_env_with_key()
    if not env_success:
        logger.warning("⚠️ Failed to update .env file - continuing anyway")
        
    # Step 4: Update API implementation
    impl_success = update_api_implementation()
    if not impl_success:
        logger.error("❌ Failed to update API implementation")
        return False
        
    logger.info("✅ BirdEye API fix completed successfully!")
    return True

if __name__ == "__main__":
    success = asyncio.run(fix_birdeye_api())
    sys.exit(0 if success else 1)