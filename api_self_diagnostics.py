#!/usr/bin/env python3
"""
API Self-Diagnostics System

This module provides comprehensive API debugging, diagnosis, and self-healing
capabilities for the token discovery system. It automatically detects API issues,
tests various endpoints, and implements recovery strategies without human intervention.

Key features:
1. Comprehensive API endpoint testing
2. Detailed error classification and diagnostics
3. Automatic recovery strategies
4. Health reporting and monitoring
5. API service configuration management
"""

import os
import json
import time
import logging
import aiohttp
import asyncio
import traceback
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple, Set, Callable

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("api_diagnostics")

# API diagnostics configuration
DIAGNOSTICS_CONFIG = {
    # API services to check
    "services": [
        {
            "name": "dexscreener",
            "priority": 1,
            "endpoints": [
                {
                    "name": "token_search",
                    "url_templates": [
                        "https://api.dexscreener.com/latest/dex/search?q={query}",
                        "https://api.dexscreener.io/latest/dex/search?q={query}"
                    ],
                    "test_params": {"query": "solana"},
                    "success_criteria": lambda r: isinstance(r, dict) and "pairs" in r and len(r.get("pairs", [])) > 0
                },
                {
                    "name": "token_details",
                    "url_templates": [
                        "https://api.dexscreener.com/latest/dex/tokens/solana/{token_address}",
                        "https://api.dexscreener.io/latest/dex/tokens/solana/{token_address}"
                    ],
                    "test_params": {"token_address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"},  # USDC
                    "success_criteria": lambda r: isinstance(r, dict) and "pairs" in r and len(r.get("pairs", [])) > 0
                }
            ]
        },
        {
            "name": "jupiter",
            "priority": 2,
            "endpoints": [
                {
                    "name": "token_list",
                    "url_templates": [
                        "https://token.jup.ag/strict",
                        "https://token.jup.ag/all"
                    ],
                    "test_params": {},
                    "success_criteria": lambda r: isinstance(r, list) and len(r) > 100
                },
                {
                    "name": "token_price",
                    "url_templates": [
                        "https://price.jup.ag/v4/price?ids={token_address}",
                        "https://quote-api.jup.ag/v6/price?ids={token_address}"
                    ],
                    "test_params": {"token_address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"},  # USDC
                    "success_criteria": lambda r: isinstance(r, dict) and "data" in r
                }
            ]
        },
        {
            "name": "birdeye",
            "priority": 3,
            "endpoints": [
                {
                    "name": "token_price",
                    "url_templates": [
                        "https://public-api.birdeye.so/defi/price?address={token_address}",
                        "https://api.birdeye.so/defi/price?address={token_address}",
                        "https://public-api.birdeye.so/public/tokenPrice?address={token_address}"
                    ],
                    "test_params": {"token_address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"},  # USDC
                    "success_criteria": lambda r: isinstance(r, dict) and (("data" in r and "value" in r["data"]) or ("result" in r and "value" in r["result"]))
                }
            ]
        },
        {
            "name": "solscan",
            "priority": 4,
            "endpoints": [
                {
                    "name": "token_info",
                    "url_templates": [
                        "https://api.solscan.io/token/meta?token={token_address}",
                        "https://public-api.solscan.io/token/meta?token={token_address}"
                    ],
                    "test_params": {"token_address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"},  # USDC
                    "success_criteria": lambda r: isinstance(r, dict) and "tokenMint" in r
                }
            ]
        },
        {
            "name": "helius",
            "priority": 5,
            "headers": {
                "x-api-key": os.environ.get("HELIUS_API_KEY", "")
            },
            "endpoints": [
                {
                    "name": "token_metadata",
                    "url_templates": [
                        "https://api.helius.xyz/v0/tokens/metadata?api-key={api_key}&mints={token_address}"
                    ],
                    "test_params": {
                        "token_address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
                        "api_key": os.environ.get("HELIUS_API_KEY", "")
                    },
                    "success_criteria": lambda r: isinstance(r, dict) and "tokens" in r and len(r.get("tokens", [])) > 0
                }
            ]
        }
    ],
    
    # Common error patterns and recovery strategies
    "error_patterns": [
        {
            "type": "rate_limit",
            "patterns": ["rate limit", "too many requests", "429"],
            "recovery": "exponential_backoff"
        },
        {
            "type": "timeout",
            "patterns": ["timeout", "timed out", "deadline exceeded"],
            "recovery": "retry_with_longer_timeout"
        },
        {
            "type": "connection_error",
            "patterns": ["connection", "refused", "reset", "closed"],
            "recovery": "retry_with_different_endpoint"
        },
        {
            "type": "auth_error",
            "patterns": ["unauthorized", "forbidden", "authentication", "401", "403"],
            "recovery": "check_api_keys"
        },
        {
            "type": "not_found",
            "patterns": ["not found", "404"],
            "recovery": "check_parameters"
        },
        {
            "type": "server_error",
            "patterns": ["server error", "internal", "500", "502", "503", "504"],
            "recovery": "retry_with_different_endpoint"
        }
    ]
}

