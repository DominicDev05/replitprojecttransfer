#!/usr/bin/env python3
"""
API Diagnostic Tool

This script tests all API endpoints used by the system and generates a comprehensive report
of their status, response times, and any errors.
"""

import os
import time
import json
import asyncio
import logging
import aiohttp
from datetime import datetime
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("api_diagnostics")

# Test results
results = {
    "timestamp": datetime.now().isoformat(),
    "apis": {},
    "summary": {
        "total": 0,
        "success": 0,
        "failure": 0,
        "avg_response_time": 0,
    }
}

class ApiDiagnostics:
    def __init__(self):
        self.session = None
        
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30)
            )
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def test_birdeye_endpoints(self):
        """Test all BirdEye API endpoints"""
        api_name = "BirdEye"
        results["apis"][api_name] = {
            "endpoints": {},
            "summary": {
                "total": 0,
                "success": 0,
                "failure": 0,
                "avg_response_time": 0,
            }
        }
        
        # Get API key
        api_key = os.environ.get("BIRDEYE_API_KEY")
        if not api_key:
            results["apis"][api_name]["error"] = "BIRDEYE_API_KEY environment variable not found"
            return
        
        # Define endpoints to test
        endpoints = [
            {
                "name": "tokens/list",
                "url": "https://public-api.birdeye.so/defi/token_list?sort_by=v24hUSD&sort_type=desc&offset=0&limit=15",
                "method": "GET",
                "headers": {"X-API-KEY": api_key},
            },
            {
                "name": "token/price",
                "url": "https://public-api.birdeye.so/public/tokenPrice?address=So11111111111111111111111111111111111111112",
                "method": "GET",
                "headers": {"X-API-KEY": api_key},
            },
            {
                "name": "search",
                "url": "https://public-api.birdeye.so/public/search_token?address=sola",
                "method": "GET", 
                "headers": {"X-API-KEY": api_key},
            },
            {
                "name": "token/metadata",
                "url": "https://public-api.birdeye.so/public/tokenlist?list=customList&token_address=So11111111111111111111111111111111111111112",
                "method": "GET",
                "headers": {"X-API-KEY": api_key},
            },
            {
                "name": "token/pools",
                "url": "https://public-api.birdeye.so/defi/pools_info?address=So11111111111111111111111111111111111111112",
                "method": "GET", 
                "headers": {"X-API-KEY": api_key},
            },
        ]
        
        # Test each endpoint
        total_response_time = 0
        for endpoint in endpoints:
            await self.test_endpoint(api_name, endpoint)
            if "response_time" in results["apis"][api_name]["endpoints"][endpoint["name"]]:
                total_response_time += results["apis"][api_name]["endpoints"][endpoint["name"]]["response_time"]
        
        # Calculate summary
        results["apis"][api_name]["summary"]["total"] = len(endpoints)
        if results["apis"][api_name]["summary"]["total"] > 0:
            results["apis"][api_name]["summary"]["avg_response_time"] = total_response_time / results["apis"][api_name]["summary"]["total"]
    
    async def test_solscan_endpoints(self):
        """Test all Solscan API endpoints"""
        api_name = "Solscan"
        results["apis"][api_name] = {
            "endpoints": {},
            "summary": {
                "total": 0,
                "success": 0,
                "failure": 0,
                "avg_response_time": 0,
            }
        }
        
        # Get API key
        api_key = os.environ.get("SOLSCAN_API_KEY")
        headers = {"Accept": "application/json"}
        if api_key:
            headers["token"] = api_key
        
        # Define endpoints to test
        endpoints = [
            {
                "name": "token/metadata",
                "url": "https://public-api.solscan.io/token/meta?tokenAddress=So11111111111111111111111111111111111111112",
                "method": "GET",
                "headers": headers,
            },
            {
                "name": "token/holders",
                "url": "https://public-api.solscan.io/token/holders?tokenAddress=So11111111111111111111111111111111111111112&limit=10&offset=0",
                "method": "GET",
                "headers": headers,
            },
            {
                "name": "account/tokens",
                "url": "https://public-api.solscan.io/account/tokens?account=2wmVCSfPxGPjrnMMn7rchp4uaeoTqN39mXFC2zhPdri9",
                "method": "GET",
                "headers": headers,
            },
            {
                "name": "market/token",
                "url": "https://public-api.solscan.io/market/token/So11111111111111111111111111111111111111112",
                "method": "GET",
                "headers": headers,
            },
        ]
        
        # Test each endpoint
        total_response_time = 0
        for endpoint in endpoints:
            await self.test_endpoint(api_name, endpoint)
            if "response_time" in results["apis"][api_name]["endpoints"][endpoint["name"]]:
                total_response_time += results["apis"][api_name]["endpoints"][endpoint["name"]]["response_time"]
        
        # Calculate summary
        results["apis"][api_name]["summary"]["total"] = len(endpoints)
        if results["apis"][api_name]["summary"]["total"] > 0:
            results["apis"][api_name]["summary"]["avg_response_time"] = total_response_time / results["apis"][api_name]["summary"]["total"]
    
    async def test_helius_endpoints(self):
        """Test all Helius API endpoints"""
        api_name = "Helius"
        results["apis"][api_name] = {
            "endpoints": {},
            "summary": {
                "total": 0,
                "success": 0,
                "failure": 0,
                "avg_response_time": 0,
            }
        }
        
        # Get API key
        api_key = os.environ.get("HELIUS_API_KEY")
        if not api_key:
            results["apis"][api_name]["error"] = "HELIUS_API_KEY environment variable not found"
            return
        
        # Define endpoints to test
        endpoints = [
            {
                "name": "token/balances",
                "url": f"https://api.helius.xyz/v0/addresses/2wmVCSfPxGPjrnMMn7rchp4uaeoTqN39mXFC2zhPdri9/balances?api-key={api_key}",
                "method": "GET",
            },
            {
                "name": "token/metadata",
                "url": f"https://api.helius.xyz/v0/tokens/metadata?api-key={api_key}",
                "method": "POST",
                "json": {"mintAccounts": ["So11111111111111111111111111111111111111112"]},
            },
            {
                "name": "transactions/history",
                "url": f"https://api.helius.xyz/v0/addresses/2wmVCSfPxGPjrnMMn7rchp4uaeoTqN39mXFC2zhPdri9/transactions?api-key={api_key}",
                "method": "GET",
            }
        ]
        
        # Test each endpoint
        total_response_time = 0
        for endpoint in endpoints:
            await self.test_endpoint(api_name, endpoint)
            if "response_time" in results["apis"][api_name]["endpoints"][endpoint["name"]]:
                total_response_time += results["apis"][api_name]["endpoints"][endpoint["name"]]["response_time"]
        
        # Calculate summary
        results["apis"][api_name]["summary"]["total"] = len(endpoints)
        if results["apis"][api_name]["summary"]["total"] > 0:
            results["apis"][api_name]["summary"]["avg_response_time"] = total_response_time / results["apis"][api_name]["summary"]["total"]
    
    async def test_dexscreener_endpoints(self):
        """Test all DexScreener API endpoints"""
        api_name = "DexScreener"
        results["apis"][api_name] = {
            "endpoints": {},
            "summary": {
                "total": 0,
                "success": 0,
                "failure": 0,
                "avg_response_time": 0,
            }
        }
        
        # Define endpoints to test
        endpoints = [
            {
                "name": "tokens/search",
                "url": "https://api.dexscreener.io/latest/dex/search?q=sol",
                "method": "GET",
            },
            {
                "name": "tokens/recent",
                "url": "https://api.dexscreener.io/latest/dex/tokens/solana/recent",
                "method": "GET",
            },
            {
                "name": "tokens/trending",
                "url": "https://api.dexscreener.io/latest/dex/tokens/solana/trending",
                "method": "GET",
            },
            {
                "name": "pairs/solana",
                "url": "https://api.dexscreener.io/latest/dex/pairs/solana/raydium",
                "method": "GET",
            },
        ]
        
        # Test each endpoint
        total_response_time = 0
        for endpoint in endpoints:
            await self.test_endpoint(api_name, endpoint)
            if "response_time" in results["apis"][api_name]["endpoints"][endpoint["name"]]:
                total_response_time += results["apis"][api_name]["endpoints"][endpoint["name"]]["response_time"]
        
        # Calculate summary
        results["apis"][api_name]["summary"]["total"] = len(endpoints)
        if results["apis"][api_name]["summary"]["total"] > 0:
            results["apis"][api_name]["summary"]["avg_response_time"] = total_response_time / results["apis"][api_name]["summary"]["total"]
    
    async def test_jupiter_endpoints(self):
        """Test all Jupiter API endpoints"""
        api_name = "Jupiter"
        results["apis"][api_name] = {
            "endpoints": {},
            "summary": {
                "total": 0,
                "success": 0,
                "failure": 0,
                "avg_response_time": 0,
            }
        }
        
        # Define endpoints to test
        endpoints = [
            {
                "name": "token/list",
                "url": "https://token.jup.ag/all",
                "method": "GET",
            },
            {
                "name": "price",
                "url": "https://price.jup.ag/v4/price?ids=So11111111111111111111111111111111111111112",
                "method": "GET",
            },
            {
                "name": "quote",
                "url": "https://quote-api.jup.ag/v6/quote?inputMint=So11111111111111111111111111111111111111112&outputMint=EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v&amount=10000000&slippageBps=50",
                "method": "GET",
            },
        ]
        
        # Test each endpoint
        total_response_time = 0
        for endpoint in endpoints:
            await self.test_endpoint(api_name, endpoint)
            if "response_time" in results["apis"][api_name]["endpoints"][endpoint["name"]]:
                total_response_time += results["apis"][api_name]["endpoints"][endpoint["name"]]["response_time"]
        
        # Calculate summary
        results["apis"][api_name]["summary"]["total"] = len(endpoints)
        if results["apis"][api_name]["summary"]["total"] > 0:
            results["apis"][api_name]["summary"]["avg_response_time"] = total_response_time / results["apis"][api_name]["summary"]["total"]
    
    async def test_endpoint(self, api_name: str, endpoint: Dict[str, Any]):
        """Test a specific API endpoint"""
        endpoint_name = endpoint["name"]
        results["apis"][api_name]["endpoints"][endpoint_name] = {}
        
        await self.ensure_session()
        
        try:
            start_time = time.time()
            
            if endpoint["method"] == "GET":
                async with self.session.get(
                    endpoint["url"], 
                    headers=endpoint.get("headers", {}),
                    timeout=20
                ) as response:
                    response_time = time.time() - start_time
                    status_code = response.status
                    try:
                        response_json = await response.json()
                    except:
                        response_json = None
            elif endpoint["method"] == "POST":
                async with self.session.post(
                    endpoint["url"], 
                    headers=endpoint.get("headers", {}),
                    json=endpoint.get("json", {}),
                    timeout=20
                ) as response:
                    response_time = time.time() - start_time
                    status_code = response.status
                    try:
                        response_json = await response.json()
                    except:
                        response_json = None
            
            # Record results
            results["apis"][api_name]["endpoints"][endpoint_name] = {
                "status_code": status_code,
                "response_time": response_time,
                "success": 200 <= status_code < 300,
            }
            
            if status_code >= 400:
                results["apis"][api_name]["endpoints"][endpoint_name]["error"] = f"HTTP {status_code}"
                if response_json and isinstance(response_json, dict) and "error" in response_json:
                    results["apis"][api_name]["endpoints"][endpoint_name]["error_details"] = response_json["error"]
            
            # Update summary
            results["apis"][api_name]["summary"]["total"] += 1
            if results["apis"][api_name]["endpoints"][endpoint_name]["success"]:
                results["apis"][api_name]["summary"]["success"] += 1
            else:
                results["apis"][api_name]["summary"]["failure"] += 1
            
            logger.info(f"Tested {api_name} - {endpoint_name}: {'SUCCESS' if results['apis'][api_name]['endpoints'][endpoint_name]['success'] else 'FAILURE'} ({status_code}) in {response_time:.2f}s")
            
        except Exception as e:
            results["apis"][api_name]["endpoints"][endpoint_name] = {
                "success": False,
                "error": str(e),
                "response_time": time.time() - start_time,
            }
            
            # Update summary
            results["apis"][api_name]["summary"]["total"] += 1
            results["apis"][api_name]["summary"]["failure"] += 1
            
            logger.error(f"Error testing {api_name} - {endpoint_name}: {e}")
    
    async def run_tests(self):
        """Run all API tests"""
        logger.info("Starting API diagnostics...")
        
        await self.ensure_session()
        
        # Test all APIs
        await self.test_birdeye_endpoints()
        await self.test_solscan_endpoints()
        await self.test_helius_endpoints()
        await self.test_dexscreener_endpoints()
        await self.test_jupiter_endpoints()
        
        # Calculate overall summary
        total_endpoints = 0
        total_success = 0
        total_failure = 0
        total_response_time = 0
        
        for api_name, api_data in results["apis"].items():
            if "summary" in api_data:
                total_endpoints += api_data["summary"]["total"]
                total_success += api_data["summary"]["success"]
                total_failure += api_data["summary"]["failure"]
                total_response_time += api_data["summary"]["avg_response_time"] * api_data["summary"]["total"]
        
        results["summary"]["total"] = total_endpoints
        results["summary"]["success"] = total_success
        results["summary"]["failure"] = total_failure
        if total_endpoints > 0:
            results["summary"]["avg_response_time"] = total_response_time / total_endpoints
        
        # Save results to file
        with open("api_diagnostic_results.json", "w") as f:
            json.dump(results, f, indent=2)
        
        logger.info(f"API diagnostics completed. Success rate: {total_success}/{total_endpoints} ({total_success/total_endpoints*100:.2f}%)")
        
        await self.close()

