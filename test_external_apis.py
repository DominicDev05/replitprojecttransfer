"""
External API Test Script

This script tests all external APIs used in the pipeline to verify they're working correctly:
- DexScreener API
- BirdEye API
- TweetScout API
"""

import os
import asyncio
import requests
import json
import logging
from typing import Dict, Any, List, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("api_tester")

# API Keys
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY")
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY")

class ApiTester:
    """Test external APIs for the pipeline"""
    
    def __init__(self):
        """Initialize the API tester"""
        self.results = {
            "dexscreener": {
                "status": "untested",
                "endpoints_tested": 0,
                "endpoints_working": 0,
                "errors": []
            },
            "birdeye": {
                "status": "untested",
                "endpoints_tested": 0,
                "endpoints_working": 0,
                "errors": []
            },
            "tweetscout": {
                "status": "untested",
                "endpoints_tested": 0,
                "endpoints_working": 0,
                "errors": []
            }
        }
    
    async def test_all(self):
        """Test all APIs"""
        logger.info("Starting API tests")
        
        await self.test_dexscreener()
        await self.test_birdeye()
        await self.test_tweetscout()
        
        # Display summary of results
        logger.info("\nAPI Test Summary:")
        for api_name, result in self.results.items():
            status_emoji = "✅" if result["status"] == "working" else "❌"
            logger.info(f"{status_emoji} {api_name.upper()}: {result['status']} - {result['endpoints_working']}/{result['endpoints_tested']} endpoints working")
            
            if result["errors"]:
                for error in result["errors"]:
                    logger.info(f"  - {error}")
        
        return self.results
    
    async def test_dexscreener(self):
        """Test DexScreener API"""
        logger.info("\nTesting DexScreener API...")
        
        endpoints = [
            {
                "name": "raydium pairs",
                "url": "https://api.dexscreener.com/latest/dex/pairs/solana/raydium",
                "method": "GET",
                "params": {},
                "headers": {}
            },
            {
                "name": "trending pairs",
                "url": "https://api.dexscreener.com/latest/dex/trending",
                "method": "GET",
                "params": {"sort": "value", "limit": 10, "chain": "solana"},
                "headers": {}
            }
        ]
        
        success_count = 0
        errors = []
        
        for endpoint in endpoints:
            try:
                logger.info(f"Testing endpoint: {endpoint['name']}")
                response = requests.request(
                    method=endpoint["method"],
                    url=endpoint["url"],
                    params=endpoint["params"],
                    headers=endpoint["headers"],
                    timeout=10
                )
                
                if response.status_code == 200:
                    logger.info(f"✅ {endpoint['name']} - Success (HTTP 200)")
                    success_count += 1
                else:
                    error_msg = f"{endpoint['name']} - Failed (HTTP {response.status_code}): {response.text[:100]}"
                    logger.error(f"❌ {error_msg}")
                    errors.append(error_msg)
            
            except Exception as e:
                error_msg = f"{endpoint['name']} - Exception: {str(e)}"
                logger.error(f"❌ {error_msg}")
                errors.append(error_msg)
        
        status = "working" if success_count == len(endpoints) else "degraded" if success_count > 0 else "down"
        
        self.results["dexscreener"] = {
            "status": status,
            "endpoints_tested": len(endpoints),
            "endpoints_working": success_count,
            "errors": errors
        }
        
        logger.info(f"DexScreener API Status: {status} ({success_count}/{len(endpoints)} endpoints working)")
    
    async def test_birdeye(self):
        """Test BirdEye API"""
        logger.info("\nTesting BirdEye API...")
        
        if not BIRDEYE_API_KEY:
            logger.error("❌ BIRDEYE_API_KEY not found in environment variables")
            self.results["birdeye"] = {
                "status": "error",
                "endpoints_tested": 0,
                "endpoints_working": 0,
                "errors": ["API key not found in environment variables"]
            }
            return
        
        headers = {
            "X-API-KEY": BIRDEYE_API_KEY
        }
        
        endpoints = [
            {
                "name": "token metadata",
                "url": f"https://public-api.birdeye.so/public/tokenlist",
                "method": "GET",
                "params": {"sort_by": "v24hUSD", "sort_type": "desc", "offset": 0, "limit": 5},
                "headers": headers
            },
            {
                "name": "token screener",
                "url": f"https://public-api.birdeye.so/defi/screener",
                "method": "GET",
                "params": {"chain": "solana", "type": "token", "offset": 0, "limit": 5},
                "headers": headers
            }
        ]
        
        success_count = 0
        errors = []
        
        for endpoint in endpoints:
            try:
                logger.info(f"Testing endpoint: {endpoint['name']}")
                response = requests.request(
                    method=endpoint["method"],
                    url=endpoint["url"],
                    params=endpoint["params"],
                    headers=endpoint["headers"],
                    timeout=10
                )
                
                if response.status_code == 200:
                    logger.info(f"✅ {endpoint['name']} - Success (HTTP 200)")
                    success_count += 1
                else:
                    error_msg = f"{endpoint['name']} - Failed (HTTP {response.status_code}): {response.text[:100]}"
                    logger.error(f"❌ {error_msg}")
                    errors.append(error_msg)
            
            except Exception as e:
                error_msg = f"{endpoint['name']} - Exception: {str(e)}"
                logger.error(f"❌ {error_msg}")
                errors.append(error_msg)
        
        status = "working" if success_count == len(endpoints) else "degraded" if success_count > 0 else "down"
        
        self.results["birdeye"] = {
            "status": status,
            "endpoints_tested": len(endpoints),
            "endpoints_working": success_count,
            "errors": errors
        }
        
        logger.info(f"BirdEye API Status: {status} ({success_count}/{len(endpoints)} endpoints working)")
    
    async def test_tweetscout(self):
        """Test TweetScout API"""
        logger.info("\nTesting TweetScout API...")
        
        if not TWEETSCOUT_API_KEY:
            logger.error("❌ TWEETSCOUT_API_KEY not found in environment variables")
            self.results["tweetscout"] = {
                "status": "error",
                "endpoints_tested": 0,
                "endpoints_working": 0,
                "errors": ["API key not found in environment variables"]
            }
            return
        
        # Test multiple base URL patterns to find the correct one
        base_urls = [
            "https://api.tweetscout.io/api/v1",
            "https://api.tweetscout.io/v1",
            "https://api.tweetscout.com/api/v1",
            "https://api.tweetscout.com/v1",
            "https://tweetscout.io/api/v1",
            "https://tweetscout.com/api/v1"
        ]
        
        # Test each potential base URL with the search endpoint
        for base_url in base_urls:
            logger.info(f"Testing base URL: {base_url}")
            
            headers = {
                "Authorization": f"Bearer {TWEETSCOUT_API_KEY}",
                "Content-Type": "application/json"
            }
            
            endpoints = [
                {
                    "name": "search",
                    "url": f"{base_url}/search",
                    "method": "GET",
                    "params": {
                        "query": "solana", 
                        "platform": "twitter", 
                        "limit": 5
                    },
                    "headers": headers
                },
                {
                    "name": "trending",
                    "url": f"{base_url}/trending",
                    "method": "GET",
                    "params": {"platform": "twitter", "limit": 5},
                    "headers": headers
                }
            ]
            
            success_count = 0
            errors = []
            
            for endpoint in endpoints:
                try:
                    logger.info(f"Testing endpoint: {endpoint['name']} on {base_url}")
                    response = requests.request(
                        method=endpoint["method"],
                        url=endpoint["url"],
                        params=endpoint["params"],
                        headers=endpoint["headers"],
                        timeout=10
                    )
                    
                    if response.status_code == 200:
                        logger.info(f"✅ {endpoint['name']} - Success (HTTP 200)")
                        logger.info(f"Sample response: {response.text[:100]}...")
                        success_count += 1
                    else:
                        error_msg = f"{endpoint['name']} - Failed (HTTP {response.status_code}): {response.text[:100]}"
                        logger.error(f"❌ {error_msg}")
                        errors.append(error_msg)
                
                except Exception as e:
                    error_msg = f"{endpoint['name']} - Exception: {str(e)}"
                    logger.error(f"❌ {error_msg}")
                    errors.append(error_msg)
            
            # If any endpoint worked with this base URL, update the results and stop testing other URLs
            if success_count > 0:
                status = "working" if success_count == len(endpoints) else "degraded"
                
                self.results["tweetscout"] = {
                    "status": status,
                    "endpoints_tested": len(endpoints),
                    "endpoints_working": success_count,
                    "errors": errors,
                    "working_base_url": base_url
                }
                
                logger.info(f"TweetScout API Status: {status} ({success_count}/{len(endpoints)} endpoints working)")
                logger.info(f"Working base URL: {base_url}")
                return
        
        # If we get here, no base URL worked
        self.results["tweetscout"] = {
            "status": "down",
            "endpoints_tested": len(endpoints) * len(base_urls),
            "endpoints_working": 0,
            "errors": ["No working base URL found", *errors]
        }
        
        logger.error(f"❌ TweetScout API Status: down (0 endpoints working)")

async def main():
    """Main function"""
    tester = ApiTester()
    await tester.test_all()

if __name__ == "__main__":
    asyncio.run(main())