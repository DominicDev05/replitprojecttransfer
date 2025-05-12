#!/usr/bin/env python3
"""
API Diagnostics

This script diagnoses API issues and provides solutions to improve reliability.
"""

import os
import sys
import json
import time
import logging
import asyncio
import aiohttp
from typing import Dict, Any, List, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/api_diagnostics.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)
os.makedirs("api_cache", exist_ok=True)

# API keys
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "")
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY", "")
HELIUS_API_KEY = os.environ.get("HELIUS_API_KEY", "")
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY", "")

class ApiDiagnostics:
    """
    Diagnoses API issues and provides solutions to improve reliability
    """
    
    def __init__(self):
        """Initialize the API diagnostics"""
        self.session = None
        self.results = {
            "timestamp": time.time(),
            "birdeye": {"status": "unknown", "details": {}},
            "solscan": {"status": "unknown", "details": {}},
            "dexscreener": {"status": "unknown", "details": {}},
            "helius": {"status": "unknown", "details": {}},
            "jupiter": {"status": "unknown", "details": {}}
        }
        
        # Headers for browser-like requests
        self.browser_headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Referer": "https://dexscreener.com/",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-Dest": "empty"
        }
    
    async def ensure_session(self) -> aiohttp.ClientSession:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            # Create a session with increased timeout and connection limit
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                connector=aiohttp.TCPConnector(limit=20, ssl=False)
            )
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    async def diagnose_birdeye(self):
        """Diagnose BirdEye API issues"""
        logger.info("Diagnosing BirdEye API...")
        
        session = await self.ensure_session()
        
        # Test various BirdEye endpoints
        endpoints = [
            {
                "name": "v2/trending",
                "url": "https://public-api.birdeye.so/public/v2/trending",
                "headers": {"X-API-KEY": BIRDEYE_API_KEY},
                "params": {"include_buys": "true", "include_sells": "true"}
            },
            {
                "name": "v1/trending",
                "url": "https://public-api.birdeye.so/public/tokenlist/trending_sol",
                "headers": {"X-API-KEY": BIRDEYE_API_KEY},
                "params": {}
            },
            {
                "name": "v1/defi/history",
                "url": "https://public-api.birdeye.so/public/defi/history",
                "headers": {"X-API-KEY": BIRDEYE_API_KEY},
                "params": {"type": "solana"}
            },
            {
                "name": "browser_trending",
                "url": "https://public-api.birdeye.so/defi/trending_tokens",
                "headers": {
                    **self.browser_headers,
                    "X-API-KEY": BIRDEYE_API_KEY
                },
                "params": {}
            }
        ]
        
        endpoint_results = []
        
        for endpoint in endpoints:
            logger.info(f"Testing BirdEye endpoint: {endpoint['name']}")
            
            try:
                async with session.get(
                    endpoint["url"],
                    headers=endpoint["headers"],
                    params=endpoint["params"],
                    timeout=20
                ) as response:
                    status = response.status
                    
                    # Get response text up to 1000 chars
                    text = await response.text()
                    text = text[:1000] + "..." if len(text) > 1000 else text
                    
                    # Try to parse JSON
                    json_data = None
                    try:
                        json_data = await response.json()
                    except Exception:
                        pass
                    
                    endpoint_result = {
                        "endpoint": endpoint["name"],
                        "status": status,
                        "text": text,
                        "json": json_data is not None,
                        "success": status == 200 and json_data is not None
                    }
                    
                    endpoint_results.append(endpoint_result)
                    
                    if endpoint_result["success"]:
                        logger.info(f"BirdEye endpoint {endpoint['name']} is working")
                    else:
                        logger.warning(f"BirdEye endpoint {endpoint['name']} failed with status {status}")
            except Exception as e:
                logger.error(f"Error testing BirdEye endpoint {endpoint['name']}: {str(e)}")
                
                endpoint_results.append({
                    "endpoint": endpoint["name"],
                    "status": "error",
                    "text": str(e),
                    "json": False,
                    "success": False
                })
        
        # Check if any endpoint is working
        working_endpoints = [r for r in endpoint_results if r["success"]]
        
        if working_endpoints:
            self.results["birdeye"]["status"] = "working"
            self.results["birdeye"]["details"] = {
                "working_endpoints": [r["endpoint"] for r in working_endpoints],
                "failed_endpoints": [r["endpoint"] for r in endpoint_results if not r["success"]]
            }
            
            # Cache a working response for fallback
            for r in working_endpoints:
                if r["json"]:
                    with open(f"api_cache/birdeye_{r['endpoint']}.json", "w") as f:
                        f.write(r["text"])
                    
                    logger.info(f"Cached working response from BirdEye endpoint {r['endpoint']}")
        else:
            self.results["birdeye"]["status"] = "failing"
            self.results["birdeye"]["details"] = {
                "endpoints_tested": len(endpoint_results),
                "all_failing": True,
                "errors": [
                    {"endpoint": r["endpoint"], "status": r["status"], "text": r["text"][:100]}
                    for r in endpoint_results
                ]
            }
        
        # Specific diagnosis and recommendations
        if self.results["birdeye"]["status"] == "failing":
            self.results["birdeye"]["diagnosis"] = "All BirdEye endpoints are failing"
            self.results["birdeye"]["recommendations"] = [
                "Check if your BirdEye API key is valid",
                "Try using browser-like headers to bypass rate limiting",
                "Implement fallback to cached responses",
                "Use DexScreener as primary source and BirdEye as fallback"
            ]
        else:
            self.results["birdeye"]["diagnosis"] = "Some BirdEye endpoints are working"
            self.results["birdeye"]["recommendations"] = [
                f"Use these working endpoints: {', '.join(self.results['birdeye']['details']['working_endpoints'])}",
                "Add retry logic with exponential backoff for failed requests",
                "Implement circuit breaker to prevent cascading failures"
            ]
    
    async def diagnose_solscan(self):
        """Diagnose SolScan API issues"""
        logger.info("Diagnosing SolScan API...")
        
        session = await self.ensure_session()
        
        # Test various SolScan endpoints
        endpoints = [
            {
                "name": "token/list",
                "url": "https://api.solscan.io/token/list",
                "headers": self.browser_headers.copy(),
                "params": {
                    "sortBy": "created",
                    "direction": "desc",
                    "limit": 10,
                    "offset": 0
                }
            },
            {
                "name": "market/token/SOL",
                "url": "https://api.solscan.io/market/token/SOL",
                "headers": self.browser_headers.copy(),
                "params": {}
            },
            {
                "name": "browser_token_list",
                "url": "https://api.solscan.io/token/list",
                "headers": {
                    **self.browser_headers,
                    "Origin": "https://solscan.io",
                    "Referer": "https://solscan.io/"
                },
                "params": {
                    "sortBy": "created",
                    "direction": "desc",
                    "limit": 10,
                    "offset": 0
                }
            }
        ]
        
        # Add API key to headers if available
        if SOLSCAN_API_KEY:
            for endpoint in endpoints:
                endpoint["headers"]["Authorization"] = f"Bearer {SOLSCAN_API_KEY}"
        
        endpoint_results = []
        
        for endpoint in endpoints:
            logger.info(f"Testing SolScan endpoint: {endpoint['name']}")
            
            try:
                async with session.get(
                    endpoint["url"],
                    headers=endpoint["headers"],
                    params=endpoint["params"],
                    timeout=20
                ) as response:
                    status = response.status
                    
                    # Get response text up to 1000 chars
                    text = await response.text()
                    text = text[:1000] + "..." if len(text) > 1000 else text
                    
                    # Try to parse JSON
                    json_data = None
                    try:
                        json_data = await response.json()
                    except Exception:
                        pass
                    
                    endpoint_result = {
                        "endpoint": endpoint["name"],
                        "status": status,
                        "text": text,
                        "json": json_data is not None,
                        "success": status == 200 and json_data is not None
                    }
                    
                    endpoint_results.append(endpoint_result)
                    
                    if endpoint_result["success"]:
                        logger.info(f"SolScan endpoint {endpoint['name']} is working")
                        
                        # Cache working response
                        with open(f"api_cache/solscan_{endpoint['name']}.json", "w") as f:
                            f.write(text)
                        
                        logger.info(f"Cached working response from SolScan endpoint {endpoint['name']}")
                    else:
                        logger.warning(f"SolScan endpoint {endpoint['name']} failed with status {status}")
            except Exception as e:
                logger.error(f"Error testing SolScan endpoint {endpoint['name']}: {str(e)}")
                
                endpoint_results.append({
                    "endpoint": endpoint["name"],
                    "status": "error",
                    "text": str(e),
                    "json": False,
                    "success": False
                })
        
        # Check if any endpoint is working
        working_endpoints = [r for r in endpoint_results if r["success"]]
        
        if working_endpoints:
            self.results["solscan"]["status"] = "working"
            self.results["solscan"]["details"] = {
                "working_endpoints": [r["endpoint"] for r in working_endpoints],
                "failed_endpoints": [r["endpoint"] for r in endpoint_results if not r["success"]]
            }
        else:
            self.results["solscan"]["status"] = "failing"
            self.results["solscan"]["details"] = {
                "endpoints_tested": len(endpoint_results),
                "all_failing": True,
                "errors": [
                    {"endpoint": r["endpoint"], "status": r["status"], "text": r["text"][:100]}
                    for r in endpoint_results
                ],
                "cloudflare_detected": any("cloudflare" in r["text"].lower() for r in endpoint_results)
            }
        
        # Specific diagnosis and recommendations
        if self.results["solscan"]["status"] == "failing":
            cloudflare_detected = self.results["solscan"]["details"].get("cloudflare_detected", False)
            
            if cloudflare_detected:
                self.results["solscan"]["diagnosis"] = "SolScan API is blocked by Cloudflare protection"
                self.results["solscan"]["recommendations"] = [
                    "Use browser-like headers with randomized User-Agent",
                    "Add small random delays between requests to avoid rate limiting",
                    "Implement IP rotation if possible",
                    "Implement fallback to cached responses",
                    "Use DexScreener or Helius as alternative sources"
                ]
            else:
                self.results["solscan"]["diagnosis"] = "All SolScan endpoints are failing"
                self.results["solscan"]["recommendations"] = [
                    "Check if your SolScan API key is valid",
                    "Try using browser-like headers to bypass rate limiting",
                    "Implement fallback to cached responses",
                    "Use DexScreener as primary source and SolScan as fallback"
                ]
        else:
            self.results["solscan"]["diagnosis"] = "Some SolScan endpoints are working"
            self.results["solscan"]["recommendations"] = [
                f"Use these working endpoints: {', '.join(self.results['solscan']['details']['working_endpoints'])}",
                "Add retry logic with exponential backoff for failed requests",
                "Implement circuit breaker to prevent cascading failures"
            ]
    
    async def diagnose_dexscreener(self):
        """Diagnose DexScreener API issues"""
        logger.info("Diagnosing DexScreener API...")
        
        session = await self.ensure_session()
        
        # Test various DexScreener endpoints
        endpoints = [
            {
                "name": "tokens/solana",
                "url": "https://api.dexscreener.com/latest/dex/tokens/solana",
                "headers": self.browser_headers.copy(),
                "params": {}
            },
            {
                "name": "search?q=solana",
                "url": "https://api.dexscreener.com/latest/dex/search",
                "headers": self.browser_headers.copy(),
                "params": {"q": "solana"}
            },
            {
                "name": "tokens/WiF3HeWBgXYLYSXcema8J8U2qKwU2wiZ8nB7PGqhqyk",
                "url": "https://api.dexscreener.com/latest/dex/tokens/WiF3HeWBgXYLYSXcema8J8U2qKwU2wiZ8nB7PGqhqyk",
                "headers": self.browser_headers.copy(),
                "params": {}
            }
        ]
        
        endpoint_results = []
        
        for endpoint in endpoints:
            logger.info(f"Testing DexScreener endpoint: {endpoint['name']}")
            
            try:
                async with session.get(
                    endpoint["url"],
                    headers=endpoint["headers"],
                    params=endpoint["params"],
                    timeout=20
                ) as response:
                    status = response.status
                    
                    # Get response text up to 1000 chars
                    text = await response.text()
                    text = text[:1000] + "..." if len(text) > 1000 else text
                    
                    # Try to parse JSON
                    json_data = None
                    try:
                        json_data = await response.json()
                    except Exception:
                        pass
                    
                    endpoint_result = {
                        "endpoint": endpoint["name"],
                        "status": status,
                        "text": text,
                        "json": json_data is not None,
                        "success": status == 200 and json_data is not None
                    }
                    
                    endpoint_results.append(endpoint_result)
                    
                    if endpoint_result["success"]:
                        logger.info(f"DexScreener endpoint {endpoint['name']} is working")
                        
                        # Cache working response
                        with open(f"api_cache/dexscreener_{endpoint['name'].replace('?', '_').replace('/', '_')}.json", "w") as f:
                            f.write(text)
                        
                        logger.info(f"Cached working response from DexScreener endpoint {endpoint['name']}")
                    else:
                        logger.warning(f"DexScreener endpoint {endpoint['name']} failed with status {status}")
            except Exception as e:
                logger.error(f"Error testing DexScreener endpoint {endpoint['name']}: {str(e)}")
                
                endpoint_results.append({
                    "endpoint": endpoint["name"],
                    "status": "error",
                    "text": str(e),
                    "json": False,
                    "success": False
                })
        
        # Check if any endpoint is working
        working_endpoints = [r for r in endpoint_results if r["success"]]
        
        if working_endpoints:
            self.results["dexscreener"]["status"] = "working"
            self.results["dexscreener"]["details"] = {
                "working_endpoints": [r["endpoint"] for r in working_endpoints],
                "failed_endpoints": [r["endpoint"] for r in endpoint_results if not r["success"]]
            }
        else:
            self.results["dexscreener"]["status"] = "failing"
            self.results["dexscreener"]["details"] = {
                "endpoints_tested": len(endpoint_results),
                "all_failing": True,
                "errors": [
                    {"endpoint": r["endpoint"], "status": r["status"], "text": r["text"][:100]}
                    for r in endpoint_results
                ]
            }
        
        # Specific diagnosis and recommendations
        if self.results["dexscreener"]["status"] == "failing":
            self.results["dexscreener"]["diagnosis"] = "All DexScreener endpoints are failing"
            self.results["dexscreener"]["recommendations"] = [
                "Try using browser-like headers to bypass rate limiting",
                "Add small random delays between requests",
                "Implement fallback to cached responses",
                "Use BirdEye or Helius as alternative sources"
            ]
        else:
            self.results["dexscreener"]["diagnosis"] = "DexScreener API is working normally"
            self.results["dexscreener"]["recommendations"] = [
                "Continue using DexScreener as primary discovery source",
                "Add retry logic with exponential backoff for occasional failures",
                "Use keywords that consistently return results: solana, bonk, wif, etc."
            ]
    
    async def diagnose_helius(self):
        """Diagnose Helius API issues"""
        logger.info("Diagnosing Helius API...")
        
        if not HELIUS_API_KEY:
            logger.warning("Helius API key not set, skipping diagnosis")
            self.results["helius"]["status"] = "unknown"
            self.results["helius"]["details"] = {"error": "API key not set"}
            return
        
        session = await self.ensure_session()
        
        # Test various Helius endpoints
        endpoints = [
            {
                "name": "v0/addresses",
                "url": "https://api.helius.xyz/v0/addresses/EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v/balances",
                "headers": self.browser_headers.copy(),
                "params": {"api-key": HELIUS_API_KEY}
            },
            {
                "name": "v0/tokens",
                "url": "https://api.helius.xyz/v0/tokens/metadata",
                "headers": self.browser_headers.copy(),
                "params": {
                    "api-key": HELIUS_API_KEY,
                    "mintAccounts": ["EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"]
                }
            },
            {
                "name": "v0/token-activity",
                "url": "https://api.helius.xyz/v0/token-activity",
                "headers": self.browser_headers.copy(),
                "params": {"api-key": HELIUS_API_KEY}
            },
            {
                "name": "v0/transactions",
                "url": "https://api.helius.xyz/v0/transactions",
                "headers": self.browser_headers.copy(),
                "params": {
                    "api-key": HELIUS_API_KEY,
                    "limit": 5
                }
            }
        ]
        
        endpoint_results = []
        
        for endpoint in endpoints:
            logger.info(f"Testing Helius endpoint: {endpoint['name']}")
            
            try:
                async with session.get(
                    endpoint["url"],
                    headers=endpoint["headers"],
                    params=endpoint["params"],
                    timeout=20
                ) as response:
                    status = response.status
                    
                    # Get response text up to 1000 chars
                    text = await response.text()
                    text = text[:1000] + "..." if len(text) > 1000 else text
                    
                    # Try to parse JSON
                    json_data = None
                    try:
                        json_data = await response.json()
                    except Exception:
                        pass
                    
                    endpoint_result = {
                        "endpoint": endpoint["name"],
                        "status": status,
                        "text": text,
                        "json": json_data is not None,
                        "success": status == 200 and json_data is not None
                    }
                    
                    endpoint_results.append(endpoint_result)
                    
                    if endpoint_result["success"]:
                        logger.info(f"Helius endpoint {endpoint['name']} is working")
                        
                        # Cache working response
                        with open(f"api_cache/helius_{endpoint['name'].replace('/', '_')}.json", "w") as f:
                            f.write(text)
                        
                        logger.info(f"Cached working response from Helius endpoint {endpoint['name']}")
                    else:
                        logger.warning(f"Helius endpoint {endpoint['name']} failed with status {status}")
            except Exception as e:
                logger.error(f"Error testing Helius endpoint {endpoint['name']}: {str(e)}")
                
                endpoint_results.append({
                    "endpoint": endpoint["name"],
                    "status": "error",
                    "text": str(e),
                    "json": False,
                    "success": False
                })
        
        # Check if any endpoint is working
        working_endpoints = [r for r in endpoint_results if r["success"]]
        
        if working_endpoints:
            self.results["helius"]["status"] = "working"
            self.results["helius"]["details"] = {
                "working_endpoints": [r["endpoint"] for r in working_endpoints],
                "failed_endpoints": [r["endpoint"] for r in endpoint_results if not r["success"]]
            }
        else:
            self.results["helius"]["status"] = "failing"
            self.results["helius"]["details"] = {
                "endpoints_tested": len(endpoint_results),
                "all_failing": True,
                "errors": [
                    {"endpoint": r["endpoint"], "status": r["status"], "text": r["text"][:100]}
                    for r in endpoint_results
                ]
            }
        
        # Specific diagnosis and recommendations
        if self.results["helius"]["status"] == "failing":
            # Check if error is due to invalid API key
            api_key_invalid = any("API key" in r["text"] or "api key" in r["text"].lower() for r in endpoint_results)
            
            if api_key_invalid:
                self.results["helius"]["diagnosis"] = "Helius API key appears to be invalid"
                self.results["helius"]["recommendations"] = [
                    "Check your Helius API key and regenerate if necessary",
                    "Verify API key format and make sure it's correctly set in the environment",
                    "Use DexScreener and BirdEye as alternative sources"
                ]
            else:
                self.results["helius"]["diagnosis"] = "All Helius endpoints are failing"
                self.results["helius"]["recommendations"] = [
                    "Check for Helius API endpoint changes or deprecations",
                    "Verify your account is active and has sufficient credits",
                    "Implement fallback to other data sources"
                ]
        else:
            self.results["helius"]["diagnosis"] = "Some Helius endpoints are working"
            self.results["helius"]["recommendations"] = [
                f"Use these working endpoints: {', '.join(self.results['helius']['details']['working_endpoints'])}",
                "Add retry logic with exponential backoff for failed requests"
            ]
    
    async def diagnose_jupiter(self):
        """Diagnose Jupiter API issues"""
        logger.info("Diagnosing Jupiter API...")
        
        session = await self.ensure_session()
        
        # Test various Jupiter endpoints
        endpoints = [
            {
                "name": "v4/tokens",
                "url": "https://jupiter.genesysgo.net/v4/tokens",
                "headers": self.browser_headers.copy(),
                "params": {}
            },
            {
                "name": "v4/price",
                "url": "https://price.jup.ag/v4/price",
                "headers": self.browser_headers.copy(),
                "params": {"ids": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"}
            },
            {
                "name": "v6/quote",
                "url": "https://quote-api.jup.ag/v6/quote",
                "headers": self.browser_headers.copy(),
                "params": {
                    "inputMint": "So11111111111111111111111111111111111111112",
                    "outputMint": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
                    "amount": "1000000"
                }
            }
        ]
        
        endpoint_results = []
        
        for endpoint in endpoints:
            logger.info(f"Testing Jupiter endpoint: {endpoint['name']}")
            
            try:
                async with session.get(
                    endpoint["url"],
                    headers=endpoint["headers"],
                    params=endpoint["params"],
                    timeout=20
                ) as response:
                    status = response.status
                    
                    # Get response text up to 1000 chars
                    text = await response.text()
                    text = text[:1000] + "..." if len(text) > 1000 else text
                    
                    # Try to parse JSON
                    json_data = None
                    try:
                        json_data = await response.json()
                    except Exception:
                        pass
                    
                    endpoint_result = {
                        "endpoint": endpoint["name"],
                        "status": status,
                        "text": text,
                        "json": json_data is not None,
                        "success": status == 200 and json_data is not None
                    }
                    
                    endpoint_results.append(endpoint_result)
                    
                    if endpoint_result["success"]:
                        logger.info(f"Jupiter endpoint {endpoint['name']} is working")
                        
                        # Cache working response
                        with open(f"api_cache/jupiter_{endpoint['name'].replace('/', '_')}.json", "w") as f:
                            f.write(text)
                        
                        logger.info(f"Cached working response from Jupiter endpoint {endpoint['name']}")
                    else:
                        logger.warning(f"Jupiter endpoint {endpoint['name']} failed with status {status}")
            except Exception as e:
                logger.error(f"Error testing Jupiter endpoint {endpoint['name']}: {str(e)}")
                
                endpoint_results.append({
                    "endpoint": endpoint["name"],
                    "status": "error",
                    "text": str(e),
                    "json": False,
                    "success": False
                })
        
        # Check if any endpoint is working
        working_endpoints = [r for r in endpoint_results if r["success"]]
        
        if working_endpoints:
            self.results["jupiter"]["status"] = "working"
            self.results["jupiter"]["details"] = {
                "working_endpoints": [r["endpoint"] for r in working_endpoints],
                "failed_endpoints": [r["endpoint"] for r in endpoint_results if not r["success"]]
            }
        else:
            self.results["jupiter"]["status"] = "failing"
            self.results["jupiter"]["details"] = {
                "endpoints_tested": len(endpoint_results),
                "all_failing": True,
                "errors": [
                    {"endpoint": r["endpoint"], "status": r["status"], "text": r["text"][:100]}
                    for r in endpoint_results
                ]
            }
        
        # Specific diagnosis and recommendations
        if self.results["jupiter"]["status"] == "failing":
            self.results["jupiter"]["diagnosis"] = "All Jupiter endpoints are failing"
            self.results["jupiter"]["recommendations"] = [
                "Jupiter API might be experiencing an outage",
                "Check Jupiter API documentation for changes to endpoints",
                "Use BirdEye, DexScreener, or Helius as alternative sources"
            ]
        else:
            self.results["jupiter"]["diagnosis"] = "Some Jupiter endpoints are working"
            self.results["jupiter"]["recommendations"] = [
                f"Use these working endpoints: {', '.join(self.results['jupiter']['details']['working_endpoints'])}",
                "Add retry logic with exponential backoff for failed requests",
                "Consider using Jupiter for price and token metadata retrieval"
            ]
    
    async def diagnose_all(self):
        """Run diagnostics on all APIs"""
        logger.info("Running diagnostics on all APIs")
        
        # Run diagnostics in parallel
        await asyncio.gather(
            self.diagnose_birdeye(),
            self.diagnose_solscan(),
            self.diagnose_dexscreener(),
            self.diagnose_helius(),
            self.diagnose_jupiter()
        )
        
        # Add overall status
        self.results["overall"] = {
            "working_apis": [
                api for api, data in self.results.items()
                if api != "timestamp" and api != "overall" and data["status"] == "working"
            ],
            "failing_apis": [
                api for api, data in self.results.items()
                if api != "timestamp" and api != "overall" and data["status"] == "failing"
            ],
            "unknown_apis": [
                api for api, data in self.results.items()
                if api != "timestamp" and api != "overall" and data["status"] == "unknown"
            ]
        }
        
        # Add overall recommendations
        self.results["overall"]["recommendations"] = []
        
        if self.results["overall"]["failing_apis"]:
            self.results["overall"]["status"] = "degraded"
            self.results["overall"]["recommendations"].append(
                f"Configure fallbacks for failing APIs: {', '.join(self.results['overall']['failing_apis'])}"
            )
        elif self.results["overall"]["unknown_apis"] and not self.results["overall"]["working_apis"]:
            self.results["overall"]["status"] = "unknown"
            self.results["overall"]["recommendations"].append(
                "Check API keys and network connectivity"
            )
        else:
            self.results["overall"]["status"] = "healthy"
            
        # Basic recommendations regardless of status
        self.results["overall"]["recommendations"].extend([
            "Implement caching for all API responses",
            "Add circuit breaker pattern to prevent cascading failures",
            "Use exponential backoff for retry logic",
            "Add monitoring to track API health over time"
        ])
        
        # Save results
        with open("api_diagnostics_results.json", "w") as f:
            json.dump(self.results, f, indent=2)
        
        logger.info("Diagnostics completed, results saved to api_diagnostics_results.json")
        
        return self.results

async def main():
    """Main function"""
    logger.info("Starting API diagnostics")
    
    # Create diagnostics
    diagnostics = ApiDiagnostics()
    
    try:
        # Run diagnostics
        results = await diagnostics.diagnose_all()
        
        # Print summary
        print("\n=== API Diagnostics Summary ===\n")
        
        for api, data in results.items():
            if api not in ["timestamp", "overall"]:
                status_emoji = "✅" if data["status"] == "working" else "❌" if data["status"] == "failing" else "❓"
                print(f"{status_emoji} {api.upper()}: {data['status']}")
                
                if "diagnosis" in data:
                    print(f"  Diagnosis: {data['diagnosis']}")
                
                if "recommendations" in data:
                    print("  Recommendations:")
                    for rec in data["recommendations"]:
                        print(f"   - {rec}")
                
                print()
        
        # Print overall status
        overall_status = results["overall"]["status"]
        overall_emoji = "✅" if overall_status == "healthy" else "⚠️" if overall_status == "degraded" else "❓"
        
        print(f"{overall_emoji} OVERALL STATUS: {overall_status.upper()}")
        
        if results["overall"]["recommendations"]:
            print("  Recommendations:")
            for rec in results["overall"]["recommendations"]:
                print(f"   - {rec}")
    finally:
        # Close session
        await diagnostics.close()

if __name__ == "__main__":
    asyncio.run(main())