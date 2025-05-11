"""
Enhanced API Health Monitoring Service

This module provides a comprehensive API health monitoring system for the token discovery pipeline.
It monitors the health of multiple APIs, provides fallback mechanisms, and maintains metrics.
"""

import os
import json
import time
import logging
import asyncio
import aiohttp
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Set, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_health.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_health_monitor")

# Constants
DEFAULT_TIMEOUT = 10  # Default timeout in seconds
HEALTH_CHECK_INTERVAL = 60  # Check API health every 60 seconds
DATA_DIR = "data"
HEALTH_STATE_FILE = os.path.join(DATA_DIR, "api_health_state.json")
HISTORY_FILE = os.path.join(DATA_DIR, "api_health_history.json")
MAX_HISTORY_ENTRIES = 1000  # Maximum number of history entries to keep

class ApiStatus:
    """API status enum values"""
    UNKNOWN = "unknown"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    DOWN = "down"

class ApiEndpoint:
    """API endpoint configuration"""
    
    def __init__(self, url, method="GET", name=None, expected_status=200, params=None, headers=None):
        """
        Initialize API endpoint
        
        Args:
            url: Endpoint URL
            method: HTTP method
            name: Endpoint name
            expected_status: Expected HTTP status code
            params: URL parameters
            headers: HTTP headers
        """
        self.url = url
        self.method = method
        self.name = name or url.split("/")[-1]
        self.expected_status = expected_status
        self.params = params or {}
        self.headers = headers or {}

class ApiConfig:
    """API configuration"""
    
    def __init__(self, name, base_url, endpoints=None, headers=None):
        """
        Initialize API configuration
        
        Args:
            name: API name
            base_url: Base URL for all endpoints
            endpoints: List of endpoints to check
            headers: Default headers for all endpoints
        """
        self.name = name
        self.base_url = base_url
        self.headers = headers or {}
        self.endpoints = endpoints or []
    
    def add_endpoint(self, path, method="GET", name=None, expected_status=200, params=None, headers=None):
        """
        Add endpoint to API configuration
        
        Args:
            path: Endpoint path (will be combined with base_url)
            method: HTTP method
            name: Endpoint name
            expected_status: Expected HTTP status code
            params: URL parameters
            headers: HTTP headers (will be merged with API headers)
            
        Returns:
            self for method chaining
        """
        full_url = f"{self.base_url.rstrip('/')}/{path.lstrip('/')}"
        merged_headers = {**self.headers, **(headers or {})}
        
        self.endpoints.append(
            ApiEndpoint(full_url, method, name, expected_status, params, merged_headers)
        )
        
        return self

