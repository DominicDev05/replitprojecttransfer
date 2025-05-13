#!/usr/bin/env python3
"""
Test the API endpoint discovery system
"""

import os
import asyncio
import logging
import time
import sys
from typing import Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename="discovery_test.log"
)
logger = logging.getLogger("test_api_discovery")

# Test parameters
TEST_ENDPOINTS = [
    ("birdeye", "token_price", "https://public-api.birdeye.so/defi/price?address=So11111111111111111111111111111111111111112", "GET"),
    ("jupiter", "token_list", "https://token.jup.ag/strict", "GET"),
    ("dexscreener", "token_search", "https://api.dexscreener.com/latest/dex/search?q=solana", "GET"),
    ("solscan", "token_info", "https://api.solscan.io/token/meta?token=So11111111111111111111111111111111111112", "GET"),
    ("helius", "token_metadata", "https://mainnet.helius-rpc.com/?api-key=" + os.environ.get("HELIUS_API_KEY", ""), "POST")
]

# Headers for each service
API_HEADERS = {
    "birdeye": {
        "x-api-key": os.environ.get("BIRDEYE_API_KEY", ""),
        "content-type": "application/json"
    },
    "jupiter": {
        "content-type": "application/json"
    },
    "dexscreener": {
        "content-type": "application/json"
    },
    "solscan": {
        "content-type": "application/json",
        "x-api-key": os.environ.get("SOLSCAN_API_KEY", "")
    },
    "helius": {
        "content-type": "application/json"
    }
}

# Simple validation functions
def is_success(response: Dict[str, Any]) -> bool:
    """Check if response is successful"""
    if not response:
        return False
    
    # Check for common error patterns
    if isinstance(response, dict):
        if "error" in response:
            return False
        if "success" in response and response["success"] is False:
            return False
        # For BirdEye defi/price endpoint
        if "success" in response and response["success"] is True and "data" in response:
            return True
    
    return True

async def test_endpoint(service: str, endpoint_type: str, url: str, method: str = "GET"):
    """Test an endpoint directly"""
    import aiohttp
    
    # Format URL
    formatted_url = url
    
    # Get headers
    headers = API_HEADERS.get(service, {}).copy()
    
    # Prepare request parameters
    params = {}
    json_data = None
    
    # For Helius, use a JSON RPC request
    if service == "helius" and method == "POST":
        json_data = {
            "jsonrpc": "2.0",
            "id": "get-token-metadata",
            "method": "getTokenAccounts",
            "params": {
                "owner": "So11111111111111111111111111111111111111112"
            }
        }
    
    try:
        start_time = time.time()
        
        async with aiohttp.ClientSession() as session:
            if method == "GET":
                async with session.get(formatted_url, headers=headers, params=params, timeout=10) as response:
                    if response.status != 200:
                        print(f"Error: {response.status} from {service}/{endpoint_type}")
                        return False, 0
                    
                    data = await response.json()
                    response_time = time.time() - start_time
                    
                    success = is_success(data)
                    if success:
                        print(f"Success: {service}/{endpoint_type} response in {response_time:.2f}s")
                    else:
                        print(f"Failed validation: {service}/{endpoint_type}")
                    
                    return success, response_time
            elif method == "POST":
                async with session.post(formatted_url, headers=headers, json=json_data, timeout=10) as response:
                    if response.status != 200:
                        print(f"Error: {response.status} from {service}/{endpoint_type}")
                        return False, 0
                    
                    data = await response.json()
                    response_time = time.time() - start_time
                    
                    success = is_success(data)
                    if success:
                        print(f"Success: {service}/{endpoint_type} response in {response_time:.2f}s")
                    else:
                        print(f"Failed validation: {service}/{endpoint_type}")
                    
                    return success, response_time
    except Exception as e:
        print(f"Error testing {service}/{endpoint_type}: {str(e)}")
        return False, 0

async def main():
    """Run tests"""
    print("Testing API endpoints directly...")
    
    # Test each endpoint
    results = []
    for service, endpoint_type, url, method in TEST_ENDPOINTS:
        print(f"\nTesting {service}/{endpoint_type}: {url}")
        success, response_time = await test_endpoint(service, endpoint_type, url, method)
        
        results.append({
            "service": service,
            "endpoint_type": endpoint_type,
            "url": url,
            "method": method,
            "success": success,
            "response_time": response_time
        })
    
    # Display summary
    print("\nResults Summary:")
    print("=" * 50)
    for result in results:
        status = "✅" if result["success"] else "❌"
        print(f"{status} {result['service']}/{result['endpoint_type']}: {result['response_time']:.2f}s")
    
    # Show API keys availability
    print("\nAPI Keys:")
    print("=" * 50)
    api_keys = {
        "BIRDEYE_API_KEY": os.environ.get("BIRDEYE_API_KEY", ""),
        "SOLSCAN_API_KEY": os.environ.get("SOLSCAN_API_KEY", ""),
        "HELIUS_API_KEY": os.environ.get("HELIUS_API_KEY", "")
    }
    
    for key, value in api_keys.items():
        has_key = "✅" if value else "❌"
        print(f"{has_key} {key}")

if __name__ == "__main__":
    asyncio.run(main())