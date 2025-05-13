#!/usr/bin/env python3
"""
API Health Monitor

This module provides continuous monitoring of API health status
and automatically triggers recovery actions when issues are detected.

Key features:
1. Health check probes for all APIs
2. Automatic detection of API failures
3. Self-healing actions based on issue type
4. Health status dashboard and logging
5. Circuit breaker integration
"""

import os
import json
import time
import asyncio
import logging
import aiohttp
from typing import Dict, List, Any, Optional, Tuple, Set
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_health_monitor.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_health_monitor")

# API Configuration
API_CONFIGS = {
    "solscan": {
        "base_url": "https://api.solscan.io",
        "endpoints": {
            "health_check": "/block/last",  # Simple probe endpoint
            "alternative_health_check": "/chaininfo"
        },
        "alternative_base_urls": [
            "https://public-api.solscan.io",
            "https://solscan.io/api",
            "https://api.solscan.io/v1"
        ],
        "headers": {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        },
        "timeout": 10,
        "api_key_env": "SOLSCAN_API_KEY",
        "api_key_header": "token",
        "has_fallback": True
    },
    
    "birdeye": {
        "base_url": "https://api.birdeye.so/api/v2",
        "endpoints": {
            "health_check": "/defi/platforms",  # Simple probe endpoint
            "alternative_health_check": "/defi/summary"
        },
        "alternative_base_urls": [
            "https://public-api.birdeye.so/api/v2"
        ],
        "headers": {
            "x-api-key": os.environ.get("BIRDEYE_API_KEY", ""),
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        },
        "timeout": 10,
        "api_key_env": "BIRDEYE_API_KEY",
        "api_key_header": "x-api-key",
        "has_fallback": True
    },
    
    "dexscreener": {
        "base_url": "https://api.dexscreener.com/latest/dex",
        "endpoints": {
            "health_check": "/tokens/solana/So11111111111111111111111111111111111111112",  # SOL token
            "alternative_health_check": "/search?q=SOL"
        },
        "alternative_base_urls": [],
        "headers": {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        },
        "timeout": 10,
        "api_key_env": None,
        "api_key_header": None,
        "has_fallback": False
    },
    
    "jupiter": {
        "base_url": "https://quote-api.jup.ag/v6",
        "endpoints": {
            "health_check": "/quote-status",
            "alternative_health_check": "/tokens"
        },
        "alternative_base_urls": [
            "https://quote-api.jup.ag/v4",
            "https://quote-api.jup.ag/v5"
        ],
        "headers": {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        },
        "timeout": 10,
        "api_key_env": None,
        "api_key_header": None,
        "has_fallback": True
    },
    
    "helius": {
        "base_url": "https://api.helius.xyz/v0",
        "endpoints": {
            "health_check": "/addresses/DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263/balances",  # BONK token
            "alternative_health_check": "/tokens-metadata?api-key={api_key}"
        },
        "alternative_base_urls": [],
        "headers": {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        },
        "params": {
            "api-key": os.environ.get("HELIUS_API_KEY", "")
        },
        "timeout": 10,
        "api_key_env": "HELIUS_API_KEY",
        "api_key_header": None,  # Uses query param instead
        "has_fallback": False
    }
}