class ApiHealthMonitor:
    """
    Advanced API health monitoring system
    """
    
    def __init__(self):
        """Initialize API health monitor"""
        # Create data directory
        os.makedirs(DATA_DIR, exist_ok=True)
        
        # API configurations
        self.api_configs = {}
        
        # Current health state (name -> status mapping)
        self.health_state = {}
        
        # API metrics and state
        self.metrics = {
            "start_time": time.time(),
            "checks_performed": 0,
            "last_check": 0,
            "api_states": {}
        }
        
        # History of API health state changes
        self.state_history = []
        
        # Session object
        self.session = None
        
        # Background task
        self.monitor_task = None
        
        # Initialize with default APIs
        self._initialize_default_apis()
        
        # Load state
        self._load_state()
        self._load_history()
    
    def _initialize_default_apis(self):
        """Initialize configurations for default APIs"""
        # DexScreener
        dex_screener = ApiConfig(
            name="dexscreener",
            base_url="https://api.dexscreener.com/latest/dex",
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "application/json",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://dexscreener.com/",
                "Origin": "https://dexscreener.com"
            }
        )
        
        dex_screener.add_endpoint("/pairs/solana/recent?limit=1", name="recent")
        dex_screener.add_endpoint("/search?q=solana&limit=1", name="search")
        
        # BirdEye
        birdeye = ApiConfig(
            name="birdeye",
            base_url="https://public-api.birdeye.so",
            headers={
                "X-API-KEY": os.environ.get("BIRDEYE_API_KEY", ""),
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "application/json"
            }
        )
        
        birdeye.add_endpoint("/public/tokenlist?sort_by=v24hUSD&sort_type=desc&offset=0&limit=1", name="tokens")
        birdeye.add_endpoint("/public/price?address=So11111111111111111111111111111111111111112", name="price")
        
        # Helius
        helius_api_key = os.environ.get("HELIUS_API_KEY", "")
        helius = ApiConfig(
            name="helius",
            base_url=f"https://mainnet.helius-rpc.com/?api-key={helius_api_key}",
            headers={
                "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
        )
        
        # Add Helius JSON-RPC endpoint with POST method
        helius.add_endpoint(
            "/",
            method="POST",
            name="rpc",
            params={
                "jsonrpc": "2.0",
                "id": "1",
                "method": "getHealth",
                "params": []
            }
        )
        
        # Jupiter
        jupiter = ApiConfig(
            name="jupiter",
            base_url="https://quote-api.jup.ag/v6",
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "application/json"
            }
        )
        
        jupiter.add_endpoint("/tokens", name="tokens")
        
        # SolScan
        solscan = ApiConfig(
            name="solscan",
            base_url="https://api.solscan.io",
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "application/json",
                "Authorization": f"Bearer {os.environ.get('SOLSCAN_API_KEY', '')}"
            }
        )
        
        solscan.add_endpoint("/v2/tokens?limit=1", name="tokens")
        
        # Register all APIs
        self.register_api(dex_screener)
        self.register_api(birdeye)
        self.register_api(helius)
        self.register_api(jupiter)
        self.register_api(solscan)
    
    def register_api(self, api_config):
        """
        Register API for health monitoring
        
        Args:
            api_config: ApiConfig object
            
        Returns:
            None
        """
        self.api_configs[api_config.name] = api_config
        
        # Initialize health state if not already present
        if api_config.name not in self.health_state:
            self.health_state[api_config.name] = {
                "status": ApiStatus.UNKNOWN,
                "last_check": 0,
                "endpoints": {
                    endpoint.name: {
                        "healthy": True,
                        "last_check": 0,
                        "failures": 0,
                        "last_failure": 0,
                        "avg_response_time": 0
                    }
                    for endpoint in api_config.endpoints
                }
            }
    
    def _save_state(self):
        """Save current health state to file"""
        try:
            with open(HEALTH_STATE_FILE, 'w') as f:
                state_data = {
                    "health_state": self.health_state,
                    "metrics": self.metrics,
                    "timestamp": time.time()
                }
                json.dump(state_data, f, indent=2)
                logger.debug(f"Saved health state to {HEALTH_STATE_FILE}")
        except Exception as e:
            logger.error(f"Error saving health state: {e}")
    
    def _load_state(self):
        """Load health state from file"""
        try:
            if os.path.exists(HEALTH_STATE_FILE):
                with open(HEALTH_STATE_FILE, 'r') as f:
                    data = json.load(f)
                    
                    # Check if data isn't too old (< 30 minutes)
                    if time.time() - data.get("timestamp", 0) < 1800:
                        self.health_state = data.get("health_state", {})
                        self.metrics = data.get("metrics", self.metrics)
                        logger.info("Loaded API health state from cache")
        except Exception as e:
            logger.error(f"Error loading health state: {e}")
    
    def _save_history(self):
        """Save health state history to file"""
        try:
            # Trim history if needed
            if len(self.state_history) > MAX_HISTORY_ENTRIES:
                self.state_history = self.state_history[-MAX_HISTORY_ENTRIES:]
            
            with open(HISTORY_FILE, 'w') as f:
                history_data = {
                    "history": self.state_history,
                    "count": len(self.state_history),
                    "timestamp": time.time()
                }
                json.dump(history_data, f, indent=2)
                logger.debug(f"Saved health history to {HISTORY_FILE}")
        except Exception as e:
            logger.error(f"Error saving health history: {e}")
    
    def _load_history(self):
        """Load health state history from file"""
        try:
            if os.path.exists(HISTORY_FILE):
                with open(HISTORY_FILE, 'r') as f:
                    data = json.load(f)
                    self.state_history = data.get("history", [])
                    logger.info(f"Loaded {len(self.state_history)} API health history entries")
        except Exception as e:
            logger.error(f"Error loading health history: {e}")
    
    def _record_state_change(self, api_name, old_status, new_status):
        """
        Record API state change in history
        
        Args:
            api_name: API name
            old_status: Previous status
            new_status: New status
            
        Returns:
            None
        """
        if old_status != new_status:
            self.state_history.append({
                "timestamp": time.time(),
                "datetime": datetime.now().isoformat(),
                "api": api_name,
                "previous_status": old_status,
                "new_status": new_status
            })
            
            logger.info(f"API {api_name} status changed: {old_status} -> {new_status}")
            
            # Save history after changes
            self._save_history()
    
    async def ensure_session(self):
        """
        Ensure aiohttp session exists
        
        Returns:
            aiohttp.ClientSession
        """
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=DEFAULT_TIMEOUT)
            )
        return self.session
    
    async def close(self):
        """Close resources"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
        
        if self.monitor_task:
            self.monitor_task.cancel()
            try:
                await self.monitor_task
            except asyncio.CancelledError:
                pass
    
    def start_monitoring(self):
        """Start background health monitoring"""
        if self.monitor_task is None:
            self.monitor_task = asyncio.create_task(self._monitoring_loop())
            logger.info("API health monitoring started")
    
    async def _monitoring_loop(self):
        """Background monitoring loop"""
        while True:
            try:
                await self._check_all_apis()
                self.metrics["checks_performed"] += 1
                self.metrics["last_check"] = time.time()
                self._save_state()
            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
            
            # Sleep until next check
            await asyncio.sleep(HEALTH_CHECK_INTERVAL)
    
    async def _check_all_apis(self):
        """Check health of all registered APIs"""
        # First, ensure we have a session
        await self.ensure_session()
        
        # Run all API checks concurrently
        tasks = []
        for api_name, api_config in self.api_configs.items():
            tasks.append(self._check_api_health(api_name, api_config))
        
        # Wait for all checks to complete
        await asyncio.gather(*tasks)
    
    async def _check_api_health(self, api_name, api_config):
        """
        Check health of a specific API
        
        Args:
            api_name: API name
            api_config: ApiConfig object
            
        Returns:
            None
        """
        # Collect endpoint healths
        endpoint_results = {}
        healthy_count = 0
        total_count = len(api_config.endpoints)
        
        # Check each endpoint concurrently
        tasks = []
        for endpoint in api_config.endpoints:
            tasks.append(self._check_endpoint_health(api_name, endpoint))
        
        endpoint_results = await asyncio.gather(*tasks)
        
        # Count healthy endpoints
        for result in endpoint_results:
            if result.get("healthy", False):
                healthy_count += 1
        
        # Update API status
        old_status = self.health_state[api_name]["status"]
        
        if healthy_count == 0:
            new_status = ApiStatus.DOWN
        elif healthy_count < total_count:
            new_status = ApiStatus.DEGRADED
        else:
            new_status = ApiStatus.HEALTHY
        
        # Record status change if needed
        self._record_state_change(api_name, old_status, new_status)
        
        # Update health state
        self.health_state[api_name]["status"] = new_status
        self.health_state[api_name]["last_check"] = time.time()
        self.health_state[api_name]["healthy_endpoints"] = healthy_count
        self.health_state[api_name]["total_endpoints"] = total_count
        
        # Log status
        logger.info(f"{api_name} API health check: {new_status} ({healthy_count}/{total_count} endpoints healthy)")
    
    async def _check_endpoint_health(self, api_name, endpoint):
        """
        Check health of a specific endpoint
        
        Args:
            api_name: API name
            endpoint: ApiEndpoint object
            
        Returns:
            Health check result
        """
        # Default result
        result = {
            "healthy": False,
            "response_time": 0,
            "status_code": None,
            "error": None
        }
        
        # Get endpoint state
        endpoint_state = self.health_state[api_name]["endpoints"].get(endpoint.name, {
            "healthy": True,
            "last_check": 0,
            "failures": 0,
            "last_failure": 0,
            "avg_response_time": 0
        })
        
        # Measure response time
        start_time = time.time()
        
        try:
            # Ensure session
            session = await self.ensure_session()
            
            # Make request based on method
            if endpoint.method.upper() == "GET":
                async with session.get(
                    endpoint.url,
                    params=endpoint.params,
                    headers=endpoint.headers
                ) as response:
                    result["status_code"] = response.status
                    
                    # Check if status code matches expected
                    if response.status == endpoint.expected_status:
                        # Try parsing response to confirm it's valid
                        try:
                            data = await response.json()
                            result["healthy"] = True
                        except:
                            # Not a valid JSON response
                            result["error"] = "Invalid JSON response"
                    else:
                        result["error"] = f"Unexpected status code: {response.status}"
            
            elif endpoint.method.upper() == "POST":
                async with session.post(
                    endpoint.url,
                    json=endpoint.params,
                    headers=endpoint.headers
                ) as response:
                    result["status_code"] = response.status
                    
                    # Check if status code matches expected
                    if response.status == endpoint.expected_status:
                        # Try parsing response to confirm it's valid
                        try:
                            data = await response.json()
                            result["healthy"] = True
                        except:
                            # Not a valid JSON response
                            result["error"] = "Invalid JSON response"
                    else:
                        result["error"] = f"Unexpected status code: {response.status}"
        
        except asyncio.TimeoutError:
            result["error"] = "Request timed out"
        except Exception as e:
            result["error"] = str(e)
        
        # Calculate response time
        result["response_time"] = time.time() - start_time
        
        # Update endpoint state
        if result["healthy"]:
            # Reset failures
            endpoint_state["failures"] = 0
            
            # Update average response time (simple moving average)
            if endpoint_state["avg_response_time"] > 0:
                endpoint_state["avg_response_time"] = (
                    0.7 * endpoint_state["avg_response_time"] + 
                    0.3 * result["response_time"]
                )
            else:
                endpoint_state["avg_response_time"] = result["response_time"]
        else:
            # Increment failures
            endpoint_state["failures"] += 1
            endpoint_state["last_failure"] = time.time()
            
            # Log error
            logger.warning(
                f"{api_name} endpoint {endpoint.name} health check failed: "
                f"{result['error']} ({endpoint_state['failures']} consecutive failures)"
            )
        
        # Mark as unhealthy if too many consecutive failures
        if endpoint_state["failures"] >= 3:
            endpoint_state["healthy"] = False
        else:
            endpoint_state["healthy"] = True
        
        # Update last check time
        endpoint_state["last_check"] = time.time()
        
        # Update endpoint state in health state
        self.health_state[api_name]["endpoints"][endpoint.name] = endpoint_state
        
        # Return result including updated state
        result.update({
            "healthy": endpoint_state["healthy"],
            "failures": endpoint_state["failures"],
            "avg_response_time": endpoint_state["avg_response_time"],
            "endpoint": endpoint.name
        })
        
        return result
    
    def get_api_health(self, api_name):
        """
        Get health status for specific API
        
        Args:
            api_name: API name
            
        Returns:
            Health status dict or None if API not found
        """
        return self.health_state.get(api_name)
    
    def get_all_health(self):
        """
        Get health status for all APIs
        
        Returns:
            Dict of API health statuses
        """
        return self.health_state
    
    def get_preferred_api_order(self, api_names):
        """
        Get preferred order of APIs based on health
        
        Args:
            api_names: List of API names to consider
            
        Returns:
            List of API names in preferred order (healthiest first)
        """
        # Filter to only requested APIs
        apis = [name for name in api_names if name in self.health_state]
        
        # Sort by health status: healthy > degraded > unknown > down
        def sort_key(api):
            status = self.health_state[api]["status"]
            if status == ApiStatus.HEALTHY:
                return 0
            elif status == ApiStatus.DEGRADED:
                return 1
            elif status == ApiStatus.UNKNOWN:
                return 2
            else:  # DOWN
                return 3
        
        return sorted(apis, key=sort_key)
    
    def is_api_healthy(self, api_name):
        """
        Check if API is healthy
        
        Args:
            api_name: API name
            
        Returns:
            True if API is healthy, False otherwise
        """
        api_state = self.health_state.get(api_name)
        if not api_state:
            return False
        
        return api_state["status"] == ApiStatus.HEALTHY

# Global singleton instance
_api_health_monitor = None

def get_api_health_monitor() -> ApiHealthMonitor:
    """Get the global API health monitor instance"""
    global _api_health_monitor
    if _api_health_monitor is None:
        _api_health_monitor = ApiHealthMonitor()
    return _api_health_monitor

async def test_health_monitor():
    """Test the API health monitor"""
    monitor = get_api_health_monitor()
    monitor.start_monitoring()
    
    # Wait for initial health check
    print("Performing API health check...")
    await asyncio.sleep(5)
    
    # Get status of all APIs
    health = monitor.get_all_health()
    
    print("\nAPI Health Status:")
    print("-" * 50)
    for api_name, api_state in health.items():
        status = api_state["status"]
        healthy_endpoints = 0
        total_endpoints = 0
        
        for ep_name, ep_state in api_state.get("endpoints", {}).items():
            if ep_state.get("healthy", False):
                healthy_endpoints += 1
            total_endpoints += 1
        
        print(f"{api_name}: {status} ({healthy_endpoints}/{total_endpoints} endpoints healthy)")
    
    print("\nPreferred API order:")
    preferred = monitor.get_preferred_api_order(["dexscreener", "birdeye", "jupiter"])
    print(", ".join(preferred))
    
    # Clean up
    await monitor.close()

if __name__ == "__main__":
    asyncio.run(test_health_monitor())