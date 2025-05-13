#!/usr/bin/env python3
"""
API Endpoint Discovery

This module automatically discovers working API endpoints for various services.
It continuously tests different URL patterns to find working endpoints and
maintains a registry of functional endpoints for each service.

Key features:
1. Automatic discovery of working endpoints
2. Pattern-based URL testing
3. Endpoint health monitoring
4. Statistics collection
5. Automatic adaptation to API changes
"""

import os
import time
import json
import logging
import asyncio
import aiohttp
import itertools
from typing import Dict, List, Set, Any, Optional, Tuple, Callable

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename="api_discovery.log"
)
logger = logging.getLogger("api_endpoint_discovery")

# Constants
ENDPOINT_FILE = "data/api_endpoints.json"
DEFAULT_TEST_TIMEOUT = 5  # seconds
MAX_ENDPOINTS_PER_SERVICE = 5
DISCOVERY_INTERVAL = 3600  # 1 hour

# Ensure data directory exists
os.makedirs(os.path.dirname(ENDPOINT_FILE), exist_ok=True)

# API endpoint patterns for each service
ENDPOINT_PATTERNS = {
    "birdeye": {
        "token_price": [
            "https://public-api.birdeye.so/defi/price?address={token_address}",
            "https://api.birdeye.so/defi/price?address={token_address}",
            "https://public-api.birdeye.so/public/tokenPrice?address={token_address}",
            "https://api.birdeye.so/v1/token/price?address={token_address}",
            "https://api.birdeye.so/v2/token/price?address={token_address}"
        ],
        "token_list": [
            "https://public-api.birdeye.so/public/tokenlist",
            "https://api.birdeye.so/v1/tokens/list",
            "https://api.birdeye.so/v2/tokens/list",
            "https://public-api.birdeye.so/tokens/list/v1",
            "https://public-api.birdeye.so/tokens/list/v2"
        ],
        "token_search": [
            "https://public-api.birdeye.so/public/search?query={query}",
            "https://api.birdeye.so/v1/search?query={query}",
            "https://api.birdeye.so/v2/search?query={query}",
            "https://public-api.birdeye.so/search/v1?query={query}",
            "https://public-api.birdeye.so/search/v2?query={query}"
        ]
    },
    "jupiter": {
        "token_list": [
            "https://token.jup.ag/strict",
            "https://token.jup.ag/all",
            "https://api.jup.ag/api/tokens/list",
            "https://api.jup.ag/api/tokens"
        ],
        "token_price": [
            "https://price.jup.ag/v4/price?ids={token_address}",
            "https://price.jup.ag/v1/price?ids={token_address}",
            "https://price.jup.ag/price?ids={token_address}",
            "https://api.jup.ag/api/v4/price?ids={token_address}"
        ]
    },
    "dexscreener": {
        "token_search": [
            "https://api.dexscreener.com/latest/dex/search?q={query}",
            "https://api.dexscreener.io/latest/dex/search?q={query}",
            "https://api.dexscreener.com/v1/dex/search?q={query}",
            "https://api.dexscreener.io/v1/dex/search?q={query}"
        ],
        "token_list": [
            "https://api.dexscreener.com/latest/dex/tokens/solana",
            "https://api.dexscreener.io/latest/dex/tokens/solana",
            "https://api.dexscreener.com/v1/dex/tokens/solana",
            "https://api.dexscreener.io/v1/dex/tokens/solana",
            "https://api.dexscreener.com/latest/dex/pairs/solana",
            "https://api.dexscreener.io/latest/dex/pairs/solana",
            "https://api.dexscreener.com/v1/dex/pairs/solana",
            "https://api.dexscreener.io/v1/dex/pairs/solana"
        ]
    },
    "solscan": {
        "token_info": [
            "https://api.solscan.io/token/meta?token={token_address}",
            "https://public-api.solscan.io/token/meta?token={token_address}",
            "https://api.solscan.io/v1/token/meta?token={token_address}",
            "https://public-api.solscan.io/v1/token/meta?token={token_address}"
        ],
        "token_holders": [
            "https://api.solscan.io/token/holders?token={token_address}",
            "https://public-api.solscan.io/token/holders?token={token_address}",
            "https://api.solscan.io/v1/token/holders?token={token_address}",
            "https://public-api.solscan.io/v1/token/holders?token={token_address}"
        ]
    },
    "helius": {
        "token_metadata": [
            "https://mainnet.helius-rpc.com/?api-key={api_key}",
            "https://api.helius.xyz/v0/tokens/metadata?api-key={api_key}",
            "https://mainnet.helius.xyz/v0/tokens/metadata?api-key={api_key}",
            "https://rpc.helius.xyz/?api-key={api_key}"
        ]
    }
}

