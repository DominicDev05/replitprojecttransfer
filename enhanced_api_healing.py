#!/usr/bin/env python3
"""
Enhanced API Healing System

This script provides a simple, robust healing system for API services
that automatically detects and fixes issues with external APIs.
"""

import os
import json
import time
import asyncio
import logging
import traceback
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_healing.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_healing")

# Ensure necessary directories exist
os.makedirs("data", exist_ok=True)

class EnhancedAPIHealing:
    """
    Enhanced API healing system that automatically detects and fixes API issues.
    """
    
    def __init__(self):
        """Initialize enhanced API healing"""
        self.api_services = [
            "birdeye",
            "dexscreener", 
            "jupiter",
            "solscan",
            "helius",
            "goplus"
        ]
        
        # Default API endpoints
        self.default_endpoints = {
            "birdeye": [
                "https://public-api.birdeye.so/defi",
                "https://public-api.birdeye.so/public"
            ],
            "dexscreener": [
                "https://api.dexscreener.com/latest/dex",
                "https://api.dexscreener.io/latest/dex"
            ],
            "jupiter": [
                "https://token.jup.ag",
                "https://price.jup.ag"
            ],
            "solscan": [
                "https://api.solscan.io",
                "https://public-api.solscan.io"
            ],
            "helius": [
                "https://api.helius.xyz/v0",
                "https://api.helius.xyz/v1"
            ],
            "goplus": [
                "https://api.gopluslabs.io/api/v1",
                "https://api.gopluslabs.io"
            ]
        }
        
        # Test endpoints for each service
        self.test_endpoints = {
            "birdeye": "https://public-api.birdeye.so/defi/price?address=DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
            "dexscreener": "https://api.dexscreener.com/latest/dex/search?q=BONK%20solana",
            "jupiter": "https://token.jup.ag/strict",
            "solscan": "https://api.solscan.io/token/meta?tokenAddress=DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
            "helius": "https://api.helius.xyz/v0/tokens?api-key={API_KEY}",
            "goplus": "https://api.gopluslabs.io/api/v1/token_security/solana?contract_addresses=DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        }
        
        # Alternative endpoints to try for problematic services
        self.alternative_endpoints = {
            "solscan": [
                "https://api.solscan.io/account?account=DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
                "https://public-api.solscan.io/token/meta?tokenAddress=DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
                "https://solscan.io/api/public/token/DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
                "https://pro-api.solscan.io/v1.0/token?tokenAddress=DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
                "https://api.solscan.io/v2/token/meta?address=DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
                "https://api.solscan.io/transaction?tx=DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
            ],
            "helius": [
                "https://api.helius.xyz/v0/addresses/DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263/balances?api-key={API_KEY}",
                "https://api.helius.xyz/v1/tokens?api-key={API_KEY}",
                "https://api.helius.xyz/v1/token-metadata?api-key={API_KEY}",
                "https://api.helius.xyz/v0/addresses/DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263/transactions?api-key={API_KEY}"
            ]
        }
        
        # Known working API endpoints
        self.working_endpoints = {}
        
        # Import only when used to avoid circular imports
        self.aiohttp = None
        
    def _load_api_endpoints(self) -> Dict[str, Any]:
        """
        Load API endpoints from configuration.
        
        Returns:
            API endpoint configuration
        """
        try:
            api_endpoints_file = os.path.join("data", "api_endpoints.json")
            
            if os.path.exists(api_endpoints_file):
                with open(api_endpoints_file, "r") as f:
                    return json.load(f)
            else:
                # Create default endpoints configuration
                endpoints = {}
                for service in self.api_services:
                    endpoints[service] = {
                        "base_urls": self.default_endpoints.get(service, [])
                    }
                
                # Save default configuration
                with open(api_endpoints_file, "w") as f:
                    json.dump(endpoints, f, indent=2)
                
                return endpoints
        except Exception as e:
            logger.error(f"Error loading API endpoints: {e}")
            
            # Return default endpoints
            endpoints = {}
            for service in self.api_services:
                endpoints[service] = {
                    "base_urls": self.default_endpoints.get(service, [])
                }
            return endpoints
    
    def _save_api_endpoints(self, endpoints: Dict[str, Any]) -> None:
        """
        Save API endpoints to configuration.
        
        Args:
            endpoints: API endpoint configuration
        """
        try:
            api_endpoints_file = os.path.join("data", "api_endpoints.json")
            
            with open(api_endpoints_file, "w") as f:
                json.dump(endpoints, f, indent=2)
                
            logger.info("Updated API endpoints configuration")
        except Exception as e:
            logger.error(f"Error saving API endpoints: {e}")
    
    def _load_service_health(self, service: str) -> Dict[str, Any]:
        """
        Load health status for a service.
        
        Args:
            service: Service name
            
        Returns:
            Health status
        """
        try:
            health_file = os.path.join("data", f"{service}_health.json")
            
            if os.path.exists(health_file):
                with open(health_file, "r") as f:
                    return json.load(f)
            else:
                return {
                    "status": "unknown",
                    "last_updated": 0,
                    "working_endpoints": [],
                    "degraded_endpoints": [],
                    "failed_endpoints": []
                }
        except Exception as e:
            logger.error(f"Error loading health status for {service}: {e}")
            return {
                "status": "unknown",
                "last_updated": 0,
                "working_endpoints": [],
                "degraded_endpoints": [],
                "failed_endpoints": []
            }
    
    def _save_service_health(self, service: str, status: Dict[str, Any]) -> None:
        """
        Save health status for a service.
        
        Args:
            service: Service name
            status: Health status
        """
        try:
            health_file = os.path.join("data", f"{service}_health.json")
            
            with open(health_file, "w") as f:
                json.dump(status, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving health status for {service}: {e}")
    
    async def test_service_endpoint(self, service: str, endpoint: str) -> bool:
        """
        Test if a service endpoint is working.
        
        Args:
            service: Service name
            endpoint: Endpoint URL
            
        Returns:
            True if endpoint is working
        """
        # Import aiohttp only when needed
        if self.aiohttp is None:
            import aiohttp
            self.aiohttp = aiohttp
            
        # Create session
        async with self.aiohttp.ClientSession() as session:
            try:
                # Create headers with API keys if needed
                headers = {}
                
                # Add BirdEye API key
                if service == "birdeye" and os.environ.get("BIRDEYE_API_KEY"):
                    headers["X-API-KEY"] = os.environ.get("BIRDEYE_API_KEY")
                
                # Add SolScan API key if available
                if service == "solscan" and os.environ.get("SOLSCAN_API_KEY"):
                    headers["token"] = os.environ.get("SOLSCAN_API_KEY")
                
                # Handle Helius API key
                if service == "helius":
                    helius_api_key = os.environ.get("HELIUS_API_KEY")
                    if helius_api_key:
                        # Replace API key placeholder in URL safely
                        if "{API_KEY}" in endpoint:
                            endpoint = endpoint.replace("{API_KEY}", helius_api_key)
                    else:
                        logger.warning("No HELIUS_API_KEY environment variable found")
                        return False
                
                # Timeout for request (longer timeout for slower APIs)
                timeout_seconds = 15 if service in ["solscan", "helius"] else 10
                timeout = self.aiohttp.ClientTimeout(total=timeout_seconds)
                
                # Make request
                async with session.get(endpoint, headers=headers, timeout=timeout) as response:
                    if response.status < 400:
                        # Read response data
                        _ = await response.text()
                        return True
                    else:
                        logger.warning(f"{service} endpoint {endpoint} returned status {response.status}")
                        return False
            except Exception as e:
                logger.warning(f"Error testing {service} endpoint {endpoint}: {str(e)}")
                return False
    
    async def test_service(self, service: str) -> Dict[str, Any]:
        """
        Test if a service is working.
        
        Args:
            service: Service name
            
        Returns:
            Health status for the service
        """
        # Get test endpoint for the service
        test_endpoint = self.test_endpoints.get(service)
        
        if not test_endpoint:
            logger.warning(f"No test endpoint defined for {service}")
            return {
                "status": "unknown",
                "last_updated": time.time(),
                "working_endpoints": [],
                "degraded_endpoints": [],
                "failed_endpoints": [service]
            }
        
        # Load current API endpoints
        endpoints = self._load_api_endpoints()
        base_urls = endpoints.get(service, {}).get("base_urls", [])
        
        if not base_urls:
            # Use default endpoints if none defined
            base_urls = self.default_endpoints.get(service, [])
        
        # Test each base URL
        working_endpoints = []
        failed_endpoints = []
        
        # Try using endpoint directly first
        is_working = await self.test_service_endpoint(service, test_endpoint)
        
        if is_working:
            # Extract base URL from test endpoint
            parts = test_endpoint.split("/")
            if len(parts) >= 3:
                base_url = parts[0] + "//" + parts[2]
                working_endpoints.append(base_url)
            else:
                working_endpoints.append(test_endpoint)
        else:
            failed_endpoints.append(test_endpoint)
            
            # For problematic services, try alternative endpoints
            if service in self.alternative_endpoints:
                logger.info(f"Primary endpoint for {service} failed, trying alternatives...")
                
                for alt_endpoint in self.alternative_endpoints[service]:
                    logger.info(f"Testing alternative endpoint for {service}: {alt_endpoint}")
                    is_alt_working = await self.test_service_endpoint(service, alt_endpoint)
                    
                    if is_alt_working:
                        logger.info(f"Alternative endpoint for {service} is working: {alt_endpoint}")
                        
                        # Extract base URL
                        parts = alt_endpoint.split("/")
                        if len(parts) >= 3:
                            base_url = parts[0] + "//" + parts[2]
                            if base_url not in working_endpoints:
                                working_endpoints.append(base_url)
                    else:
                        failed_endpoints.append(alt_endpoint)
        
        # Update service health
        status = "healthy" if working_endpoints else "critical"
        health_data = {
            "status": status,
            "last_updated": time.time(),
            "working_endpoints": working_endpoints,
            "degraded_endpoints": [],
            "failed_endpoints": failed_endpoints
        }
        
        # Save service health
        self._save_service_health(service, health_data)
        
        return health_data
    
    async def update_service_endpoints(self, service: str, working_endpoints: List[str]) -> bool:
        """
        Update service endpoints with working ones.
        
        Args:
            service: Service name
            working_endpoints: List of working endpoints
            
        Returns:
            True if endpoints were updated
        """
        if not working_endpoints:
            logger.warning(f"No working endpoints for {service}")
            return False
        
        # Load current API endpoints
        endpoints = self._load_api_endpoints()
        
        # Make sure service exists
        if service not in endpoints:
            endpoints[service] = {}
        
        # Update base URLs
        current_urls = endpoints[service].get("base_urls", [])
        
        # Add new working endpoints to the beginning
        new_urls = []
        for url in working_endpoints:
            if url not in new_urls:
                new_urls.append(url)
        
        # Add existing URLs that aren't in working list
        for url in current_urls:
            if url not in new_urls:
                new_urls.append(url)
        
        # Update endpoints
        endpoints[service]["base_urls"] = new_urls
        
        # Save updated endpoints
        self._save_api_endpoints(endpoints)
        
        logger.info(f"Updated {service} endpoints: {new_urls}")
        
        return True
    
    async def heal_service(self, service: str) -> bool:
        """
        Heal a service by testing endpoints and updating configuration.
        
        Args:
            service: Service name
            
        Returns:
            True if service was healed
        """
        logger.info(f"Healing {service} API...")
        
        # Test the service
        health_data = await self.test_service(service)
        
        # Update endpoints if we have working ones
        working_endpoints = health_data.get("working_endpoints", [])
        if working_endpoints:
            await self.update_service_endpoints(service, working_endpoints)
            logger.info(f"Healed {service} API with {len(working_endpoints)} working endpoints")
            return True
        else:
            # Try using default endpoints
            default_endpoints = self.default_endpoints.get(service, [])
            if default_endpoints:
                await self.update_service_endpoints(service, default_endpoints)
                logger.info(f"Partially healed {service} API with default endpoints")
                return True
            else:
                logger.warning(f"Could not heal {service} API - no working or default endpoints")
                return False
    
    async def heal_all_services(self) -> Dict[str, bool]:
        """
        Heal all services.
        
        Returns:
            Dictionary mapping services to healing result
        """
        logger.info("Healing all API services...")
        
        results = {}
        
        for service in self.api_services:
            try:
                results[service] = await self.heal_service(service)
            except Exception as e:
                logger.error(f"Error healing {service} API: {e}")
                logger.error(traceback.format_exc())
                results[service] = False
        
        # Log results
        healed_count = sum(1 for result in results.values() if result)
        logger.info(f"Healed {healed_count}/{len(self.api_services)} API services")
        
        return results
    
    async def monitor_services(self, interval_seconds: int = 300) -> None:
        """
        Monitor services continuously.
        
        Args:
            interval_seconds: Interval between checks in seconds
        """
        logger.info(f"Starting API service monitoring (interval: {interval_seconds}s)")
        
        while True:
            try:
                # Check and heal all services
                await self.heal_all_services()
                
                # Wait for next check
                await asyncio.sleep(interval_seconds)
            
            except asyncio.CancelledError:
                logger.info("API monitoring cancelled")
                break
            
            except Exception as e:
                logger.error(f"Error in API monitoring: {e}")
                logger.error(traceback.format_exc())
                await asyncio.sleep(60)  # Wait a bit before retrying

async def run_healing():
    """Run the API healing"""
    healer = EnhancedAPIHealing()
    await healer.heal_all_services()

async def run_monitoring(interval_seconds: int = 300):
    """Run the continuous API monitoring"""
    healer = EnhancedAPIHealing()
    await healer.monitor_services(interval_seconds=interval_seconds)

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "monitor":
        # Run continuous monitoring
        try:
            asyncio.run(run_monitoring())
        except KeyboardInterrupt:
            logger.info("API monitoring interrupted")
    else:
        # Run one-time healing
        try:
            asyncio.run(run_healing())
        except KeyboardInterrupt:
            logger.info("API healing interrupted")