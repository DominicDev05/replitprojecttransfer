#!/usr/bin/env python3
"""
Test script to determine working BirdEye API endpoints.
This will help identify which endpoints are currently active and accessible.
"""

import os
import json
import logging
import asyncio
import aiohttp
from aiohttp import ClientTimeout

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Get API key from environment
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "")
if not BIRDEYE_API_KEY:
    logger.error("BIRDEYE_API_KEY environment variable not set")
    raise ValueError("BIRDEYE_API_KEY environment variable is required")

# Define test endpoints
BIRDEYE_BASE_URL = "https://public-api.birdeye.so"
TEST_ENDPOINTS = [
    # Token list endpoints
    {"name": "All tokens list", "url": f"{BIRDEYE_BASE_URL}/public/tokenlist", "params": {"chain_id": "solana", "page_size": 10}},
    {"name": "Alternative tokens list", "url": f"{BIRDEYE_BASE_URL}/public/multi_chain/all_tokens", "params": {"chain": "solana", "limit": 10}},
    {"name": "Search tokens", "url": f"{BIRDEYE_BASE_URL}/public/search_token", "params": {"chain_id": "solana", "query": "bonk", "limit": 10}},
    
    # Trending endpoints
    {"name": "Trending tokens v2", "url": f"{BIRDEYE_BASE_URL}/public/trending_v2", "params": {"chain_id": "solana"}},
    {"name": "Trending tokens", "url": f"{BIRDEYE_BASE_URL}/public/trending", "params": {"chain_id": "solana"}},
    {"name": "New tokens", "url": f"{BIRDEYE_BASE_URL}/v2/tokens/solana/new", "params": {"limit": 10}},
    
    # Price endpoints
    {"name": "Token price", "url": f"{BIRDEYE_BASE_URL}/public/price", "params": {"address": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263", "chain_id": "solana"}},
    {"name": "Defi price", "url": f"{BIRDEYE_BASE_URL}/defi/price", "params": {"address": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263", "chain": "solana"}}
]

async def test_endpoint(session, endpoint):
    """Test a single API endpoint"""
    name = endpoint["name"]
    url = endpoint["url"]
    params = endpoint["params"]
    
    logger.info(f"Testing {name} endpoint: {url}")
    logger.info(f"Parameters: {params}")
    
    # Define headers
    headers = {
        "X-API-KEY": BIRDEYE_API_KEY,
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
        "accept": "application/json",
        "Origin": "https://birdeye.so",
        "Referer": "https://birdeye.so/"
    }
    
    # Add sleep to avoid rate limits
    await asyncio.sleep(1.0)
    
    try:
        timeout = ClientTimeout(total=15)
        async with session.get(url, headers=headers, params=params, timeout=timeout) as response:
            status = response.status
            logger.info(f"Response status: {status}")
            
            if status == 200:
                try:
                    data = await response.json()
                    # Try to extract useful info from response
                    data_preview = {}
                    if isinstance(data, dict):
                        if "success" in data:
                            data_preview["success"] = data["success"]
                        if "data" in data:
                            if isinstance(data["data"], list):
                                data_preview["data_type"] = "list"
                                data_preview["count"] = len(data["data"])
                                if len(data["data"]) > 0:
                                    data_preview["first_item_keys"] = list(data["data"][0].keys())
                            elif isinstance(data["data"], dict):
                                data_preview["data_type"] = "dict"
                                data_preview["keys"] = list(data["data"].keys())
                                
                    logger.info(f"Response data preview: {json.dumps(data_preview, indent=2)}")
                    return {"name": name, "status": "success", "status_code": status, "data_preview": data_preview}
                except Exception as e:
                    logger.error(f"Error parsing response: {str(e)}")
                    return {"name": name, "status": "error", "status_code": status, "error": f"Parsing error: {str(e)}"}
            else:
                try:
                    error_text = await response.text()
                    logger.error(f"Error response: {error_text[:200]}")
                    return {"name": name, "status": "error", "status_code": status, "error": error_text[:200]}
                except:
                    return {"name": name, "status": "error", "status_code": status, "error": "Unknown error"}
    except Exception as e:
        logger.error(f"Request error for {name}: {str(e)}")
        return {"name": name, "status": "error", "error": f"Request failed: {str(e)}"}

async def main():
    """Test all endpoints"""
    logger.info("Starting BirdEye API endpoint tests")
    
    async with aiohttp.ClientSession() as session:
        results = []
        for endpoint in TEST_ENDPOINTS:
            result = await test_endpoint(session, endpoint)
            results.append(result)
        
        # Display summary
        logger.info("\n========== TEST RESULTS ==========")
        successful = [r for r in results if r["status"] == "success"]
        failed = [r for r in results if r["status"] != "success"]
        
        logger.info(f"Successful endpoints: {len(successful)}/{len(results)}")
        for result in successful:
            logger.info(f"✓ {result['name']}")
            
        logger.info(f"\nFailed endpoints: {len(failed)}/{len(results)}")
        for result in failed:
            logger.info(f"✗ {result['name']} - Status: {result.get('status_code', 'n/a')} - Error: {result.get('error', 'Unknown')}")
        
        # Save results to file
        with open("birdeye_api_test_results.json", "w") as f:
            json.dump(results, f, indent=2)
        logger.info("\nTest results saved to birdeye_api_test_results.json")

if __name__ == "__main__":
    asyncio.run(main())