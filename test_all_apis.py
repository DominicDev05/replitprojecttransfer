#!/usr/bin/env python3
"""
API Status Test

This script tests all external APIs used in the pipeline and reports their status.
"""

import requests
import os
import json
import logging
import time
import dotenv
import asyncio
from typing import Dict, Any

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("api_test")

# Load environment variables
dotenv.load_dotenv()

# API keys
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "")
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY", "")
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY", "")
TELEGRAM_API_ID = os.environ.get("TELEGRAM_API_ID", "")
TELEGRAM_API_HASH = os.environ.get("TELEGRAM_API_HASH", "")
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")

# Test endpoints
TEST_TOKEN_ADDRESS = "7dGEYMPsAVxJY3qQJaCHwLPkCCx9SSE52H4k1wF617uE"  # BRRR token

# API results
api_results = {}

def test_dexscreener_api():
    """Test the DexScreener API"""
    api_name = "DexScreener"
    logger.info(f"Testing {api_name} API...")
    
    endpoints = [
        # Basic token info
        {
            "name": "Token Info",
            "url": f"https://api.dexscreener.com/latest/dex/tokens/{TEST_TOKEN_ADDRESS}",
            "method": "GET",
            "params": {},
            "headers": {}
        },
        # Search
        {
            "name": "Search",
            "url": "https://api.dexscreener.com/latest/dex/search",
            "method": "GET",
            "params": {"q": "BRRR"},
            "headers": {}
        },
        # Trending (known to have issues)
        {
            "name": "Trending",
            "url": "https://api.dexscreener.com/latest/dex/trending",
            "method": "GET",
            "params": {"q": "solana"},
            "headers": {}
        },
        # Pairs
        {
            "name": "Pairs",
            "url": "https://api.dexscreener.com/latest/dex/pairs/solana",
            "method": "GET",
            "params": {},
            "headers": {}
        }
    ]
    
    results = []
    for endpoint in endpoints:
        try:
            start_time = time.time()
            
            if endpoint["method"] == "GET":
                response = requests.get(
                    endpoint["url"], 
                    params=endpoint["params"],
                    headers=endpoint["headers"],
                    timeout=10
                )
            else:  # POST
                response = requests.post(
                    endpoint["url"], 
                    json=endpoint["params"],
                    headers=endpoint["headers"],
                    timeout=10
                )
            
            elapsed = time.time() - start_time
            
            result = {
                "endpoint": endpoint["name"],
                "status_code": response.status_code,
                "response_time": f"{elapsed:.2f}s",
                "working": response.status_code == 200,
                "error": None if response.status_code == 200 else f"HTTP {response.status_code}"
            }
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    result["data_sample"] = str(data)[:100] + "..." if len(str(data)) > 100 else str(data)
                except Exception as e:
                    result["error"] = f"JSON parse error: {str(e)}"
                    result["working"] = False
            
            results.append(result)
            
        except Exception as e:
            results.append({
                "endpoint": endpoint["name"],
                "status_code": None,
                "response_time": None,
                "working": False,
                "error": str(e)
            })
    
    # Calculate summary
    working_count = sum(1 for r in results if r["working"])
    success_rate = (working_count / len(results)) * 100
    
    api_results[api_name] = {
        "success_rate": f"{success_rate:.1f}%",
        "working_endpoints": working_count,
        "total_endpoints": len(results),
        "results": results
    }

