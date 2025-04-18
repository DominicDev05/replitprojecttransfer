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
import sys
import os
from typing import Dict, Any, Optional, Callable, Awaitable, Tuple, List
from functools import wraps
from datetime import datetime, timedelta

# Configure logging
logger = logging.getLogger(__name__)

# Cache for API responses
api_cache = {}

# Stats for monitoring
api_stats = {
    "cache_hits": 0,
    "cache_misses": 0,
    "requests": {},      # By API name
    "throttled": 0,      # Total throttled requests
    "errors": 0,         # Total errors
    "response_times": [] # List of response times (ms)
}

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

# Historical request data for visualization
historical_requests = {
    "birdeye": [],    # List of (timestamp, count) tuples
    "tweetscout": [],
    "dexscreener": [],
    "jupiter": []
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
    start_time = time.time()
    
    # Get rate limiting config for this API
    rate_limit_config = RATE_LIMITS.get(api_name, RATE_LIMITS["default"])
    timestamps = request_timestamps.get(api_name, request_timestamps["default"])
    semaphore = concurrency_semaphores.get(api_name, concurrency_semaphores["default"])
    
    # Generate cache key
    cache_key = f"{method}:{url}:{json.dumps(params or {})}:{json.dumps(json_data or {})}"
    
    # Check cache first
    cached_data = _get_from_cache(cache_key)
    if cached_data is not None:
        # Update stats
        api_stats["cache_hits"] += 1
        response_time_ms = int((time.time() - start_time) * 1000)
        update_request_stats(api_name, url, True, response_time_ms)
        return True, cached_data
    
    # Cache miss
    api_stats["cache_misses"] += 1
    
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
            api_stats["throttled"] += 1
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
                            api_stats["throttled"] += 1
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
                                
                            # Update stats for failed request
                            response_time_ms = int((time.time() - start_time) * 1000)
                            update_request_stats(api_name, url, False, response_time_ms)
                            
                            return False, {"error": f"HTTP {response.status}", "message": error_text}
                        
                        # Parse successful response
                        if response.headers.get("Content-Type", "").startswith("application/json"):
                            data = await response.json()
                        else:
                            data = await response.text()
                        
                        # Cache the successful response
                        _add_to_cache(cache_key, data, cache_ttl)
                        
                        # Update stats for successful request
                        response_time_ms = int((time.time() - start_time) * 1000)
                        update_request_stats(api_name, url, True, response_time_ms)
                        
                        return True, data
            
            except Exception as e:
                logger.error(f"Request error ({api_name}): {str(e)}")
                if attempt < retry_count:
                    retry_delay = 2 ** attempt  # Exponential backoff
                    logger.info(f"Retrying in {retry_delay} seconds (attempt {attempt+1}/{retry_count})")
                    await asyncio.sleep(retry_delay)
                else:
                    # Update stats for failed request
                    response_time_ms = int((time.time() - start_time) * 1000)
                    update_request_stats(api_name, url, False, response_time_ms)
                    
                    return False, {"error": "Request failed", "message": str(e)}
        
        # If we get here, all retries failed
        # Update stats for failed request
        response_time_ms = int((time.time() - start_time) * 1000)
        update_request_stats(api_name, url, False, response_time_ms)
        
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
    
def get_cache_stats() -> Dict[str, Any]:
    """Get statistics about the cache"""
    # Calculate cache size in bytes
    cache_size_bytes = 0
    for key, entry in api_cache.items():
        # Estimate size of key and data
        try:
            cache_size_bytes += sys.getsizeof(key)
            cache_size_bytes += sys.getsizeof(json.dumps(entry["data"]))
        except:
            # If we can't calculate size, make a rough estimate
            cache_size_bytes += 1000
    
    # Get cache hit rate
    total_requests = api_stats["cache_hits"] + api_stats["cache_misses"]
    hit_rate = (api_stats["cache_hits"] / total_requests * 100) if total_requests > 0 else 0
    
    # Count entries by API
    api_counts = {}
    for key in api_cache:
        api_name = key.split(":")[0] if ":" in key else "unknown"
        api_counts[api_name] = api_counts.get(api_name, 0) + 1
    
    # Calculate expiration stats
    now = time.time()
    expiration_stats = {
        "expired": 0,
        "expires_soon": 0,  # Within 1 minute
        "expires_later": 0  # More than 1 minute
    }
    
    for entry in api_cache.values():
        expires = entry.get("expires", 0)
        if expires < now:
            expiration_stats["expired"] += 1
        elif expires < now + 60:
            expiration_stats["expires_soon"] += 1
        else:
            expiration_stats["expires_later"] += 1
    
    return {
        "total_entries": len(api_cache),
        "size_bytes": cache_size_bytes,
        "size_formatted": format_size(cache_size_bytes),
        "hits": api_stats["cache_hits"],
        "misses": api_stats["cache_misses"],
        "hit_rate": hit_rate,
        "by_api": api_counts,
        "expiration": expiration_stats
    }

def get_rate_limit_stats() -> Dict[str, Any]:
    """Get statistics about rate limiting"""
    # Calculate current request rates
    now = time.time()
    current_rates = {}
    
    for api_name, timestamps in request_timestamps.items():
        # Clean up old timestamps
        active_timestamps = [ts for ts in timestamps if ts > now - 60]
        current_rates[api_name] = len(active_timestamps)
    
    # Calculate average response time
    avg_response_time = 0
    if api_stats["response_times"]:
        avg_response_time = sum(api_stats["response_times"]) / len(api_stats["response_times"])
    
    # Calculate request counts by API
    request_counts = {}
    for api_name, counts in api_stats["requests"].items():
        request_counts[api_name] = sum(counts.values()) if isinstance(counts, dict) else counts
    
    # Get rate limit info
    rate_limits = {}
    for api_name, config in RATE_LIMITS.items():
        rate_limits[api_name] = config["requests_per_minute"]
    
    return {
        "current_rates": current_rates,
        "throttled_requests": api_stats["throttled"],
        "error_count": api_stats["errors"],
        "avg_response_time": avg_response_time,
        "request_counts": request_counts,
        "rate_limits": rate_limits,
        "historical": historical_requests
    }

def format_size(size_bytes):
    """Format a size in bytes to a human-readable string"""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    else:
        return f"{size_bytes / (1024 * 1024 * 1024):.1f} GB"

def update_request_stats(api_name: str, url: str, success: bool, response_time_ms: int):
    """Update request statistics"""
    # Initialize if needed
    if api_name not in api_stats["requests"]:
        api_stats["requests"][api_name] = {
            "success": 0,
            "error": 0,
            "total": 0
        }
    
    # Update counts
    api_stats["requests"][api_name]["total"] += 1
    
    if success:
        api_stats["requests"][api_name]["success"] += 1
    else:
        api_stats["requests"][api_name]["error"] += 1
        api_stats["errors"] += 1
    
    # Add response time to the list (keep only last 100)
    api_stats["response_times"].append(response_time_ms)
    if len(api_stats["response_times"]) > 100:
        api_stats["response_times"].pop(0)
    
    # Update historical data for visualization
    if api_name in historical_requests:
        current_hour = datetime.now().replace(minute=0, second=0, microsecond=0)
        
        # If we already have an entry for this hour, update it
        if historical_requests[api_name] and historical_requests[api_name][-1][0] == current_hour.timestamp():
            historical_requests[api_name][-1] = (current_hour.timestamp(), historical_requests[api_name][-1][1] + 1)
        else:
            # Add a new entry
            historical_requests[api_name].append((current_hour.timestamp(), 1))
            
            # Keep only last 24 hours
            if len(historical_requests[api_name]) > 24:
                historical_requests[api_name].pop(0)