class ApiDiagnostics:
    """
    API diagnostics and self-healing system.
    """
    
    def __init__(self):
        """Initialize the API diagnostics system."""
        self.config = DIAGNOSTICS_CONFIG
        self.results = {}
        self.operational_endpoints = {}
        self.failed_endpoints = {}
        self.last_diagnostics_run = 0
        self.session = None
        self.api_endpoints_file = "data/api_endpoints.json"
        self.diagnostics_results_file = "data/api_diagnostics.json"
        
        # Ensure directories exist
        os.makedirs("data", exist_ok=True)
        
        # Load existing API endpoints if available
        self._load_api_endpoints()
    
    def _load_api_endpoints(self) -> None:
        """Load existing API endpoints configuration."""
        try:
            if os.path.exists(self.api_endpoints_file):
                with open(self.api_endpoints_file, 'r') as f:
                    self.operational_endpoints = json.load(f)
                    logger.info(f"Loaded {len(self.operational_endpoints)} services from {self.api_endpoints_file}")
            else:
                logger.info(f"No existing API endpoints file found at {self.api_endpoints_file}")
                self.operational_endpoints = {}
        except Exception as e:
            logger.error(f"Error loading API endpoints: {e}")
            self.operational_endpoints = {}
    
    def _save_api_endpoints(self) -> None:
        """Save operational API endpoints to file."""
        try:
            with open(self.api_endpoints_file, 'w') as f:
                json.dump(self.operational_endpoints, f, indent=2)
                logger.info(f"Saved API endpoints to {self.api_endpoints_file}")
        except Exception as e:
            logger.error(f"Error saving API endpoints: {e}")
    
    def _save_diagnostics_results(self) -> None:
        """Save diagnostics results to file."""
        try:
            with open(self.diagnostics_results_file, 'w') as f:
                json.dump(self.results, f, indent=2)
                logger.info(f"Saved diagnostics results to {self.diagnostics_results_file}")
        except Exception as e:
            logger.error(f"Error saving diagnostics results: {e}")
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session."""
        if self.session is None:
            self.session = aiohttp.ClientSession()
    
    async def close(self) -> None:
        """Close the session."""
        if self.session is not None:
            await self.session.close()
            self.session = None
    
    async def _test_endpoint(self, service: str, endpoint_name: str, url_template: str, 
                             test_params: Dict[str, Any], success_criteria: Callable,
                             headers: Optional[Dict[str, str]] = None) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
        """
        Test a specific API endpoint.
        
        Args:
            service: Service name
            endpoint_name: Endpoint name
            url_template: URL template
            test_params: Test parameters to substitute in URL
            success_criteria: Function to determine if response is successful
            headers: Optional headers to include
            
        Returns:
            Tuple of (success, response_data, error_message)
        """
        await self.ensure_session()
        
        # Format URL with test parameters
        try:
            url = url_template.format(**test_params)
        except KeyError as e:
            return False, None, f"Missing parameter in URL template: {e}"
        
        try:
            # Make request
            async with self.session.get(url, headers=headers, timeout=10) as response:
                if response.status != 200:
                    return False, None, f"HTTP error: {response.status}"
                
                # Parse response
                try:
                    data = await response.json()
                except Exception as e:
                    return False, None, f"Error parsing response: {e}"
                
                # Check if response meets success criteria
                if success_criteria(data):
                    return True, data, None
                else:
                    return False, data, "Response didn't meet success criteria"
        except asyncio.TimeoutError:
            return False, None, "Request timed out"
        except Exception as e:
            return False, None, f"Request error: {str(e)}"
    
    async def run_diagnostics(self, force: bool = False) -> Dict[str, Any]:
        """
        Run comprehensive API diagnostics.
        
        Args:
            force: Force running diagnostics even if recently run
            
        Returns:
            Diagnostics results
        """
        # Check if diagnostics were run recently (within the last hour)
        current_time = time.time()
        if not force and (current_time - self.last_diagnostics_run) < 3600:
            logger.info("Skipping diagnostics: last run was less than an hour ago")
            return self.results
        
        logger.info("Running API diagnostics...")
        self.last_diagnostics_run = current_time
        self.results = {
            "timestamp": datetime.now().isoformat(),
            "services": {}
        }
        
        # Test endpoints for each service
        for service in self.config["services"]:
            service_name = service["name"]
            logger.info(f"Testing service: {service_name}")
            self.results["services"][service_name] = {
                "endpoints": {},
                "operational": False
            }
            
            # Get headers for service if any
            headers = service.get("headers", {})
            
            # Initialize service in operational endpoints if not present
            if service_name not in self.operational_endpoints:
                self.operational_endpoints[service_name] = {}
            
            # Initialize service in failed endpoints if not present
            if service_name not in self.failed_endpoints:
                self.failed_endpoints[service_name] = {}
            
            # Test each endpoint
            working_endpoints_count = 0
            for endpoint in service["endpoints"]:
                endpoint_name = endpoint["name"]
                logger.info(f"Testing endpoint: {endpoint_name}")
                self.results["services"][service_name]["endpoints"][endpoint_name] = {
                    "url_templates": endpoint["url_templates"],
                    "results": {}
                }
                
                # Initialize endpoint in operational endpoints if not present
                if endpoint_name not in self.operational_endpoints[service_name]:
                    self.operational_endpoints[service_name][endpoint_name] = {}
                
                # Initialize endpoint in failed endpoints if not present
                if endpoint_name not in self.failed_endpoints[service_name]:
                    self.failed_endpoints[service_name][endpoint_name] = {}
                
                # Test each URL template
                working_url_found = False
                for url_template in endpoint["url_templates"]:
                    logger.info(f"Testing URL template: {url_template}")
                    success, data, error = await self._test_endpoint(
                        service_name, 
                        endpoint_name, 
                        url_template, 
                        endpoint["test_params"],
                        endpoint["success_criteria"],
                        headers
                    )
                    
                    self.results["services"][service_name]["endpoints"][endpoint_name]["results"][url_template] = {
                        "success": success,
                        "error": error
                    }
                    
                    if success:
                        logger.info(f"✅ {service_name}/{endpoint_name}: {url_template} is working")
                        working_url_found = True
                        
                        # Update operational endpoints
                        self.operational_endpoints[service_name][endpoint_name][url_template] = {
                            "method": "GET",
                            "success_count": self.operational_endpoints[service_name][endpoint_name].get(url_template, {}).get("success_count", 0) + 1,
                            "failure_count": self.operational_endpoints[service_name][endpoint_name].get(url_template, {}).get("failure_count", 0),
                            "response_times": self.operational_endpoints[service_name][endpoint_name].get(url_template, {}).get("response_times", []) + [0.5],  # Placeholder response time
                            "last_success": current_time,
                            "last_failure": self.operational_endpoints[service_name][endpoint_name].get(url_template, {}).get("last_failure", 0),
                            "success_rate": 1.0,  # Will be recalculated later
                            "avg_response_time": 0.5  # Will be recalculated later
                        }
                        
                        # Recalculate success rate and average response time
                        success_count = self.operational_endpoints[service_name][endpoint_name][url_template]["success_count"]
                        failure_count = self.operational_endpoints[service_name][endpoint_name][url_template]["failure_count"]
                        total_count = success_count + failure_count
                        if total_count > 0:
                            self.operational_endpoints[service_name][endpoint_name][url_template]["success_rate"] = success_count / total_count
                        
                        response_times = self.operational_endpoints[service_name][endpoint_name][url_template]["response_times"]
                        if response_times:
                            self.operational_endpoints[service_name][endpoint_name][url_template]["avg_response_time"] = sum(response_times) / len(response_times)
                        
                        # Remove from failed endpoints if present
                        if url_template in self.failed_endpoints[service_name][endpoint_name]:
                            del self.failed_endpoints[service_name][endpoint_name][url_template]
                    else:
                        logger.warning(f"❌ {service_name}/{endpoint_name}: {url_template} failed: {error}")
                        
                        # Update failed endpoints
                        self.failed_endpoints[service_name][endpoint_name][url_template] = {
                            "error": error,
                            "last_failure": current_time
                        }
                        
                        # Update operational endpoints if present
                        if url_template in self.operational_endpoints[service_name][endpoint_name]:
                            self.operational_endpoints[service_name][endpoint_name][url_template]["failure_count"] += 1
                            self.operational_endpoints[service_name][endpoint_name][url_template]["last_failure"] = current_time
                            
                            # Recalculate success rate
                            success_count = self.operational_endpoints[service_name][endpoint_name][url_template]["success_count"]
                            failure_count = self.operational_endpoints[service_name][endpoint_name][url_template]["failure_count"]
                            total_count = success_count + failure_count
                            if total_count > 0:
                                self.operational_endpoints[service_name][endpoint_name][url_template]["success_rate"] = success_count / total_count
                
                # Update working endpoints count
                if working_url_found:
                    working_endpoints_count += 1
                    self.results["services"][service_name]["endpoints"][endpoint_name]["operational"] = True
                else:
                    self.results["services"][service_name]["endpoints"][endpoint_name]["operational"] = False
            
            # Update service operational status
            if working_endpoints_count == len(service["endpoints"]):
                self.results["services"][service_name]["operational"] = True
            
        # Save results
        self._save_api_endpoints()
        self._save_diagnostics_results()
        
        logger.info("API diagnostics completed")
        return self.results
    
    def get_best_endpoint(self, service: str, endpoint_name: str) -> Optional[str]:
        """
        Get the best endpoint for a service/endpoint combination.
        
        Args:
            service: Service name
            endpoint_name: Endpoint name
            
        Returns:
            Best endpoint URL or None if none available
        """
        # Check if service and endpoint exist in operational endpoints
        if service not in self.operational_endpoints:
            logger.warning(f"Service {service} not found in operational endpoints")
            return None
        
        if endpoint_name not in self.operational_endpoints[service]:
            logger.warning(f"Endpoint {endpoint_name} not found in service {service}")
            return None
        
        # Get all operational endpoints for this service/endpoint
        endpoints = self.operational_endpoints[service][endpoint_name]
        if not endpoints:
            logger.warning(f"No operational endpoints found for {service}/{endpoint_name}")
            return None
        
        # Sort endpoints by success rate and average response time
        sorted_endpoints = sorted(
            endpoints.items(),
            key=lambda x: (x[1]["success_rate"], -x[1]["avg_response_time"]),
            reverse=True
        )
        
        # Return the best endpoint
        if sorted_endpoints:
            return sorted_endpoints[0][0]
        
        return None
    
    def analyze_error(self, error_message: str) -> Tuple[str, str]:
        """
        Analyze an error message to determine the type and recovery strategy.
        
        Args:
            error_message: Error message
            
        Returns:
            Tuple of (error_type, recovery_strategy)
        """
        if not error_message:
            return "unknown", "retry"
        
        error_message = error_message.lower()
        
        # Check for known error patterns
        for error_pattern in self.config["error_patterns"]:
            for pattern in error_pattern["patterns"]:
                if pattern.lower() in error_message:
                    return error_pattern["type"], error_pattern["recovery"]
        
        return "unknown", "retry"
    
    def suggest_recovery_action(self, service: str, endpoint_name: str, url: str, error: str) -> Dict[str, Any]:
        """
        Suggest a recovery action for a failed API call.
        
        Args:
            service: Service name
            endpoint_name: Endpoint name
            url: URL that failed
            error: Error message
            
        Returns:
            Recovery action details
        """
        # Analyze error
        error_type, recovery_strategy = self.analyze_error(error)
        
        # Generate recovery action based on strategy
        if recovery_strategy == "exponential_backoff":
            return {
                "action": "wait",
                "wait_seconds": 30,
                "reason": f"Rate limit detected: {error_type}",
                "next_steps": ["retry_with_backoff"]
            }
        elif recovery_strategy == "retry_with_longer_timeout":
            return {
                "action": "retry",
                "timeout_seconds": 30,
                "reason": f"Timeout detected: {error_type}",
                "next_steps": ["increase_timeout"]
            }
        elif recovery_strategy == "retry_with_different_endpoint":
            # Get alternative endpoint
            alternative_endpoint = self.get_best_endpoint(service, endpoint_name)
            if alternative_endpoint and alternative_endpoint != url:
                return {
                    "action": "switch_endpoint",
                    "new_endpoint": alternative_endpoint,
                    "reason": f"Connection error detected: {error_type}",
                    "next_steps": ["use_alternative_endpoint"]
                }
            else:
                return {
                    "action": "wait",
                    "wait_seconds": 60,
                    "reason": f"Connection error detected: {error_type}, no alternative endpoints available",
                    "next_steps": ["wait_and_retry"]
                }
        elif recovery_strategy == "check_api_keys":
            return {
                "action": "check_config",
                "reason": f"Authentication error detected: {error_type}",
                "next_steps": ["verify_api_keys"]
            }
        elif recovery_strategy == "check_parameters":
            return {
                "action": "check_params",
                "reason": f"Resource not found: {error_type}",
                "next_steps": ["verify_parameters"]
            }
        else:
            return {
                "action": "retry",
                "reason": f"Unknown error: {error_type}",
                "next_steps": ["general_retry"]
            }
    
    def get_service_health(self, service: str) -> Dict[str, Any]:
        """
        Get health information for a service.
        
        Args:
            service: Service name
            
        Returns:
            Service health information
        """
        # Check if service exists
        if service not in self.operational_endpoints:
            return {
                "status": "unknown",
                "message": f"Service {service} not found",
                "endpoints": {},
                "last_update": datetime.now().isoformat()
            }
        
        # Check if any endpoints are operational
        endpoints = self.operational_endpoints[service]
        operational_endpoints = []
        failed_endpoints = []
        
        for endpoint_name, endpoint_data in endpoints.items():
            # Check if any URL for this endpoint is operational
            working_urls = [url for url, data in endpoint_data.items() 
                            if data.get("success_rate", 0) > 0.5 and
                            time.time() - data.get("last_success", 0) < 3600]
            
            if working_urls:
                operational_endpoints.append(endpoint_name)
            else:
                failed_endpoints.append(endpoint_name)
        
        # Determine overall status
        if operational_endpoints and not failed_endpoints:
            status = "healthy"
            message = f"All endpoints operational"
        elif operational_endpoints and failed_endpoints:
            status = "degraded"
            message = f"{len(operational_endpoints)} endpoints operational, {len(failed_endpoints)} endpoints failing"
        else:
            status = "critical"
            message = f"All endpoints failing"
        
        return {
            "status": status,
            "message": message,
            "operational_endpoints": operational_endpoints,
            "failed_endpoints": failed_endpoints,
            "last_update": datetime.now().isoformat()
        }
    
    def get_overall_health(self) -> Dict[str, Any]:
        """
        Get overall health information for all services.
        
        Returns:
            Overall health information
        """
        services_health = {}
        for service in self.config["services"]:
            service_name = service["name"]
            services_health[service_name] = self.get_service_health(service_name)
        
        # Determine overall status
        healthy_services = [s for s, data in services_health.items() if data["status"] == "healthy"]
        degraded_services = [s for s, data in services_health.items() if data["status"] == "degraded"]
        critical_services = [s for s, data in services_health.items() if data["status"] == "critical"]
        
        if healthy_services and not degraded_services and not critical_services:
            status = "healthy"
            message = "All services operational"
        elif critical_services:
            status = "critical"
            message = f"{len(critical_services)} services in critical state"
        elif degraded_services:
            status = "degraded"
            message = f"{len(degraded_services)} services in degraded state"
        else:
            status = "unknown"
            message = "Service health unknown"
        
        return {
            "status": status,
            "message": message,
            "services": services_health,
            "last_update": datetime.now().isoformat()
        }

# Initialize global instance
api_diagnostics = ApiDiagnostics()

async def test_diagnostics():
    """Test the API diagnostics system."""
    try:
        # Run diagnostics
        results = await api_diagnostics.run_diagnostics(force=True)
        
        # Print results
        print(f"\nDiagnostics results:")
        for service_name, service_data in results["services"].items():
            operational = "✅" if service_data["operational"] else "❌"
            print(f"{operational} Service: {service_name}")
            
            for endpoint_name, endpoint_data in service_data["endpoints"].items():
                operational = "✅" if endpoint_data["operational"] else "❌"
                print(f"  {operational} Endpoint: {endpoint_name}")
                
                for url_template, url_data in endpoint_data["results"].items():
                    operational = "✅" if url_data["success"] else "❌"
                    if url_data["success"]:
                        print(f"    {operational} {url_template}")
                    else:
                        print(f"    {operational} {url_template}: {url_data['error']}")
        
        # Get overall health
        health = api_diagnostics.get_overall_health()
        print(f"\nOverall health: {health['status']}")
        print(f"Message: {health['message']}")
        
        # Test error analysis
        test_errors = [
            "Request timed out after 30 seconds",
            "429 Too Many Requests",
            "Connection refused",
            "401 Unauthorized: Invalid API key",
            "404 Not Found",
            "500 Internal Server Error",
            "Unknown error occurred"
        ]
        
        print(f"\nError analysis:")
        for error in test_errors:
            error_type, recovery = api_diagnostics.analyze_error(error)
            print(f"Error: {error}")
            print(f"  Type: {error_type}")
            print(f"  Recovery: {recovery}")
            
            recovery_action = api_diagnostics.suggest_recovery_action("dexscreener", "token_search", "https://api.dexscreener.com/latest/dex/search", error)
            print(f"  Action: {recovery_action['action']}")
            print(f"  Reason: {recovery_action['reason']}")
            print(f"  Next steps: {', '.join(recovery_action['next_steps'])}")
            print()
    
    finally:
        await api_diagnostics.close()

if __name__ == "__main__":
    asyncio.run(test_diagnostics())