def test_birdeye_api():
    """Test the BirdEye API"""
    api_name = "BirdEye"
    logger.info(f"Testing {api_name} API...")
    
    if not BIRDEYE_API_KEY:
        api_results[api_name] = {
            "success_rate": "0%",
            "working_endpoints": 0,
            "total_endpoints": 0,
            "results": [],
            "error": "API key not set"
        }
        return
    
    endpoints = [
        # Basic token info
        {
            "name": "Token Info",
            "url": f"https://public-api.birdeye.so/public/tokenInfo",
            "method": "GET",
            "params": {"address": TEST_TOKEN_ADDRESS},
            "headers": {"X-API-KEY": BIRDEYE_API_KEY}
        },
        # Top tokens
        {
            "name": "Top Tokens",
            "url": "https://public-api.birdeye.so/public/tokenList",
            "method": "GET",
            "params": {
                "sort_by": "v24hUSD", 
                "sort_type": "desc", 
                "offset": 0, 
                "limit": 10
            },
            "headers": {"X-API-KEY": BIRDEYE_API_KEY}
        },
        # Recent tokens
        {
            "name": "Recent Tokens",
            "url": "https://public-api.birdeye.so/public/recently_added",
            "method": "GET",
            "params": {
                "offset": 0,
                "limit": 10
            },
            "headers": {"X-API-KEY": BIRDEYE_API_KEY}
        }
    ]
    
    results = []
    for endpoint in endpoints:
        try:
            start_time = time.time()
            
            if endpoint["method"] == "GET":
                response = requests.get(
                    endpoint["url"], 
                    params=endpoint["params"],
                    headers=endpoint["headers"],
                    timeout=10
                )
            else:  # POST
                response = requests.post(
                    endpoint["url"], 
                    json=endpoint["params"],
                    headers=endpoint["headers"],
                    timeout=10
                )
            
            elapsed = time.time() - start_time
            
            result = {
                "endpoint": endpoint["name"],
                "status_code": response.status_code,
                "response_time": f"{elapsed:.2f}s",
                "working": response.status_code == 200,
                "error": None if response.status_code == 200 else f"HTTP {response.status_code}"
            }
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    success = data.get("success", False)
                    result["working"] = success
                    if not success:
                        result["error"] = data.get("message", "API returned success=false")
                    result["data_sample"] = str(data)[:100] + "..." if len(str(data)) > 100 else str(data)
                except Exception as e:
                    result["error"] = f"JSON parse error: {str(e)}"
                    result["working"] = False
            
            results.append(result)
            
        except Exception as e:
            results.append({
                "endpoint": endpoint["name"],
                "status_code": None,
                "response_time": None,
                "working": False,
                "error": str(e)
            })
    
    # Calculate summary
    working_count = sum(1 for r in results if r["working"])
    success_rate = (working_count / len(results)) * 100 if results else 0
    
    api_results[api_name] = {
        "success_rate": f"{success_rate:.1f}%",
        "working_endpoints": working_count,
        "total_endpoints": len(results),
        "results": results
    }

def test_solscan_api():
    """Test the Solscan API"""
    api_name = "Solscan"
    logger.info(f"Testing {api_name} API...")
    
    if not SOLSCAN_API_KEY:
        api_results[api_name] = {
            "success_rate": "0%",
            "working_endpoints": 0,
            "total_endpoints": 0,
            "results": [],
            "error": "API key not set"
        }
        return
    
    endpoints = [
        # Token info
        {
            "name": "Token Info",
            "url": f"https://api.solscan.io/token/meta",
            "method": "GET",
            "params": {"token": TEST_TOKEN_ADDRESS},
            "headers": {"Authorization": f"Bearer {SOLSCAN_API_KEY}"}
        },
        # Token holders
        {
            "name": "Token Holders",
            "url": f"https://api.solscan.io/token/holders",
            "method": "GET",
            "params": {"token": TEST_TOKEN_ADDRESS, "offset": 0, "limit": 10},
            "headers": {"Authorization": f"Bearer {SOLSCAN_API_KEY}"}
        },
        # Token list
        {
            "name": "Token List",
            "url": "https://api.solscan.io/market",
            "method": "GET", 
            "params": {"sortBy": "marketCapRank", "direction": "asc", "limit": 10, "offset": 0},
            "headers": {"Authorization": f"Bearer {SOLSCAN_API_KEY}"}
        }
    ]
    
    results = []
    for endpoint in endpoints:
        try:
            start_time = time.time()
            
            if endpoint["method"] == "GET":
                response = requests.get(
                    endpoint["url"], 
                    params=endpoint["params"],
                    headers=endpoint["headers"],
                    timeout=10
                )
            else:  # POST
                response = requests.post(
                    endpoint["url"], 
                    json=endpoint["params"],
                    headers=endpoint["headers"],
                    timeout=10
                )
            
            elapsed = time.time() - start_time
            
            result = {
                "endpoint": endpoint["name"],
                "status_code": response.status_code,
                "response_time": f"{elapsed:.2f}s",
                "working": response.status_code == 200,
                "error": None if response.status_code == 200 else f"HTTP {response.status_code}"
            }
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    result["data_sample"] = str(data)[:100] + "..." if len(str(data)) > 100 else str(data)
                except Exception as e:
                    result["error"] = f"JSON parse error: {str(e)}"
                    result["working"] = False
            
            results.append(result)
            
        except Exception as e:
            results.append({
                "endpoint": endpoint["name"],
                "status_code": None,
                "response_time": None,
                "working": False,
                "error": str(e)
            })
    
    # Calculate summary
    working_count = sum(1 for r in results if r["working"])
    success_rate = (working_count / len(results)) * 100 if results else 0
    
    api_results[api_name] = {
        "success_rate": f"{success_rate:.1f}%",
        "working_endpoints": working_count,
        "total_endpoints": len(results),
        "results": results
    }