# Test tokens and parameters for each service
TEST_PARAMS = {
    "birdeye": {
        "token_address": "So11111111111111111111111111111111111111112",  # SOL
        "query": "solana"
    },
    "jupiter": {
        "token_address": "So11111111111111111111111111111111111111112",  # SOL
    },
    "dexscreener": {
        "query": "solana"
    },
    "solscan": {
        "token_address": "So11111111111111111111111111111111111112",  # SOL
    },
    "helius": {
        "api_key": os.environ.get("HELIUS_API_KEY", "")
    }
}

# JSON payloads for POST requests
POST_PAYLOADS = {
    "helius": {
        "token_metadata": {
            "jsonrpc": "2.0",
            "id": "get-token-metadata",
            "method": "getTokenAccounts",
            "params": {
                "wallet": "So11111111111111111111111111111111111111112"
            }
        }
    }
}

# Validation functions for each endpoint type
def validate_birdeye_token_price(response: Dict[str, Any]) -> bool:
    """Validate BirdEye token price response"""
    if not response:
        return False
    
    # New BirdEye defi/price endpoint format
    if "success" in response and response["success"] is True and "data" in response:
        if isinstance(response["data"], dict) and "value" in response["data"]:
            return True
    # Legacy format support
    elif "data" in response and "value" in response["data"]:
        return True
    elif "price" in response:
        return True
    
    return False

def validate_birdeye_token_list(response: Dict[str, Any]) -> bool:
    """Validate BirdEye token list response"""
    if not response:
        return False
    
    if "data" in response and isinstance(response["data"], list) and len(response["data"]) > 0:
        return True
    elif isinstance(response, list) and len(response) > 0:
        return True
    
    return False

def validate_birdeye_token_search(response: Dict[str, Any]) -> bool:
    """Validate BirdEye token search response"""
    if not response:
        return False
    
    if "data" in response and isinstance(response["data"], list):
        return True
    elif isinstance(response, list):
        return True
    
    return False

def validate_jupiter_token_list(response: Any) -> bool:
    """Validate Jupiter token list response"""
    if not response:
        return False
    
    if isinstance(response, list) and len(response) > 0:
        return True
    
    return False

def validate_jupiter_token_price(response: Dict[str, Any]) -> bool:
    """Validate Jupiter token price response"""
    if not response:
        return False
    
    if "data" in response and TEST_PARAMS["jupiter"]["token_address"] in response["data"]:
        return True
    
    return False

def validate_dexscreener_token_search(response: Dict[str, Any]) -> bool:
    """Validate DexScreener token search response"""
    if not response:
        return False
    
    if "pairs" in response and isinstance(response["pairs"], list):
        return True
    
    return False

def validate_dexscreener_token_list(response: Dict[str, Any]) -> bool:
    """Validate DexScreener token list response"""
    if not response:
        return False
    
    if "pairs" in response and isinstance(response["pairs"], list):
        return True
    
    return False

def validate_solscan_token_info(response: Dict[str, Any]) -> bool:
    """Validate SolScan token info response"""
    if not response:
        return False
    
    if "succcess" in response and response["succcess"] is False:
        return False
    
    if "success" in response and response["success"] is False:
        return False
    
    if "address" in response or "mint" in response:
        return True
    
    return False

def validate_solscan_token_holders(response: Dict[str, Any]) -> bool:
    """Validate SolScan token holders response"""
    if not response:
        return False
    
    if "succcess" in response and response["succcess"] is False:
        return False
    
    if "success" in response and response["success"] is False:
        return False
    
    if "data" in response and isinstance(response["data"], list):
        return True
    
    return False

def validate_helius_token_metadata(response: Dict[str, Any]) -> bool:
    """Validate Helius token metadata response"""
    if not response:
        return False
    
    if "result" in response:
        return True
    
    return False

