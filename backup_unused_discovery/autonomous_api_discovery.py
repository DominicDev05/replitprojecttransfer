#!/usr/bin/env python3
"""
Autonomous API Discovery System

This module provides automatic discovery and testing of alternative API endpoints
when primary endpoints fail. It works as part of the self-healing system to maintain
reliable API access without manual intervention.

Key features:
1. Dynamic endpoint discovery for Solana DEX APIs
2. Automated testing of alternative endpoints
3. Seamless switching between endpoints based on availability
4. Persistent storage of working endpoints
5. Regular health checks to ensure continued reliability
"""

import os
import json
import time
import asyncio
import logging
import aiohttp
import random
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/api_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_discovery")

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# Constants
ENDPOINTS_FILE = "data/api_endpoints.json"
HEALTH_CHECK_INTERVAL = 900  # 15 minutes
SUCCESS_THRESHOLD = 3  # Number of successful tests required to consider an endpoint reliable
TEST_TIMEOUT = 5  # Seconds
MAX_ENDPOINTS_PER_SERVICE = 5  # Maximum number of endpoints to store per service

# Default endpoints for discovery
DEFAULT_ENDPOINTS = {
    "birdeye": [
        "https://public-api.birdeye.so/public",
        "https://api.birdeye.so/api/v1",
        "https://api.birdeye.so/defi",
        "https://public-api-v2.birdeye.so"
    ],
    "dexscreener": [
        "https://api.dexscreener.com/latest/dex",
        "https://api2.dexscreener.com/latest/dex",
        "https://api-staging.dexscreener.com/latest/dex"
    ],
    "jupiter": [
        "https://quote-api.jup.ag/v4",
        "https://jupiter-price-api.solflare.net/v4",
        "https://jupiter-price-api.birdeye.so/v4"
    ],
    "solscan": [
        "https://api.solscan.io",
        "https://api-v2.solscan.io",
        "https://public-api.solscan.io"
    ],
    "helius": [
        "https://api.helius.xyz/v0",
        "https://mainnet.helius-rpc.com"
    ]
}

# Service-specific test endpoints
TEST_ENDPOINTS = {
    "birdeye": "/token_list/all",
    "dexscreener": "/search?q=solana",
    "jupiter": "/quote",
    "solscan": "/v1/tokens",
    "helius": "/token-metadata"
}


