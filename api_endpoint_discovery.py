#!/usr/bin/env python3
"""
API Endpoint Discovery

This module provides automatic discovery and verification of API endpoints
to ensure the system remains operational even when APIs change their structure
or endpoints.

Key features:
1. Automatic endpoint discovery using well-known patterns
2. Health checks for discovered endpoints
3. Versioned endpoint tracking
4. Self-healing capability for API clients
"""

import os
import re
import json
import time
import logging
import asyncio
import aiohttp
from typing import Dict, List, Any, Optional, Tuple, Set
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename="api_discovery.log"
)
logger = logging.getLogger("api_discovery")

# Constants
ENDPOINTS_FILE = "data/discovered_endpoints.json"
DISCOVERY_INTERVAL = 3600  # 1 hour in seconds
VERIFICATION_INTERVAL = 300  # 5 minutes in seconds
MAX_RETRIES = 3
RETRY_DELAY = 2  # seconds

# Ensure data directory exists
os.makedirs(os.path.dirname(ENDPOINTS_FILE), exist_ok=True)

class ApiEndpointDiscovery:
    """
    Discovers and verifies API endpoints to ensure system reliability.
    """
    
    def __init__(self):
        """Initialize the API endpoint discovery module"""
        self.session = None
        self.running = False
        self.tasks = []
        self.known_endpoints = {}
        self.endpoint_patterns = self._load_endpoint_patterns()
        self.verification_results = {}
        self.last_discovery = 0
        self.last_verification = 0
        
        # Load previously discovered endpoints
        self._load_endpoints()
    
    def _load_endpoint_patterns(self) -> Dict[str, Dict[str, Any]]:
        """
        Load endpoint patterns for various APIs.
        
        Returns:
            Dictionary mapping API names to their endpoint patterns
        """
        return {
            "birdeye": {
                "base_urls": [
                    "https://public-api.birdeye.so",
                    "https://api.birdeye.so/public",
                    "https://api.birdeye.so/v1",
                    "https://api.birdeye.so/v2"
                ],
                "endpoints": [
                    # Token price endpoints
                    {
                        "path_patterns": [
                            "/public/tokenPrice",
                            "/public/price",
                            "/defi/tokenPrice",
                            "/v1/tokenPrice",
                            "/v2/tokenPrice",
                        ],
                        "query_params": {
                            "address": "So11111111111111111111111111111111111111112"
                        },
                        "method": "GET",
                        "success_pattern": re.compile(r'("price"|"value"|"tokenPrice")'),
                        "type": "token_price"
                    },
                    # Token list endpoints
                    {
                        "path_patterns": [
                            "/defi/token_list",
                            "/public/token_list",
                            "/v1/token_list",
                            "/v2/tokens",
                        ],
                        "query_params": {
                            "offset": "0",
                            "limit": "10"
                        },
                        "method": "GET",
                        "success_pattern": re.compile(r'("tokens"|"data"|"items")'),
                        "type": "token_list"
                    },
                    # Token search endpoints
                    {
                        "path_patterns": [
                            "/public/search_token",
                            "/public/search",
                            "/v1/search",
                            "/v2/search",
                        ],
                        "query_params": {
                            "query": "sol"
                        },
                        "method": "GET",
                        "success_pattern": re.compile(r'("tokens"|"data"|"items"|"results")'),
                        "type": "token_search"
                    }
                ],
                "headers": {
                    "X-API-KEY": os.environ.get("BIRDEYE_API_KEY", "")
                }
            },
            "jupiter": {
                "base_urls": [
                    "https://price.jup.ag",
                    "https://token.jup.ag"
                ],
                "endpoints": [
                    # Token list endpoint
                    {
                        "path_patterns": [
                            "/all",
                            "/v1/all",
                            "/v2/all"
                        ],
                        "query_params": {},
                        "method": "GET",
                        "success_pattern": re.compile(r'\[.*\]'),
                        "type": "token_list"
                    },
                    # Price endpoint
                    {
                        "path_patterns": [
                            "/v4/price",
                            "/v1/price",
                            "/v2/price",
                            "/v3/price",
                            "/price"
                        ],
                        "query_params": {
                            "ids": "So11111111111111111111111111111111111111112"
                        },
                        "method": "GET",
                        "success_pattern": re.compile(r'"data"'),
                        "type": "token_price"
                    }
                ],
                "headers": {}
            },
            "dexscreener": {
                "base_urls": [
                    "https://api.dexscreener.io/latest/dex"
                ],
                "endpoints": [
                    # Tokens search endpoint
                    {
                        "path_patterns": [
                            "/search",
                            "/tokens/search",
                            "/v1/search"
                        ],
                        "query_params": {
                            "q": "sol"
                        },
                        "method": "GET",
                        "success_pattern": re.compile(r'"pairs"'),
                        "type": "token_search"
                    },
                    # Tokens/pairs by chain endpoint
                    {
                        "path_patterns": [
                            "/tokens/solana/recent",
                            "/pairs/solana/recent",
                            "/tokens/solana",
                            "/pairs/solana"
                        ],
                        "query_params": {},
                        "method": "GET",
                        "success_pattern": re.compile(r'"pairs"'),
                        "type": "token_list"
                    }
                ],
                "headers": {}
            },
            "solscan": {
                "base_urls": [
                    "https://public-api.solscan.io",
                    "https://api.solscan.io"
                ],
                "endpoints": [
                    # Token metadata endpoint
                    {
                        "path_patterns": [
                            "/token/meta",
                            "/v1/token/meta",
                            "/v2/token",
                            "/token"
                        ],
                        "query_params": {
                            "tokenAddress": "So11111111111111111111111111111111111111112"
                        },
                        "method": "GET",
                        "success_pattern": re.compile(r'("mint"|"address"|"symbol")'),
                        "type": "token_metadata"
                    },
                    # Token holders endpoint
                    {
                        "path_patterns": [
                            "/token/holders",
                            "/v1/token/holders",
                            "/v2/token/holders"
                        ],
                        "query_params": {
                            "tokenAddress": "So11111111111111111111111111111111111111112",
                            "limit": "10",
                            "offset": "0"
                        },
                        "method": "GET",
                        "success_pattern": re.compile(r'("data"|"holders"|"items")'),
                        "type": "token_holders"
                    }
                ],
                "headers": {
                    "Accept": "application/json"
                }
            }
        }
    
    def _load_endpoints(self) -> None:
        """Load previously discovered endpoints from file"""
        try:
            if os.path.exists(ENDPOINTS_FILE):
                with open(ENDPOINTS_FILE, "r") as f:
                    data = json.load(f)
                    self.known_endpoints = data.get("endpoints", {})
                    self.last_discovery = data.get("last_discovery", 0)
                    self.last_verification = data.get("last_verification", 0)
                    logger.info(f"Loaded {sum(len(v) for v in self.known_endpoints.values())} endpoints from {ENDPOINTS_FILE}")
            else:
                logger.info(f"No previous endpoints file found at {ENDPOINTS_FILE}")
        except Exception as e:
            logger.error(f"Error loading endpoints: {e}")
    
    def _save_endpoints(self) -> None:
        """Save discovered endpoints to file"""
        try:
            with open(ENDPOINTS_FILE, "w") as f:
                json.dump({
                    "endpoints": self.known_endpoints,
                    "last_discovery": self.last_discovery,
                    "last_verification": self.last_verification,
                    "timestamp": datetime.now().isoformat()
                }, f, indent=2)
            logger.info(f"Saved {sum(len(v) for v in self.known_endpoints.values())} endpoints to {ENDPOINTS_FILE}")
        except Exception as e:
            logger.error(f"Error saving endpoints: {e}")
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30)
            )
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def discover_endpoints(self) -> None:
        """Discover endpoints for all APIs"""
        await self.ensure_session()
        
        logger.info("Starting endpoint discovery")
        self.last_discovery = time.time()
        
        # Discovered endpoints
        discovered = {}
        
        # Discover endpoints for each API
        for api_name, api_config in self.endpoint_patterns.items():
            discovered[api_name] = {}
            
            for endpoint_config in api_config["endpoints"]:
                endpoint_type = endpoint_config["type"]
                
                # Check all possible base URLs
                for base_url in api_config["base_urls"]:
                    # Check all possible path patterns
                    for path_pattern in endpoint_config["path_patterns"]:
                        # Construct full URL
                        url = f"{base_url}{path_pattern}"
                        
                        # Test endpoint
                        success, response_time = await self._test_endpoint(
                            url,
                            endpoint_config["query_params"],
                            api_config["headers"],
                            endpoint_config["method"],
                            endpoint_config["success_pattern"]
                        )
                        
                        if success:
                            # Add to discovered endpoints
                            if endpoint_type not in discovered[api_name]:
                                discovered[api_name][endpoint_type] = []
                            
                            discovered[api_name][endpoint_type].append({
                                "url": url,
                                "discovered_at": time.time(),
                                "last_verified": time.time(),
                                "response_time": response_time,
                                "success_count": 1,
                                "failure_count": 0,
                                "status": "active"
                            })
                            
                            logger.info(f"Discovered endpoint for {api_name}/{endpoint_type}: {url}")
        
        # Update known endpoints with newly discovered ones
        for api_name, api_endpoints in discovered.items():
            if api_name not in self.known_endpoints:
                self.known_endpoints[api_name] = {}
                
            for endpoint_type, endpoints in api_endpoints.items():
                if endpoint_type not in self.known_endpoints[api_name]:
                    self.known_endpoints[api_name][endpoint_type] = []
                
                # Add new endpoints
                existing_urls = {e["url"] for e in self.known_endpoints[api_name][endpoint_type]}
                for endpoint in endpoints:
                    if endpoint["url"] not in existing_urls:
                        self.known_endpoints[api_name][endpoint_type].append(endpoint)
        
        # Save to file
        self._save_endpoints()
        
        logger.info("Endpoint discovery completed")
    
    async def verify_endpoints(self) -> None:
        """Verify all known endpoints"""
        await self.ensure_session()
        
        logger.info("Starting endpoint verification")
        self.last_verification = time.time()
        
        # Verification results
        verification_results = {}
        
        # Verify endpoints for each API
        for api_name, api_endpoints in self.known_endpoints.items():
            verification_results[api_name] = {}
            
            # Get API configuration
            api_config = self.endpoint_patterns.get(api_name, {})
            if not api_config:
                logger.warning(f"No configuration found for API: {api_name}")
                continue
            
            # Get headers for API
            headers = api_config.get("headers", {})
            
            for endpoint_type, endpoints in api_endpoints.items():
                verification_results[api_name][endpoint_type] = []
                
                # Find endpoint configuration
                endpoint_config = None
                for ec in api_config.get("endpoints", []):
                    if ec["type"] == endpoint_type:
                        endpoint_config = ec
                        break
                
                if not endpoint_config:
                    logger.warning(f"No configuration found for endpoint type: {api_name}/{endpoint_type}")
                    continue
                
                # Verify each endpoint
                for endpoint in endpoints:
                    url = endpoint["url"]
                    
                    # Test endpoint
                    success, response_time = await self._test_endpoint(
                        url,
                        endpoint_config["query_params"],
                        headers,
                        endpoint_config["method"],
                        endpoint_config["success_pattern"]
                    )
                    
                    # Update endpoint status
                    if success:
                        endpoint["last_verified"] = time.time()
                        endpoint["response_time"] = response_time
                        endpoint["success_count"] += 1
                        endpoint["status"] = "active"
                        
                        verification_results[api_name][endpoint_type].append({
                            "url": url,
                            "success": True,
                            "response_time": response_time
                        })
                        
                        logger.info(f"Verified endpoint for {api_name}/{endpoint_type}: {url}")
                    else:
                        endpoint["failure_count"] += 1
                        
                        # Mark as inactive if too many failures
                        if endpoint["failure_count"] > 5:
                            endpoint["status"] = "inactive"
                        
                        verification_results[api_name][endpoint_type].append({
                            "url": url,
                            "success": False
                        })
                        
                        logger.warning(f"Failed to verify endpoint for {api_name}/{endpoint_type}: {url}")
        
        # Save verification results
        self.verification_results = verification_results
        
        # Save updated endpoints
        self._save_endpoints()
        
        logger.info("Endpoint verification completed")
    
    async def _test_endpoint(self, url: str, query_params: Dict[str, str], headers: Dict[str, str], method: str, success_pattern: re.Pattern) -> Tuple[bool, float]:
        """
        Test an endpoint to see if it's working.
        
        Args:
            url: Endpoint URL
            query_params: Query parameters
            headers: HTTP headers
            method: HTTP method (GET or POST)
            success_pattern: Regex pattern to match in response
            
        Returns:
            Tuple of (success, response_time)
        """
        for attempt in range(MAX_RETRIES):
            try:
                start_time = time.time()
                
                if method == "GET":
                    async with self.session.get(url, params=query_params, headers=headers, timeout=10) as response:
                        response_time = time.time() - start_time
                        
                        if response.status == 200:
                            text = await response.text()
                            
                            # Check if response matches success pattern
                            if success_pattern.search(text):
                                return True, response_time
                elif method == "POST":
                    async with self.session.post(url, json=query_params, headers=headers, timeout=10) as response:
                        response_time = time.time() - start_time
                        
                        if response.status == 200:
                            text = await response.text()
                            
                            # Check if response matches success pattern
                            if success_pattern.search(text):
                                return True, response_time
                
                # Wait before retrying
                if attempt < MAX_RETRIES - 1:
                    await asyncio.sleep(RETRY_DELAY * (attempt + 1))
            
            except Exception as e:
                logger.error(f"Error testing endpoint {url}: {e}")
                
                # Wait before retrying
                if attempt < MAX_RETRIES - 1:
                    await asyncio.sleep(RETRY_DELAY * (attempt + 1))
        
        return False, 0
    
    def get_best_endpoint(self, api_name: str, endpoint_type: str) -> Optional[str]:
        """
        Get the best endpoint for a given API and endpoint type.
        
        Args:
            api_name: Name of the API
            endpoint_type: Type of endpoint
            
        Returns:
            Best endpoint URL or None if no endpoints available
        """
        if api_name not in self.known_endpoints:
            return None
        
        if endpoint_type not in self.known_endpoints[api_name]:
            return None
        
        # Filter active endpoints
        active_endpoints = [e for e in self.known_endpoints[api_name][endpoint_type] if e["status"] == "active"]
        
        if not active_endpoints:
            return None
        
        # Sort by response time (fastest first)
        sorted_endpoints = sorted(active_endpoints, key=lambda e: e.get("response_time", float('inf')))
        
        if sorted_endpoints:
            return sorted_endpoints[0]["url"]
        
        return None
    
    def get_all_endpoints(self, api_name: str, endpoint_type: str) -> List[str]:
        """
        Get all endpoints for a given API and endpoint type.
        
        Args:
            api_name: Name of the API
            endpoint_type: Type of endpoint
            
        Returns:
            List of endpoint URLs
        """
        if api_name not in self.known_endpoints:
            return []
        
        if endpoint_type not in self.known_endpoints[api_name]:
            return []
        
        # Filter active endpoints
        active_endpoints = [e for e in self.known_endpoints[api_name][endpoint_type] if e["status"] == "active"]
        
        # Sort by response time (fastest first)
        sorted_endpoints = sorted(active_endpoints, key=lambda e: e.get("response_time", float('inf')))
        
        return [e["url"] for e in sorted_endpoints]
    
    async def _discovery_task(self) -> None:
        """Periodic task to discover new endpoints"""
        while self.running:
            current_time = time.time()
            
            # Run discovery if enough time has passed
            if current_time - self.last_discovery >= DISCOVERY_INTERVAL:
                await self.discover_endpoints()
            
            # Wait for next check
            await asyncio.sleep(min(60, DISCOVERY_INTERVAL - (time.time() - self.last_discovery)))
    
    async def _verification_task(self) -> None:
        """Periodic task to verify known endpoints"""
        while self.running:
            current_time = time.time()
            
            # Run verification if enough time has passed
            if current_time - self.last_verification >= VERIFICATION_INTERVAL:
                await self.verify_endpoints()
            
            # Wait for next check
            await asyncio.sleep(min(60, VERIFICATION_INTERVAL - (time.time() - self.last_verification)))
    
    async def start(self) -> None:
        """Start the API endpoint discovery service"""
        if self.running:
            return
        
        self.running = True
        
        # Initial discovery and verification
        await self.discover_endpoints()
        await self.verify_endpoints()
        
        # Start periodic tasks
        self.tasks = [
            asyncio.create_task(self._discovery_task()),
            asyncio.create_task(self._verification_task())
        ]
        
        logger.info("API endpoint discovery service started")
    
    async def stop(self) -> None:
        """Stop the API endpoint discovery service"""
        if not self.running:
            return
        
        self.running = False
        
        # Cancel tasks
        for task in self.tasks:
            task.cancel()
        
        self.tasks = []
        
        # Close session
        await self.close()
        
        logger.info("API endpoint discovery service stopped")