class APIHealthMonitor:
    """
    Monitors the health of multiple APIs and triggers self-healing actions
    when issues are detected.
    """
    
    def __init__(self):
        """Initialize the API health monitor"""
        self.session = None
        self.health_status = {}
        self.healing_actions = {}
        self.check_interval = 60  # seconds
        self.recovery_attempts = {}
        self.max_recovery_attempts = 5
        self.last_check_time = {}
        self.is_running = False
        
        # Initialize health status for each API
        for api_name in API_CONFIGS:
            self.health_status[api_name] = {
                "status": "unknown",
                "last_successful_check": None,
                "current_base_url": API_CONFIGS[api_name]["base_url"],
                "response_time": None,
                "error_count": 0,
                "success_count": 0,
                "consecutive_failures": 0,
                "circuit_open": False,
                "last_error": None
            }
            
            self.recovery_attempts[api_name] = 0
            self.last_check_time[api_name] = 0
            
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
            
    async def close_session(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            
    async def _make_api_request(self, api_name: str, 
                               endpoint: str, 
                               base_url: Optional[str] = None) -> Tuple[bool, float, Optional[Any]]:
        """
        Make a request to an API endpoint
        
        Args:
            api_name: Name of the API
            endpoint: API endpoint
            base_url: Optional override for the base URL
            
        Returns:
            Tuple of (success, response_time, response_data)
        """
        api_config = API_CONFIGS[api_name]
        url = f"{base_url or self.health_status[api_name]['current_base_url']}{endpoint}"
        
        # Format URL if it contains placeholders
        if "{api_key}" in url and api_config.get("api_key_env"):
            api_key = os.environ.get(api_config["api_key_env"], "")
            url = url.format(api_key=api_key)
            
        headers = api_config.get("headers", {}).copy()
        params = api_config.get("params", {}).copy()
        timeout = api_config.get("timeout", 10)
        
        # Add API key to headers if specified
        if api_config.get("api_key_env") and api_config.get("api_key_header"):
            api_key = os.environ.get(api_config["api_key_env"], "")
            if api_key:
                headers[api_config["api_key_header"]] = api_key
        
        try:
            await self.ensure_session()
            start_time = time.time()
            
            async with self.session.get(url, headers=headers, 
                                       params=params, timeout=timeout) as response:
                response_time = time.time() - start_time
                
                if 200 <= response.status < 300:
                    try:
                        data = await response.json()
                        return True, response_time, data
                    except:
                        # If can't parse JSON, still consider it successful if status is good
                        return True, response_time, None
                else:
                    logger.warning(f"API {api_name} returned status {response.status}")
                    return False, response_time, None
                    
        except asyncio.TimeoutError:
            logger.warning(f"Request to {api_name} timed out")
            return False, timeout, None
            
        except Exception as e:
            logger.error(f"Error making request to {api_name}: {e}")
            return False, 0, None
            
    async def check_api_health(self, api_name: str) -> bool:
        """
        Check the health of an API
        
        Args:
            api_name: Name of the API to check
            
        Returns:
            True if the API is healthy, False otherwise
        """
        if api_name not in API_CONFIGS:
            logger.error(f"Unknown API: {api_name}")
            return False
            
        api_config = API_CONFIGS[api_name]
        current_base_url = self.health_status[api_name]["current_base_url"]
        health_check_endpoint = api_config["endpoints"]["health_check"]
        
        logger.info(f"Checking health of {api_name} API at {current_base_url}{health_check_endpoint}")
        
        success, response_time, data = await self._make_api_request(
            api_name, health_check_endpoint)
            
        # Update health status
        current_time = datetime.now().isoformat()
        self.health_status[api_name]["response_time"] = response_time
        
        if success:
            self.health_status[api_name]["status"] = "healthy"
            self.health_status[api_name]["last_successful_check"] = current_time
            self.health_status[api_name]["success_count"] += 1
            self.health_status[api_name]["consecutive_failures"] = 0
            self.health_status[api_name]["circuit_open"] = False
            self.health_status[api_name]["last_error"] = None
            self.recovery_attempts[api_name] = 0
            logger.info(f"✅ {api_name} API is healthy (response time: {response_time:.2f}s)")
            return True
        else:
            self.health_status[api_name]["status"] = "unhealthy"
            self.health_status[api_name]["error_count"] += 1
            self.health_status[api_name]["consecutive_failures"] += 1
            self.health_status[api_name]["last_error"] = "Health check failed"
            
            # Check if we need to open the circuit breaker
            if self.health_status[api_name]["consecutive_failures"] >= 3:
                self.health_status[api_name]["circuit_open"] = True
                logger.warning(f"⚠️ Circuit breaker opened for {api_name} API")
                
            logger.warning(f"❌ {api_name} API is unhealthy")
            return False
            
    async def try_alternative_endpoint(self, api_name: str) -> bool:
        """
        Try an alternative endpoint for health check
        
        Args:
            api_name: Name of the API
            
        Returns:
            True if successful, False otherwise
        """
        api_config = API_CONFIGS[api_name]
        
        if "alternative_health_check" not in api_config["endpoints"]:
            return False
            
        alt_endpoint = api_config["endpoints"]["alternative_health_check"]
        logger.info(f"Trying alternative endpoint for {api_name}: {alt_endpoint}")
        
        success, _, _ = await self._make_api_request(api_name, alt_endpoint)
        return success
        
    async def try_alternative_base_url(self, api_name: str) -> bool:
        """
        Try an alternative base URL
        
        Args:
            api_name: Name of the API
            
        Returns:
            True if a working alternative was found, False otherwise
        """
        api_config = API_CONFIGS[api_name]
        current_url = self.health_status[api_name]["current_base_url"]
        alt_urls = [url for url in api_config["alternative_base_urls"] if url != current_url]
        
        if not alt_urls:
            logger.warning(f"No alternative base URLs available for {api_name}")
            return False
            
        for alt_url in alt_urls:
            logger.info(f"Trying alternative base URL for {api_name}: {alt_url}")
            success, response_time, _ = await self._make_api_request(
                api_name, api_config["endpoints"]["health_check"], alt_url)
                
            if success:
                logger.info(f"✅ Found working alternative base URL for {api_name}: {alt_url}")
                self.health_status[api_name]["current_base_url"] = alt_url
                self.health_status[api_name]["response_time"] = response_time
                return True
                
        logger.warning(f"No working alternative base URLs found for {api_name}")
        return False
        
    async def heal_api(self, api_name: str) -> bool:
        """
        Attempt to heal an unhealthy API
        
        Args:
            api_name: Name of the API
            
        Returns:
            True if healing was successful, False otherwise
        """
        logger.info(f"🔄 Attempting to heal {api_name} API")
        
        # Check if we've reached max recovery attempts
        if self.recovery_attempts[api_name] >= self.max_recovery_attempts:
            logger.warning(f"⚠️ Max recovery attempts reached for {api_name} API")
            return False
            
        self.recovery_attempts[api_name] += 1
        
        # Healing strategy 1: Try alternative endpoint
        logger.info(f"Healing strategy 1: Try alternative endpoint for {api_name}")
        if await self.try_alternative_endpoint(api_name):
            logger.info(f"✅ Healed {api_name} API using alternative endpoint")
            return True
            
        # Healing strategy 2: Try alternative base URL
        logger.info(f"Healing strategy 2: Try alternative base URL for {api_name}")
        if await self.try_alternative_base_url(api_name):
            logger.info(f"✅ Healed {api_name} API using alternative base URL")
            return True
            
        # Healing strategy 3: Reset connection and retry
        logger.info(f"Healing strategy 3: Reset connection for {api_name}")
        await self.close_session()
        await self.ensure_session()
        success = await self.check_api_health(api_name)
        
        if success:
            logger.info(f"✅ Healed {api_name} API by resetting connection")
            return True
            
        logger.warning(f"❌ Failed to heal {api_name} API")
        return False
        
    async def monitor_api(self, api_name: str):
        """
        Continuously monitor and heal an API
        
        Args:
            api_name: Name of the API to monitor
        """
        while self.is_running:
            try:
                # Only check if enough time has passed since the last check
                current_time = time.time()
                if current_time - self.last_check_time[api_name] < self.check_interval:
                    await asyncio.sleep(1)
                    continue
                    
                self.last_check_time[api_name] = current_time
                
                # Check API health
                is_healthy = await self.check_api_health(api_name)
                
                # If unhealthy, try to heal
                if not is_healthy:
                    await self.heal_api(api_name)
                    
                # Wait before next check
                await asyncio.sleep(self.check_interval)
                
            except Exception as e:
                logger.error(f"Error monitoring {api_name} API: {e}")
                await asyncio.sleep(5)
                
    async def start_monitoring(self):
        """Start monitoring all APIs"""
        logger.info("Starting API health monitoring")
        self.is_running = True
        
        # Ensure we have a session
        await self.ensure_session()
        
        # Initial health check for all APIs
        for api_name in API_CONFIGS:
            await self.check_api_health(api_name)
            
        # Start monitoring tasks for each API
        tasks = []
        for api_name in API_CONFIGS:
            task = asyncio.create_task(self.monitor_api(api_name))
            tasks.append(task)
            
        # Wait for all tasks
        await asyncio.gather(*tasks)
        
    async def stop_monitoring(self):
        """Stop monitoring all APIs"""
        logger.info("Stopping API health monitoring")
        self.is_running = False
        await self.close_session()
        
    def get_health_status(self) -> Dict[str, Any]:
        """
        Get the current health status of all APIs
        
        Returns:
            Dictionary with health status information
        """
        return self.health_status
        
    def save_health_status(self):
        """Save the current health status to a file"""
        try:
            with open("api_health_status.json", "w") as f:
                json.dump(self.health_status, f)
                logger.info("Saved API health status to file")
        except Exception as e:
            logger.error(f"Error saving health status: {e}")

async def main():
    """Main entry point"""
    monitor = APIHealthMonitor()
    
    try:
        await monitor.start_monitoring()
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received, stopping")
    finally:
        await monitor.stop_monitoring()

if __name__ == "__main__":
    asyncio.run(main())