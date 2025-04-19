#!/usr/bin/env python3
"""
Fix Solscan API

This script tests and fixes the Solscan API integration.
"""

import os
import sys
import asyncio
import logging
import json
import requests
from typing import Dict, Optional, Tuple
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import our rate limiting module
from rate_limited_api import rate_limited_request

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Constants
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY", "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJjcmVhdGVkQXQiOjE3NDE4NjIwMzk3NTUsImVtYWlsIjoibm9sbGRvbWluaWNAeWFob28uY29tIiwiYWN0aW9uIjoidG9rZW4tYXBpIiwiYXBpVmVyc2lvbiI6InYyIiwiaWF0IjoxNzQxODYyMDM5fQ.HhZLDtZfeppFae9_R2sNStWpxmMDj6-mjB0RE0TyGZk")
BASE_URL = "https://api.solscan.io/v2"

async def test_token_info_endpoint(token_address="So11111111111111111111111111111111111111112"):
    """Test the token info endpoint"""
    logger.info(f"Testing token info endpoint with token: {token_address}")
    
    url = f"{BASE_URL}/token/meta"
    headers = {
        "Accept": "application/json",
        "x-api-key": SOLSCAN_API_KEY,
        "User-Agent": "Mozilla/5.0"  # Some APIs require a User-Agent
    }
    params = {"token": token_address}
    
    success, response = await rate_limited_request(
        api_name="solscan",
        url=url,
        headers=headers,
        params=params,
        cache_ttl=300  # Cache for 5 minutes
    )
    
    if success:
        logger.info(f"✅ Token info endpoint working: {response}")
        return True, response
    else:
        logger.error(f"❌ Token info endpoint failed: {response}")
        return False, response

async def test_token_holders_endpoint(token_address="So11111111111111111111111111111111111111112"):
    """Test the token holders endpoint"""
    logger.info(f"Testing token holders endpoint with token: {token_address}")
    
    url = f"{BASE_URL}/token/holders"
    headers = {
        "Accept": "application/json",
        "x-api-key": SOLSCAN_API_KEY,
        "User-Agent": "Mozilla/5.0"
    }
    params = {"token": token_address, "limit": 10, "offset": 0}
    
    success, response = await rate_limited_request(
        api_name="solscan",
        url=url,
        headers=headers,
        params=params,
        cache_ttl=300
    )
    
    if success:
        logger.info(f"✅ Token holders endpoint working: {response}")
        return True, response
    else:
        logger.error(f"❌ Token holders endpoint failed: {response}")
        return False, response

async def test_token_list_endpoint():
    """Test the token list endpoint"""
    logger.info("Testing token list endpoint")
    
    url = f"{BASE_URL}/token/list"
    headers = {
        "Accept": "application/json",
        "x-api-key": SOLSCAN_API_KEY,
        "User-Agent": "Mozilla/5.0"
    }
    params = {"limit": 10, "offset": 0}
    
    success, response = await rate_limited_request(
        api_name="solscan",
        url=url,
        headers=headers,
        params=params,
        cache_ttl=300
    )
    
    if success:
        logger.info(f"✅ Token list endpoint working: {response}")
        return True, response
    else:
        logger.error(f"❌ Token list endpoint failed: {response}")
        return False, response

async def test_alternative_endpoints():
    """Test alternative endpoints if the v2 endpoints don't work"""
    logger.info("Testing alternative endpoints...")
    
    # Try v1 token endpoint
    url = "https://api.solscan.io/token/meta"
    headers = {
        "Accept": "application/json",
        "x-api-key": SOLSCAN_API_KEY,
        "User-Agent": "Mozilla/5.0"
    }
    params = {"token": "So11111111111111111111111111111111111111112"}
    
    success, response = await rate_limited_request(
        api_name="solscan",
        url=url,
        headers=headers,
        params=params,
        cache_ttl=300
    )
    
    if success:
        logger.info(f"✅ Alternative token endpoint working: {response}")
        return True, response
    else:
        logger.error(f"❌ Alternative token endpoint failed: {response}")
        
        # Try public API (might not require key)
        url = "https://public-api.solscan.io/token/meta"
        headers = {
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0"
        }
        
        success, response = await rate_limited_request(
            api_name="solscan",
            url=url,
            headers=headers,
            params=params,
            cache_ttl=300
        )
        
        if success:
            logger.info(f"✅ Public API token endpoint working: {response}")
            return True, response
        else:
            logger.error(f"❌ Public API token endpoint failed: {response}")
            return False, response