# Map of validation functions for each endpoint type
VALIDATION_FUNCTIONS = {
    "birdeye": {
        "token_price": validate_birdeye_token_price,
        "token_list": validate_birdeye_token_list,
        "token_search": validate_birdeye_token_search
    },
    "jupiter": {
        "token_list": validate_jupiter_token_list,
        "token_price": validate_jupiter_token_price
    },
    "dexscreener": {
        "token_search": validate_dexscreener_token_search,
        "token_list": validate_dexscreener_token_list
    },
    "solscan": {
        "token_info": validate_solscan_token_info,
        "token_holders": validate_solscan_token_holders
    },
    "helius": {
        "token_metadata": validate_helius_token_metadata
    }
}

# Headers for each service
API_HEADERS = {
    "birdeye": {
        "x-api-key": os.environ.get("BIRDEYE_API_KEY", ""),
        "content-type": "application/json"
    },
    "jupiter": {
        "content-type": "application/json"
    },
    "dexscreener": {
        "content-type": "application/json"
    },
    "solscan": {
        "content-type": "application/json",
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0",
        "token": os.environ.get("SOLSCAN_API_KEY", "")
    },
    "helius": {
        "content-type": "application/json"
    }
}

class ApiEndpointDiscovery:
    """
    API Endpoint Discovery System
    
    Automatically discovers working API endpoints for various services and
    maintains a registry of working endpoints.
    """
    
    def __init__(self):
        """Initialize the API endpoint discovery system"""
        self.running = False
        self.tasks = []
        self.session = None
        self.endpoints = {}
        
        # Load endpoints
        self._load_endpoints()
    
    def _load_endpoints(self) -> None:
        """Load endpoints from file"""
        try:
            if os.path.exists(ENDPOINT_FILE):
                with open(ENDPOINT_FILE, "r") as f:
                    self.endpoints = json.load(f)
                logger.info(f"Loaded {len(self.endpoints)} services from {ENDPOINT_FILE}")
        except Exception as e:
            logger.error(f"Error loading endpoints: {e}")
            self.endpoints = {}
    
    def _save_endpoints(self) -> None:
        """Save endpoints to file"""
        try:
            with open(ENDPOINT_FILE, "w") as f:
                json.dump(self.endpoints, f, indent=2)
            logger.info(f"Saved {len(self.endpoints)} services to {ENDPOINT_FILE}")
        except Exception as e:
            logger.error(f"Error saving endpoints: {e}")
    
    def get_best_endpoint(self, service: str, endpoint_type: str) -> Optional[str]:
        """
        Get the best endpoint for a service and endpoint type.
        
        Args:
            service: Service name
            endpoint_type: Endpoint type
            
        Returns:
            Best endpoint URL or None if not available
        """
        if service not in self.endpoints:
            return None
        
        if endpoint_type not in self.endpoints[service]:
            return None
        
        endpoints = self.endpoints[service][endpoint_type]
        
        if not endpoints:
            return None
        
        # Sort by success rate and response time
        sorted_endpoints = sorted(
            endpoints.items(),
            key=lambda x: (
                x[1]["success_rate"],
                -x[1]["avg_response_time"]
            ),
            reverse=True
        )
        
        if not sorted_endpoints:
            return None
        
        return sorted_endpoints[0][0]
    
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
            self.session = None
    
    async def test_endpoint(self, service: str, endpoint_type: str, url: str, method: str = "GET") -> Tuple[bool, float]:
        """
        Test an endpoint to see if it's working.
        
        Args:
            service: Service name
            endpoint_type: Endpoint type
            url: Endpoint URL
            method: HTTP method
            
        Returns:
            Tuple of (success, response_time)
        """
        await self.ensure_session()
        
        # Get headers for the service
        headers = API_HEADERS.get(service, {}).copy()
        
        # Format URL with test parameters
        formatted_url = url
        for param, value in TEST_PARAMS.get(service, {}).items():
            if param != "api_key" and isinstance(value, str):
                formatted_url = formatted_url.replace(f"{{{param}}}", value)
        
        # Add API key to URL for Helius if needed
        if service == "helius" and "api-key" not in formatted_url:
            api_key = TEST_PARAMS.get("helius", {}).get("api_key", "")
            if api_key:
                if "?" in formatted_url:
                    formatted_url += f"&api-key={api_key}"
                else:
                    formatted_url += f"?api-key={api_key}"
        
        # Get payload for POST requests
        json_data = {}
        if method == "POST" and service in POST_PAYLOADS and endpoint_type in POST_PAYLOADS[service]:
            json_data = POST_PAYLOADS[service][endpoint_type]
        
        # Get validation function
        validation_fn = VALIDATION_FUNCTIONS.get(service, {}).get(endpoint_type)
        
        if not validation_fn:
            logger.warning(f"No validation function for {service}/{endpoint_type}")
            return False, 0
        
        try:
            start_time = time.time()
            
            if method == "GET":
                async with self.session.get(formatted_url, headers=headers, timeout=10) as response:
                    if response.status != 200:
                        return False, 0
                    
                    data = await response.json()
                    response_time = time.time() - start_time
                    
                    return validation_fn(data), response_time
            elif method == "POST":
                async with self.session.post(formatted_url, headers=headers, json=json_data, timeout=10) as response:
                    if response.status != 200:
                        return False, 0
                    
                    data = await response.json()
                    response_time = time.time() - start_time
                    
                    return validation_fn(data), response_time
        except Exception as e:
            logger.error(f"Error testing endpoint {url}: {e}")
            return False, 0
    
    async def discover_endpoints(self, service: str, endpoint_type: str) -> None:
        """
        Discover working endpoints for a service and endpoint type.
        
        Args:
            service: Service name
            endpoint_type: Endpoint type
        """
        if service not in ENDPOINT_PATTERNS:
            logger.warning(f"No endpoint patterns defined for {service}")
            return
        
        if endpoint_type not in ENDPOINT_PATTERNS[service]:
            logger.warning(f"No endpoint patterns defined for {service}/{endpoint_type}")
            return
        
        # Initialize service and endpoint type in registry if they don't exist
        if service not in self.endpoints:
            self.endpoints[service] = {}
        
        if endpoint_type not in self.endpoints[service]:
            self.endpoints[service][endpoint_type] = {}
        
        # Store the best found endpoints
        best_endpoints = {}
        
        # Test all patterns
        for url in ENDPOINT_PATTERNS[service][endpoint_type]:
            logger.info(f"Testing endpoint {service}/{endpoint_type}: {url}")
            
            # Test both GET and POST methods
            for method in ["GET", "POST"]:
                success, response_time = await self.test_endpoint(service, endpoint_type, url, method)
                
                if success:
                    logger.info(f"Found working endpoint {service}/{endpoint_type}: {url} ({method})")
                    
                    # Create endpoint entry if it doesn't exist
                    if url not in self.endpoints[service][endpoint_type]:
                        self.endpoints[service][endpoint_type][url] = {
                            "method": method,
                            "success_count": 0,
                            "failure_count": 0,
                            "response_times": [],
                            "last_success": 0,
                            "last_failure": 0,
                            "success_rate": 0,
                            "avg_response_time": 0
                        }
                    
                    # Update endpoint stats
                    endpoint = self.endpoints[service][endpoint_type][url]
                    endpoint["method"] = method  # Use the method that worked
                    endpoint["success_count"] += 1
                    endpoint["last_success"] = time.time()
                    endpoint["response_times"].append(response_time)
                    
                    # Keep only the last 10 response times
                    if len(endpoint["response_times"]) > 10:
                        endpoint["response_times"] = endpoint["response_times"][-10:]
                    
                    # Update success rate and average response time
                    total_requests = endpoint["success_count"] + endpoint["failure_count"]
                    if total_requests > 0:
                        endpoint["success_rate"] = endpoint["success_count"] / total_requests
                    
                    if endpoint["response_times"]:
                        endpoint["avg_response_time"] = sum(endpoint["response_times"]) / len(endpoint["response_times"])
                    
                    # Add to best endpoints
                    best_endpoints[url] = endpoint
                    
                    # Stop testing after finding a working method
                    break
                else:
                    logger.info(f"Endpoint {service}/{endpoint_type}: {url} ({method}) is not working")
                    
                    # Create endpoint entry if it doesn't exist
                    if url in self.endpoints[service][endpoint_type]:
                        # Update endpoint stats
                        endpoint = self.endpoints[service][endpoint_type][url]
                        endpoint["failure_count"] += 1
                        endpoint["last_failure"] = time.time()
                        
                        # Update success rate
                        total_requests = endpoint["success_count"] + endpoint["failure_count"]
                        if total_requests > 0:
                            endpoint["success_rate"] = endpoint["success_count"] / total_requests
        
        # Keep only the top endpoints for each service/type
        if best_endpoints:
            # Sort by success rate and response time
            sorted_endpoints = sorted(
                best_endpoints.items(),
                key=lambda x: (
                    x[1]["success_rate"],
                    -x[1]["avg_response_time"]
                ),
                reverse=True
            )
            
            # Keep only the top endpoints
            top_endpoints = dict(sorted_endpoints[:MAX_ENDPOINTS_PER_SERVICE])
            
            # Update the registry with only the top endpoints
            # (keeping any existing endpoints that weren't tested this round)
            for url, endpoint in list(self.endpoints[service][endpoint_type].items()):
                if url not in top_endpoints and url not in best_endpoints:
                    # Keep existing endpoints that weren't tested this round
                    top_endpoints[url] = endpoint
            
            # Update the registry
            self.endpoints[service][endpoint_type] = top_endpoints
            
            # Save endpoints
            self._save_endpoints()
    
    async def _discovery_task(self) -> None:
        """Periodic task to discover endpoints"""
        while self.running:
            try:
                logger.info("Starting API endpoint discovery")
                
                # Discover endpoints for all services and endpoint types
                for service in ENDPOINT_PATTERNS:
                    for endpoint_type in ENDPOINT_PATTERNS[service]:
                        await self.discover_endpoints(service, endpoint_type)
                
                logger.info("API endpoint discovery complete")
                
                # Save endpoints
                self._save_endpoints()
                
                # Wait for next discovery
                await asyncio.sleep(DISCOVERY_INTERVAL)
            
            except Exception as e:
                logger.error(f"Error in discovery task: {e}")
                await asyncio.sleep(60)  # Wait before retrying
    
    async def start(self) -> None:
        """Start the API endpoint discovery system"""
        if self.running:
            return
        
        self.running = True
        await self.ensure_session()
        
        # Start discovery task
        self.tasks.append(
            asyncio.create_task(self._discovery_task())
        )
        
        logger.info("API endpoint discovery started")
    
    async def stop(self) -> None:
        """Stop the API endpoint discovery system"""
        if not self.running:
            return
        
        self.running = False
        
        # Cancel tasks
        for task in self.tasks:
            task.cancel()
        
        self.tasks = []
        
        # Close session
        await self.close()
        
        logger.info("API endpoint discovery stopped")

