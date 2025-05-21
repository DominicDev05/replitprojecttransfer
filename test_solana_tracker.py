#!/usr/bin/env python3
"""
Test script for Solana Tracker discovery method.
This tests if the Solana Tracker API is working correctly.
"""

import os
import time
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
logger = logging.getLogger("solana_tracker_test")

class SolanaTrackerTester:
    """Tester for Solana Tracker API"""
    
    def __init__(self):
        """Initialize the tester"""
        self.base_url = "https://api.solanatracker.io/v1"  # Updated URL with v1 path
        self.api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
        self.session = None
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(headers={
                "Accept": "application/json",
                "User-Agent": "SolanaTrackerDiscovery/1.0"
            })
            if self.api_key:
                self.session.headers.update({"Authorization": f"Bearer {self.api_key}"})
            logger.info("Created new API session")
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
        logger.info("Closed API session")
    
    async def test_endpoints(self):
        """Test various Solana Tracker API endpoints"""
        await self.ensure_session()
        
        # Test endpoints
        endpoints = [
            # Public endpoints - should work without API key
            {"url": "/tokens/latest", "name": "Latest Tokens"},
            {"url": "/tokens/trending", "name": "Trending Tokens"},
            {"url": "/search", "name": "Search", "params": {
                "minLiquidity": 5000,
                "minMarketCap": 30000,
                "maxMarketCap": 15000000,
                "limit": 10,
                "sort": "createdAt:desc"
            }},
            
            # Try alternative paths (in case endpoint structure changed)
            {"url": "/v1/tokens/latest", "name": "Latest Tokens (v1)"},
            {"url": "/v1/tokens/trending", "name": "Trending Tokens (v1)"},
            {"url": "/tokens", "name": "All Tokens"},
            
            # Test token details endpoint with a known token
            {"url": "/tokens/SOL", "name": "Token Details (SOL)"}
        ]
        
        results = {}
        
        for endpoint in endpoints:
            url = f"{self.base_url}{endpoint['url']}"
            params = endpoint.get("params", {})
            
            try:
                logger.info(f"Testing endpoint: {endpoint['name']} ({url})")
                async with self.session.get(url, params=params) as response:
                    status = response.status
                    
                    if status == 200:
                        data = await response.json()
                        results[endpoint['name']] = {
                            "status": status,
                            "success": True,
                            "sample": self._get_sample(data)
                        }
                        logger.info(f"✅ {endpoint['name']}: Success (Status: {status})")
                    else:
                        text = await response.text()
                        results[endpoint['name']] = {
                            "status": status,
                            "success": False,
                            "error": text
                        }
                        logger.error(f"❌ {endpoint['name']}: Failed (Status: {status}) - {text}")
            except Exception as e:
                results[endpoint['name']] = {
                    "status": None,
                    "success": False,
                    "error": str(e)
                }
                logger.error(f"❌ {endpoint['name']}: Exception - {e}")
        
        # Save results to file
        with open("solana_tracker_test_results.json", "w") as f:
            json.dump(results, f, indent=2)
        
        # Return overall success status
        success_count = sum(1 for r in results.values() if r["success"])
        success_rate = success_count / len(endpoints) if endpoints else 0
        
        logger.info(f"Test completed: {success_count}/{len(endpoints)} endpoints succeeded ({success_rate:.0%})")
        return success_count > 0
    
    def _get_sample(self, data):
        """Extract a sample from the response data"""
        if isinstance(data, list):
            return data[:2] if len(data) > 0 else []
        elif isinstance(data, dict):
            if "data" in data and isinstance(data["data"], list):
                return data["data"][:2] if len(data["data"]) > 0 else []
            else:
                # For token details or other structured responses
                return {k: v for k, v in list(data.items())[:5]}
        return data

async def main():
    """Run the Solana Tracker API test"""
    tester = SolanaTrackerTester()
    try:
        success = await tester.test_endpoints()
        if success:
            logger.info("✅ Solana Tracker API is partially or fully working!")
        else:
            logger.error("❌ Solana Tracker API test failed completely!")
    finally:
        await tester.close()

if __name__ == "__main__":
    asyncio.run(main())