class AutonomousAPIDiscovery:
    """
    Autonomously discovers and tests alternative API endpoints for enhanced reliability.
    """
    
    def __init__(self):
        """Initialize the autonomous API discovery system"""
        self.session = None
        self.endpoints = {}  # Dictionary of working endpoints by service
        self.reliability_scores = {}  # Dictionary of reliability scores by endpoint
        self.last_check_time = {}  # Dictionary of last check times by service
        
        # Load saved endpoints
        self.load_endpoints()
        
    async def initialize(self):
        """Initialize the discovery system"""
        logger.info("Initializing autonomous API discovery")
        
        # Create aiohttp session
        await self.ensure_session()
        
        # Initialize endpoints if none were loaded
        if not self.endpoints:
            self.endpoints = DEFAULT_ENDPOINTS.copy()
            
        # Start the background health check task
        asyncio.create_task(self.periodic_health_check())
        
        logger.info("Autonomous API discovery initialized")
        
    async def ensure_session(self):
        """Ensure we have an active aiohttp session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=10),
                connector=aiohttp.TCPConnector(limit=20, ttl_dns_cache=300)
            )
            
    async def close(self):
        """Close the aiohttp session"""
        if self.session and not self.session.closed:
            await self.session.close()
            
    def load_endpoints(self):
        """Load endpoints from file"""
        try:
            if os.path.exists(ENDPOINTS_FILE):
                with open(ENDPOINTS_FILE, "r") as f:
                    data = json.load(f)
                    
                    # Load endpoints
                    if "endpoints" in data:
                        self.endpoints = data["endpoints"]
                        
                    # Load reliability scores
                    if "reliability_scores" in data:
                        self.reliability_scores = data["reliability_scores"]
                        
                    # Load last check times
                    if "last_check_time" in data:
                        self.last_check_time = data["last_check_time"]
                        
                logger.info(f"Loaded API endpoints from {ENDPOINTS_FILE}")
        except Exception as e:
            logger.error(f"Error loading API endpoints: {e}")
            
    def save_endpoints(self):
        """Save endpoints to file"""
        try:
            # Create data directory if it doesn't exist
            os.makedirs(os.path.dirname(ENDPOINTS_FILE), exist_ok=True)
            
            # Prepare data
            data = {
                "endpoints": self.endpoints,
                "reliability_scores": self.reliability_scores,
                "last_check_time": self.last_check_time
            }
            
            # Save to file
            with open(ENDPOINTS_FILE, "w") as f:
                json.dump(data, f, indent=2)
                
            logger.info(f"Saved API endpoints to {ENDPOINTS_FILE}")
        except Exception as e:
            logger.error(f"Error saving API endpoints: {e}")
            
    async def test_endpoint(self, service: str, base_url: str) -> bool:
        """
        Test an API endpoint for a service.
        
        Args:
            service: Service name
            base_url: Base URL of the endpoint
            
        Returns:
            True if endpoint is working, False otherwise
        """
        if service not in TEST_ENDPOINTS:
            logger.warning(f"No test endpoint defined for {service}")
            return False
            
        test_path = TEST_ENDPOINTS[service]
        test_url = f"{base_url}{test_path}"
        
        await self.ensure_session()
        
        try:
            async with self.session.get(
                test_url, 
                timeout=aiohttp.ClientTimeout(total=TEST_TIMEOUT)
            ) as response:
                if response.status == 200:
                    # Update reliability score
                    endpoint_key = f"{service}:{base_url}"
                    current_score = self.reliability_scores.get(endpoint_key, 0)
                    self.reliability_scores[endpoint_key] = min(current_score + 1, 10)
                    
                    logger.info(f"Endpoint {base_url} for {service} is working (score: {self.reliability_scores[endpoint_key]})")
                    return True
                else:
                    # Decrease reliability score
                    endpoint_key = f"{service}:{base_url}"
                    current_score = self.reliability_scores.get(endpoint_key, 0)
                    self.reliability_scores[endpoint_key] = max(current_score - 1, 0)
                    
                    logger.warning(f"Endpoint {base_url} for {service} returned status {response.status}")
                    return False
        except Exception as e:
            # Decrease reliability score
            endpoint_key = f"{service}:{base_url}"
            current_score = self.reliability_scores.get(endpoint_key, 0)
            self.reliability_scores[endpoint_key] = max(current_score - 1, 0)
            
            logger.warning(f"Error testing endpoint {base_url} for {service}: {e}")
            return False
            
    async def discover_endpoints(self, service: str) -> List[str]:
        """
        Discover working endpoints for a service.
        
        Args:
            service: Service name
            
        Returns:
            List of working endpoints
        """
        logger.info(f"Discovering endpoints for {service}")
        
        # Start with default endpoints and any saved endpoints
        test_endpoints = set()
        
        # Add default endpoints
        if service in DEFAULT_ENDPOINTS:
            test_endpoints.update(DEFAULT_ENDPOINTS[service])
            
        # Add existing endpoints
        if service in self.endpoints:
            test_endpoints.update(self.endpoints[service])
            
        # Convert to list and shuffle to randomize testing order
        test_endpoints = list(test_endpoints)
        random.shuffle(test_endpoints)
        
        # Test each endpoint
        working_endpoints = []
        
        for endpoint in test_endpoints:
            if await self.test_endpoint(service, endpoint):
                working_endpoints.append(endpoint)
                
                # Sort by reliability score
                working_endpoints.sort(
                    key=lambda e: self.reliability_scores.get(f"{service}:{e}", 0),
                    reverse=True
                )
                
                # Limit number of endpoints
                if len(working_endpoints) >= MAX_ENDPOINTS_PER_SERVICE:
                    break
                    
        # Update endpoints
        if working_endpoints:
            self.endpoints[service] = working_endpoints
            self.last_check_time[service] = time.time()
            self.save_endpoints()
            
            logger.info(f"Found {len(working_endpoints)} working endpoints for {service}")
            
        else:
            logger.warning(f"No working endpoints found for {service}")
            
        return working_endpoints
        
    async def get_best_endpoint(self, service: str) -> Optional[str]:
        """
        Get the best working endpoint for a service.
        
        Args:
            service: Service name
            
        Returns:
            Best working endpoint or None if none are working
        """
        # Check if we need to discover endpoints
        current_time = time.time()
        last_check = self.last_check_time.get(service, 0)
        
        if current_time - last_check > HEALTH_CHECK_INTERVAL or service not in self.endpoints or not self.endpoints[service]:
            # Discover new endpoints
            await self.discover_endpoints(service)
            
        # Get endpoints for the service
        endpoints = self.endpoints.get(service, [])
        
        # Return first (highest reliability) endpoint or None
        return endpoints[0] if endpoints else None
        
    async def periodic_health_check(self):
        """Run periodic health checks on all endpoints"""
        logger.info("Starting periodic API endpoint health checks")
        
        while True:
            try:
                # Check each service
                for service in set(self.endpoints.keys()) | set(DEFAULT_ENDPOINTS.keys()):
                    # Skip if recently checked
                    current_time = time.time()
                    last_check = self.last_check_time.get(service, 0)
                    
                    if current_time - last_check > HEALTH_CHECK_INTERVAL:
                        logger.info(f"Running health check for {service} endpoints")
                        await self.discover_endpoints(service)
                        
                # Save endpoints
                self.save_endpoints()
                
                # Wait before next check
                await asyncio.sleep(HEALTH_CHECK_INTERVAL)
                
            except asyncio.CancelledError:
                logger.info("Health check task cancelled")
                break
                
            except Exception as e:
                logger.error(f"Error in health check task: {e}")
                await asyncio.sleep(60)  # Shorter interval on error
                
    def get_endpoints(self, service: str) -> List[str]:
        """
        Get all known endpoints for a service.
        
        Args:
            service: Service name
            
        Returns:
            List of known endpoints
        """
        return self.endpoints.get(service, [])
        
    def get_reliability_score(self, service: str, endpoint: str) -> int:
        """
        Get reliability score for an endpoint.
        
        Args:
            service: Service name
            endpoint: Endpoint URL
            
        Returns:
            Reliability score (0-10)
        """
        endpoint_key = f"{service}:{endpoint}"
        return self.reliability_scores.get(endpoint_key, 0)
        
    def get_endpoint_status(self) -> Dict[str, Any]:
        """
        Get the status of all endpoints.
        
        Returns:
            Dictionary with endpoint status information
        """
        status = {}
        
        for service, endpoints in self.endpoints.items():
            service_status = {
                "endpoints": [],
                "last_check": self.last_check_time.get(service, 0),
                "working_count": len(endpoints)
            }
            
            for endpoint in endpoints:
                endpoint_key = f"{service}:{endpoint}"
                reliability = self.reliability_scores.get(endpoint_key, 0)
                
                service_status["endpoints"].append({
                    "url": endpoint,
                    "reliability": reliability
                })
                
            status[service] = service_status
            
        return status


# Create global instance
api_discovery = AutonomousAPIDiscovery()

async def initialize():
    """Initialize the autonomous API discovery system"""
    await api_discovery.initialize()
    
async def close():
    """Close the autonomous API discovery system"""
    await api_discovery.close()
    
async def get_best_endpoint(service: str) -> Optional[str]:
    """Get the best working endpoint for a service"""
    return await api_discovery.get_best_endpoint(service)
    
def get_all_endpoints(service: str) -> List[str]:
    """Get all known endpoints for a service"""
    return api_discovery.get_endpoints(service)
    
def get_endpoint_status() -> Dict[str, Any]:
    """Get the status of all endpoints"""
    return api_discovery.get_endpoint_status()
    
async def main():
    """Main entry point for running as a standalone module"""
    # Initialize
    await initialize()
    
    try:
        # Test all services
        for service in DEFAULT_ENDPOINTS.keys():
            logger.info(f"Testing {service} endpoints")
            best_endpoint = await get_best_endpoint(service)
            
            if best_endpoint:
                logger.info(f"Best {service} endpoint: {best_endpoint}")
            else:
                logger.warning(f"No working {service} endpoints found")
                
        # Keep running for health checks
        while True:
            await asyncio.sleep(60)
            
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received")
        
    finally:
        # Close
        await close()

if __name__ == "__main__":
    asyncio.run(main())