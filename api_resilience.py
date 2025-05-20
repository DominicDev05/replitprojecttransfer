#!/usr/bin/env python3
"""
API Resilience Module

This module provides a resilient API client that can handle temporary outages
while maintaining data integrity. It uses caching for temporary outages but
still requires valid API credentials for authentic data.
"""

import os
import json
import time
import logging
import aiohttp
import asyncio
from typing import Dict, Any, Optional
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("api_resilience")

class ResilientApiClient:
    """
    A resilient API client that can handle temporary outages while maintaining
    data integrity. It uses caching for temporary outages but still requires
    valid API credentials for authentic data.
    """
    
    def __init__(self, 
                 api_name: str,
                 base_url: str, 
                 api_key: str = None, 
                 cache_dir: str = "data",
                 cache_duration: int = 3600):
        """
        Initialize the resilient API client.
        
        Args:
            api_name: Name of the API for logging purposes
            base_url: Base URL of the API
            api_key: API key for authentication
            cache_dir: Directory to store cache files
            cache_duration: Cache duration in seconds (default: 1 hour)
        """
        self.api_name = api_name
        self.base_url = base_url
        self.api_key = api_key
        self.cache_dir = cache_dir
        self.cache_duration = cache_duration
        self.session = None
        self.health_check_interval = 300  # 5 minutes
        self.last_health_check = 0
        self.is_healthy = False
        
        # Create cache directory if it doesn't exist
        os.makedirs(cache_dir, exist_ok=True)
        
    async def ensure_session(self):
        """Ensure an active session exists"""
        if self.session is None:
            self.session = aiohttp.ClientSession()
            
    async def close(self):
        """Close the session"""
        if self.session:
            await self.session.close()
            self.session = None
            
    async def health_check(self) -> bool:
        """
        Check if the API is healthy.
        
        Returns:
            True if the API is healthy, False otherwise
        """
        current_time = time.time()
        
        # Only check health if the interval has passed
        if current_time - self.last_health_check < self.health_check_interval:
            return self.is_healthy
            
        self.last_health_check = current_time
        
        try:
            await self.ensure_session()
            
            # Try to access a simple endpoint like status or ping
            test_url = f"{self.base_url}/status"
            headers = {}
            
            if self.api_key:
                # Try multiple auth methods as a fallback
                headers.update({
                    "x-api-key": self.api_key,
                    "Authorization": f"Bearer {self.api_key}",
                    "Api-Key": self.api_key
                })
                
            async with self.session.get(test_url, headers=headers, timeout=10) as response:
                self.is_healthy = response.status < 500  # Any 2xx, 3xx, or 4xx response means the API is up
                
                if response.status == 200:
                    logger.info(f"{self.api_name} API is healthy")
                elif response.status == 401 or response.status == 403:
                    logger.warning(f"{self.api_name} API key issue: {response.status}")
                elif response.status >= 500:
                    logger.error(f"{self.api_name} API is down: {response.status}")
                else:
                    logger.warning(f"{self.api_name} API health check: {response.status}")
                    
                return self.is_healthy
                
        except Exception as e:
            logger.error(f"Error checking {self.api_name} API health: {e}")
            self.is_healthy = False
            return False
            
    def get_cache_path(self, endpoint: str, params: Dict[str, Any] = None) -> str:
        """
        Get the cache file path for the given endpoint and parameters.
        
        Args:
            endpoint: API endpoint
            params: Query parameters
            
        Returns:
            Cache file path
        """
        # Create a cache key from the endpoint and parameters
        params_str = json.dumps(params or {}, sort_keys=True)
        cache_key = f"{endpoint}_{params_str}"
        
        # Hash the cache key to create a filename
        import hashlib
        filename = hashlib.md5(cache_key.encode()).hexdigest()
        
        return os.path.join(self.cache_dir, f"{self.api_name}_{filename}.json")
        
    def read_cache(self, endpoint: str, params: Dict[str, Any] = None) -> Optional[Dict[str, Any]]:
        """
        Read cached data for the given endpoint and parameters.
        
        Args:
            endpoint: API endpoint
            params: Query parameters
            
        Returns:
            Cached data or None if no cache exists or it has expired
        """
        cache_path = self.get_cache_path(endpoint, params)
        
        try:
            if os.path.exists(cache_path):
                with open(cache_path, "r") as f:
                    cache_data = json.load(f)
                    
                    # Check if cache has expired
                    if time.time() - cache_data.get("timestamp", 0) < self.cache_duration:
                        logger.info(f"Using cached data for {self.api_name} API: {endpoint}")
                        return cache_data.get("data")
                    else:
                        logger.info(f"Cache expired for {self.api_name} API: {endpoint}")
        except Exception as e:
            logger.error(f"Error reading cache for {self.api_name} API: {e}")
            
        return None
        
    def write_cache(self, endpoint: str, params: Dict[str, Any], data: Any) -> None:
        """
        Write data to cache for the given endpoint and parameters.
        
        Args:
            endpoint: API endpoint
            params: Query parameters
            data: Data to cache
        """
        cache_path = self.get_cache_path(endpoint, params)
        
        try:
            cache_data = {
                "data": data,
                "timestamp": time.time(),
                "cached_at": datetime.now().isoformat()
            }
            
            with open(cache_path, "w") as f:
                json.dump(cache_data, f)
                
            logger.info(f"Cached data for {self.api_name} API: {endpoint}")
        except Exception as e:
            logger.error(f"Error writing cache for {self.api_name} API: {e}")
            
    async def request(self, 
                     endpoint: str, 
                     params: Dict[str, Any] = None, 
                     method: str = "GET",
                     body: Dict[str, Any] = None,
                     headers: Dict[str, str] = None,
                     use_cache: bool = True) -> Optional[Any]:
        """
        Make a request to the API with resilience and caching.
        
        Args:
            endpoint: API endpoint
            params: Query parameters
            method: HTTP method
            body: Request body for POST/PUT requests
            headers: Additional headers
            use_cache: Whether to use cache
            
        Returns:
            Response data or None on failure
        """
        # Check if we should use cache
        if use_cache:
            cache_data = self.read_cache(endpoint, params)
            if cache_data is not None:
                return cache_data
                
        # Check API health if we haven't recently
        if time.time() - self.last_health_check >= self.health_check_interval:
            await self.health_check()
            
        await self.ensure_session()
        
        url = f"{self.base_url}/{endpoint}"
        request_headers = {"Accept": "application/json"}
        
        # Add API key if available
        if self.api_key:
            request_headers.update({
                "x-api-key": self.api_key,
                "Authorization": f"Bearer {self.api_key}"
            })
            
        # Add custom headers
        if headers:
            request_headers.update(headers)
            
        try:
            timeout = aiohttp.ClientTimeout(total=30)
            
            if method == "GET":
                async with self.session.get(url, params=params, headers=request_headers, timeout=timeout) as response:
                    if response.status == 200:
                        data = await response.json()
                        
                        # Cache successful responses
                        if use_cache:
                            self.write_cache(endpoint, params, data)
                            
                        return data
                    elif response.status >= 500:
                        # Server error, try to use cache even if expired
                        logger.error(f"{self.api_name} API server error: {response.status} for {endpoint}")
                        cache_data = self.read_cache(endpoint, params)
                        if cache_data is not None:
                            logger.warning(f"Using expired cache for {self.api_name} API due to server error")
                            return cache_data
                    else:
                        logger.warning(f"{self.api_name} API returned status {response.status} for {endpoint}")
                        
            elif method == "POST":
                async with self.session.post(url, params=params, json=body, headers=request_headers, timeout=timeout) as response:
                    if response.status == 200:
                        data = await response.json()
                        
                        # Cache successful responses
                        if use_cache:
                            self.write_cache(endpoint, params, data)
                            
                        return data
                    elif response.status >= 500:
                        # Server error, try to use cache even if expired
                        logger.error(f"{self.api_name} API server error: {response.status} for {endpoint}")
                        cache_data = self.read_cache(endpoint, params)
                        if cache_data is not None:
                            logger.warning(f"Using expired cache for {self.api_name} API due to server error")
                            return cache_data
                    else:
                        logger.warning(f"{self.api_name} API returned status {response.status} for {endpoint}")
                        
        except Exception as e:
            logger.error(f"Error making request to {self.api_name} API: {e}")
            
            # Try to use cache on exception
            if use_cache:
                cache_data = self.read_cache(endpoint, params)
                if cache_data is not None:
                    logger.warning(f"Using cache for {self.api_name} API due to request error")
                    return cache_data
                    
        return None