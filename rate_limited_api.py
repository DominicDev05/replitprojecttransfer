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
from typing import Dict, Any, Tuple, Optional, List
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

async def check_rate_limit(api_name: str, min_interval: float = 1.0) -> None:
    """
    Check rate limit and wait if necessary
    
    Parameters:
    - api_name: API name
    - min_interval: Minimum interval between requests in seconds
    """
    # Get current time
    now = time.time()
    
    # BirdEye API needs special handling with longer delays
    if api_name.lower() == "birdeye":
        # Using a longer delay for BirdEye API to avoid 429 rate limits
        min_interval = max(min_interval, 2.0)  # Force at least 2 seconds between requests
    
    # If API not in rate_limits, add it
    if api_name not in rate_limits:
        rate_limits[api_name] = {
            "last_request_time": 0,
            "min_interval": min_interval,
            "consecutive_429": 0  # Track consecutive 429 errors
        }
        
    # Check rate limit
    api_state = rate_limits[api_name]
    elapsed = now - api_state["last_request_time"]
    
    # If elapsed time is less than min_interval, wait
    if elapsed < api_state["min_interval"]:
        wait_time = api_state["min_interval"] - elapsed
        logger.info(f"Rate limiting {api_name} API: waiting {wait_time:.2f} seconds")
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
    cache_ttl: int = 0,
    max_retries: int = 3,
    retry_codes: List[int] = [429, 500, 502, 503, 504]
) -> Tuple[bool, Any]:
    """
    Make a rate-limited request with caching and retry logic
    
    Parameters:
    - api_name: API name for rate limiting
    - url: Request URL
    - method: HTTP method
    - headers: Request headers
    - params: URL parameters
    - data: Request data
    - cache_ttl: Cache TTL in seconds (0 to disable caching)
    - max_retries: Maximum number of retries on failure
    - retry_codes: HTTP status codes to retry on
    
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
    
    # Get API state
    if api_name not in rate_limits:
        rate_limits[api_name] = {
            "last_request_time": 0,
            "min_interval": 1.0 if api_name.lower() != "birdeye" else 2.0,
            "consecutive_429": 0
        }
    
    api_state = rate_limits[api_name]
    
    # Make request with retries
    for attempt in range(max_retries + 1):  # +1 for initial attempt
        # Check rate limit before making request
        await check_rate_limit(api_name)
        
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
                        try:
                            # Try to parse as JSON again
                            response_data = json.loads(response_data)
                        except:
                            pass
                    
                    # Handle 429 rate limit errors specially
                    if response.status == 429:
                        # Increment consecutive 429 counter
                        api_state["consecutive_429"] += 1
                        
                        # Exponential backoff based on consecutive 429s
                        backoff = min(30, 2 ** api_state["consecutive_429"])
                        
                        if attempt < max_retries:
                            logger.warning(f"Rate limited ({response.status}). Retrying in {backoff} seconds. Attempt {attempt+1}/{max_retries}")
                            await asyncio.sleep(backoff)
                            continue
                    elif response.status in retry_codes:
                        # For other retry-able errors
                        if attempt < max_retries:
                            backoff = min(10, 2 ** attempt)
                            logger.warning(f"Request failed with {response.status}. Retrying in {backoff} seconds. Attempt {attempt+1}/{max_retries}")
                            await asyncio.sleep(backoff)
                            continue
                    elif response.status < 400:
                        # Success - reset consecutive 429 counter
                        api_state["consecutive_429"] = 0
                        
                        # Cache response if GET and cache_ttl > 0
                        if method.upper() == "GET" and cache_ttl > 0:
                            cache_key = get_cache_key(url, params, data)
                            cache_file = get_cache_file(cache_key)
                            save_to_cache(cache_file, response_data)
                        
                        return True, response_data
                    
                    # If we get here, it's a non-retryable error or we've exhausted retries
                    logger.warning(f"Request failed: {url} - Status: {response.status}")
                    return False, {"error": f"HTTP error {response.status}", "response": response_data}
                    
        except Exception as e:
            logger.warning(f"Request exception: {url} - {str(e)}")
            
            if attempt < max_retries:
                backoff = min(5, 2 ** attempt)
                logger.warning(f"Network error, retrying in {backoff} seconds. Attempt {attempt+1}/{max_retries}")
                await asyncio.sleep(backoff)
                continue
                
            # If we've exhausted retries
            return False, {"error": str(e)}
    
    # If we somehow get here (shouldn't happen)
    return False, {"error": "Max retries exceeded"}