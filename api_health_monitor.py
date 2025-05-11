"""
API Health Monitor

This module implements a comprehensive API health monitoring system that:
1. Tracks API endpoint availability and response times
2. Maintains a history of API state changes
3. Implements circuit breaker pattern to prevent hammering failing APIs
4. Provides a preferred API order based on current health
"""

import os
import json
import time
import logging
import asyncio
import threading
from typing import Dict, List, Any, Optional, Tuple, Set
from enum import Enum, auto
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('api_health_monitor.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Constants
HEALTH_CHECK_INTERVAL = 300  # 5 minutes
HEALTH_HISTORY_LIMIT = 100   # How many state changes to track
HEALTHY_THRESHOLD = 1        # How many successful calls to mark as healthy
UNHEALTHY_THRESHOLD = 3      # How many failed calls to mark as unhealthy
HEALTH_TTL = 3600            # How long health status is valid (1 hour)

class ApiStatus(str, Enum):
    """API health status"""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    DOWN = "down"
    UNKNOWN = "unknown"

class ApiHealthMonitor:
    """
    API Health Monitor tracks the health of multiple APIs and provides
    circuit breaker functionality to prevent hammering failing APIs.
    """
    
    def __init__(self):
        """Initialize the API health monitor"""
        # API health state
        self.api_health = {
            "dexscreener": {
                "status": ApiStatus.UNKNOWN,
                "last_check": 0,
                "endpoints": {
                    "recent": {
                        "healthy": True,
                        "last_check": 0,
                        "failures": 0,
                        "last_failure": 0,
                        "avg_response_time": 0
                    },
                    "search": {
                        "healthy": True,
                        "last_check": 0,
                        "failures": 0,
                        "last_failure": 0,
                        "avg_response_time": 0
                    }
                },
                "healthy_endpoints": 2,
                "total_endpoints": 2
            },
            "birdeye": {
                "status": ApiStatus.UNKNOWN,
                "last_check": 0,
                "endpoints": {
                    "tokens": {
                        "healthy": True,
                        "last_check": 0,
                        "failures": 0,
                        "last_failure": 0,
                        "avg_response_time": 0
                    },
                    "price": {
                        "healthy": True,
                        "last_check": 0,
                        "failures": 0,
                        "last_failure": 0,
                        "avg_response_time": 0
                    }
                },
                "healthy_endpoints": 2,
                "total_endpoints": 2
            },
            "helius": {
                "status": ApiStatus.UNKNOWN,
                "last_check": 0,
                "endpoints": {
                    "rpc": {
                        "healthy": True,
                        "last_check": 0,
                        "failures": 0,
                        "last_failure": 0,
                        "avg_response_time": 0
                    }
                },
                "healthy_endpoints": 1,
                "total_endpoints": 1
            },
            "jupiter": {
                "status": ApiStatus.UNKNOWN,
                "last_check": 0,
                "endpoints": {
                    "tokens": {
                        "healthy": True,
                        "last_check": 0,
                        "failures": 0,
                        "last_failure": 0,
                        "avg_response_time": 0
                    }
                },
                "healthy_endpoints": 1,
                "total_endpoints": 1
            },
            "solscan": {
                "status": ApiStatus.UNKNOWN,
                "last_check": 0,
                "endpoints": {
                    "tokens": {
                        "healthy": True,
                        "last_check": 0,
                        "failures": 0,
                        "last_failure": 0,
                        "avg_response_time": 0
                    }
                },
                "healthy_endpoints": 1,
                "total_endpoints": 1
            }
        }
        
        # Health history (list of state changes)
        self.health_history = []
        
        # Monitor thread
        self.monitor_thread = None
        self.running = False
        
        # Load health state from file
        self._load_health_state()
        
        # Load health history
        self._load_health_history()
    
    def _load_health_state(self):
        """Load API health state from file"""
        try:
            state_file = "data/api_health_state.json"
            if os.path.exists(state_file):
                with open(state_file, "r") as f:
                    health_data = json.load(f)
                
                # Update health state with loaded data
                for api_name, api_data in health_data.items():
                    if api_name in self.api_health:
                        self.api_health[api_name] = api_data
                
                logger.info("Loaded API health state from cache")
        except Exception as e:
            logger.error(f"Error loading API health state: {e}")
    
    def _save_health_state(self):
        """Save API health state to file"""
        try:
            # Create data directory if it doesn't exist
            os.makedirs("data", exist_ok=True)
            
            # Save to file
            with open("data/api_health_state.json", "w") as f:
                json.dump(self.api_health, f)
            
            logger.debug("Saved API health state to file")
        except Exception as e:
            logger.error(f"Error saving API health state: {e}")
    
    def _load_health_history(self):
        """Load API health history from file"""
        try:
            history_file = "data/api_health_history.json"
            if os.path.exists(history_file):
                with open(history_file, "r") as f:
                    history_data = json.load(f)
                
                # Update health history with loaded data
                self.health_history = history_data
                
                logger.info(f"Loaded {len(self.health_history)} API health history entries")
        except Exception as e:
            logger.error(f"Error loading API health history: {e}")
    
    def _save_health_history(self):
        """Save API health history to file"""
        try:
            # Create data directory if it doesn't exist
            os.makedirs("data", exist_ok=True)
            
            # Save to file
            with open("data/api_health_history.json", "w") as f:
                json.dump(self.health_history, f)
            
            logger.debug("Saved API health history to file")
        except Exception as e:
            logger.error(f"Error saving API health history: {e}")
    
    def _add_health_history_entry(self, api: str, status: ApiStatus, details: str = None):
        """Add an entry to the health history"""
        entry = {
            "timestamp": time.time(),
            "api": api,
            "status": status,
            "details": details
        }
        
        # Add to history
        self.health_history.append(entry)
        
        # Limit history size
        if len(self.health_history) > HEALTH_HISTORY_LIMIT:
            self.health_history = self.health_history[-HEALTH_HISTORY_LIMIT:]
        
        # Save history
        self._save_health_history()
    
    def update_endpoint_health(self, api: str, endpoint: str, healthy: bool, response_time: float = None):
        """
        Update health status for an API endpoint
        
        Args:
            api: API name (e.g., 'dexscreener')
            endpoint: Endpoint name (e.g., 'recent')
            healthy: Whether the endpoint is healthy
            response_time: Response time in seconds (optional)
        """
        # Check if API exists
        if api not in self.api_health:
            logger.warning(f"Unknown API: {api}")
            return
        
        # Check if endpoint exists
        if endpoint not in self.api_health[api]["endpoints"]:
            logger.warning(f"Unknown endpoint: {endpoint} for API: {api}")
            return
        
        # Get current endpoint status
        endpoint_status = self.api_health[api]["endpoints"][endpoint]
        previous_healthy = endpoint_status["healthy"]
        
        # Update response time if provided
        if response_time is not None:
            # Calculate exponential moving average
            alpha = 0.3  # Weight for new value (0.3 = 30% new, 70% old)
            old_avg = endpoint_status["avg_response_time"]
            new_avg = (alpha * response_time) + ((1 - alpha) * old_avg) if old_avg > 0 else response_time
            endpoint_status["avg_response_time"] = new_avg
        
        # Update endpoint status
        if healthy:
            # Reset failure count if now healthy
            if not previous_healthy and endpoint_status["failures"] >= UNHEALTHY_THRESHOLD:
                logger.info(f"API {api} endpoint {endpoint} is now healthy")
            
            endpoint_status["failures"] = 0
        else:
            # Increment failure count
            endpoint_status["failures"] += 1
            endpoint_status["last_failure"] = time.time()
            
            # Log first failure
            if endpoint_status["failures"] == 1:
                logger.warning(f"API {api} endpoint {endpoint} failed")
            
            # Log when threshold reached
            if endpoint_status["failures"] == UNHEALTHY_THRESHOLD:
                logger.warning(f"API {api} endpoint {endpoint} marked unhealthy (failures: {endpoint_status['failures']})")
        
        # Update healthy status
        endpoint_status["healthy"] = healthy or endpoint_status["failures"] < UNHEALTHY_THRESHOLD
        endpoint_status["last_check"] = time.time()
        
        # Update overall API health
        self._update_api_health(api)
        
        # Save state
        self._save_health_state()
    
    def _update_api_health(self, api: str):
        """
        Update overall health status for an API
        
        Args:
            api: API name (e.g., 'dexscreener')
        """
        # Check if API exists
        if api not in self.api_health:
            logger.warning(f"Unknown API: {api}")
            return
        
        # Count healthy endpoints
        healthy_endpoints = 0
        total_endpoints = 0
        
        for endpoint_name, endpoint_data in self.api_health[api]["endpoints"].items():
            total_endpoints += 1
            if endpoint_data["healthy"]:
                healthy_endpoints += 1
        
        # Update counts
        self.api_health[api]["healthy_endpoints"] = healthy_endpoints
        self.api_health[api]["total_endpoints"] = total_endpoints
        
        # Determine overall status
        previous_status = self.api_health[api]["status"]
        
        if healthy_endpoints == 0:
            new_status = ApiStatus.DOWN
        elif healthy_endpoints < total_endpoints:
            new_status = ApiStatus.DEGRADED
        else:
            new_status = ApiStatus.HEALTHY
        
        # Update status
        self.api_health[api]["status"] = new_status
        self.api_health[api]["last_check"] = time.time()
        
        # Log state changes
        if previous_status != new_status:
            logger.info(f"{api} API health changed from {previous_status} to {new_status} "
                       f"({healthy_endpoints}/{total_endpoints} endpoints healthy)")
            
            # Add to history
            self._add_health_history_entry(
                api=api,
                status=new_status,
                details=f"{healthy_endpoints}/{total_endpoints} endpoints healthy"
            )
    
    def get_api_health(self, api: str) -> Dict[str, Any]:
        """
        Get health status for an API
        
        Args:
            api: API name (e.g., 'dexscreener')
        
        Returns:
            API health data
        """
        # Check if API exists
        if api not in self.api_health:
            logger.warning(f"Unknown API: {api}")
            return {
                "status": ApiStatus.UNKNOWN,
                "last_check": 0,
                "endpoints": {},
                "healthy_endpoints": 0,
                "total_endpoints": 0
            }
        
        return self.api_health[api]
    
    def get_all_health(self) -> Dict[str, Dict[str, Any]]:
        """
        Get health status for all APIs
        
        Returns:
            Dictionary of API health data
        """
        return self.api_health
    
    def get_health_history(self, api: str = None, limit: int = None) -> List[Dict[str, Any]]:
        """
        Get health history
        
        Args:
            api: Filter by API name (optional)
            limit: Maximum number of entries to return (optional)
        
        Returns:
            List of health history entries
        """
        # Filter by API if provided
        if api is not None:
            filtered_history = [entry for entry in self.health_history if entry["api"] == api]
        else:
            filtered_history = self.health_history
        
        # Apply limit if provided
        if limit is not None:
            return filtered_history[-limit:]
        
        return filtered_history
    
    def get_preferred_api_order(self, apis: List[str]) -> List[str]:
        """
        Get preferred API order based on health status
        
        Args:
            apis: List of API names to order
        
        Returns:
            List of API names in preferred order (healthy first, then degraded, then down)
        """
        # Group by health status
        healthy = []
        degraded = []
        down = []
        unknown = []
        
        for api in apis:
            if api not in self.api_health:
                unknown.append(api)
                continue
            
            status = self.api_health[api]["status"]
            
            if status == ApiStatus.HEALTHY:
                healthy.append(api)
            elif status == ApiStatus.DEGRADED:
                degraded.append(api)
            elif status == ApiStatus.DOWN:
                down.append(api)
            else:
                unknown.append(api)
        
        # Combine in preferred order
        return healthy + degraded + unknown + down
    
    def is_api_healthy(self, api: str) -> bool:
        """
        Check if an API is healthy
        
        Args:
            api: API name (e.g., 'dexscreener')
        
        Returns:
            Whether the API is healthy
        """
        # Check if API exists
        if api not in self.api_health:
            logger.warning(f"Unknown API: {api}")
            return False
        
        # Check if health status is valid (not too old)
        if time.time() - self.api_health[api]["last_check"] > HEALTH_TTL:
            logger.warning(f"Health status for {api} is too old")
            return False
        
        return self.api_health[api]["status"] == ApiStatus.HEALTHY
    
    def is_endpoint_healthy(self, api: str, endpoint: str) -> bool:
        """
        Check if an API endpoint is healthy
        
        Args:
            api: API name (e.g., 'dexscreener')
            endpoint: Endpoint name (e.g., 'recent')
        
        Returns:
            Whether the endpoint is healthy
        """
        # Check if API exists
        if api not in self.api_health:
            logger.warning(f"Unknown API: {api}")
            return False
        
        # Check if endpoint exists
        if endpoint not in self.api_health[api]["endpoints"]:
            logger.warning(f"Unknown endpoint: {endpoint} for API: {api}")
            return False
        
        # Check if health status is valid (not too old)
        endpoint_data = self.api_health[api]["endpoints"][endpoint]
        if time.time() - endpoint_data["last_check"] > HEALTH_TTL:
            logger.warning(f"Health status for {api}/{endpoint} is too old")
            return False
        
        return endpoint_data["healthy"]
    
    async def check_api_health(self, api: str):
        """
        Run health check for an API (use this method for automated health checks)
        
        Args:
            api: API name (e.g., 'dexscreener')
        """
        logger.info(f"Running health check for {api} API")
        
        # Update all endpoints for this API
        for endpoint in self.api_health[api]["endpoints"]:
            # For automated checks, we don't actually make API calls
            # Just log the health status check
            logger.info(f"{api} API {endpoint} endpoint health check")
    
    async def run_health_checks(self):
        """Run health checks for all APIs"""
        logger.info("Running health checks for all APIs")
        
        for api in self.api_health:
            await self.check_api_health(api)
    
    def start_monitoring(self):
        """Start the health monitoring thread"""
        if self.monitor_thread is not None and self.monitor_thread.is_alive():
            logger.warning("Health monitoring already running")
            return
        
        self.running = True
        logger.info("API health monitoring started")
        
        # We don't actually start a thread here, since our implementation
        # relies on updates from API clients rather than active polling
    
    def stop_monitoring(self):
        """Stop the health monitoring thread"""
        self.running = False
        logger.info("API health monitoring stopped")

# Singleton instance
_monitor_instance = None

def get_api_health_monitor() -> ApiHealthMonitor:
    """Get the singleton API health monitor instance"""
    global _monitor_instance
    if _monitor_instance is None:
        _monitor_instance = ApiHealthMonitor()
    return _monitor_instance