# Create singleton instance
api_discovery = ApiEndpointDiscovery()

async def test_discovery():
    """Test the API endpoint discovery system"""
    print("Testing API Endpoint Discovery...")
    
    # Initialize and test just a few specific endpoints
    await api_discovery.ensure_session()
    
    # Test a few selected endpoints directly
    test_endpoints = [
        ("birdeye", "token_price", "https://public-api.birdeye.so/public/price?address={token_address}", "GET"),
        ("jupiter", "token_list", "https://token.jup.ag/strict", "GET"),
        ("dexscreener", "token_search", "https://api.dexscreener.com/latest/dex/search?q={query}", "GET")
    ]
    
    print("\nTesting specific endpoints:")
    for service, endpoint_type, url, method in test_endpoints:
        print(f"\nTesting {service}/{endpoint_type}: {url}")
        success, response_time = await api_discovery.test_endpoint(service, endpoint_type, url, method)
        print(f"  Success: {success}")
        if success:
            print(f"  Response time: {response_time:.2f}s")
            
            # Add to endpoints registry for demonstration
            if service not in api_discovery.endpoints:
                api_discovery.endpoints[service] = {}
                
            if endpoint_type not in api_discovery.endpoints[service]:
                api_discovery.endpoints[service][endpoint_type] = {}
                
            api_discovery.endpoints[service][endpoint_type][url] = {
                "method": method,
                "success_count": 1,
                "failure_count": 0,
                "response_times": [response_time],
                "last_success": time.time(),
                "last_failure": 0,
                "success_rate": 1.0,
                "avg_response_time": response_time
            }
    
    # Test getting best endpoints
    print("\nBest endpoints:")
    for service in api_discovery.endpoints:
        for endpoint_type in api_discovery.endpoints[service]:
            best_endpoint = api_discovery.get_best_endpoint(service, endpoint_type)
            print(f"  {service}/{endpoint_type}: {best_endpoint}")
    
    # Save endpoints
    api_discovery._save_endpoints()
    
    # Close session
    await api_discovery.close()

if __name__ == "__main__":
    asyncio.run(test_discovery())