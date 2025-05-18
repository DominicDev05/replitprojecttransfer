#!/usr/bin/env python3
"""
TweetScout API Health Monitor and Self-Healing Module

This module monitors the health of the TweetScout API and implements
self-healing strategies to maintain optimal performance.
"""

import os
import json
import time
import logging
import asyncio
import aiohttp
from datetime import datetime, timedelta
from typing import Dict, Any, List

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("api_health_tweetscout")

# Constants
HEALTH_FILE = "data/tweetscout_health.json"
CHECK_INTERVAL = 300  # Check every 5 minutes
MAX_CONSECUTIVE_FAILURES = 3
HEALTH_DATA_RETENTION_DAYS = 3

class TweetScoutHealthMonitor:
    """
    Monitor and self-heal TweetScout API issues
    """
    
    def __init__(self):
        """Initialize the TweetScout health monitor"""
        self.session = None
        self.api_key = os.environ.get("TWEETSCOUT_API_KEY", "")
        self.base_url = "https://api.tweetscout.io/api/v1"
        self.health_data = self._load_health_data()
        self.running = False
        
        # Test endpoints
        self.test_endpoints = [
            {"name": "trending", "url": "/trending/topics", "method": "GET"},
            {"name": "search", "url": "/search/tweets", "method": "GET", "params": {"query": "solana", "max_results": 10}}
        ]
        
        logger.info("TweetScout health monitor initialized")
    
    def _load_health_data(self) -> Dict[str, Any]:
        """Load health data from file"""
        try:
            if os.path.exists(HEALTH_FILE):
                with open(HEALTH_FILE, "r") as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Error loading TweetScout health data: {e}")
        
        # Default health data
        return {
            "last_checked": 0,
            "status": "unknown",
            "endpoints": {},
            "consecutive_failures": 0,
            "total_checks": 0,
            "total_failures": 0,
            "history": []
        }
    
    def _save_health_data(self) -> None:
        """Save health data to file"""
        try:
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(HEALTH_FILE), exist_ok=True)
            
            # Trim history to avoid file size growth
            now = time.time()
            max_age = 60 * 60 * 24 * HEALTH_DATA_RETENTION_DAYS  # 3 days
            self.health_data["history"] = [
                entry for entry in self.health_data.get("history", [])
                if now - entry.get("timestamp", 0) < max_age
            ]
            
            with open(HEALTH_FILE, "w") as f:
                json.dump(self.health_data, f, indent=2)
                
            logger.debug("Saved TweetScout health data")
        except Exception as e:
            logger.error(f"Error saving TweetScout health data: {e}")
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=10)
            )
            logger.debug("Created new aiohttp session for TweetScout health checks")
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            logger.debug("Closed TweetScout health check session")
    
    async def check_health(self) -> Dict[str, Any]:
        """
        Check the health of TweetScout API
        
        Returns:
            Health status data
        """
        # Skip if API key not set
        if not self.api_key:
            logger.warning("TweetScout API key not set, skipping health check")
            self.health_data["status"] = "unavailable"
            self.health_data["reason"] = "API key not set"
            self._save_health_data()
            return self.health_data
        
        await self.ensure_session()
        
        # Check each test endpoint
        endpoint_results = {}
        all_healthy = True
        
        for endpoint in self.test_endpoints:
            result = await self._check_endpoint(endpoint)
            endpoint_results[endpoint["name"]] = result
            if not result.get("healthy", False):
                all_healthy = False
        
        # Update health data
        now = time.time()
        self.health_data["last_checked"] = now
        self.health_data["endpoints"] = endpoint_results
        self.health_data["total_checks"] += 1
        
        # Track history
        self.health_data["history"].append({
            "timestamp": now,
            "status": "healthy" if all_healthy else "unhealthy",
            "details": endpoint_results
        })
        
        # Update status
        if all_healthy:
            self.health_data["status"] = "healthy"
            self.health_data["consecutive_failures"] = 0
        else:
            self.health_data["status"] = "unhealthy"
            self.health_data["consecutive_failures"] += 1
            self.health_data["total_failures"] += 1
            
            # Implement self-healing if needed
            if self.health_data["consecutive_failures"] >= MAX_CONSECUTIVE_FAILURES:
                await self._apply_self_healing()
        
        # Save updated health data
        self._save_health_data()
        
        return self.health_data
    
    async def _check_endpoint(self, endpoint: Dict[str, Any]) -> Dict[str, Any]:
        """
        Check the health of a specific endpoint
        
        Args:
            endpoint: Endpoint configuration
            
        Returns:
            Endpoint health data
        """
        url = f"{self.base_url}{endpoint['url']}"
        method = endpoint.get("method", "GET")
        params = endpoint.get("params", {})
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        start_time = time.time()
        result = {
            "url": url,
            "method": method,
            "timestamp": start_time,
            "healthy": False,
            "response_time": 0
        }
        
        try:
            if method == "GET":
                async with self.session.get(url, headers=headers, params=params) as response:
                    result["status_code"] = response.status
                    result["response_time"] = time.time() - start_time
                    
                    if response.status == 200:
                        # Try to parse JSON to make sure it's valid
                        try:
                            data = await response.json()
                            result["healthy"] = True
                        except Exception as e:
                            logger.error(f"Error parsing TweetScout API response: {e}")
                            result["error"] = f"JSON parse error: {str(e)}"
                    else:
                        result["error"] = f"HTTP error: {response.status}"
                        
                        # Try to get error message from response
                        try:
                            error_data = await response.text()
                            result["error_details"] = error_data[:200]  # Limit to first 200 chars
                        except:
                            pass
            else:
                result["error"] = f"Unsupported method: {method}"
        
        except asyncio.TimeoutError:
            result["error"] = "Timeout"
            logger.warning(f"Timeout checking TweetScout endpoint {url}")
        
        except Exception as e:
            result["error"] = str(e)
            logger.error(f"Error checking TweetScout endpoint {url}: {e}")
        
        return result
    
    async def _apply_self_healing(self) -> None:
        """Apply self-healing strategies based on health data"""
        logger.warning(f"Applying self-healing for TweetScout API after {self.health_data['consecutive_failures']} consecutive failures")
        
        # Reload API key from environment (in case it changed)
        self.api_key = os.environ.get("TWEETSCOUT_API_KEY", "")
        
        # Close and recreate session
        await self.close()
        await self.ensure_session()
        
        # Log the self-healing attempt
        self.health_data["healing_attempts"] = self.health_data.get("healing_attempts", 0) + 1
        self.health_data["last_healing"] = time.time()
        
        logger.info("TweetScout API self-healing applied")
    
    async def start_monitoring(self) -> None:
        """Start continuous health monitoring"""
        if self.running:
            logger.warning("TweetScout health monitoring already running")
            return
        
        self.running = True
        logger.info("Starting TweetScout health monitoring")
        
        try:
            while self.running:
                try:
                    await self.check_health()
                except Exception as e:
                    logger.error(f"Error in TweetScout health check: {e}")
                
                # Wait for next check
                await asyncio.sleep(CHECK_INTERVAL)
        
        except asyncio.CancelledError:
            logger.info("TweetScout health monitoring cancelled")
            self.running = False
        
        finally:
            await self.close()
            self.running = False
    
    def stop_monitoring(self) -> None:
        """Stop health monitoring"""
        logger.info("Stopping TweetScout health monitoring")
        self.running = False

async def test_monitor():
    """Test the TweetScout health monitor"""
    monitor = TweetScoutHealthMonitor()
    result = await monitor.check_health()
    print(json.dumps(result, indent=2))
    await monitor.close()

if __name__ == "__main__":
    asyncio.run(test_monitor())