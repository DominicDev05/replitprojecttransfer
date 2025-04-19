"""
Rate Limited API

This module provides a rate limited request function that handles API caching and rate limiting.
"""

import os
import logging
import json
import time
import asyncio
import hashlib
from typing import Dict, Any, Tuple, Optional
import aiohttp

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Constants
CACHE_DIR = "api_cache"
DEFAULT_TIMEOUT = 10.0  # seconds

# Rate limiting state
rate_limits = {}  # API name -> {last_request_time, min_interval}

# Create cache directory if it doesn't exist
os.makedirs(CACHE_DIR, exist_ok=True)

def get_cache_key(url: str, params: Dict = None, data: Dict = None) -> str:
    """
    Generate a cache key from URL and parameters
    
    Parameters:
    - url: API URL
    - params: URL parameters
    - data: Request data
    
    Returns:
    - Cache key string
    """
    # Combine URL and parameters
    key_parts = [url]
    
    if params:
        # Sort params to ensure consistent ordering
        key_parts.extend([f"{k}={v}" for k, v in sorted(params.items())])
        
    if data:
        # Convert data to sorted JSON
        key_parts.append(json.dumps(data, sort_keys=True))
        
    # Join and hash
    key_str = "|".join(key_parts)
    return hashlib.md5(key_str.encode()).hexdigest()

def get_cache_file(cache_key: str) -> str:
    """
    Get cache file path for a cache key
    
    Parameters:
    - cache_key: Cache key
    
    Returns:
    - Cache file path
    """
    return os.path.join(CACHE_DIR, f"{cache_key}.json")

def is_cache_valid(cache_file: str, ttl: int) -> bool:
    """
    Check if cache is still valid
    
    Parameters:
    - cache_file: Cache file path
    - ttl: Cache TTL in seconds
    
    Returns:
    - True if cache is valid, False otherwise
    """
    if not os.path.exists(cache_file):
        return False
        
    # Check file age
    file_age = time.time() - os.path.getmtime(cache_file)
    return file_age < ttl

def load_from_cache(cache_file: str) -> Tuple[bool, Any]:
    """
    Load data from cache
    
    Parameters:
    - cache_file: Cache file path
    
    Returns:
    - Tuple of (success, data)
    """
    try:
        with open(cache_file, "r") as f:
            data = json.load(f)
            return True, data
    except Exception as e:
        logger.warning(f"Failed to load from cache: {e}")
        return False, None

def save_to_cache(cache_file: str, data: Any) -> bool:
    """
    Save data to cache
    
    Parameters:
    - cache_file: Cache file path
    - data: Data to save
    
    Returns:
    - True if saved successfully, False otherwise
    """
    try:
        with open(cache_file, "w") as f:
            json.dump(data, f)
        return True
    except Exception as e:
        logger.warning(f"Failed to save to cache: {e}")
        return False

async def check_rate_limit(api_name: str, min_interval: float = 0.5) -> None:
    """
    Check rate limit and wait if necessary
    
    Parameters:
    - api_name: API name
    - min_interval: Minimum interval between requests in seconds
    """
    # Get current time
    now = time.time()
    
    # If API not in rate_limits, add it
    if api_name not in rate_limits:
        rate_limits[api_name] = {
            "last_request_time": 0,
            "min_interval": min_interval
        }
        
    # Check rate limit
    api_state = rate_limits[api_name]
    elapsed = now - api_state["last_request_time"]
    
    # If elapsed time is less than min_interval, wait
    if elapsed < api_state["min_interval"]:
        wait_time = api_state["min_interval"] - elapsed
        logger.debug(f"Rate limiting {api_name} API: waiting {wait_time:.2f} seconds")
        await asyncio.sleep(wait_time)
        
    # Update last request time
    rate_limits[api_name]["last_request_time"] = time.time()

async def rate_limited_request(
    api_name: str,
    url: str,
    method: str = "GET",
    headers: Dict = None,
    params: Dict = None,
    data: Dict = None,
    cache_ttl: int = 0
) -> Tuple[bool, Any]:
    """
    Make a rate-limited request with caching
    
    Parameters:
    - api_name: API name for rate limiting
    - url: Request URL
    - method: HTTP method
    - headers: Request headers
    - params: URL parameters
    - data: Request data
    - cache_ttl: Cache TTL in seconds (0 to disable caching)
    
    Returns:
    - Tuple of (success, data)
    """
    # Check cache if GET request and cache_ttl > 0
    if method.upper() == "GET" and cache_ttl > 0:
        cache_key = get_cache_key(url, params, data)
        cache_file = get_cache_file(cache_key)
        
        if is_cache_valid(cache_file, cache_ttl):
            success, cached_data = load_from_cache(cache_file)
            if success:
                logger.debug(f"Using cached response for {url}")
                return True, cached_data
    
    # Check rate limit before making request
    await check_rate_limit(api_name)
    
    # Make request
    try:
        async with aiohttp.ClientSession() as session:
            async with session.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                json=data,
                timeout=DEFAULT_TIMEOUT
            ) as response:
                # Read response
                try:
                    response_data = await response.json()
                except:
                    # If not JSON, get text
                    response_data = await response.text()
                    
                # Check if request was successful
                if response.status < 400:
                    # Cache response if GET and cache_ttl > 0
                    if method.upper() == "GET" and cache_ttl > 0:
                        cache_key = get_cache_key(url, params, data)
                        cache_file = get_cache_file(cache_key)
                        save_to_cache(cache_file, response_data)
                        
                    return True, response_data
                else:
                    logger.warning(f"Request failed: {url} - Status: {response.status}")
                    return False, {"error": f"HTTP error {response.status}"}
    except Exception as e:
        logger.warning(f"Request exception: {url} - {str(e)}")
        return False, {"error": str(e)}