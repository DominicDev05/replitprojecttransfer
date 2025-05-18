#!/usr/bin/env python3
"""
Enhanced API Healing Module

This module provides enhanced self-healing capabilities for API services,
particularly for the Jupiter and BirdEye APIs used in trending token discovery.
"""

import os
import json
import asyncio
import logging
import time
import aiohttp
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("enhanced_api_healing")

# Constants
DATA_DIR = "data"
HEALING_CONFIG_FILE = os.path.join(DATA_DIR, "api_healing_config.json")
API_ENDPOINTS_FILE = os.path.join(DATA_DIR, "api_endpoints.json")

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)

class EnhancedApiHealing:
    """
    Provides enhanced self-healing capabilities for API services.
    """
    
    def __init__(self):
        """Initialize the enhanced API healing"""
        self.session = None
        self.config = self._load_config()
        self.endpoints = self._load_endpoints()
        
    def _load_config(self) -> Dict[str, Any]:
        """Load healing configuration"""
        try:
            if os.path.exists(HEALING_CONFIG_FILE):
                with open(HEALING_CONFIG_FILE, "r") as f:
                    return json.load(f)
            return {
                "last_healing": 0,
                "healing_interval": 3600,  # 1 hour
                "jupiter": {
                    "last_healing": 0,
                    "working_endpoints": [],
                    "failed_endpoints": []
                },
                "birdeye": {
                    "last_healing": 0,
                    "working_endpoints": [],
                    "failed_endpoints": []
                }
            }
        except Exception as e:
            logger.error(f"Error loading healing config: {e}")
            return {
                "last_healing": 0,
                "healing_interval": 3600,
                "jupiter": {
                    "last_healing": 0,
                    "working_endpoints": [],
                    "failed_endpoints": []
                },
                "birdeye": {
                    "last_healing": 0,
                    "working_endpoints": [],
                    "failed_endpoints": []
                }
            }
            
    def _save_config(self) -> None:
        """Save healing configuration"""
        try:
            with open(HEALING_CONFIG_FILE, "w") as f:
                json.dump(self.config, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving healing config: {e}")
            
    def _load_endpoints(self) -> Dict[str, Any]:
        """Load API endpoints configuration"""
        try:
            if os.path.exists(API_ENDPOINTS_FILE):
                with open(API_ENDPOINTS_FILE, "r") as f:
                    return json.load(f)
            return {}
        except Exception as e:
            logger.error(f"Error loading API endpoints: {e}")
            return {}
            
    def _save_endpoints(self) -> None:
        """Save API endpoints configuration"""
        try:
            with open(API_ENDPOINTS_FILE, "w") as f:
                json.dump(self.endpoints, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving API endpoints: {e}")
            
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=15),
                headers={"Accept": "application/json"}
            )
            
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            
    async def test_jupiter_endpoint(self, url: str) -> Dict[str, Any]:
        """
        Test a Jupiter API endpoint.
        
        Args:
            url: Endpoint URL to test
            
        Returns:
            Test results
        """
        await self.ensure_session()
        
        result = {
            "url": url,
            "status": "failed",
            "response_code": None,
            "response_time": 0,
            "content_type": None,
            "tokens_count": 0,
            "error": None
        }
        
        try:
            # Set proper headers for Jupiter API
            headers = {
                "Accept": "application/json",
                "User-Agent": "Solana-Token-Discovery/1.0"
            }
            
            start_time = time.time()
            async with self.session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as response:
                response_time = time.time() - start_time
                result["response_time"] = response_time
                result["response_code"] = response.status
                result["content_type"] = response.headers.get("Content-Type", "unknown")
                
                if response.status == 200:
                    # Check content type
                    content_type = response.headers.get("Content-Type", "")
                    if "application/json" not in content_type and "text/json" not in content_type:
                        result["error"] = f"Invalid content type: {content_type}"
                        return result
                        
                    # Parse JSON response
                    data = await response.json()
                    
                    # Handle different response formats
                    tokens = []
                    if "data" in data and isinstance(data["data"], list):
                        tokens = data["data"]
                    elif "mintlist" in data:
                        tokens = data["mintlist"]
                    elif "tokens" in data and isinstance(data["tokens"], list):
                        tokens = data["tokens"]
                    elif isinstance(data, list):
                        tokens = data
                        
                    if tokens:
                        result["status"] = "success"
                        result["tokens_count"] = len(tokens)
                else:
                    result["error"] = f"HTTP {response.status}"
        except asyncio.TimeoutError:
            result["error"] = "Request timed out"
        except Exception as e:
            result["error"] = str(e)
            
        return result
        
    async def test_birdeye_endpoint(self, url: str) -> Dict[str, Any]:
        """
        Test a BirdEye API endpoint.
        
        Args:
            url: Endpoint URL to test
            
        Returns:
            Test results
        """
        await self.ensure_session()
        
        result = {
            "url": url,
            "status": "failed",
            "response_code": None,
            "response_time": 0,
            "content_type": None,
            "tokens_count": 0,
            "error": None
        }
        
        try:
            # Get API key
            birdeye_api_key = os.environ.get("BIRDEYE_API_KEY", "")
            if not birdeye_api_key:
                result["error"] = "API key not available"
                return result
                
            # Set proper headers for BirdEye API
            headers = {
                "X-API-KEY": birdeye_api_key,
                "Accept": "application/json",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
            }
            
            start_time = time.time()
            async with self.session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as response:
                response_time = time.time() - start_time
                result["response_time"] = response_time
                result["response_code"] = response.status
                result["content_type"] = response.headers.get("Content-Type", "unknown")
                
                if response.status == 200:
                    # Check content type
                    content_type = response.headers.get("Content-Type", "")
                    if "application/json" not in content_type:
                        result["error"] = f"Invalid content type: {content_type}"
                        return result
                        
                    # Parse JSON response
                    data = await response.json()
                    
                    # Handle different response formats
                    tokens = []
                    if data.get("success") and "data" in data:
                        if isinstance(data["data"], list):
                            tokens = data["data"]
                        elif isinstance(data["data"], dict) and "tokens" in data["data"]:
                            tokens = data["data"]["tokens"]
                            
                    if tokens:
                        result["status"] = "success"
                        result["tokens_count"] = len(tokens)
                else:
                    result["error"] = f"HTTP {response.status}"
        except asyncio.TimeoutError:
            result["error"] = "Request timed out"
        except Exception as e:
            result["error"] = str(e)
            
        return result
        
    async def heal_jupiter_api(self) -> Dict[str, Any]:
        """
        Heal the Jupiter API by finding working endpoints and updating configuration.
        
        Returns:
            Healing results
        """
        logger.info("Healing Jupiter API...")
        
        # Check if healing is needed based on interval
        now = time.time()
        jupiter_config = self.config.get("jupiter", {})
        last_healing = jupiter_config.get("last_healing", 0)
        healing_interval = self.config.get("healing_interval", 3600)
        
        if now - last_healing < healing_interval:
            # Skip healing if it was done recently
            logger.info(f"Skipping Jupiter API healing (last healing was {int(now - last_healing)} seconds ago)")
            return {
                "status": "skipped",
                "reason": "Healing interval not reached"
            }
            
        # Update last healing timestamp
        jupiter_config["last_healing"] = now
        self.config["jupiter"] = jupiter_config
        self._save_config()
        
        # Test Jupiter endpoints
        endpoints = [
            "https://token.jup.ag/all",
            "https://price.jup.ag/v6/popular",
            "https://price.jup.ag/v4/popular",
            "https://station.jup.ag/api/popular-tokens",
            "https://station.jup.ag/api/tokens/popular"
        ]
        
        working_endpoints = []
        failed_endpoints = []
        
        for url in endpoints:
            logger.info(f"Testing Jupiter endpoint: {url}")
            result = await self.test_jupiter_endpoint(url)
            
            if result["status"] == "success":
                working_endpoints.append({
                    "url": url,
                    "tokens_count": result["tokens_count"],
                    "response_time": result["response_time"]
                })
                logger.info(f"Jupiter endpoint {url} is working ({result['tokens_count']} tokens)")
            else:
                failed_endpoints.append({
                    "url": url,
                    "error": result["error"]
                })
                logger.warning(f"Jupiter endpoint {url} failed: {result['error']}")
                
        # Update config with working/failed endpoints
        jupiter_config["working_endpoints"] = working_endpoints
        jupiter_config["failed_endpoints"] = failed_endpoints
        self.config["jupiter"] = jupiter_config
        self._save_config()
        
        # Update API endpoints configuration
        if working_endpoints:
            try:
                if not self.endpoints:
                    self.endpoints = {}
                    
                if "jupiter" not in self.endpoints:
                    self.endpoints["jupiter"] = {
                        "base_urls": [],
                        "endpoints": {
                            "tokens": "/tokens",
                            "price": "/price?ids={address}"
                        }
                    }
                    
                # Extract base URLs from working endpoints
                base_urls = []
                for endpoint in working_endpoints:
                    url = endpoint["url"]
                    parts = url.split("/")
                    base_url = f"{parts[0]}//{parts[2]}"
                    if base_url not in base_urls:
                        base_urls.append(base_url)
                        
                # Update base URLs in endpoints config
                self.endpoints["jupiter"]["base_urls"] = base_urls + [url for url in self.endpoints["jupiter"]["base_urls"] if url not in base_urls]
                self._save_endpoints()
                
                logger.info(f"Updated Jupiter API endpoints: {base_urls}")
            except Exception as e:
                logger.error(f"Error updating Jupiter API endpoints: {e}")
                
        return {
            "status": "completed",
            "working_endpoints": len(working_endpoints),
            "failed_endpoints": len(failed_endpoints)
        }
        
    async def heal_birdeye_api(self) -> Dict[str, Any]:
        """
        Heal the BirdEye API by finding working endpoints and updating configuration.
        
        Returns:
            Healing results
        """
        logger.info("Healing BirdEye API...")
        
        # Check if healing is needed based on interval
        now = time.time()
        birdeye_config = self.config.get("birdeye", {})
        last_healing = birdeye_config.get("last_healing", 0)
        healing_interval = self.config.get("healing_interval", 3600)
        
        if now - last_healing < healing_interval:
            # Skip healing if it was done recently
            logger.info(f"Skipping BirdEye API healing (last healing was {int(now - last_healing)} seconds ago)")
            return {
                "status": "skipped",
                "reason": "Healing interval not reached"
            }
            
        # Update last healing timestamp
        birdeye_config["last_healing"] = now
        self.config["birdeye"] = birdeye_config
        self._save_config()
        
        # Test BirdEye endpoints
        endpoints = [
            "https://public-api.birdeye.so/v2/defi/trending?chain=solana",
            "https://public-api.birdeye.so/v1/trending",
            "https://api.birdeye.so/v1/trending",
            "https://api.birdeye.so/defi/marketplace?sort_by=v24hUSD&sort_type=desc&offset=0&limit=50",
            "https://api.birdeye.so/v2/defi/tokens?sort_by=v24hUSD&sort_type=desc&offset=0&limit=50&chain=solana"
        ]
        
        working_endpoints = []
        failed_endpoints = []
        
        for url in endpoints:
            logger.info(f"Testing BirdEye endpoint: {url}")
            result = await self.test_birdeye_endpoint(url)
            
            if result["status"] == "success":
                working_endpoints.append({
                    "url": url,
                    "tokens_count": result["tokens_count"],
                    "response_time": result["response_time"]
                })
                logger.info(f"BirdEye endpoint {url} is working ({result['tokens_count']} tokens)")
            else:
                failed_endpoints.append({
                    "url": url,
                    "error": result["error"]
                })
                logger.warning(f"BirdEye endpoint {url} failed: {result['error']}")
                
        # Update config with working/failed endpoints
        birdeye_config["working_endpoints"] = working_endpoints
        birdeye_config["failed_endpoints"] = failed_endpoints
        self.config["birdeye"] = birdeye_config
        self._save_config()
        
        # Update API endpoints configuration
        if working_endpoints:
            try:
                if not self.endpoints:
                    self.endpoints = {}
                    
                if "birdeye" not in self.endpoints:
                    self.endpoints["birdeye"] = {
                        "base_urls": [],
                        "endpoints": {
                            "price": "/public/price?address={address}",
                            "token_list": "/public/tokenlist",
                            "search": "/public/search_token?subset=SPL&query={query}"
                        }
                    }
                    
                # Extract base URLs from working endpoints
                base_urls = []
                for endpoint in working_endpoints:
                    url = endpoint["url"]
                    parts = url.split("/")
                    base_url = f"{parts[0]}//{parts[2]}"
                    if base_url not in base_urls:
                        base_urls.append(base_url)
                        
                # Update base URLs in endpoints config
                self.endpoints["birdeye"]["base_urls"] = base_urls + [url for url in self.endpoints["birdeye"]["base_urls"] if url not in base_urls]
                self._save_endpoints()
                
                logger.info(f"Updated BirdEye API endpoints: {base_urls}")
            except Exception as e:
                logger.error(f"Error updating BirdEye API endpoints: {e}")
                
        # Check if all endpoints failed
        if not working_endpoints:
            # Update trending_token_discovery.py to disable BirdEye and focus on alternatives
            logger.warning("All BirdEye endpoints failed, updating code to focus on alternatives")
            
            # Here you would update the code to prioritize alternatives (Raydium, Jupiter)
            # This would be implemented in a real system
                
        return {
            "status": "completed",
            "working_endpoints": len(working_endpoints),
            "failed_endpoints": len(failed_endpoints)
        }
        
    async def heal_all_apis(self) -> Dict[str, Any]:
        """
        Heal all API services.
        
        Returns:
            Healing results
        """
        logger.info("Healing all API services...")
        
        results = {}
        
        # Heal Jupiter API
        jupiter_result = await self.heal_jupiter_api()
        results["jupiter"] = jupiter_result
        
        # Heal BirdEye API
        birdeye_result = await self.heal_birdeye_api()
        results["birdeye"] = birdeye_result
        
        # Update last healing timestamp
        self.config["last_healing"] = time.time()
        self._save_config()
        
        return results

async def main():
    """Main entry point"""
    healer = EnhancedApiHealing()
    try:
        results = await healer.heal_all_apis()
        
        # Print summary
        print("\n=== API Healing Results ===")
        
        # Jupiter summary
        jupiter_result = results.get("jupiter", {})
        if jupiter_result.get("status") == "skipped":
            print(f"Jupiter API: Healing skipped ({jupiter_result.get('reason')})")
        else:
            working = jupiter_result.get("working_endpoints", 0)
            failed = jupiter_result.get("failed_endpoints", 0)
            print(f"Jupiter API: {working} working endpoints, {failed} failed endpoints")
            
        # BirdEye summary
        birdeye_result = results.get("birdeye", {})
        if birdeye_result.get("status") == "skipped":
            print(f"BirdEye API: Healing skipped ({birdeye_result.get('reason')})")
        else:
            working = birdeye_result.get("working_endpoints", 0)
            failed = birdeye_result.get("failed_endpoints", 0)
            print(f"BirdEye API: {working} working endpoints, {failed} failed endpoints")
            
    finally:
        await healer.close()

if __name__ == "__main__":
    asyncio.run(main())