# Create singleton instance
api_discovery = ApiEndpointDiscovery()

async def test_discovery():
    """Test the API endpoint discovery service"""
    await api_discovery.start()
    
    try:
        # Wait for initial discovery and verification
        await asyncio.sleep(5)
        
        # Print discovered endpoints
        print("\nDiscovered Endpoints:")
        for api_name, api_endpoints in api_discovery.known_endpoints.items():
            print(f"\n{api_name}:")
            for endpoint_type, endpoints in api_endpoints.items():
                print(f"  {endpoint_type}:")
                for endpoint in endpoints:
                    status = "✓" if endpoint["status"] == "active" else "✗"
                    print(f"    {status} {endpoint['url']} - {endpoint.get('response_time', 0):.2f}s")
        
        # Print best endpoints
        print("\nBest Endpoints:")
        for api_name in api_discovery.known_endpoints:
            print(f"\n{api_name}:")
            for endpoint_type in api_discovery.known_endpoints[api_name]:
                best_endpoint = api_discovery.get_best_endpoint(api_name, endpoint_type)
                if best_endpoint:
                    print(f"  {endpoint_type}: {best_endpoint}")
                else:
                    print(f"  {endpoint_type}: None available")
    
    finally:
        # Stop discovery service
        await api_discovery.stop()

if __name__ == "__main__":
    asyncio.run(test_discovery())