async def main():
    diagnostics = ApiDiagnostics()
    await diagnostics.run_tests()
    
    # Print summary
    print("\n==== API DIAGNOSTICS SUMMARY ====")
    print(f"Timestamp: {results['timestamp']}")
    print(f"Total endpoints: {results['summary']['total']}")
    print(f"Success: {results['summary']['success']} ({results['summary']['success']/results['summary']['total']*100:.2f}%)")
    print(f"Failure: {results['summary']['failure']} ({results['summary']['failure']/results['summary']['total']*100:.2f}%)")
    print(f"Average response time: {results['summary']['avg_response_time']:.2f}s")
    print("\n")
    
    # Print failures
    print("==== API FAILURES ====")
    failures = []
    for api_name, api_data in results["apis"].items():
        for endpoint_name, endpoint_data in api_data.get("endpoints", {}).items():
            if not endpoint_data.get("success", False):
                failures.append({
                    "api": api_name,
                    "endpoint": endpoint_name,
                    "error": endpoint_data.get("error", "Unknown error"),
                    "status_code": endpoint_data.get("status_code", None),
                })
    
    if failures:
        for failure in failures:
            status_code = f" (HTTP {failure['status_code']})" if failure["status_code"] else ""
            print(f"{failure['api']} - {failure['endpoint']}: {failure['error']}{status_code}")
    else:
        print("No failures detected!")

if __name__ == "__main__":
    asyncio.run(main())