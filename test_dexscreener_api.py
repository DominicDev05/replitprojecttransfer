#!/usr/bin/env python3
"""
Test script for DexScreener API.
Checks if the DexScreener API is working correctly.
"""

import os
import json
import asyncio
import logging
from typing import Dict, Any, List, Optional

import aiohttp

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("dexscreener_test")

class DexScreenerTester:
    """Tester for DexScreener API"""
    
    def __init__(self):
        """Initialize the tester"""
        self.session = None
        
        # We'll test multiple base URLs since the API might have moved
        self.base_urls = [
            "https://api.dexscreener.com/latest",  # Standard endpoint
            "https://dexscreener.com/api/latest",  # Alternative
            "https://api.dexscreener.io/latest",   # Another possible domain
            "https://dexscreener.io/api/latest"    # Another alternative
        ]
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(headers={
                "Accept": "application/json",
                "User-Agent": "DexScreenerTester/1.0"
            })
            logger.info("Created new API session")
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
        logger.info("Closed API session")
    
    async def test_endpoints(self):
        """Test various DexScreener API endpoints across multiple possible URLs"""
        await self.ensure_session()
        
        # Test standard endpoints used in our discovery system
        endpoints = [
            {"path": "/dex/pairs/solana", "name": "Solana Pairs"},
            {"path": "/dex/search?q=solana", "name": "Search for Solana"},
            {"path": "/dex/tokens/{address}", "name": "Token Info", "address_param": "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"}  # Placeholder
        ]
        
        results = {}
        working_base_url = None
        
        # Try each base URL with the endpoints
        for base_url in self.base_urls:
            logger.info(f"Testing with base URL: {base_url}")
            base_results = {}
            success_count = 0
            
            for endpoint in endpoints:
                path = endpoint["path"]
                if "{address}" in path and "address_param" in endpoint:
                    path = path.replace("{address}", endpoint["address_param"])
                
                url = f"{base_url}{path}"
                
                try:
                    logger.info(f"Testing endpoint: {endpoint['name']} ({url})")
                    async with self.session.get(url) as response:
                        status = response.status
                        
                        if status == 200:
                            data = await response.json()
                            base_results[endpoint['name']] = {
                                "status": status,
                                "success": True,
                                "sample": self._get_sample(data)
                            }
                            logger.info(f"✅ {endpoint['name']}: Success (Status: {status})")
                            success_count += 1
                        else:
                            text = await response.text()
                            base_results[endpoint['name']] = {
                                "status": status,
                                "success": False,
                                "error": text
                            }
                            logger.error(f"❌ {endpoint['name']}: Failed (Status: {status}) - {text}")
                except Exception as e:
                    base_results[endpoint['name']] = {
                        "status": None,
                        "success": False,
                        "error": str(e)
                    }
                    logger.error(f"❌ {endpoint['name']}: Exception - {e}")
            
            # Store results for this base URL
            results[base_url] = {
                "results": base_results,
                "success_count": success_count,
                "total": len(endpoints)
            }
            
            # If we found a working base URL, remember it
            if success_count > 0:
                working_base_url = base_url
                logger.info(f"Found working base URL: {base_url}")
                break
        
        # Save results to file
        with open("dexscreener_test_results.json", "w") as f:
            json.dump(results, f, indent=2)
        
        # Print recommended configuration
        if working_base_url:
            logger.info(f"✅ DexScreener API is working with base URL: {working_base_url}")
            logger.info("Recommended configuration:")
            logger.info(f"BASE_URL = \"{working_base_url}\"")
            return working_base_url
        else:
            logger.error("❌ DexScreener API test failed for all base URLs!")
            return None
    
    def _get_sample(self, data):
        """Extract a sample from the response data"""
        if isinstance(data, list):
            return data[:2] if len(data) > 0 else []
        elif isinstance(data, dict):
            if "pairs" in data and isinstance(data["pairs"], list):
                return {"pairs": data["pairs"][:2]} if len(data["pairs"]) > 0 else {"pairs": []}
            else:
                return {k: v for k, v in list(data.items())[:5]}
        return data

async def main():
    """Run the DexScreener API test"""
    tester = DexScreenerTester()
    try:
        working_url = await tester.test_endpoints()
        if working_url:
            logger.info("✅ DexScreener API is working!")
            
            # Test GraphQL endpoint if we found a working base URL
            graphql_url = working_url.replace("/latest", "/graphql")
            logger.info(f"Testing GraphQL endpoint: {graphql_url}")
            
            try:
                async with tester.session.post(
                    graphql_url,
                    json={
                        "query": """
                        {
                          tokenSearch(
                            query: "SOL"
                            first: 5
                            filter: {
                              chain: "solana"
                            }
                          ) {
                            items {
                              address
                              name
                              symbol
                            }
                          }
                        }
                        """
                    }
                ) as response:
                    if response.status == 200:
                        logger.info("✅ GraphQL endpoint is also working!")
                    else:
                        logger.warning(f"GraphQL endpoint returned status {response.status}")
            except Exception as e:
                logger.warning(f"GraphQL endpoint test failed: {e}")
        else:
            logger.error("❌ DexScreener API test failed completely!")
    finally:
        await tester.close()

if __name__ == "__main__":
    asyncio.run(main())