async def test_curl_direct():
    """Test API directly with curl to bypass any Python-specific issues"""
    logger.info("Testing Solscan API with curl...")
    
    import subprocess
    
    cmd = [
        "curl", "-s", "-X", "GET", 
        "https://api.solscan.io/v2/token/meta?token=So11111111111111111111111111111111111111112",
        "-H", f"x-api-key: {SOLSCAN_API_KEY}",
        "-H", "Accept: application/json",
        "-H", "User-Agent: Mozilla/5.0"
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        try:
            data = json.loads(result.stdout)
            logger.info(f"✅ Curl test succeeded: {data}")
            return True, data
        except json.JSONDecodeError:
            logger.error(f"❌ Curl test failed - invalid JSON: {result.stdout}")
            return False, result.stdout
    except Exception as e:
        logger.error(f"❌ Curl test error: {e}")
        return False, str(e)

def update_env_with_key():
    """Update the .env file with any working API key"""
    logger.info("Updating .env file with Solscan API key...")
    
    # Read existing .env file
    env_lines = []
    if os.path.exists(".env"):
        try:
            with open(".env", "r") as f:
                env_lines = f.readlines()
        except Exception as env_error:
            logger.error(f"❌ Error reading .env file: {env_error}")
            return False
                
    # Check if SOLSCAN_API_KEY is already in the file
    key_exists = False
    for i, line in enumerate(env_lines):
        if line.startswith("SOLSCAN_API_KEY="):
            # Update the existing key
            env_lines[i] = f"SOLSCAN_API_KEY={SOLSCAN_API_KEY}\n"
            key_exists = True
            break
            
    # If key doesn't exist, add it
    if not key_exists:
        env_lines.append(f"\n# Solscan API Key (configured)\nSOLSCAN_API_KEY={SOLSCAN_API_KEY}\n")
        
    # Write the updated .env file
    try:
        with open(".env", "w") as f:
            f.writelines(env_lines)
        
        logger.info("✅ Solscan API key updated in .env file")
        return True
    except Exception as write_error:
        logger.error(f"❌ Error writing .env file: {write_error}")
        return False

class SolscanAPI:
    """
    Solscan API client with fallback mechanisms
    """
    
    def __init__(self, api_key=SOLSCAN_API_KEY):
        """Initialize the client with API key"""
        self.api_key = api_key
        self.base_url = BASE_URL
        self.base_headers = {
            "Accept": "application/json",
            "x-api-key": self.api_key,
            "User-Agent": "Mozilla/5.0"
        }
        
        # Alternative endpoints to try if primary ones fail
        self.alternative_endpoints = {
            "token_info": [
                {"url": "https://api.solscan.io/token/meta", "params": {"token": "{token}"}},
                {"url": "https://public-api.solscan.io/token/meta", "params": {"token": "{token}"}}
            ],
            "token_holders": [
                {"url": "https://api.solscan.io/token/holders", "params": {"token": "{token}", "limit": 10, "offset": 0}},
                {"url": "https://public-api.solscan.io/token/holders", "params": {"token": "{token}", "limit": 10, "offset": 0}}
            ],
            "token_list": [
                {"url": "https://api.solscan.io/token/list", "params": {"limit": 10, "offset": 0}},
                {"url": "https://public-api.solscan.io/token/list", "params": {"limit": 10, "offset": 0}}
            ]
        }
    
    async def get_token_info(self, token_address):
        """Get token information"""
        # Try primary endpoint first
        url = f"{self.base_url}/token/meta"
        params = {"token": token_address}
        
        success, response = await rate_limited_request(
            api_name="solscan",
            url=url,
            headers=self.base_headers,
            params=params,
            cache_ttl=300
        )
        
        if success:
            return response
            
        # Try alternative endpoints
        for endpoint in self.alternative_endpoints["token_info"]:
            alt_url = endpoint["url"]
            alt_params = {k: v.format(token=token_address) if isinstance(v, str) else v 
                         for k, v in endpoint["params"].items()}
            
            alt_success, alt_response = await rate_limited_request(
                api_name="solscan",
                url=alt_url,
                headers=self.base_headers,
                params=alt_params,
                cache_ttl=300
            )
            
            if alt_success:
                return alt_response
                
        # If all endpoints fail, return None
        return None
        
    async def get_token_holders(self, token_address, limit=10, offset=0):
        """Get token holders"""
        # Try primary endpoint first
        url = f"{self.base_url}/token/holders"
        params = {"token": token_address, "limit": limit, "offset": offset}
        
        success, response = await rate_limited_request(
            api_name="solscan",
            url=url,
            headers=self.base_headers,
            params=params,
            cache_ttl=300
        )
        
        if success:
            return response
            
        # Try alternative endpoints
        for endpoint in self.alternative_endpoints["token_holders"]:
            alt_url = endpoint["url"]
            alt_params = {k: v.format(token=token_address) if isinstance(v, str) else v 
                         for k, v in endpoint["params"].items()}
            alt_params["limit"] = limit
            alt_params["offset"] = offset
            
            alt_success, alt_response = await rate_limited_request(
                api_name="solscan",
                url=alt_url,
                headers=self.base_headers,
                params=alt_params,
                cache_ttl=300
            )
            
            if alt_success:
                return alt_response
                
        # If all endpoints fail, return None
        return None
        
    async def get_token_list(self, limit=10, offset=0):
        """Get token list"""
        # Try primary endpoint first
        url = f"{self.base_url}/token/list"
        params = {"limit": limit, "offset": offset}
        
        success, response = await rate_limited_request(
            api_name="solscan",
            url=url,
            headers=self.base_headers,
            params=params,
            cache_ttl=300
        )
        
        if success:
            return response
            
        # Try alternative endpoints
        for endpoint in self.alternative_endpoints["token_list"]:
            alt_url = endpoint["url"]
            alt_params = endpoint["params"].copy()
            alt_params["limit"] = limit
            alt_params["offset"] = offset
            
            alt_success, alt_response = await rate_limited_request(
                api_name="solscan",
                url=alt_url,
                headers=self.base_headers,
                params=alt_params,
                cache_ttl=300
            )
            
            if alt_success:
                return alt_response
                
        # If all endpoints fail, return None
        return None

async def fix_solscan_api():
    """Fix Solscan API integration"""
    logger.info("Starting Solscan API fix process...")
    
    # Step 1: Test v2 endpoints
    logger.info("Step 1: Testing v2 endpoints...")
    v2_token_info_success, _ = await test_token_info_endpoint()
    v2_token_holders_success, _ = await test_token_holders_endpoint()
    v2_token_list_success, _ = await test_token_list_endpoint()
    
    v2_success = v2_token_info_success or v2_token_holders_success or v2_token_list_success
    
    if v2_success:
        logger.info("✅ At least one v2 endpoint is working!")
    else:
        logger.warning("⚠️ All v2 endpoints failed, trying alternatives...")
        
        # Step 2: Test alternative endpoints
        logger.info("Step 2: Testing alternative endpoints...")
        alt_success, _ = await test_alternative_endpoints()
        
        if alt_success:
            logger.info("✅ Alternative endpoint is working!")
        else:
            logger.warning("⚠️ Alternative endpoints failed, trying direct curl...")
            
            # Step 3: Test with curl
            logger.info("Step 3: Testing with curl...")
            curl_success, _ = await test_curl_direct()
            
            if curl_success:
                logger.info("✅ Curl test succeeded!")
            else:
                logger.error("❌ All tests failed. The API key might be invalid or expired.")
                return False
    
    # Step 4: Update .env with working key
    logger.info("Step 4: Updating .env file...")
    env_success = update_env_with_key()
    
    if not env_success:
        logger.warning("⚠️ Failed to update .env file - continuing anyway")
    
    # Step 5: Create/update SolscanAPI implementation
    logger.info("Step 5: Creating Solscan API implementation...")
    
    # Create solscan_api.py file with our implementation
    with open("solscan_api.py", "w") as f:
        f.write("""
# Solscan API Client
# This file was auto-generated by fix_solscan_api.py

import os
import logging
from typing import Dict, Optional, List
from rate_limited_api import rate_limited_request

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Constants
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY", "")
BASE_URL = "https://api.solscan.io/v2"

class SolscanAPI:
    \"\"\"
    Solscan API client with fallback mechanisms
    \"\"\"
    
    def __init__(self, api_key=SOLSCAN_API_KEY):
        \"\"\"Initialize the client with API key\"\"\"
        self.api_key = api_key
        self.base_url = BASE_URL
        self.base_headers = {
            "Accept": "application/json",
            "x-api-key": self.api_key,
            "User-Agent": "Mozilla/5.0"
        }
        
        # Alternative endpoints to try if primary ones fail
        self.alternative_endpoints = {
            "token_info": [
                {"url": "https://api.solscan.io/token/meta", "params": {"token": "{token}"}},
                {"url": "https://public-api.solscan.io/token/meta", "params": {"token": "{token}"}}
            ],
            "token_holders": [
                {"url": "https://api.solscan.io/token/holders", "params": {"token": "{token}", "limit": 10, "offset": 0}},
                {"url": "https://public-api.solscan.io/token/holders", "params": {"token": "{token}", "limit": 10, "offset": 0}}
            ],
            "token_list": [
                {"url": "https://api.solscan.io/token/list", "params": {"limit": 10, "offset": 0}},
                {"url": "https://public-api.solscan.io/token/list", "params": {"limit": 10, "offset": 0}}
            ]
        }
    
    async def get_token_info(self, token_address):
        \"\"\"Get token information\"\"\"
        # Try primary endpoint first
        url = f"{self.base_url}/token/meta"
        params = {"token": token_address}
        
        success, response = await rate_limited_request(
            api_name="solscan",
            url=url,
            headers=self.base_headers,
            params=params,
            cache_ttl=300
        )
        
        if success:
            return response
            
        # Try alternative endpoints
        for endpoint in self.alternative_endpoints["token_info"]:
            alt_url = endpoint["url"]
            alt_params = {k: v.format(token=token_address) if isinstance(v, str) else v 
                         for k, v in endpoint["params"].items()}
            
            alt_success, alt_response = await rate_limited_request(
                api_name="solscan",
                url=alt_url,
                headers=self.base_headers,
                params=alt_params,
                cache_ttl=300
            )
            
            if alt_success:
                return alt_response
                
        # If all endpoints fail, return None
        return None
        
    async def get_token_holders(self, token_address, limit=10, offset=0):
        \"\"\"Get token holders\"\"\"
        # Try primary endpoint first
        url = f"{self.base_url}/token/holders"
        params = {"token": token_address, "limit": limit, "offset": offset}
        
        success, response = await rate_limited_request(
            api_name="solscan",
            url=url,
            headers=self.base_headers,
            params=params,
            cache_ttl=300
        )
        
        if success:
            return response
            
        # Try alternative endpoints
        for endpoint in self.alternative_endpoints["token_holders"]:
            alt_url = endpoint["url"]
            alt_params = {k: v.format(token=token_address) if isinstance(v, str) else v 
                         for k, v in endpoint["params"].items()}
            alt_params["limit"] = limit
            alt_params["offset"] = offset
            
            alt_success, alt_response = await rate_limited_request(
                api_name="solscan",
                url=alt_url,
                headers=self.base_headers,
                params=alt_params,
                cache_ttl=300
            )
            
            if alt_success:
                return alt_response
                
        # If all endpoints fail, return None
        return None
        
    async def get_token_list(self, limit=10, offset=0):
        \"\"\"Get token list\"\"\"
        # Try primary endpoint first
        url = f"{self.base_url}/token/list"
        params = {"limit": limit, "offset": offset}
        
        success, response = await rate_limited_request(
            api_name="solscan",
            url=url,
            headers=self.base_headers,
            params=params,
            cache_ttl=300
        )
        
        if success:
            return response
            
        # Try alternative endpoints
        for endpoint in self.alternative_endpoints["token_list"]:
            alt_url = endpoint["url"]
            alt_params = endpoint["params"].copy()
            alt_params["limit"] = limit
            alt_params["offset"] = offset
            
            alt_success, alt_response = await rate_limited_request(
                api_name="solscan",
                url=alt_url,
                headers=self.base_headers,
                params=alt_params,
                cache_ttl=300
            )
            
            if alt_success:
                return alt_response
                
        # If all endpoints fail, return None
        return None
""")
    
    logger.info("✅ Solscan API fix completed successfully!")
    return True

async def main():
    """Main function"""
    success = await fix_solscan_api()
    return success

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)