"""
Universal API Client Factory

This module provides a factory for creating adaptive API clients with
self-healing capabilities. It handles client initialization, caching,
and automatic recovery from API failures.
"""

import os
import json
import logging
import time
import asyncio
from typing import Dict, List, Any, Optional, Tuple, Type, cast

# Import all client classes
from adaptive_birdeye_client import AdaptiveBirdEyeClient
from adaptive_dexscreener_client import AdaptiveDexScreenerClient
from adaptive_goplus_client import AdaptiveGoPlusClient
from adaptive_jupiter_client import AdaptiveJupiterClient
from adaptive_solscan_client import AdaptiveSolScanClient
from adaptive_helius_client import AdaptiveHeliusClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_client_factory.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_client_factory")

# Constants
DEFAULT_CACHE_TTL = 3600  # 1 hour
CLIENT_POOL_SIZE = 3      # Number of clients to keep in the pool for each API
API_HEALTH_CHECK_INTERVAL = 300  # 5 minutes

class UniversalAPIClientFactory:
    """
    Factory class for creating and managing adaptive API clients.
    
    This class provides a centralized way to create, configure, and
    manage API clients with self-healing capabilities.
    """
    
    _instance = None
    
    def __new__(cls):
        """Create a singleton instance"""
        if cls._instance is None:
            cls._instance = super(UniversalAPIClientFactory, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        """Initialize the API client factory"""
        if self._initialized:
            return
            
        logger.info("Initializing Universal API Client Factory")
        
        # Client pools for each API type
        self.client_pools = {
            "birdeye": [],
            "dexscreener": [],
            "goplus": [],
            "jupiter": [],
            "solscan": [],
            "helius": []
        }
        
        # Client class mappings
        self.client_classes = {
            "birdeye": AdaptiveBirdEyeClient,
            "dexscreener": AdaptiveDexScreenerClient,
            "goplus": AdaptiveGoPlusClient,
            "jupiter": AdaptiveJupiterClient,
            "solscan": AdaptiveSolScanClient,
            "helius": AdaptiveHeliusClient
        }
        
        # API health status
        self.health_status = {}
        
        # Background tasks
        self.background_tasks = []
        
        # Locks for thread safety
        self.locks = {api_name: asyncio.Lock() for api_name in self.client_pools.keys()}
        
        # Load API endpoints configuration
        self.api_endpoints = self._load_api_endpoints()
        
        # Flag to track initialization
        self._initialized = True
        
    def _load_api_endpoints(self) -> Dict[str, Any]:
        """
        Load API endpoints configuration from file.
        
        Returns:
            API endpoints configuration
        """
        try:
            # Ensure data directory exists
            os.makedirs("data", exist_ok=True)
            
            endpoints_file = os.path.join("data", "api_endpoints.json")
            
            if os.path.exists(endpoints_file):
                with open(endpoints_file, "r") as f:
                    return json.load(f)
            else:
                # Create default API endpoints file if it doesn't exist
                default_endpoints = {}
                for api_name in self.client_pools.keys():
                    default_endpoints[api_name] = {
                        "base_urls": self._get_default_base_urls(api_name)
                    }
                
                with open(endpoints_file, "w") as f:
                    json.dump(default_endpoints, f, indent=2)
                
                return default_endpoints
                
        except Exception as e:
            logger.error(f"Error loading API endpoints: {e}")
            
            # Fallback to default configuration
            default_endpoints = {}
            for api_name in self.client_pools.keys():
                default_endpoints[api_name] = {
                    "base_urls": self._get_default_base_urls(api_name)
                }
            
            return default_endpoints
            
    def _get_default_base_urls(self, api_name: str) -> List[str]:
        """
        Get default base URLs for an API.
        
        Args:
            api_name: API name
            
        Returns:
            List of default base URLs
        """
        defaults = {
            "birdeye": ["https://public-api.birdeye.so/defi", "https://public-api.birdeye.so/public"],
            "dexscreener": ["https://api.dexscreener.com/latest/dex", "https://api.dexscreener.io/latest/dex"],
            "goplus": ["https://api.gopluslabs.io/api/v1", "https://api.gopluslabs.io"],
            "jupiter": ["https://token.jup.ag", "https://price.jup.ag"],
            "solscan": ["https://api.solscan.io", "https://public-api.solscan.io"],
            "helius": ["https://api.helius.xyz/v0", "https://api.helius.xyz/v1"]
        }
        
        return defaults.get(api_name, [])
                
    async def _load_api_health_status(self, api_name: str) -> Dict[str, Any]:
        """
        Load API health status from file.
        
        Args:
            api_name: API name
            
        Returns:
            API health status
        """
        try:
            health_file = os.path.join("data", f"{api_name}_health.json")
            
            if os.path.exists(health_file):
                with open(health_file, "r") as f:
                    health_data = json.load(f)
                    
                # Check if health data is recent (last 24 hours)
                if time.time() - health_data.get("last_updated", 0) < 86400:
                    return health_data
                    
            # Return empty health data if file doesn't exist or is too old
            return {
                "last_updated": 0,
                "status": "unknown",
                "working_endpoints": [],
                "degraded_endpoints": [],
                "failed_endpoints": []
            }
                
        except Exception as e:
            logger.error(f"Error loading health status for {api_name}: {e}")
            
            # Return empty health data
            return {
                "last_updated": 0,
                "status": "unknown",
                "working_endpoints": [],
                "degraded_endpoints": [],
                "failed_endpoints": []
            }
            
    async def _create_client(self, api_name: str) -> Optional[Any]:
        """
        Create a new API client.
        
        Args:
            api_name: API name
            
        Returns:
            New API client or None on failure
        """
        try:
            # Get client class
            client_class = self.client_classes.get(api_name)
            
            if not client_class:
                logger.error(f"Unknown API name: {api_name}")
                return None
                
            # Get base URLs from configuration
            base_urls = self.api_endpoints.get(api_name, {}).get("base_urls", [])
            
            if not base_urls:
                logger.warning(f"No base URLs defined for {api_name}, using defaults")
                base_urls = self._get_default_base_urls(api_name)
                
            # Load health status to prioritize working endpoints
            health_status = await self._load_api_health_status(api_name)
            
            # Prioritize working endpoints
            working_endpoints = health_status.get("working_endpoints", [])
            
            if working_endpoints:
                # Extract base URLs from working endpoints
                working_base_urls = []
                for endpoint in working_endpoints:
                    parts = endpoint.split("/")
                    if len(parts) >= 3:
                        base_url = parts[0] + "//" + parts[2]
                        if base_url and base_url not in working_base_urls:
                            working_base_urls.append(base_url)
                            
                # Add working base URLs to the beginning of the list
                for url in working_base_urls:
                    if url in base_urls:
                        base_urls.remove(url)
                        
                base_urls = working_base_urls + base_urls
                
            # Create client
            client = client_class()
            
            # Update client configuration with optimized base URLs
            if hasattr(client, 'update_base_urls') and callable(getattr(client, 'update_base_urls')):
                await client.update_base_urls(base_urls)
                
            # Initialize session
            await client.ensure_session()
            
            logger.info(f"Created new {api_name} client with {len(base_urls)} base URLs")
            
            return client
                
        except Exception as e:
            logger.error(f"Error creating {api_name} client: {e}")
            return None
            
    async def get_client(self, api_name: str) -> Optional[Any]:
        """
        Get an API client from the pool or create a new one.
        
        Args:
            api_name: API name
            
        Returns:
            API client or None on failure
        """
        if api_name not in self.client_pools:
            logger.error(f"Unknown API name: {api_name}")
            return None
            
        # Get lock for this API
        async with self.locks[api_name]:
            # Check if we have available clients in the pool
            pool = self.client_pools[api_name]
            
            if pool:
                # Return the first available client
                client = pool.pop(0)
                
                # Ensure the client has an active session
                try:
                    await client.ensure_session()
                except Exception as e:
                    logger.warning(f"Error reactivating {api_name} client: {e}, creating new client")
                    client = await self._create_client(api_name)
                    
                return client
                
            # Create a new client if pool is empty
            return await self._create_client(api_name)
            
    async def release_client(self, api_name: str, client: Any) -> None:
        """
        Release a client back to the pool.
        
        Args:
            api_name: API name
            client: Client to release
        """
        if api_name not in self.client_pools:
            logger.error(f"Unknown API name: {api_name}")
            return
            
        # Get lock for this API
        async with self.locks[api_name]:
            # Check if pool is full
            if len(self.client_pools[api_name]) >= CLIENT_POOL_SIZE:
                # Close the client if pool is full
                try:
                    await client.close()
                except Exception as e:
                    logger.warning(f"Error closing {api_name} client: {e}")
            else:
                # Add client back to the pool
                self.client_pools[api_name].append(client)
                
    async def close_all_clients(self) -> None:
        """Close all clients in all pools"""
        for api_name, pool in self.client_pools.items():
            logger.info(f"Closing {len(pool)} {api_name} clients")
            
            for client in pool:
                try:
                    await client.close()
                except Exception as e:
                    logger.warning(f"Error closing {api_name} client: {e}")
                    
            # Clear the pool
            self.client_pools[api_name] = []
            
    async def start_health_check(self) -> None:
        """Start the health check task"""
        # Cancel any existing health check tasks
        for task in self.background_tasks:
            if not task.done():
                task.cancel()
                
        # Start a new health check task
        health_check_task = asyncio.create_task(self._health_check_task())
        self.background_tasks.append(health_check_task)
        
        logger.info("Started API health check task")
        
    async def _health_check_task(self) -> None:
        """Background task for checking API health"""
        while True:
            try:
                logger.info("Checking API health...")
                
                # Check health for each API
                for api_name in self.client_pools.keys():
                    await self._check_api_health(api_name)
                    
                # Wait for next check
                await asyncio.sleep(API_HEALTH_CHECK_INTERVAL)
                
            except asyncio.CancelledError:
                logger.info("API health check task cancelled")
                break
                
            except Exception as e:
                logger.error(f"Error in API health check task: {e}")
                await asyncio.sleep(60)  # Wait a bit before retrying
                
    async def _check_api_health(self, api_name: str) -> None:
        """
        Check health for a specific API.
        
        Args:
            api_name: API name
        """
        try:
            # Get a client
            client = await self.get_client(api_name)
            
            if not client:
                logger.error(f"Failed to create {api_name} client for health check")
                return
                
            try:
                # Perform a simple health check
                if api_name == "birdeye":
                    # Check BirdEye health
                    result = await client.get_token_price("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263")  # BONK
                    is_healthy = result is not None
                elif api_name == "dexscreener":
                    # Check DexScreener health
                    result = await client.search_tokens("BONK")
                    is_healthy = len(result) > 0
                elif api_name == "goplus":
                    # Check GoPlus health
                    result = await client.get_token_security("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263")  # BONK
                    is_healthy = result is not None
                elif api_name == "jupiter":
                    # Check Jupiter health
                    result = await client.get_token_list()
                    is_healthy = result is not None
                elif api_name == "solscan":
                    # Check SolScan health
                    result = await client.get_token_info("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263")  # BONK
                    is_healthy = result is not None
                elif api_name == "helius":
                    # Check Helius health
                    result = await client.get_token_metadata("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263")  # BONK
                    is_healthy = result is not None
                else:
                    logger.warning(f"No health check defined for {api_name}")
                    is_healthy = False
                    
                # Update health status
                self.health_status[api_name] = {
                    "timestamp": time.time(),
                    "status": "healthy" if is_healthy else "unhealthy",
                    "error": None
                }
                
                logger.info(f"{api_name} API health check: {'healthy' if is_healthy else 'unhealthy'}")
                
            except Exception as e:
                logger.error(f"Error in {api_name} health check: {e}")
                
                # Update health status
                self.health_status[api_name] = {
                    "timestamp": time.time(),
                    "status": "unhealthy",
                    "error": str(e)
                }
                
            finally:
                # Release the client
                await self.release_client(api_name, client)
                
        except Exception as e:
            logger.error(f"Error in {api_name} health check: {e}")
            
    def get_api_health_status(self) -> Dict[str, Dict[str, Any]]:
        """
        Get the current health status for all APIs.
        
        Returns:
            Dictionary mapping API names to health status
        """
        return self.health_status
        
    async def shutdown(self) -> None:
        """Shutdown the API client factory"""
        logger.info("Shutting down API client factory")
        
        # Cancel all background tasks
        for task in self.background_tasks:
            if not task.done():
                task.cancel()
                
        self.background_tasks = []
        
        # Close all clients
        await self.close_all_clients()
        
        logger.info("API client factory shut down")

# Global instance
api_client_factory = UniversalAPIClientFactory()

# Async initialization
async def initialize() -> None:
    """Initialize the API client factory"""
    await api_client_factory.start_health_check()
    
# Async shutdown
async def shutdown() -> None:
    """Shutdown the API client factory"""
    await api_client_factory.shutdown()