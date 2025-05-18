#!/usr/bin/env python3
"""
TweetScout API Client

This module provides a reliable TweetScout API client that automatically
adapts to API changes and failures. TweetScout provides social media metrics
for token verification.

Key features:
1. Multiple endpoint support
2. Built-in circuit breaker
3. Response caching
4. Rate limiting with exponential backoff
5. Self-healing recovery
"""

import os
import json
import time
import logging
import aiohttp
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from urllib.parse import urljoin

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("tweetscout_api")

# Constants
TWEETSCOUT_API_URL = "https://api.tweetscout.io/api/v1"
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY", "")
CACHE_FILE = "data/tweetscout_cache.json"
HEALTH_FILE = "data/tweetscout_health.json"
CACHE_EXPIRY = 3600  # 1 hour

class TweetScoutClient:
    """
    Reliable TweetScout API client with error handling and fallbacks
    """
    
    def __init__(self):
        """Initialize the TweetScout client"""
        self.session = None
        self.api_key = TWEETSCOUT_API_KEY
        self.base_url = TWEETSCOUT_API_URL
        self.cache = {}
        self.health_data = {
            "last_checked": 0,
            "endpoints": {}
        }
        self.circuit_open = False
        self.circuit_open_time = 0
        self.circuit_reset_timeout = 300  # 5 minutes
        self.failure_count = 0
        self.failure_threshold = 3
        self.rate_limiter = asyncio.Semaphore(5)  # Max 5 concurrent requests
        self.last_request_time = 0
        self.min_request_interval = 0.5  # 2 requests per second max
        
        # Endpoints for different search types
        self.endpoints = {
            "search_tweets": "/search/tweets",
            "trending_topics": "/trending/topics",
            "account_info": "/info-id/{user_id}"
        }
        
        # Load cache and health data
        self._load_cache()
        self._load_health_data()
        
        logger.info("TweetScout API client initialized")
    
    def _load_cache(self) -> None:
        """Load cache from file"""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, "r") as f:
                    self.cache = json.load(f)
                logger.info(f"Loaded {len(self.cache)} entries from TweetScout cache")
        except Exception as e:
            logger.error(f"Error loading TweetScout cache: {e}")
            self.cache = {}
    
    def _save_cache(self) -> None:
        """Save cache to file"""
        try:
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
            
            # Clean expired entries before saving
            self._clean_cache()
            
            with open(CACHE_FILE, "w") as f:
                json.dump(self.cache, f)
                
            logger.debug(f"Saved {len(self.cache)} entries to TweetScout cache")
        except Exception as e:
            logger.error(f"Error saving TweetScout cache: {e}")
    
    def _clean_cache(self) -> None:
        """Remove expired entries from cache"""
        now = time.time()
        expired_keys = [k for k, v in self.cache.items() if v.get("timestamp", 0) + CACHE_EXPIRY < now]
        for key in expired_keys:
            del self.cache[key]
        
        if expired_keys:
            logger.debug(f"Removed {len(expired_keys)} expired entries from TweetScout cache")
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """
        Get a value from cache if it exists and is not expired
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        if key in self.cache:
            entry = self.cache[key]
            if entry.get("timestamp", 0) + CACHE_EXPIRY > time.time():
                logger.debug(f"Cache hit for {key}")
                return entry.get("data")
        
        return None
    
    def _add_to_cache(self, key: str, value: Any) -> None:
        """
        Add a value to cache
        
        Args:
            key: Cache key
            value: Value to cache
        """
        self.cache[key] = {
            "data": value,
            "timestamp": time.time()
        }
        
        # Save cache periodically (1% chance)
        if time.time() % 100 < 1:
            self._save_cache()
    
    def _load_health_data(self) -> None:
        """Load API health data from file"""
        try:
            if os.path.exists(HEALTH_FILE):
                with open(HEALTH_FILE, "r") as f:
                    self.health_data = json.load(f)
                logger.info(f"Loaded TweetScout API health data")
        except Exception as e:
            logger.error(f"Error loading TweetScout health data: {e}")
            self.health_data = {
                "last_checked": 0,
                "endpoints": {}
            }
    
    def _save_health_data(self) -> None:
        """Save API health data to file"""
        try:
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(HEALTH_FILE), exist_ok=True)
            
            with open(HEALTH_FILE, "w") as f:
                json.dump(self.health_data, f)
                
            logger.debug(f"Saved TweetScout API health data")
        except Exception as e:
            logger.error(f"Error saving TweetScout health data: {e}")
    
    def _open_circuit_breaker(self) -> None:
        """Open the circuit breaker"""
        self.circuit_open = True
        self.circuit_open_time = time.time()
        logger.warning("TweetScout API circuit breaker opened")
    
    def _check_circuit_breaker(self) -> bool:
        """
        Check if circuit breaker is open
        
        Returns:
            True if circuit is closed (requests allowed), False if open
        """
        if not self.circuit_open:
            return True
        
        # Check if circuit reset timeout has expired
        if time.time() - self.circuit_open_time > self.circuit_reset_timeout:
            logger.info("TweetScout API circuit breaker reset")
            self.circuit_open = False
            self.failure_count = 0
            return True
        
        return False
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30)
            )
            logger.info("Created new aiohttp session for TweetScout API")
            
            # Reload API key from environment
            self.api_key = os.environ.get("TWEETSCOUT_API_KEY", "")
            if self.api_key:
                api_key_preview = self.api_key[:6] + "..." if len(self.api_key) > 6 else ""
                logger.info(f"Using TweetScout API key: {api_key_preview}")
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("Closed TweetScout API session")
    
    async def check_api_health(self) -> Dict[str, Any]:
        """
        Check the health of all TweetScout API endpoints
        
        Returns:
            Dictionary with health status for each endpoint
        """
        # Skip if checked recently (within 5 minutes)
        if time.time() - self.health_data.get("last_checked", 0) < 300:
            return self.health_data
        
        await self.ensure_session()
        
        health_results = {"endpoints": {}}
        
        # Check trending endpoint as a simple test
        endpoint = self.endpoints["trending_topics"]
        url = urljoin(self.base_url, endpoint)
        
        try:
            # Make request with small timeout
            timeout = aiohttp.ClientTimeout(total=5)
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            async with self.session.get(url, headers=headers, timeout=timeout) as response:
                status = response.status
                healthy = status == 200
                
                # Update health data
                health_results["endpoints"][endpoint] = {
                    "healthy": healthy,
                    "status_code": status,
                    "timestamp": time.time()
                }
                
                if healthy:
                    logger.info(f"TweetScout API endpoint {endpoint} is healthy")
                else:
                    logger.warning(f"TweetScout API endpoint {endpoint} returned status {status}")
        
        except Exception as e:
            logger.error(f"Error checking TweetScout API health for {endpoint}: {e}")
            health_results["endpoints"][endpoint] = {
                "healthy": False,
                "error": str(e),
                "timestamp": time.time()
            }
        
        # Update and save health data
        health_results["last_checked"] = time.time()
        self.health_data = health_results
        self._save_health_data()
        
        return health_results
    
    async def _make_request(
        self, 
        endpoint_type: str, 
        params: Dict[str, Any] = None, 
        method: str = "GET",
        max_retries: int = 3
    ) -> Optional[Any]:
        """
        Make a request to the TweetScout API
        
        Args:
            endpoint_type: Type of endpoint (must be in self.endpoints)
            params: Query parameters
            method: HTTP method
            max_retries: Maximum number of retries
            
        Returns:
            Response data or None on failure
        """
        # Check if we have the API key
        if not self.api_key:
            logger.error("TweetScout API key not set")
            return None
        
        # Check circuit breaker
        if not self._check_circuit_breaker():
            logger.warning("TweetScout API circuit breaker open, skipping request")
            return None
        
        # Ensure we have a session
        await self.ensure_session()
        
        # Get endpoint from type
        if endpoint_type not in self.endpoints:
            logger.error(f"Unknown TweetScout API endpoint type: {endpoint_type}")
            return None
        
        endpoint = self.endpoints[endpoint_type]
        url = urljoin(self.base_url, endpoint)
        
        # Format URL if it contains parameters
        if "{" in url and params:
            for param_name, param_value in params.items():
                if "{" + param_name + "}" in url:
                    url = url.replace("{" + param_name + "}", str(param_value))
                    # Remove from params to avoid duplicate
                    params = {k: v for k, v in params.items() if k != param_name}
        
        # Prepare headers
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        # Rate limiting
        now = time.time()
        if now - self.last_request_time < self.min_request_interval:
            await asyncio.sleep(self.min_request_interval - (now - self.last_request_time))
        
        self.last_request_time = time.time()
        
        # Make the request with retries
        retry_count = 0
        last_error = None
        
        while retry_count < max_retries:
            try:
                async with self.rate_limiter:
                    if method == "GET":
                        async with self.session.get(url, headers=headers, params=params) as response:
                            status = response.status
                            
                            # Handle different status codes
                            if status == 200:
                                # Success, reset failure count
                                self.failure_count = 0
                                
                                # Parse response
                                try:
                                    data = await response.json()
                                    return data
                                except Exception as e:
                                    logger.error(f"Error parsing TweetScout API response: {e}")
                                    last_error = e
                                    retry_count += 1
                                    await asyncio.sleep(1 * (2 ** retry_count))  # Exponential backoff
                                    continue
                            
                            elif status == 429:
                                # Rate limited, extract retry-after header and wait
                                retry_after = response.headers.get("Retry-After", "5")
                                try:
                                    wait_time = float(retry_after)
                                except ValueError:
                                    wait_time = 5
                                
                                logger.warning(f"TweetScout API rate limited, waiting {wait_time}s")
                                await asyncio.sleep(wait_time)
                                retry_count += 1
                                continue
                            
                            elif status == 401 or status == 403:
                                # Auth failure, might be invalid API key
                                logger.error(f"TweetScout API authentication failure: {status}")
                                self.failure_count += 1
                                if self.failure_count >= self.failure_threshold:
                                    self._open_circuit_breaker()
                                return None
                            
                            elif status >= 500:
                                # Server error, retry with backoff
                                logger.warning(f"TweetScout API server error: {status}")
                                retry_count += 1
                                await asyncio.sleep(1 * (2 ** retry_count))  # Exponential backoff
                                continue
                            
                            else:
                                # Other error
                                logger.error(f"TweetScout API error: {status}")
                                self.failure_count += 1
                                if self.failure_count >= self.failure_threshold:
                                    self._open_circuit_breaker()
                                return None
                    
                    else:
                        # POST and other methods not implemented yet
                        logger.error(f"Unsupported HTTP method: {method}")
                        return None
            
            except asyncio.TimeoutError:
                logger.warning(f"TweetScout API request timed out (retry {retry_count+1}/{max_retries})")
                retry_count += 1
                await asyncio.sleep(1 * (2 ** retry_count))  # Exponential backoff
                continue
            
            except Exception as e:
                logger.error(f"Error making TweetScout API request: {e}")
                last_error = e
                retry_count += 1
                await asyncio.sleep(1 * (2 ** retry_count))  # Exponential backoff
                continue
        
        # All retries failed
        logger.error(f"TweetScout API request failed after {max_retries} retries: {last_error}")
        self.failure_count += 1
        if self.failure_count >= self.failure_threshold:
            self._open_circuit_breaker()
        
        return None
    
    async def search_tweets(
        self, 
        query: str, 
        days_back: int = 7,
        max_results: int = 100
    ) -> Dict[str, Any]:
        """
        Search for tweets matching a query
        
        Args:
            query: Search query
            days_back: Number of days back to search
            max_results: Maximum number of results to return
            
        Returns:
            Dictionary with search results
        """
        # Check cache first
        cache_key = f"tweet_search:{query}:{days_back}"
        cached = self._get_from_cache(cache_key)
        if cached:
            return cached
        
        # Set time range
        end_time = datetime.now()
        start_time = end_time - timedelta(days=days_back)
        
        # Prepare parameters
        params = {
            "query": query,
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
            "max_results": max_results
        }
        
        # Make request
        logger.info(f"Searching tweets for: {query} (last {days_back} days)")
        data = await self._make_request("search_tweets", params)
        
        if not data:
            return {
                "success": False,
                "tweets": [],
                "metadata": {
                    "total_tweets": 0
                }
            }
        
        # Format results
        tweets = data.get("data", [])
        result = {
            "success": True,
            "tweets": tweets,
            "metadata": {
                "total_tweets": len(tweets)
            }
        }
        
        # Add metrics
        unique_accounts = len(set(tweet.get("author_id", "") for tweet in tweets))
        engagement = sum(tweet.get("public_metrics", {}).get("like_count", 0) + 
                        tweet.get("public_metrics", {}).get("retweet_count", 0) + 
                        tweet.get("public_metrics", {}).get("reply_count", 0) 
                        for tweet in tweets)
        
        result["metrics"] = {
            "total_tweets": len(tweets),
            "unique_accounts": unique_accounts,
            "total_engagement": engagement,
            "engagement_rate": engagement / len(tweets) if tweets else 0
        }
        
        # Cache results
        self._add_to_cache(cache_key, result)
        
        return result
    
    async def get_trending_topics(self) -> List[Dict[str, Any]]:
        """
        Get trending topics
        
        Returns:
            List of trending topics
        """
        # Check cache first
        cache_key = "trending_topics"
        cached = self._get_from_cache(cache_key)
        if cached:
            return cached
        
        # Make request
        logger.info("Getting trending topics")
        data = await self._make_request("trending_topics")
        
        if not data:
            return []
        
        # Extract trends
        trends = data.get("data", [])
        
        # Cache results
        self._add_to_cache(cache_key, trends)
        
        return trends
    
    async def get_account_info(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get basic account information for a Twitter user
        
        Args:
            user_id: Twitter user ID
            
        Returns:
            Dictionary with account information or None on failure
        """
        # Check cache first
        cache_key = f"account_info:{user_id}"
        cached = self._get_from_cache(cache_key)
        if cached:
            return cached
        
        # Make request
        logger.info(f"Getting account info for user: {user_id}")
        params = {"user_id": user_id}
        data = await self._make_request("account_info", params)
        
        if not data:
            return None
        
        # Cache results
        self._add_to_cache(cache_key, data)
        
        return data

async def test_client():
    """Test the TweetScout API client"""
    logger.info("Testing TweetScout API client")
    
    client = TweetScoutClient()
    await client.ensure_session()
    
    # Check API health
    logger.info("Checking API health")
    health = await client.check_api_health()
    logger.info(f"API health: {health}")
    
    # Get trending topics
    logger.info("Getting trending topics")
    trends = await client.get_trending_topics()
    logger.info(f"Found {len(trends)} trending topics")
    if trends:
        logger.info(f"Top trending topic: {trends[0]}")
    
    # Search for tweets
    logger.info("Searching for tweets")
    search_result = await client.search_tweets("Solana")
    tweets = search_result.get("tweets", [])
    logger.info(f"Found {len(tweets)} tweets about Solana")
    if tweets:
        logger.info(f"Tweet 1: {tweets[0].get('text', '')}")
    
    # Clean up
    await client.close()
    logger.info("Test complete")

if __name__ == "__main__":
    asyncio.run(test_client())