"""
Rate Limited API Module

This module provides rate limiting and caching for external API calls to prevent 
hitting rate limits and improve reliability of data access.
"""

import logging
import asyncio
import time
import aiohttp
import json
from typing import Dict, Any, Optional, Callable, Awaitable, Tuple
from functools import wraps

# Configure logging
logger = logging.getLogger(__name__)

# Cache for API responses
api_cache = {}

# Rate limiting settings for different APIs
RATE_LIMITS = {
    "birdeye": {
        "requests_per_minute": 20,  # Maximum requests per minute
        "concurrency_limit": 2,     # Maximum concurrent requests
        "retry_after": 60           # Seconds to wait after hitting rate limit
    },
    "tweetscout": {
        "requests_per_minute": 10,
        "concurrency_limit": 1,
        "retry_after": 120
    },
    "dexscreener": {
        "requests_per_minute": 30,
        "concurrency_limit": 3,
        "retry_after": 30
    },
    "default": {
        "requests_per_minute": 10,
        "concurrency_limit": 1,
        "retry_after": 60
    }
}

# Track request timestamps for rate limiting
request_timestamps = {
    "birdeye": [],
    "tweetscout": [],
    "dexscreener": [],
    "default": []
}

# Semaphores for concurrency control
concurrency_semaphores = {
    api_name: asyncio.Semaphore(config["concurrency_limit"])
    for api_name, config in RATE_LIMITS.items()
}

# Cache TTL in seconds
DEFAULT_CACHE_TTL = 300  # 5 minutes

async def rate_limited_request(
    api_name: str,
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    params: Optional[Dict[str, Any]] = None,
    json_data: Optional[Dict[str, Any]] = None,
    cache_ttl: int = DEFAULT_CACHE_TTL,
    retry_count: int = 2
) -> Tuple[bool, Any]:
    """
    Make a rate-limited API request with caching
    
    Parameters:
    - api_name: Name of the API (e.g., "birdeye", "tweetscout")
    - url: Request URL
    - method: HTTP method ("GET", "POST", etc.)
    - headers: Request headers
    - params: Query parameters
    - json_data: JSON body for POST requests
    - cache_ttl: Cache time-to-live in seconds
    - retry_count: Number of retries on failure
    
    Returns:
    - Tuple of (success, data)
    """
    # Get rate limiting config for this API
    rate_limit_config = RATE_LIMITS.get(api_name, RATE_LIMITS["default"])
    timestamps = request_timestamps.get(api_name, request_timestamps["default"])
    semaphore = concurrency_semaphores.get(api_name, concurrency_semaphores["default"])
    
    # Generate cache key
    cache_key = f"{method}:{url}:{json.dumps(params or {})}:{json.dumps(json_data or {})}"
    
    # Check cache first
    cached_data = _get_from_cache(cache_key)
    if cached_data is not None:
        return True, cached_data
    
    # Apply rate limiting
    async with semaphore:
        # Check if we need to throttle
        current_time = time.time()
        
        # Clean up old timestamps
        while timestamps and timestamps[0] < current_time - 60:
            timestamps.pop(0)
        
        # Check if we've hit the rate limit
        if len(timestamps) >= rate_limit_config["requests_per_minute"]:
            logger.warning(f"Rate limit reached for {api_name}, waiting {rate_limit_config['retry_after']} seconds")
            await asyncio.sleep(rate_limit_config["retry_after"])
            # Clear timestamps after waiting
            timestamps.clear()
        
        # Add current request timestamp
        timestamps.append(current_time)
        
        # Make the request with retries
        for attempt in range(retry_count + 1):
            try:
                async with aiohttp.ClientSession() as session:
                    request_args = {
                        "headers": headers,
                        "params": params,
                        "timeout": 30  # 30 second timeout
                    }
                    
                    if json_data is not None and method in ["POST", "PUT", "PATCH"]:
                        request_args["json"] = json_data
                    
                    async with session.request(method, url, **request_args) as response:
                        # Handle rate limiting response
                        if response.status == 429:
                            retry_after = int(response.headers.get("Retry-After", rate_limit_config["retry_after"]))
                            logger.warning(f"Rate limit hit for {api_name}, retrying after {retry_after} seconds")
                            await asyncio.sleep(retry_after)
                            continue
                        
                        # Handle other errors
                        if response.status >= 400:
                            error_text = await response.text()
                            logger.error(f"API error ({api_name}): {response.status} - {error_text}")
                            if attempt < retry_count:
                                retry_delay = 2 ** attempt  # Exponential backoff
                                logger.info(f"Retrying in {retry_delay} seconds (attempt {attempt+1}/{retry_count})")
                                await asyncio.sleep(retry_delay)
                                continue
                            return False, {"error": f"HTTP {response.status}", "message": error_text}
                        
                        # Parse successful response
                        if response.headers.get("Content-Type", "").startswith("application/json"):
                            data = await response.json()
                        else:
                            data = await response.text()
                        
                        # Cache the successful response
                        _add_to_cache(cache_key, data, cache_ttl)
                        
                        return True, data
            
            except Exception as e:
                logger.error(f"Request error ({api_name}): {str(e)}")
                if attempt < retry_count:
                    retry_delay = 2 ** attempt  # Exponential backoff
                    logger.info(f"Retrying in {retry_delay} seconds (attempt {attempt+1}/{retry_count})")
                    await asyncio.sleep(retry_delay)
                else:
                    return False, {"error": "Request failed", "message": str(e)}
        
        # If we get here, all retries failed
        return False, {"error": "All retries failed"}

def _get_from_cache(key: str) -> Optional[Any]:
    """Get data from cache if available and not expired"""
    if key in api_cache:
        entry = api_cache[key]
        if entry["expires"] > time.time():
            logger.debug(f"Cache hit for {key}")
            return entry["data"]
        else:
            # Expired entry
            del api_cache[key]
    return None

def _add_to_cache(key: str, data: Any, ttl: int) -> None:
    """Add data to cache with expiration"""
    api_cache[key] = {
        "data": data,
        "expires": time.time() + ttl
    }
    logger.debug(f"Added to cache: {key}")

def clear_cache() -> None:
    """Clear all cached data"""
    api_cache.clear()
    logger.info("API cache cleared")

def clear_api_cache(api_name: str) -> None:
    """Clear cached data for a specific API"""
    keys_to_delete = [key for key in api_cache if key.startswith(f"{api_name}:")]
    for key in keys_to_delete:
        del api_cache[key]
    logger.info(f"Cache cleared for {api_name}")