def test_tweetscout_api():
    """Test the TweetScout API"""
    api_name = "TweetScout"
    logger.info(f"Testing {api_name} API...")
    
    if not TWEETSCOUT_API_KEY:
        api_results[api_name] = {
            "success_rate": "0%",
            "working_endpoints": 0,
            "total_endpoints": 0,
            "results": [],
            "error": "API key not set"
        }
        return
    
    endpoints = [
        # Twitter metrics
        {
            "name": "Twitter Metrics",
            "url": "https://api.tweetscout.io/api/v1/token/twitter/metrics",
            "method": "POST",
            "params": {
                "search_terms": ["Bitcoin Printer", "BRRR"],
                "time_window": "24h"
            },
            "headers": {"X-API-KEY": TWEETSCOUT_API_KEY}
        }
    ]
    
    results = []
    for endpoint in endpoints:
        try:
            start_time = time.time()
            
            if endpoint["method"] == "GET":
                response = requests.get(
                    endpoint["url"], 
                    params=endpoint["params"],
                    headers=endpoint["headers"],
                    timeout=10
                )
            else:  # POST
                response = requests.post(
                    endpoint["url"], 
                    json=endpoint["params"],
                    headers=endpoint["headers"],
                    timeout=10
                )
            
            elapsed = time.time() - start_time
            
            result = {
                "endpoint": endpoint["name"],
                "status_code": response.status_code,
                "response_time": f"{elapsed:.2f}s",
                "working": response.status_code == 200,
                "error": None if response.status_code == 200 else f"HTTP {response.status_code}"
            }
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    result["data_sample"] = str(data)[:100] + "..." if len(str(data)) > 100 else str(data)
                except Exception as e:
                    result["error"] = f"JSON parse error: {str(e)}"
                    result["working"] = False
            
            results.append(result)
            
        except Exception as e:
            results.append({
                "endpoint": endpoint["name"],
                "status_code": None,
                "response_time": None,
                "working": False,
                "error": str(e)
            })
    
    # Calculate summary
    working_count = sum(1 for r in results if r["working"])
    success_rate = (working_count / len(results)) * 100 if results else 0
    
    api_results[api_name] = {
        "success_rate": f"{success_rate:.1f}%",
        "working_endpoints": working_count,
        "total_endpoints": len(results),
        "results": results
    }

def test_telegram_api():
    """Test the Telegram API (basic check)"""
    api_name = "Telegram"
    logger.info(f"Testing {api_name} API...")
    
    if not TELEGRAM_BOT_TOKEN:
        api_results[api_name] = {
            "success_rate": "0%",
            "working_endpoints": 0,
            "total_endpoints": 0,
            "results": [],
            "error": "Bot token not set"
        }
        return
    
    endpoints = [
        # Bot info
        {
            "name": "Get Bot Info",
            "url": f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getMe",
            "method": "GET",
            "params": {},
            "headers": {}
        }
    ]
    
    results = []
    for endpoint in endpoints:
        try:
            start_time = time.time()
            
            if endpoint["method"] == "GET":
                response = requests.get(
                    endpoint["url"], 
                    params=endpoint["params"],
                    headers=endpoint["headers"],
                    timeout=10
                )
            else:  # POST
                response = requests.post(
                    endpoint["url"], 
                    json=endpoint["params"],
                    headers=endpoint["headers"],
                    timeout=10
                )
            
            elapsed = time.time() - start_time
            
            result = {
                "endpoint": endpoint["name"],
                "status_code": response.status_code,
                "response_time": f"{elapsed:.2f}s",
                "working": response.status_code == 200,
                "error": None if response.status_code == 200 else f"HTTP {response.status_code}"
            }
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    result["working"] = data.get("ok", False)
                    if not result["working"]:
                        result["error"] = f"API returned ok=false: {data.get('description', 'Unknown error')}"
                    result["data_sample"] = str(data)[:100] + "..." if len(str(data)) > 100 else str(data)
                except Exception as e:
                    result["error"] = f"JSON parse error: {str(e)}"
                    result["working"] = False
            
            results.append(result)
            
        except Exception as e:
            results.append({
                "endpoint": endpoint["name"],
                "status_code": None,
                "response_time": None,
                "working": False,
                "error": str(e)
            })
    
    # Calculate summary
    working_count = sum(1 for r in results if r["working"])
    success_rate = (working_count / len(results)) * 100 if results else 0
    
    api_results[api_name] = {
        "success_rate": f"{success_rate:.1f}%",
        "working_endpoints": working_count,
        "total_endpoints": len(results),
        "results": results
    }

