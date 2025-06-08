"""
Enhanced API Endpoint Discovery

This module provides automatic discovery and validation of API endpoints
across multiple services. It constantly seeks new working endpoints and
validates them to ensure the system always has functional API access.

Key features:
1. Automated discovery of new API endpoints
2. Multi-stage validation process
3. Endpoint scoring and prioritization
4. Adaptive retry strategies
5. Cross-reference endpoint verification
"""

import os
import json
import time
import random
import logging
import asyncio
import aiohttp
import hashlib
import traceback
from typing import Dict, List, Any, Optional, Tuple, Set
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_endpoint_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_endpoint_discovery")

# Constants
DATA_DIR = "data"
ENDPOINTS_DIR = os.path.join(DATA_DIR, "endpoints")
ENDPOINTS_FILE = os.path.join(DATA_DIR, "api_endpoints.json")
DISCOVERY_HISTORY_FILE = os.path.join(ENDPOINTS_DIR, "discovery_history.json")

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(ENDPOINTS_DIR, exist_ok=True)

class APIEndpointDiscovery:
    """
    Discovers and validates API endpoints across multiple services.
    """
    
    def __init__(self):
        """Initialize the API endpoint discovery system"""
        logger.info("Initializing Enhanced API Endpoint Discovery")
        
        # Services to discover
        self.services = [
            "birdeye",
            "dexscreener",
            "goplus",
            "jupiter",
            "solscan",
            "helius",
            "tweetscout"
        ]
        
        # API endpoints
        self.endpoints = self._load_endpoints()
        
        # Discovery history
        self.discovery_history = self._load_discovery_history()
        
        # Session for making requests
        self.session = None
        
        # Discovery settings
        self.config = {
            "discovery_interval": 3600,  # 1 hour
            "validation_retries": 3,     # Number of validation retries
            "validation_timeout": 10,    # Timeout for validation requests (seconds)
            "max_endpoints_per_service": 10,  # Maximum endpoints to store per service
            "endpoint_score_threshold": 0.5,  # Minimum score for an endpoint to be considered valid
        }
        
        # Common endpoint patterns
        self.endpoint_patterns = {
            "birdeye": [
                "https://api.birdeye.so",
                "https://public-api.birdeye.so",
                "https://pro-api.birdeye.so",
                "https://api.birdeye.com",
                "https://public-api.birdeye.com",
                "https://api-solana.birdeye.so",
                "https://birdapp.birdeye.so/api"
            ],
            "dexscreener": [
                "https://api.dexscreener.com",
                "https://api-staging.dexscreener.com",
                "https://cdn.dexscreener.com/api",
                "https://live.dexscreener.com/api"
            ],
            "jupiter": [
                "https://price.jup.ag",
                "https://token.jup.ag",
                "https://api.jup.ag",
                "https://quote-api.jup.ag"
            ],
            "solscan": [
                "https://api.solscan.io",
                "https://public-api.solscan.io",
                "https://pro-api.solscan.io",
                "https://api-v2.solscan.io",
                "https://cdn.solscan.io/api"
            ],
            "helius": [
                "https://api.helius.xyz",
                "https://rpc.helius.xyz",
                "https://mainnet.helius-rpc.com",
                "https://mainnet.helius.xyz"
            ],
            "goplus": [
                "https://api.gopluslabs.io",
                "https://api-security.gopluslabs.io",
                "https://api-sol.gopluslabs.io",
                "https://api-sol-token.gopluslabs.io"
            ],
            "tweetscout": [
                "https://api.tweetscout.io",
                "https://v2.api.tweetscout.io",
                "https://analytics.tweetscout.io/api"
            ]
        }
        
        # Endpoint validation tests
        self.validation_tests = {
            "birdeye": [
                {
                    "path": "/v1/tokens",
                    "params": {"chain": "solana"},
                    "method": "GET",
                    "expected_status": 200,
                    "expected_content_type": "application/json",
                    "validation_key": "data"
                },
                {
                    "path": "/v2/defi/trending",
                    "params": {"chain": "solana"},
                    "method": "GET",
                    "expected_status": 200,
                    "expected_content_type": "application/json",
                    "validation_key": "data"
                }
            ],
            "dexscreener": [
                {
                    "path": "/latest/dex/search",
                    "params": {"q": "solana"},
                    "method": "GET",
                    "expected_status": 200,
                    "expected_content_type": "application/json",
                    "validation_key": "pairs"
                },
                {
                    "path": "/latest/dex/tokens",
                    "params": {"q": "SOL"},
                    "method": "GET",
                    "expected_status": 200,
                    "expected_content_type": "application/json",
                    "validation_key": "pairs"
                }
            ],
            "jupiter": [
                {
                    "path": "/all",
                    "params": {},
                    "method": "GET",
                    "expected_status": 200,
                    "expected_content_type": "application/json",
                    "validation_key": None
                }
            ],
            "solscan": [
                {
                    "path": "/v2/token/list",
                    "params": {},
                    "method": "GET",
                    "expected_status": 200,
                    "expected_content_type": "application/json",
                    "validation_key": "data"
                }
            ],
            "helius": [
                {
                    "path": "/v0/addresses/TOKEN_ADDRESS/transactions",
                    "params": {"limit": "1"},
                    "method": "GET",
                    "expected_status": [200, 400, 401],  # May need API key
                    "expected_content_type": "application/json",
                    "validation_key": None
                }
            ],
            "goplus": [
                {
                    "path": "/api/v1/token_security/solana",
                    "params": {"contract_addresses": "So11111111111111111111111111111111111111112"},
                    "method": "GET",
                    "expected_status": [200, 400, 401],  # May need API key
                    "expected_content_type": "application/json",
                    "validation_key": None
                }
            ],
            "tweetscout": [
                {
                    "path": "/v2/tweets/search",
                    "params": {"query": "solana"},
                    "method": "GET",
                    "expected_status": [200, 401, 403],  # May need API key
                    "expected_content_type": "application/json",
                    "validation_key": None
                }
            ]
        }
        
    def _load_endpoints(self) -> Dict[str, Any]:
        """Load API endpoints from file"""
        try:
            if os.path.exists(ENDPOINTS_FILE):
                with open(ENDPOINTS_FILE, "r") as f:
                    return json.load(f)
            return self._create_default_endpoints()
        except Exception as e:
            logger.error(f"Error loading API endpoints: {e}")
            return self._create_default_endpoints()
            
    def _create_default_endpoints(self) -> Dict[str, Any]:
        """Create default endpoints structure"""
        endpoints = {}
        
        for service in self.services:
            endpoints[service] = {
                "base_urls": self.endpoint_patterns.get(service, [])[:2],
                "last_updated": time.time(),
                "endpoints": {}
            }
            
        return endpoints
        
    def _save_endpoints(self) -> None:
        """Save API endpoints to file"""
        try:
            with open(ENDPOINTS_FILE, "w") as f:
                json.dump(self.endpoints, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving API endpoints: {e}")
            
    def _load_discovery_history(self) -> Dict[str, Any]:
        """Load discovery history from file"""
        try:
            if os.path.exists(DISCOVERY_HISTORY_FILE):
                with open(DISCOVERY_HISTORY_FILE, "r") as f:
                    return json.load(f)
            return {"services": {}}
        except Exception as e:
            logger.error(f"Error loading discovery history: {e}")
            return {"services": {}}
            
    def _save_discovery_history(self) -> None:
        """Save discovery history to file"""
        try:
            with open(DISCOVERY_HISTORY_FILE, "w") as f:
                json.dump(self.discovery_history, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving discovery history: {e}")
            
    def _add_to_discovery_history(self, service: str, base_url: str, success: bool, details: Dict[str, Any]) -> None:
        """
        Add an entry to the discovery history.
        
        Args:
            service: Service name
            base_url: Base URL
            success: Whether discovery was successful
            details: Discovery details
        """
        try:
            if service not in self.discovery_history["services"]:
                self.discovery_history["services"][service] = []
                
            entry = {
                "timestamp": time.time(),
                "base_url": base_url,
                "success": success,
                "details": details
            }
            
            self.discovery_history["services"][service].append(entry)
            
            # Limit history size
            if len(self.discovery_history["services"][service]) > 100:
                self.discovery_history["services"][service] = self.discovery_history["services"][service][-100:]
                
            self._save_discovery_history()
        except Exception as e:
            logger.error(f"Error adding to discovery history: {e}")
            
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None:
            self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20))
            
    async def close(self) -> None:
        """Close the session"""
        if self.session:
            await self.session.close()
            self.session = None
            
    async def discover_all_endpoints(self) -> Dict[str, List[str]]:
        """
        Discover endpoints for all services.
        
        Returns:
            Dict mapping service names to lists of discovered endpoints
        """
        logger.info("Discovering endpoints for all services...")
        
        await self.ensure_session()
        
        discovered_endpoints = {}
        
        for service in self.services:
            discovered = await self.discover_service_endpoints(service)
            discovered_endpoints[service] = discovered
            
        return discovered_endpoints
        
    async def discover_service_endpoints(self, service: str) -> List[str]:
        """
        Discover endpoints for a service.
        
        Args:
            service: Service name
            
        Returns:
            List of discovered base URLs
        """
        logger.info(f"Discovering endpoints for {service}...")
        
        await self.ensure_session()
        
        discovered_endpoints = []
        
        # Try predefined patterns first
        patterns = self.endpoint_patterns.get(service, [])
        for base_url in patterns:
            if base_url not in discovered_endpoints:
                valid, score, details = await self.validate_base_url(service, base_url)
                
                if valid:
                    discovered_endpoints.append(base_url)
                    
                # Add to discovery history
                self._add_to_discovery_history(service, base_url, valid, {
                    "score": score,
                    "details": details
                })
                
        # Update endpoints in main config
        if discovered_endpoints:
            if service not in self.endpoints:
                self.endpoints[service] = {
                    "base_urls": [],
                    "last_updated": time.time(),
                    "endpoints": {}
                }
                
            # Sort by recently validated working endpoints
            working_endpoints = [e for e in discovered_endpoints if e in self.endpoints[service].get("base_urls", [])]
            new_endpoints = [e for e in discovered_endpoints if e not in self.endpoints[service].get("base_urls", [])]
            
            # Limit total endpoints
            all_endpoints = working_endpoints + new_endpoints
            if len(all_endpoints) > self.config["max_endpoints_per_service"]:
                all_endpoints = all_endpoints[:self.config["max_endpoints_per_service"]]
                
            self.endpoints[service]["base_urls"] = all_endpoints
            self.endpoints[service]["last_updated"] = time.time()
            
            # Save updated endpoints
            self._save_endpoints()
            
            # Log results
            logger.info(f"Discovered {len(discovered_endpoints)} endpoints for {service}: {', '.join(discovered_endpoints[:3])}")
        else:
            logger.warning(f"No valid endpoints discovered for {service}")
            
        return discovered_endpoints
        
    async def validate_base_url(self, service: str, base_url: str) -> Tuple[bool, float, Dict[str, Any]]:
        """
        Validate a base URL for a service.
        
        Args:
            service: Service name
            base_url: Base URL to validate
            
        Returns:
            Tuple of (is_valid, score, details)
        """
        logger.debug(f"Validating {base_url} for {service}...")
        
        await self.ensure_session()
        
        # Get validation tests for this service
        tests = self.validation_tests.get(service, [])
        if not tests:
            logger.warning(f"No validation tests defined for {service}")
            return False, 0.0, {"error": "No validation tests defined"}
            
        # Run validation tests
        results = []
        for test_idx, test in enumerate(tests):
            # Replace placeholder in path if needed
            path = test["path"]
            if "TOKEN_ADDRESS" in path:
                path = path.replace("TOKEN_ADDRESS", "So11111111111111111111111111111111111111112")
                
            # Build request URL
            url = f"{base_url}{path}"
            
            # Add API key header if available (would need to be implemented in a real system)
            headers = {}
            
            # Run test with retries
            test_result = {
                "test_idx": test_idx,
                "url": url,
                "success": False,
                "status": None,
                "content_type": None,
                "error": None,
                "latency": 0.0
            }
            
            for attempt in range(self.config["validation_retries"]):
                try:
                    start_time = time.time()
                    
                    # Make request
                    if test["method"] == "GET":
                        async with self.session.get(url, params=test["params"], headers=headers, 
                                                  timeout=self.config["validation_timeout"]) as response:
                            status = response.status
                            content_type = response.headers.get("Content-Type", "")
                            
                            # Check status code
                            expected_status = test["expected_status"]
                            if isinstance(expected_status, list):
                                status_match = status in expected_status
                            else:
                                status_match = status == expected_status
                                
                            # Check content type
                            expected_content_type = test["expected_content_type"]
                            content_type_match = expected_content_type in content_type
                            
                            # Check response content if status is 200
                            content_valid = False
                            if status == 200 and test["validation_key"] is not None:
                                try:
                                    data = await response.json()
                                    content_valid = test["validation_key"] in data
                                except:
                                    content_valid = False
                            else:
                                content_valid = True  # Skip content validation if not 200 or no validation key
                                
                            # Record results
                            latency = time.time() - start_time
                            
                            test_result.update({
                                "success": status_match and content_type_match and content_valid,
                                "status": status,
                                "content_type": content_type,
                                "latency": latency
                            })
                            
                            # Break if successful
                            if test_result["success"]:
                                break
                                
                except asyncio.TimeoutError:
                    test_result["error"] = "Timeout"
                    latency = self.config["validation_timeout"]
                    test_result["latency"] = latency
                except Exception as e:
                    test_result["error"] = str(e)
                    latency = time.time() - start_time
                    test_result["latency"] = latency
                    
                # Add delay between retries
                if attempt < self.config["validation_retries"] - 1 and not test_result["success"]:
                    await asyncio.sleep(1)
                    
            results.append(test_result)
            
        # Calculate score based on results
        successes = sum(1 for r in results if r["success"])
        if not results:
            return False, 0.0, {"error": "No tests were run"}
            
        score = successes / len(results)
        is_valid = score >= self.config["endpoint_score_threshold"]
        
        details = {
            "tests": len(results),
            "successes": successes,
            "score": score,
            "results": results
        }
        
        return is_valid, score, details
        
    async def discover_new_endpoints(self) -> Dict[str, List[str]]:
        """
        Discover new endpoints for all services.
        
        Returns:
            Dict mapping service names to lists of discovered endpoints
        """
        logger.info("Discovering new endpoints for all services...")
        
        await self.ensure_session()
        
        new_endpoints = {}
        
        for service in self.services:
            # Skip services that were recently updated
            last_updated = self.endpoints.get(service, {}).get("last_updated", 0)
            if time.time() - last_updated < self.config["discovery_interval"]:
                logger.debug(f"Skipping discovery for {service} - discovered recently")
                continue
                
            new = await self.discover_service_endpoints(service)
            new_endpoints[service] = new
            
        return new_endpoints
        
    async def validate_existing_endpoints(self) -> Dict[str, List[Tuple[str, bool]]]:
        """
        Validate existing endpoints for all services.
        
        Returns:
            Dict mapping service names to lists of (endpoint, is_valid) tuples
        """
        logger.info("Validating existing endpoints for all services...")
        
        await self.ensure_session()
        
        validation_results = {}
        
        for service in self.services:
            # Get existing endpoints
            base_urls = self.endpoints.get(service, {}).get("base_urls", [])
            
            results = []
            for base_url in base_urls:
                valid, score, details = await self.validate_base_url(service, base_url)
                results.append((base_url, valid))
                
                # Add to discovery history
                self._add_to_discovery_history(service, base_url, valid, {
                    "score": score,
                    "details": details
                })
                
            # Update endpoints order to prioritize working ones
            working_urls = [url for url, valid in results if valid]
            non_working_urls = [url for url, valid in results if not valid]
            
            if service in self.endpoints:
                # Update with working URLs first, then add non-working ones at the end
                self.endpoints[service]["base_urls"] = working_urls + non_working_urls
                self.endpoints[service]["last_updated"] = time.time()
                
                # Save updated endpoints
                self._save_endpoints()
                
            validation_results[service] = results
            
        return validation_results
        
    def get_endpoints_for_service(self, service: str) -> List[str]:
        """
        Get endpoints for a service.
        
        Args:
            service: Service name
            
        Returns:
            List of base URLs for the service
        """
        return self.endpoints.get(service, {}).get("base_urls", [])
        
    def get_best_endpoint_for_service(self, service: str) -> Optional[str]:
        """
        Get the best endpoint for a service.
        
        Args:
            service: Service name
            
        Returns:
            Best base URL for the service or None if no endpoints available
        """
        base_urls = self.endpoints.get(service, {}).get("base_urls", [])
        if base_urls:
            return base_urls[0]
        return None
        
    async def validate_endpoint_connectivity(self, service: str, base_url: str) -> bool:
        """
        Validate basic connectivity to an endpoint.
        
        Args:
            service: Service name
            base_url: Base URL to validate
            
        Returns:
            True if the endpoint is reachable
        """
        logger.debug(f"Validating connectivity to {base_url} for {service}...")
        
        await self.ensure_session()
        
        try:
            # Simple HEAD request to check if the endpoint is reachable
            async with self.session.head(base_url, timeout=5) as response:
                return response.status < 500  # Consider any non-server error as reachable
        except Exception as e:
            logger.debug(f"Connectivity check failed for {base_url}: {e}")
            return False
            
    async def check_all_endpoints(self) -> Dict[str, Any]:
        """
        Check all endpoints for all services.
        
        Returns:
            Dict with check results
        """
        logger.info("Checking all endpoints...")
        
        await self.ensure_session()
        
        results = {}
        all_working = True
        
        for service in self.services:
            base_urls = self.endpoints.get(service, {}).get("base_urls", [])
            service_results = []
            
            for base_url in base_urls:
                valid = await self.validate_endpoint_connectivity(service, base_url)
                service_results.append({"url": base_url, "valid": valid})
                
            working_count = sum(1 for r in service_results if r["valid"])
            service_working = working_count > 0
            
            results[service] = {
                "working": service_working,
                "working_count": working_count,
                "total_count": len(service_results),
                "endpoints": service_results
            }
            
            all_working = all_working and service_working
            
        summary = {
            "timestamp": time.time(),
            "all_working": all_working,
            "services": results
        }
        
        # Save summary to file
        try:
            summary_file = os.path.join(ENDPOINTS_DIR, "endpoints_check.json")
            with open(summary_file, "w") as f:
                json.dump(summary, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving endpoints check summary: {e}")
            
        return summary
        
    async def get_service_endpoint_health(self, service: str) -> Dict[str, Any]:
        """
        Get health information for all endpoints of a service.
        
        Args:
            service: Service name
            
        Returns:
            Dict with health information
        """
        base_urls = self.endpoints.get(service, {}).get("base_urls", [])
        
        # Load discovery history for this service
        service_history = self.discovery_history.get("services", {}).get(service, [])
        
        # Group history by base URL
        url_history = {}
        for entry in service_history:
            base_url = entry.get("base_url")
            if base_url:
                if base_url not in url_history:
                    url_history[base_url] = []
                url_history[base_url].append(entry)
                
        # Calculate health metrics for each base URL
        health_metrics = []
        for base_url in base_urls:
            entries = url_history.get(base_url, [])
            
            # Calculate success rate
            if entries:
                success_count = sum(1 for e in entries if e.get("success", False))
                success_rate = success_count / len(entries)
            else:
                success_rate = 0.0
                
            # Get latest validation result
            latest_entry = entries[-1] if entries else None
            
            health_metrics.append({
                "base_url": base_url,
                "success_rate": success_rate,
                "last_checked": latest_entry.get("timestamp") if latest_entry else None,
                "last_status": latest_entry.get("success") if latest_entry else None
            })
            
        return {
            "service": service,
            "endpoints": health_metrics,
            "last_updated": self.endpoints.get(service, {}).get("last_updated")
        }


# Global instance
endpoint_discovery = APIEndpointDiscovery()

async def discover_and_check():
    """Discover and check endpoints"""
    try:
        await endpoint_discovery.ensure_session()
        
        # Initial discovery
        await endpoint_discovery.discover_all_endpoints()
        
        # Validate existing endpoints
        await endpoint_discovery.validate_existing_endpoints()
        
        # Check all endpoints
        await endpoint_discovery.check_all_endpoints()
        
    except Exception as e:
        logger.error(f"Error in discovery: {e}")
        logger.error(traceback.format_exc())
    finally:
        await endpoint_discovery.close()

if __name__ == "__main__":
    try:
        asyncio.run(discover_and_check())
    except KeyboardInterrupt:
        logger.info("Endpoint discovery interrupted")
    except Exception as e:
        logger.error(f"Error in endpoint discovery: {e}")
        logger.error(traceback.format_exc())