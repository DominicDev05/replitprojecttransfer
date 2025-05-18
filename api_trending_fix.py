#!/usr/bin/env python3
"""
API Trending Fix Module

This module fixes issues with the BirdEye and Jupiter APIs for trending token discovery.
It updates endpoints, enhances error handling, and adds resiliency.
"""

import os
import json
import asyncio
import logging
import aiohttp
from typing import Dict, List, Any, Optional, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("api_trending_fix")

# Constants
DATA_DIR = "data"
API_ENDPOINTS_FILE = os.path.join(DATA_DIR, "api_endpoints.json")
TRENDING_FIX_FILE = os.path.join(DATA_DIR, "trending_fix_applied.json")

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)

class ApiTrendingFix:
    """
    Fixes issues with the BirdEye and Jupiter APIs for trending token discovery.
    """
    
    def __init__(self):
        """Initialize the API trending fix"""
        self.session = None
        
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                headers={"Accept": "application/json"}
            )
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            
    async def test_birdeye_endpoints(self) -> Dict[str, Any]:
        """
        Test BirdEye API endpoints for trending tokens.
        
        Returns:
            Test results
        """
        logger.info("Testing BirdEye API endpoints...")
        
        # BirdEye endpoints to test
        endpoints = [
            # v2 API endpoints
            "https://public-api.birdeye.so/v2/defi/trending?chain=solana",
            "https://api.birdeye.so/v2/defi/trending?chain=solana",
            # v1 API endpoints
            "https://public-api.birdeye.so/v1/trending",
            "https://api.birdeye.so/v1/trending",
            # Alternative endpoints
            "https://api.birdeye.so/defi/marketplace?sort_by=v24hUSD&sort_type=desc&offset=0&limit=50"
        ]
        
        # Get API key
        birdeye_api_key = os.environ.get("BIRDEYE_API_KEY", "")
        if not birdeye_api_key:
            logger.warning("BirdEye API key not available")
            return {"status": "missing_key", "working_endpoints": []}
            
        # Test each endpoint
        await self.ensure_session()
        
        working_endpoints = []
        
        for endpoint in endpoints:
            try:
                logger.info(f"Testing BirdEye endpoint: {endpoint}")
                
                headers = {"X-API-KEY": birdeye_api_key, "Accept": "application/json"}
                
                async with self.session.get(endpoint, headers=headers) as response:
                    if response.status == 200:
                        content_type = response.headers.get('Content-Type', '')
                        if 'application/json' not in content_type:
                            logger.warning(f"BirdEye endpoint returned non-JSON content type: {content_type}")
                            continue
                            
                        data = await response.json()
                        if data.get("success") and "data" in data:
                            tokens = data["data"]
                            if isinstance(tokens, list) and tokens:
                                logger.info(f"✅ BirdEye endpoint {endpoint} working with {len(tokens)} tokens")
                                working_endpoints.append(endpoint)
                            elif isinstance(tokens, dict) and "tokens" in tokens:
                                tokens_list = tokens["tokens"]
                                if isinstance(tokens_list, list) and tokens_list:
                                    logger.info(f"✅ BirdEye endpoint {endpoint} working with {len(tokens_list)} tokens")
                                    working_endpoints.append(endpoint)
                    else:
                        logger.warning(f"BirdEye endpoint {endpoint} returned status {response.status}")
                        
            except Exception as e:
                logger.error(f"Error testing BirdEye endpoint {endpoint}: {e}")
                
        return {
            "status": "success" if working_endpoints else "failure",
            "working_endpoints": working_endpoints
        }
        
    async def test_jupiter_endpoints(self) -> Dict[str, Any]:
        """
        Test Jupiter API endpoints for trending tokens.
        
        Returns:
            Test results
        """
        logger.info("Testing Jupiter API endpoints...")
        
        # Jupiter endpoints to test
        endpoints = [
            # Primary endpoints
            "https://price.jup.ag/v6/popular",
            "https://price.jup.ag/v4/popular",
            # Fallback endpoints
            "https://token.jup.ag/all",
            "https://station.jup.ag/api/popular-tokens"
        ]
        
        # Test each endpoint
        await self.ensure_session()
        
        working_endpoints = []
        
        for endpoint in endpoints:
            try:
                logger.info(f"Testing Jupiter endpoint: {endpoint}")
                
                # Set proper headers for Jupiter API
                headers = {
                    "Accept": "application/json",
                    "User-Agent": "Solana-Token-Discovery/1.0"
                }
                
                async with self.session.get(endpoint, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        tokens = []
                        
                        # Handle different response formats
                        if "data" in data and isinstance(data["data"], list):
                            # Standard popular tokens endpoint
                            tokens = data["data"]
                        elif "mintlist" in data:
                            # Alternative format with mintlist
                            tokens = data["mintlist"]
                        elif "tokens" in data and isinstance(data["tokens"], list):
                            # Station API format
                            tokens = data["tokens"]
                        elif isinstance(data, list):
                            # All tokens list
                            tokens = data
                            
                        if tokens:
                            logger.info(f"✅ Jupiter endpoint {endpoint} working with {len(tokens)} tokens")
                            working_endpoints.append(endpoint)
                    else:
                        logger.warning(f"Jupiter endpoint {endpoint} returned status {response.status}")
                        
            except Exception as e:
                logger.error(f"Error testing Jupiter endpoint {endpoint}: {e}")
                
        return {
            "status": "success" if working_endpoints else "failure",
            "working_endpoints": working_endpoints
        }
        
    async def update_api_endpoints(self, birdeye_results: Dict[str, Any], jupiter_results: Dict[str, Any]) -> bool:
        """
        Update API endpoints configuration with working endpoints.
        
        Args:
            birdeye_results: BirdEye test results
            jupiter_results: Jupiter test results
            
        Returns:
            True if updates were applied, False otherwise
        """
        logger.info("Updating API endpoints configuration...")
        
        try:
            # Load existing config
            if os.path.exists(API_ENDPOINTS_FILE):
                with open(API_ENDPOINTS_FILE, "r") as f:
                    api_endpoints = json.load(f)
            else:
                # Create default config if not exists
                api_endpoints = {
                    "birdeye": {
                        "base_urls": [
                            "https://public-api.birdeye.so/v2",
                            "https://api.birdeye.so/v2"
                        ],
                        "endpoints": {
                            "price": "/public/price?address={address}",
                            "token_list": "/public/tokenlist",
                            "search": "/public/search_token?subset=SPL&query={query}"
                        }
                    },
                    "jupiter": {
                        "base_urls": [
                            "https://price.jup.ag/v6",
                            "https://token.jup.ag"
                        ],
                        "endpoints": {
                            "tokens": "/tokens",
                            "price": "/price?ids={address}"
                        }
                    }
                }
                
            # Update BirdEye endpoints if we found working ones
            if birdeye_results.get("status") == "success" and birdeye_results.get("working_endpoints"):
                working_endpoints = birdeye_results["working_endpoints"]
                
                # Extract base URLs from full endpoints
                birdeye_base_urls = []
                for endpoint in working_endpoints:
                    parts = endpoint.split("/")
                    base_url = f"{parts[0]}//{parts[2]}"
                    if base_url not in birdeye_base_urls:
                        birdeye_base_urls.append(base_url)
                
                # Update config
                if "birdeye" in api_endpoints:
                    # Add working base URLs to the start of the list
                    existing_base_urls = api_endpoints["birdeye"]["base_urls"]
                    new_base_urls = birdeye_base_urls.copy()
                    
                    # Add any existing URLs that aren't in the working list
                    for url in existing_base_urls:
                        if url not in new_base_urls:
                            new_base_urls.append(url)
                            
                    api_endpoints["birdeye"]["base_urls"] = new_base_urls
                    logger.info(f"Updated BirdEye base URLs to: {new_base_urls}")
                    
            # Update Jupiter endpoints if we found working ones
            if jupiter_results.get("status") == "success" and jupiter_results.get("working_endpoints"):
                working_endpoints = jupiter_results["working_endpoints"]
                
                # Extract base URLs from full endpoints
                jupiter_base_urls = []
                for endpoint in working_endpoints:
                    parts = endpoint.split("/")
                    base_url = f"{parts[0]}//{parts[2]}"
                    if base_url not in jupiter_base_urls:
                        jupiter_base_urls.append(base_url)
                
                # Update config
                if "jupiter" in api_endpoints:
                    # Add working base URLs to the start of the list
                    existing_base_urls = api_endpoints["jupiter"]["base_urls"]
                    new_base_urls = jupiter_base_urls.copy()
                    
                    # Add any existing URLs that aren't in the working list
                    for url in existing_base_urls:
                        if url not in new_base_urls:
                            new_base_urls.append(url)
                            
                    api_endpoints["jupiter"]["base_urls"] = new_base_urls
                    logger.info(f"Updated Jupiter base URLs to: {new_base_urls}")
                    
            # Save updated config
            with open(API_ENDPOINTS_FILE, "w") as f:
                json.dump(api_endpoints, f, indent=2)
                
            # Record that the fix was applied
            with open(TRENDING_FIX_FILE, "w") as f:
                json.dump({
                    "timestamp": asyncio.get_event_loop().time(),
                    "birdeye": birdeye_results,
                    "jupiter": jupiter_results
                }, f, indent=2)
                
            return True
            
        except Exception as e:
            logger.error(f"Error updating API endpoints: {e}")
            return False
            
    async def run(self) -> Dict[str, Any]:
        """
        Run the API trending fix.
        
        Returns:
            Results of the fix
        """
        logger.info("Running API trending fix...")
        
        results = {
            "birdeye": {},
            "jupiter": {},
            "config_updated": False
        }
        
        try:
            # Test BirdEye endpoints
            birdeye_results = await self.test_birdeye_endpoints()
            results["birdeye"] = birdeye_results
            
            # Test Jupiter endpoints
            jupiter_results = await self.test_jupiter_endpoints()
            results["jupiter"] = jupiter_results
            
            # Update API endpoints
            config_updated = await self.update_api_endpoints(birdeye_results, jupiter_results)
            results["config_updated"] = config_updated
            
            return results
            
        except Exception as e:
            logger.error(f"Error in API trending fix: {e}")
            return {"error": str(e)}
        finally:
            await self.close()

async def main():
    """Main entry point"""
    fix = ApiTrendingFix()
    results = await fix.run()
    
    # Print summary
    if results.get("birdeye", {}).get("working_endpoints"):
        print(f"✅ Found {len(results['birdeye']['working_endpoints'])} working BirdEye endpoints")
        for endpoint in results["birdeye"]["working_endpoints"]:
            print(f"  - {endpoint}")
    else:
        print("❌ No working BirdEye endpoints found")
        
    if results.get("jupiter", {}).get("working_endpoints"):
        print(f"✅ Found {len(results['jupiter']['working_endpoints'])} working Jupiter endpoints")
        for endpoint in results["jupiter"]["working_endpoints"]:
            print(f"  - {endpoint}")
    else:
        print("❌ No working Jupiter endpoints found")
        
    if results.get("config_updated"):
        print("✅ API endpoints configuration updated successfully")
    else:
        print("❌ API endpoints configuration not updated")

if __name__ == "__main__":
    asyncio.run(main())