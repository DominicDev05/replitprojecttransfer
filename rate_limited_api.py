#!/usr/bin/env python3
"""
Rate Limited API Client

This module provides functions for rate-limited API requests with caching.
"""

import os
import sys
import time
import json
import logging
import random
import asyncio
import aiohttp
from typing import Dict, Optional, Tuple, Any, List, Callable

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Constants
DEFAULT_TIMEOUT = 30  # seconds
DEFAULT_CACHE_TTL = 300  # 5 minutes
RATE_LIMIT_TIMERS = {
    "birdeye": 1.5,     # 1.5 seconds between requests for BirdEye API
    "solscan": 1.0,     # 1.0 seconds between requests for Solscan API
    "dexscreener": 1.0, # 1.0 seconds between requests for DexScreener API
    "jupiter": 1.0,     # 1.0 seconds between requests for Jupiter API
    "tweetscout": 1.0,  # 1.0 seconds between requests for TweetScout API
    "default": 0.5      # 0.5 seconds for other APIs
}

# In-memory cache for API responses
API_CACHE = {}
LAST_REQUEST_TIME = {}

async def rate_limited_request(
    api_name: str, 
    url: str, 
    headers: Optional[Dict] = None, 
    params: Optional[Dict] = None, 
    data: Optional[Dict] = None,
    method: str = "GET",
    cache_ttl: int = DEFAULT_CACHE_TTL,
    max_retries: int = 1
) -> Tuple[bool, Any]:
    """
    Make a rate-limited request to an API with caching
    
    Parameters:
    - api_name: Name of the API for rate limiting (birdeye, solscan, etc.)
    - url: URL to request
    - headers: Optional request headers
    - params: Optional query parameters
    - data: Optional request body (for POST)
    - method: HTTP method (GET, POST, etc.)
    - cache_ttl: Cache time-to-live in seconds
    - max_retries: Maximum number of retry attempts
    
    Returns:
    - Tuple of (success, response)
    """
    headers = headers or {}
    params = params or {}
    data = data or {}
    
    # Create cache key from URL, params, and data
    cache_key = f"{url}_{json.dumps(params, sort_keys=True)}_{json.dumps(data, sort_keys=True)}"
    
    # Check if response is in cache
    cache_entry = API_CACHE.get(cache_key)
    if cache_entry and time.time() - cache_entry["timestamp"] < cache_ttl:
        return True, cache_entry["data"]
    
    # Apply rate limiting
    rate_limit = RATE_LIMIT_TIMERS.get(api_name, RATE_LIMIT_TIMERS["default"])
    last_time = LAST_REQUEST_TIME.get(api_name, 0)
    current_time = time.time()
    time_since_last = current_time - last_time
    
    if time_since_last < rate_limit:
        sleep_time = rate_limit + random.uniform(0, 0.2)  # Add jitter
        logger.info(f"Rate limiting {api_name} API: waiting {sleep_time:.2f} seconds")
        await asyncio.sleep(sleep_time)
    
    LAST_REQUEST_TIME[api_name] = time.time()
    
    # Make the request
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=DEFAULT_TIMEOUT)) as session:
            async with session.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                json=data if method != "GET" else None
            ) as response:
                # Check if rate limited
                if response.status == 429:
                    # Exponential backoff (2x the normal rate limit)
                    backoff = rate_limit * 2 + random.uniform(0, 1)
                    logger.warning(f"Rate limited by {api_name} API. Backing off for {backoff:.2f} seconds.")
                    await asyncio.sleep(backoff)
                    return await rate_limited_request(api_name, url, headers, params, data, method, cache_ttl, max_retries)
                
                # Handle other errors
                if response.status != 200:
                    logger.warning(f"Request failed: {url} - Status: {response.status}")
                    return False, {"error": f"HTTP {response.status}", "url": url}
                
                # Parse response
                try:
                    result = await response.json()
                    
                    # Cache successful response
                    API_CACHE[cache_key] = {
                        "timestamp": time.time(),
                        "data": result
                    }
                    
                    return True, result
                except Exception as parse_error:
                    logger.error(f"Failed to parse response: {parse_error}")
                    return False, {"error": "Failed to parse response", "details": str(parse_error)}
    
    except aiohttp.ClientError as client_error:
        logger.error(f"Request error: {client_error}")
        return False, {"error": "Request failed", "details": str(client_error)}
    
    except asyncio.TimeoutError:
        logger.error(f"Request timeout: {url}")
        return False, {"error": "Request timeout", "url": url}
    
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        return False, {"error": "Unexpected error", "details": str(e)}

def clear_cache(api_name: Optional[str] = None):
    """
    Clear the API cache
    
    Parameters:
    - api_name: Optional API name to clear cache for. If None, clear all.
    """
    global API_CACHE
    
    if api_name:
        # Clear cache for specific API
        API_CACHE = {k: v for k, v in API_CACHE.items() if api_name not in k}
        logger.info(f"Cache cleared for {api_name} API")
    else:
        # Clear all cache
        API_CACHE = {}
        logger.info("All API cache cleared")