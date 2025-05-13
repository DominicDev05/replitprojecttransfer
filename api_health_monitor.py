#!/usr/bin/env python3
"""
API Health Monitor

This module provides continuous monitoring of API health status and circuit breaker
functionality for API resilience. It detects API failures and recovers gracefully.
"""

import os
import time
import json
import logging
import asyncio
import datetime
from typing import Dict, List, Any, Optional, Tuple, Set
import aiohttp
import traceback

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_health.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_health")

class APIHealthMonitor:
    """
    Monitor API health status and manage circuit breakers
    """
    
    def __init__(self):
        """Initialize the API health monitor"""
        # API base URLs
        self.base_urls = {
            "solscan": "https://api.solscan.io",
            "birdeye": "https://api.birdeye.so/api/v2",
            "dexscreener": "https://api.dexscreener.com/latest/dex",
            "jupiter": "https://quote-api.jup.ag/v6",
            "helius": "https://api.helius.xyz/v0"
        }
        
        # API health check endpoints
        self.health_check_endpoints = {
            "solscan": "/v2/status",
            "birdeye": "/status",
            "dexscreener": "/health",
            "jupiter": "/health",
            "helius": "/health"
        }
        
        # API keys
        self.api_keys = {
            "solscan": os.environ.get("SOLSCAN_API_KEY"),
            "birdeye": os.environ.get("BIRDEYE_API_KEY"),
            "helius": os.environ.get("HELIUS_API_KEY")
        }
        
        # API status
        self.api_status = {}
        for api_name in self.base_urls.keys():
            self.api_status[api_name] = {
                "status": "unknown",
                "last_successful_check": None,
                "current_base_url": self.base_urls[api_name],
                "response_time": None,
                "error_count": 0,
                "success_count": 0,
                "consecutive_failures": 0,
                "circuit_open": False,
                "last_error": None
            }
            
        # HTTP session
        self.session = None
        
        # Monitor task
        self.monitor_task = None
        
        # Running flag
        self.is_running = False
        
    async def start(self) -> None:
        """Start the API health monitor"""
        if self.is_running:
            logger.warning("API Health Monitor is already running")
            return
            
        logger.info("Starting API Health Monitor")
        
        # Create session
        if not self.session:
            self.session = aiohttp.ClientSession()
            
        # Start monitoring task
        self.is_running = True
        self.monitor_task = asyncio.create_task(self._monitor_apis())
        
    async def stop(self) -> None:
        """Stop the API health monitor"""
        if not self.is_running:
            logger.warning("API Health Monitor is not running")
            return
            
        logger.info("Stopping API Health Monitor")
        
        # Stop monitoring task
        self.is_running = False
        if self.monitor_task and not self.monitor_task.done():
            self.monitor_task.cancel()
            
        # Close session
        if self.session:
            await self.session.close()
            self.session = None
            
    async def _monitor_apis(self) -> None:
        """Monitor API health status"""
        logger.info("API health monitoring started")
        
        while self.is_running:
            try:
                # Check all APIs
                for api_name in self.base_urls.keys():
                    await self._check_api_health(api_name)
                    
                # Wait before next check
                await asyncio.sleep(60)  # Check every minute
                
            except asyncio.CancelledError:
                logger.info("API health monitoring cancelled")
                break
                
            except Exception as e:
                logger.error(f"Error in API health monitoring: {e}")
                await asyncio.sleep(30)  # Wait before retry
                
    async def _check_api_health(self, api_name: str) -> None:
        """
        Check the health of an API
        
        Args:
            api_name: Name of the API to check
        """
        # Skip if circuit is open
        if self.api_status[api_name]["circuit_open"]:
            # Check if circuit should be closed
            if time.time() - self.api_status[api_name].get("circuit_open_time", 0) > 300:  # 5 minutes
                logger.info(f"Closing circuit breaker for {api_name} API")
                self.api_status[api_name]["circuit_open"] = False
            else:
                return
                
        # Get health check URL
        base_url = self.api_status[api_name]["current_base_url"]
        endpoint = self.health_check_endpoints.get(api_name, "/")
        url = f"{base_url}{endpoint}"
        
        # Get API key if available
        api_key = self.api_keys.get(api_name)
        
        # Set headers
        headers = {}
        if api_key:
            if api_name == "birdeye":
                headers["X-API-KEY"] = api_key
            elif api_name == "solscan":
                headers["token"] = api_key
            elif api_name == "helius":
                # Helius uses API key as query parameter
                url = f"{url}?api-key={api_key}"
        
        # Make request
        try:
            start_time = time.time()
            
            # Ensure session is available
            if not self.session:
                self.session = aiohttp.ClientSession()
                
            # Make request with timeout
            async with self.session.get(url, headers=headers, timeout=10) as response:
                response_time = time.time() - start_time
                
                # Parse response
                status_code = response.status
                
                # Check for successful response
                if status_code < 400:
                    # Update status
                    self.api_status[api_name]["status"] = "healthy"
                    self.api_status[api_name]["last_successful_check"] = datetime.datetime.now().isoformat()
                    self.api_status[api_name]["response_time"] = response_time
                    self.api_status[api_name]["success_count"] += 1
                    self.api_status[api_name]["consecutive_failures"] = 0
                    self.api_status[api_name]["last_error"] = None
                    
                    logger.info(f"API {api_name} is healthy (response time: {response_time:.2f}s)")
                    
                else:
                    # Update status
                    if self.api_status[api_name]["status"] == "healthy":
                        logger.warning(f"API {api_name} health check failed with status code {status_code}")
                        
                    self.api_status[api_name]["status"] = "unhealthy"
                    self.api_status[api_name]["response_time"] = response_time
                    self.api_status[api_name]["error_count"] += 1
                    self.api_status[api_name]["consecutive_failures"] += 1
                    self.api_status[api_name]["last_error"] = f"Status code {status_code}"
                    
                    # Check if circuit breaker should be opened
                    if self.api_status[api_name]["consecutive_failures"] >= 3:
                        logger.warning(f"Opening circuit breaker for {api_name} API after {self.api_status[api_name]['consecutive_failures']} consecutive failures")
                        self.api_status[api_name]["circuit_open"] = True
                        self.api_status[api_name]["circuit_open_time"] = time.time()
        
        except asyncio.TimeoutError:
            # Update status for timeout
            if self.api_status[api_name]["status"] == "healthy":
                logger.warning(f"API {api_name} health check timed out")
                
            self.api_status[api_name]["status"] = "timeout"
            self.api_status[api_name]["response_time"] = 10.0  # Timeout value
            self.api_status[api_name]["error_count"] += 1
            self.api_status[api_name]["consecutive_failures"] += 1
            self.api_status[api_name]["last_error"] = "Request timed out"
            
            # Check if circuit breaker should be opened
            if self.api_status[api_name]["consecutive_failures"] >= 3:
                logger.warning(f"Opening circuit breaker for {api_name} API after {self.api_status[api_name]['consecutive_failures']} consecutive failures")
                self.api_status[api_name]["circuit_open"] = True
                self.api_status[api_name]["circuit_open_time"] = time.time()
                
        except Exception as e:
            # Update status for error
            if self.api_status[api_name]["status"] == "healthy":
                logger.warning(f"API {api_name} health check failed with error: {e}")
                
            self.api_status[api_name]["status"] = "error"
            self.api_status[api_name]["response_time"] = None
            self.api_status[api_name]["error_count"] += 1
            self.api_status[api_name]["consecutive_failures"] += 1
            self.api_status[api_name]["last_error"] = str(e)
            
            # Check if circuit breaker should be opened
            if self.api_status[api_name]["consecutive_failures"] >= 3:
                logger.warning(f"Opening circuit breaker for {api_name} API after {self.api_status[api_name]['consecutive_failures']} consecutive failures")
                self.api_status[api_name]["circuit_open"] = True
                self.api_status[api_name]["circuit_open_time"] = time.time()
    
    def get_status(self) -> Dict[str, Dict[str, Any]]:
        """
        Get the current status of all APIs
        
        Returns:
            Dictionary with API status information
        """
        return self.api_status
    
    def get_api_status(self, api_name: str) -> Dict[str, Any]:
        """
        Get the current status of a specific API
        
        Args:
            api_name: Name of the API
            
        Returns:
            Dictionary with API status information
        """
        return self.api_status.get(api_name, {
            "status": "unknown",
            "last_successful_check": None,
            "current_base_url": None,
            "response_time": None,
            "error_count": 0,
            "success_count": 0,
            "consecutive_failures": 0,
            "circuit_open": False,
            "last_error": None
        })
    
    def is_api_healthy(self, api_name: str) -> bool:
        """
        Check if an API is healthy
        
        Args:
            api_name: Name of the API
            
        Returns:
            True if the API is healthy, False otherwise
        """
        status = self.get_api_status(api_name)
        return status["status"] == "healthy" and not status["circuit_open"]
    
    def is_circuit_open(self, api_name: str) -> bool:
        """
        Check if the circuit breaker is open for an API
        
        Args:
            api_name: Name of the API
            
        Returns:
            True if the circuit breaker is open, False otherwise
        """
        status = self.get_api_status(api_name)
        return status["circuit_open"]
    
    def record_api_error(self, api_name: str, error: str) -> None:
        """
        Record an API error
        
        Args:
            api_name: Name of the API
            error: Error message
        """
        if api_name not in self.api_status:
            return
            
        self.api_status[api_name]["error_count"] += 1
        self.api_status[api_name]["consecutive_failures"] += 1
        self.api_status[api_name]["last_error"] = error
        
        # Check if circuit breaker should be opened
        if self.api_status[api_name]["consecutive_failures"] >= 3:
            logger.warning(f"Opening circuit breaker for {api_name} API after {self.api_status[api_name]['consecutive_failures']} consecutive failures")
            self.api_status[api_name]["circuit_open"] = True
            self.api_status[api_name]["circuit_open_time"] = time.time()
            self.api_status[api_name]["status"] = "unhealthy"
    
    def record_api_success(self, api_name: str) -> None:
        """
        Record an API success
        
        Args:
            api_name: Name of the API
        """
        if api_name not in self.api_status:
            return
            
        self.api_status[api_name]["success_count"] += 1
        self.api_status[api_name]["consecutive_failures"] = 0
        self.api_status[api_name]["last_successful_check"] = datetime.datetime.now().isoformat()
        
        # If the API was unhealthy, mark it as healthy
        if self.api_status[api_name]["status"] != "healthy":
            self.api_status[api_name]["status"] = "healthy"
            logger.info(f"API {api_name} is now healthy")

# Create global instance
health_monitor = APIHealthMonitor()

async def start_health_monitor():
    """Start the API health monitor"""
    await health_monitor.start()
    
async def stop_health_monitor():
    """Stop the API health monitor"""
    await health_monitor.stop()

if __name__ == "__main__":
    """Run as a standalone module for testing"""
    async def main():
        # Start health monitor
        await start_health_monitor()
        
        try:
            # Wait for some health checks to complete
            for _ in range(10):
                print(json.dumps(health_monitor.get_status(), indent=2))
                await asyncio.sleep(60)
                
        finally:
            # Stop health monitor
            await stop_health_monitor()
    
    # Run the test
    asyncio.run(main())