def test_jupiter_api():
    """Test the Jupiter API"""
    api_name = "Jupiter"
    logger.info(f"Testing {api_name} API...")
    
    endpoints = [
        # Market tokens
        {
            "name": "Market Tokens",
            "url": "https://price.jup.ag/v4/market-tokens",
            "method": "GET",
            "params": {},
            "headers": {}
        },
        # Price
        {
            "name": "Token Price",
            "url": "https://price.jup.ag/v4/price",
            "method": "GET",
            "params": {"ids": TEST_TOKEN_ADDRESS},
            "headers": {}
        }
    ]
    
    results = []
    for endpoint in endpoints:
        try:
            start_time = time.time()
            
            if endpoint["method"] == "GET":
                response = requests.get(
                    endpoint["url"], 
                    params=endpoint["params"],
                    headers=endpoint["headers"],
                    timeout=10
                )
            else:  # POST
                response = requests.post(
                    endpoint["url"], 
                    json=endpoint["params"],
                    headers=endpoint["headers"],
                    timeout=10
                )
            
            elapsed = time.time() - start_time
            
            result = {
                "endpoint": endpoint["name"],
                "status_code": response.status_code,
                "response_time": f"{elapsed:.2f}s",
                "working": response.status_code == 200,
                "error": None if response.status_code == 200 else f"HTTP {response.status_code}"
            }
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    result["data_sample"] = str(data)[:100] + "..." if len(str(data)) > 100 else str(data)
                except Exception as e:
                    result["error"] = f"JSON parse error: {str(e)}"
                    result["working"] = False
            
            results.append(result)
            
        except Exception as e:
            results.append({
                "endpoint": endpoint["name"],
                "status_code": None,
                "response_time": None,
                "working": False,
                "error": str(e)
            })
    
    # Calculate summary
    working_count = sum(1 for r in results if r["working"])
    success_rate = (working_count / len(results)) * 100 if results else 0
    
    api_results[api_name] = {
        "success_rate": f"{success_rate:.1f}%",
        "working_endpoints": working_count,
        "total_endpoints": len(results),
        "results": results
    }

def run_all_tests():
    """Run all API tests"""
    # Test all APIs
    test_dexscreener_api()
    test_birdeye_api()
    test_solscan_api()
    test_tweetscout_api()
    test_telegram_api()
    test_jupiter_api()
    
    # Print summary
    logger.info("\n=== API TEST SUMMARY ===")
    for api_name, result in api_results.items():
        logger.info(f"{api_name} API: {result['success_rate']} ({result['working_endpoints']}/{result['total_endpoints']} endpoints working)")
        
        if result.get("error"):
            logger.info(f"  Error: {result['error']}")
            continue
            
        for endpoint_result in result["results"]:
            status = "✓" if endpoint_result["working"] else "✗"
            logger.info(f"  {status} {endpoint_result['endpoint']}: {endpoint_result.get('status_code', 'N/A')} ({endpoint_result.get('response_time', 'N/A')})")
            if not endpoint_result["working"] and endpoint_result.get("error"):
                logger.info(f"    Error: {endpoint_result['error']}")
    
    # Return overall summary
    return {
        "total_apis": len(api_results),
        "working_apis": sum(1 for api, result in api_results.items() if float(result["success_rate"].rstrip("%")) > 0),
        "detailed_results": api_results
    }

if __name__ == "__main__":
    run_all_tests()