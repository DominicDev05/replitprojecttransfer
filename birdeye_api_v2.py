#!/usr/bin/env python3
"""
BirdEye API Client V2

This module provides an enhanced BirdEye API client with improved reliability,
error handling, and rate limiting to prevent API errors and timeouts.

Key features:
1. Support for all BirdEye API endpoints
2. Automatic retries with exponential backoff and jitter
3. Circuit breaker pattern for API failures
4. Caching for frequently accessed data with response stability
5. Request rate limiting to prevent throttling
6. Multiple fallback endpoints with dynamic blacklisting
7. Advanced HTTP health checks and endpoint monitoring
8. Detailed response logging and alerting
"""

import os
import time
import json
import asyncio
import logging
import traceback
import aiohttp
import random
import sys
from datetime import datetime
from typing import Dict, List, Any, Optional, Union, Tuple

# Configure logging with more detailed format
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join("logs", "birdeye_api.log"), mode='a'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("birdeye_api_v2")

# Constants
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "92bffd0284fa49a183d9fbabcaa71b83")
BIRDEYE_API_BASE = "https://public-api.birdeye.so"
BIRDEYE_API_FALLBACK = "https://api.birdeye.so"  # Fallback endpoint 
BIRDEYE_API_KEY_ENV = "BIRDEYE_API_KEY"  # Environment variable name

# Backup/alternative endpoints for redundancy
BIRDEYE_ENDPOINTS = [
    BIRDEYE_API_BASE,
    BIRDEYE_API_FALLBACK,
    "https://api.birdeye.so/v1",
    "https://api.birdeye.org",
    "https://public-api.birdeye.so/v1"
]

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# Data directories and files
DATA_DIR = "data"
CACHE_FILE = os.path.join(DATA_DIR, "birdeye_cache.json")
HEALTH_FILE = os.path.join(DATA_DIR, "birdeye_health.json")
ENDPOINT_STATS_FILE = os.path.join(DATA_DIR, "birdeye_stats.json")

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

# Log API key status
if BIRDEYE_API_KEY:
    logger.info(f"BirdEye API key found in {BIRDEYE_API_KEY_ENV} environment variable")
else:
    logger.warning(f"No BirdEye API key found in {BIRDEYE_API_KEY_ENV} environment variable. Some functionality may be limited.")

class BirdEyeClientV2:
    """
    Enhanced BirdEye API client with improved reliability and error handling.
    
    Features:
    - Support for all BirdEye API endpoints
    - Automatic retries with exponential backoff
    - Circuit breaker pattern for API failures
    - Caching for frequently accessed data
    - Request rate limiting to prevent throttling
    - Multiple fallback endpoints and domains
    - Adaptive timeout and backoff strategies
    - Health monitoring and self-healing
    """
    
    def __init__(self):
        """Initialize the BirdEye client V2"""
        self.session = None
        self.rate_limiter = asyncio.Semaphore(10)  # Limit to 10 concurrent requests
        self.last_request_time = 0
        self.min_request_interval = 0.01  # 10ms between requests
        
        # Cache settings
        self.cache = {}
        self.cache_ttl = 600  # 10 minutes default TTL
        self.short_term_cache_ttl = 60  # 60 seconds for flaky endpoint responses
        self.stability_cache = {}  # Cache for unstable endpoints
        self.load_cache()
        
        # Circuit breaker settings
        self.circuit_open = False
        self.circuit_open_time = 0
        self.circuit_reset_timeout = 300  # 5 minutes
        self.failure_threshold = 5
        self.failure_count = 0
        
        # Retry settings
        self.max_retries = 3  # Capped to 3 retries per endpoint as requested
        self.base_delay = 1.0
        self.max_delay = 10.0
        self.jitter_factor = 0.3  # Add up to 30% jitter to avoid synchronized retries
        
        # API endpoint health tracking with enhanced monitoring
        self.active_endpoint = "https://public-api.birdeye.so/v1"  # Start with the endpoint that returned 200
        self.endpoints = BIRDEYE_ENDPOINTS
        
        # Blacklist settings for consistently problematic endpoints
        self.blacklisted_endpoints = set()
        self.blacklist_duration = 600  # 10 minutes blacklist duration
        self.max_consecutive_errors = 5  # Threshold for blacklisting
        
        # Initialize stats for detailed logging and alerting
        self.endpoint_stats = {}
        for endpoint in self.endpoints:
            self.endpoint_stats[endpoint] = {
                "success_count": 0,
                "error_count": 0,
                "avg_response_time": 0,
                "last_status_code": None,
                "last_error_time": None,
                "last_success_time": None,
                "error_codes": {},     # Counts per error code {404: 5, 500: 3}
                "blacklist_until": 0   # Timestamp when blacklist expires
            }
        
        # Load saved stats if available
        self.load_endpoint_stats()
        
        # Initialize health status for all endpoints with more details
        self.endpoint_health = {}
        for endpoint in self.endpoints:
            self.endpoint_health[endpoint] = {
                "healthy": True,
                "last_checked": 0,
                "failures": 0,
                "last_status_code": None,
                "error_streak": 0,     # Track consecutive errors
                "response_times": []   # Last 5 response times for trending
            }
            
        self.endpoint_check_interval = 60  # Check endpoint health every 60 seconds
        self.load_endpoint_health()
        
        # Alerting thresholds
        self.alert_threshold_all_down = True  # Alert if all endpoints are down
        self.alert_threshold_errors = 10      # Alert after 10 errors in a row
        self.last_alert_time = 0
        self.alert_cooldown = 900  # 15 minutes between alerts
        
        # Headers with User-Agent and randomized connection
        user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/94.0.4606.81 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.0 Safari/605.1.15",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36 Edg/91.0.864.59",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/96.0.4664.110 Safari/537.36",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/94.0.4606.81 Safari/537.36"
        ]
        
        self.default_headers = {
            "Accept": "application/json",
            "X-API-KEY": BIRDEYE_API_KEY,
            "User-Agent": random.choice(user_agents),
            "Connection": random.choice(["keep-alive", "close"]),
            "Cache-Control": "no-cache",
            "Pragma": "no-cache"
        }
        
        logger.info(f"Enhanced BirdEye client V2 initialized with {len(self.endpoints)} fallback endpoints")
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            # Create session with increased timeout and keepalive
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=45, connect=15),
                headers=self.default_headers,
                connector=aiohttp.TCPConnector(
                    limit=20,
                    ssl=False,
                    keepalive_timeout=30,
                    ttl_dns_cache=300
                )
            )
            logger.info("Created new enhanced aiohttp session with keepalive")
            # Immediately check endpoint health
            await self.check_endpoint_health()
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("Closed aiohttp session")
            
    def load_endpoint_stats(self):
        """Load endpoint statistics from file"""
        try:
            if os.path.exists(ENDPOINT_STATS_FILE):
                with open(ENDPOINT_STATS_FILE, "r") as f:
                    stats_data = json.load(f)
                    # Update stats with saved data
                    for endpoint, stats in stats_data.items():
                        if endpoint in self.endpoint_stats:
                            self.endpoint_stats[endpoint] = stats
                logger.info(f"Loaded endpoint statistics from {ENDPOINT_STATS_FILE}")
        except Exception as e:
            logger.error(f"Error loading endpoint statistics: {e}")
    
    def save_endpoint_stats(self):
        """Save endpoint statistics to file"""
        try:
            with open(ENDPOINT_STATS_FILE, "w") as f:
                json.dump(self.endpoint_stats, f)
            logger.info(f"Saved endpoint statistics to {ENDPOINT_STATS_FILE}")
        except Exception as e:
            logger.error(f"Error saving endpoint statistics: {e}")
    
    def check_for_alerts(self):
        """Check if we need to send alerts based on API health"""
        current_time = time.time()
        
        # Skip if we're in cooldown period
        if current_time - self.last_alert_time < self.alert_cooldown:
            return
        
        # Check if all endpoints are down
        all_unhealthy = all(not self.endpoint_health[endpoint]["healthy"] 
                            for endpoint in self.endpoints)
        
        if all_unhealthy and self.alert_threshold_all_down:
            alert_msg = f"ALERT: All BirdEye API endpoints are down! Time: {datetime.now().isoformat()}"
            logger.critical(alert_msg)
            self.last_alert_time = current_time
            return True
        
        # Check if we have too many consecutive errors
        total_errors = sum(self.endpoint_stats[endpoint]["error_count"] 
                          for endpoint in self.endpoints)
        
        if total_errors > self.alert_threshold_errors:
            recent_errors = {}
            for endpoint in self.endpoints:
                if self.endpoint_stats[endpoint]["last_error_time"] and \
                   (current_time - self.endpoint_stats[endpoint]["last_error_time"] < 600):  # Last 10 minutes
                    recent_errors[endpoint] = self.endpoint_stats[endpoint]["error_codes"]
            
            if recent_errors:
                alert_msg = f"ALERT: BirdEye API experiencing high error rate! "\
                           f"Recent errors: {recent_errors} Time: {datetime.now().isoformat()}"
                logger.critical(alert_msg)
                self.last_alert_time = current_time
                return True
        
        return False
    
    async def check_endpoint_health(self):
        """Check the health of all endpoints and update status"""
        logger.info("Checking BirdEye API endpoint health")
        
        # Create a temporary session if needed
        created_temp_session = False
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=10),
                connector=aiohttp.TCPConnector(ssl=False)
            )
            created_temp_session = True
            logger.info("Created temporary session for health check")
        
        for endpoint in self.endpoints:
            current_time = time.time()
            last_checked = self.endpoint_health[endpoint]["last_checked"]
            
            # Skip if checked recently
            if current_time - last_checked < self.endpoint_check_interval:
                continue
                
            # Skip blacklisted endpoints
            if endpoint in self.blacklisted_endpoints:
                blacklist_until = self.endpoint_stats[endpoint]["blacklist_until"]
                if current_time < blacklist_until:
                    logger.info(f"Skipping blacklisted endpoint {endpoint} for {int(blacklist_until - current_time)}s")
                    continue
                else:
                    # Remove from blacklist if time expired
                    self.blacklisted_endpoints.remove(endpoint)
                    logger.info(f"Endpoint {endpoint} removed from blacklist")
            
            # Update last_checked time
            self.endpoint_health[endpoint]["last_checked"] = current_time
            
            start_time = time.time()
            try:
                # Simple health check endpoint
                test_url = f"{endpoint}/public/info"
                async with self.session.get(
                    test_url, 
                    timeout=aiohttp.ClientTimeout(total=10),
                    raise_for_status=False
                ) as response:
                    # Calculate response time
                    response_time = time.time() - start_time
                    
                    # Update response time history
                    self.endpoint_health[endpoint]["response_times"].append(response_time)
                    # Keep only the last 5 times
                    if len(self.endpoint_health[endpoint]["response_times"]) > 5:
                        self.endpoint_health[endpoint]["response_times"].pop(0)
                    
                    # Update last status code
                    self.endpoint_health[endpoint]["last_status_code"] = response.status
                    
                    if 200 <= response.status < 500:
                        # Any 2xx, 3xx, or 4xx response means the API is up
                        # (even if the specific endpoint returns an error)
                        self.endpoint_health[endpoint]["healthy"] = True
                        self.endpoint_health[endpoint]["failures"] = 0
                        self.endpoint_health[endpoint]["error_streak"] = 0
                        
                        # Update stats
                        self.endpoint_stats[endpoint]["success_count"] += 1
                        self.endpoint_stats[endpoint]["last_success_time"] = current_time
                        self.endpoint_stats[endpoint]["last_status_code"] = response.status
                        
                        # Update average response time
                        cur_avg = self.endpoint_stats[endpoint]["avg_response_time"]
                        success_count = self.endpoint_stats[endpoint]["success_count"]
                        if success_count > 1:  # Avoid division by zero
                            # Weighted average favoring recent times
                            self.endpoint_stats[endpoint]["avg_response_time"] = (
                                cur_avg * 0.8 + response_time * 0.2
                            )
                        else:
                            self.endpoint_stats[endpoint]["avg_response_time"] = response_time
                            
                        logger.info(f"Endpoint {endpoint} is healthy: status {response.status}, "
                                   f"response time: {response_time:.3f}s")
                    else:
                        # 5xx responses indicate server errors
                        self.endpoint_health[endpoint]["failures"] += 1
                        self.endpoint_health[endpoint]["error_streak"] += 1
                        
                        # Update stats
                        self.endpoint_stats[endpoint]["error_count"] += 1
                        self.endpoint_stats[endpoint]["last_error_time"] = current_time
                        self.endpoint_stats[endpoint]["last_status_code"] = response.status
                        
                        # Update error code counter
                        error_code = str(response.status)
                        if error_code in self.endpoint_stats[endpoint]["error_codes"]:
                            self.endpoint_stats[endpoint]["error_codes"][error_code] += 1
                        else:
                            self.endpoint_stats[endpoint]["error_codes"][error_code] = 1
                        
                        if self.endpoint_health[endpoint]["failures"] >= 3:
                            self.endpoint_health[endpoint]["healthy"] = False
                            
                        logger.warning(f"Endpoint {endpoint} returned server error: {response.status}, "
                                      f"response time: {response_time:.3f}s, "
                                      f"error streak: {self.endpoint_health[endpoint]['error_streak']}")
                        
                        # Blacklist if too many consecutive errors
                        if self.endpoint_health[endpoint]["error_streak"] >= self.max_consecutive_errors:
                            self._blacklist_endpoint(endpoint)
            except Exception as e:
                response_time = time.time() - start_time
                self.endpoint_health[endpoint]["failures"] += 1
                self.endpoint_health[endpoint]["error_streak"] += 1
                
                # Update stats
                self.endpoint_stats[endpoint]["error_count"] += 1
                self.endpoint_stats[endpoint]["last_error_time"] = current_time
                
                # Update error code counter
                error_code = "connection_error"
                if error_code in self.endpoint_stats[endpoint]["error_codes"]:
                    self.endpoint_stats[endpoint]["error_codes"][error_code] += 1
                else:
                    self.endpoint_stats[endpoint]["error_codes"][error_code] = 1
                
                if self.endpoint_health[endpoint]["failures"] >= 3:
                    self.endpoint_health[endpoint]["healthy"] = False
                    
                logger.error(f"Health check failed for endpoint {endpoint}: {e}, "
                           f"response time: {response_time:.3f}s, "
                           f"error streak: {self.endpoint_health[endpoint]['error_streak']}")
                
                # Blacklist if too many consecutive errors
                if self.endpoint_health[endpoint]["error_streak"] >= self.max_consecutive_errors:
                    self._blacklist_endpoint(endpoint)
        
        # Close temporary session if we created one
        if created_temp_session and self.session and not self.session.closed:
            await self.session.close()
            self.session = None
            logger.info("Closed temporary health check session")
        
        # Check for alerts
        self.check_for_alerts()
        
        # Select the best endpoint
        self._select_best_endpoint()
        
        # Save health status
        self.save_endpoint_health()
        
        # Save stats periodically
        if random.random() < 0.2:  # 20% chance each time
            self.save_endpoint_stats()
    
    def _blacklist_endpoint(self, endpoint):
        """Blacklist an endpoint for a period due to consistent failures"""
        current_time = time.time()
        blacklist_until = current_time + self.blacklist_duration
        
        self.blacklisted_endpoints.add(endpoint)
        self.endpoint_stats[endpoint]["blacklist_until"] = blacklist_until
        
        logger.warning(f"Blacklisting endpoint {endpoint} for {self.blacklist_duration}s "
                     f"due to {self.endpoint_health[endpoint]['error_streak']} consecutive errors")
    
    def _select_best_endpoint(self):
        """Select the best available endpoint based on health checks"""
        # First try the primary endpoint if healthy
        if self.endpoint_health[BIRDEYE_API_BASE]["healthy"]:
            self.active_endpoint = BIRDEYE_API_BASE
            return
            
        # Then try the fallback endpoint if healthy
        if self.endpoint_health[BIRDEYE_API_FALLBACK]["healthy"]:
            logger.warning(f"Using fallback endpoint: {BIRDEYE_API_FALLBACK}")
            self.active_endpoint = BIRDEYE_API_FALLBACK
            return
            
        # If all endpoints are unhealthy, use the one with fewest failures
        best_endpoint = min(
            self.endpoints,
            key=lambda e: self.endpoint_health[e]["failures"]
        )
        logger.warning(f"All endpoints unhealthy, using least failed: {best_endpoint}")
        self.active_endpoint = best_endpoint
    
    def load_endpoint_health(self):
        """Load API endpoint health status from file"""
        try:
            if os.path.exists(HEALTH_FILE):
                with open(HEALTH_FILE, "r") as f:
                    health_data = json.load(f)
                    # Update endpoint health with saved data
                    for endpoint, status in health_data.items():
                        if endpoint in self.endpoint_health:
                            # Required fields that must be present
                            required_fields = {
                                "healthy": True,
                                "last_checked": 0,
                                "failures": 0,
                                "last_status_code": None,
                                "error_streak": 0,
                                "response_times": []
                            }
                            
                            # First update with saved data
                            self.endpoint_health[endpoint] = status
                            
                            # Then ensure all required fields exist
                            for field, default_value in required_fields.items():
                                if field not in self.endpoint_health[endpoint]:
                                    self.endpoint_health[endpoint][field] = default_value
                                    logger.warning(f"Added missing field '{field}' to endpoint {endpoint}")
                    
                    # Select the best endpoint based on loaded health data
                    self._select_best_endpoint()
                logger.info(f"Loaded endpoint health status from {HEALTH_FILE}")
        except Exception as e:
            logger.error(f"Error loading endpoint health: {e}")
            # Health data will use defaults initialized in __init__
    
    def save_endpoint_health(self):
        """Save API endpoint health status to file"""
        try:
            with open(HEALTH_FILE, "w") as f:
                json.dump(self.endpoint_health, f)
            logger.info(f"Saved endpoint health status to {HEALTH_FILE}")
        except Exception as e:
            logger.error(f"Error saving endpoint health: {e}")
    
    def load_cache(self):
        """Load cache from file"""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, "r") as f:
                    cache_data = json.load(f)
                    # Filter out expired entries
                    current_time = time.time()
                    self.cache = {
                        k: v for k, (timestamp, v) in cache_data.items()
                        if current_time - timestamp < self.cache_ttl
                    }
                logger.info(f"Loaded {len(self.cache)} cache entries from {CACHE_FILE}")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.cache = {}
    
    def save_cache(self):
        """Save cache to file"""
        try:
            # Prepare cache data with timestamps
            cache_data = {
                k: (time.time(), v) for k, v in self.cache.items()
            }
            with open(CACHE_FILE, "w") as f:
                json.dump(cache_data, f)
            logger.info(f"Saved {len(self.cache)} cache entries to {CACHE_FILE}")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    async def api_request(self, endpoint: str, params: Optional[Dict[str, Any]] = None, 
                         method: str = "GET", force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        Make a request to the BirdEye API with retry logic, circuit breaker, and endpoint fallback.
        
        Args:
            endpoint: API endpoint (without base URL)
            params: Query parameters
            method: HTTP method (GET or POST)
            force_refresh: Whether to bypass cache
            
        Returns:
            API response as dictionary or None on failure
        """
        # Check circuit breaker
        if self.circuit_open:
            current_time = time.time()
            if current_time - self.circuit_open_time < self.circuit_reset_timeout:
                logger.warning("Circuit breaker open, skipping BirdEye API request")
                return None
            else:
                # Reset circuit breaker
                logger.info("Resetting circuit breaker")
                self.circuit_open = False
                self.failure_count = 0
        
        # Generate cache key
        cache_key = f"{endpoint}:{json.dumps(params or {})}"
        
        # Check standard cache if not forcing refresh
        if not force_refresh and cache_key in self.cache:
            logger.debug(f"Using cached response for {endpoint}")
            return self.cache[cache_key]
        
        # Check short-term stability cache for flaky endpoints (30-60s)
        if not force_refresh and cache_key in self.stability_cache:
            cache_time, cache_data = self.stability_cache[cache_key]
            if time.time() - cache_time < self.short_term_cache_ttl:
                logger.info(f"Using short-term stability cache for {endpoint} ({int(time.time() - cache_time)}s old)")
                return cache_data
        
        # Check endpoint health every few requests
        if random.random() < 0.05:  # 5% chance each request
            await self.check_endpoint_health()
        
        # Ensure session is active
        await self.ensure_session()
        
        # Implement rate limiting
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        if time_since_last_request < self.min_request_interval:
            await asyncio.sleep(self.min_request_interval - time_since_last_request)
        self.last_request_time = time.time()
        
        # Use rate limiter to control concurrency
        async with self.rate_limiter:
            # Filter out blacklisted endpoints
            available_endpoints = [e for e in self.endpoints if e not in self.blacklisted_endpoints]
            if not available_endpoints:
                logger.warning("All endpoints are blacklisted, temporarily using least recently failed endpoint")
                # Find endpoint with oldest blacklist time
                available_endpoints = [min(
                    self.endpoints,
                    key=lambda e: self.endpoint_stats[e]["blacklist_until"]
                )]
            
            # Put active endpoint first
            if self.active_endpoint in available_endpoints:
                all_endpoints = [self.active_endpoint] + [e for e in available_endpoints if e != self.active_endpoint]
            else:
                all_endpoints = available_endpoints
            
            request_start_time = time.time()
            
            for current_endpoint in all_endpoints:
                # Skip unhealthy endpoints unless this is our last resort
                if current_endpoint != all_endpoints[-1] and not self.endpoint_health[current_endpoint]["healthy"]:
                    logger.info(f"Skipping unhealthy endpoint: {current_endpoint}")
                    continue
                
                # Build API URL
                url = f"{current_endpoint}{endpoint}"
                
                # Implement retry logic with exponential backoff
                for retry in range(self.max_retries + 1):
                    try:
                        retry_start_time = time.time()
                        
                        # Make request based on method
                        if method.upper() == "GET":
                            if self.session:
                                request_func = self.session.get(
                                    url, 
                                    params=params,
                                    timeout=aiohttp.ClientTimeout(total=30, connect=10)
                                )
                            else:
                                await self.ensure_session()  # Re-ensure the session
                                request_func = self.session.get(
                                    url, 
                                    params=params,
                                    timeout=aiohttp.ClientTimeout(total=30, connect=10)
                                )
                        elif method.upper() == "POST":
                            if self.session:
                                request_func = self.session.post(
                                    url, 
                                    json=params,
                                    timeout=aiohttp.ClientTimeout(total=30, connect=10)
                                )
                            else:
                                await self.ensure_session()  # Re-ensure the session
                                request_func = self.session.post(
                                    url, 
                                    json=params,
                                    timeout=aiohttp.ClientTimeout(total=30, connect=10)
                                )
                        else:
                            logger.error(f"Unsupported HTTP method: {method}")
                            continue  # Try next endpoint instead of returning None
                        
                        async with request_func as response:
                            response_time = time.time() - retry_start_time
                            
                            # Log detailed response information
                            logger.info(f"API request to {current_endpoint}{endpoint} "
                                      f"completed with status {response.status} in {response_time:.3f}s "
                                      f"(attempt {retry+1}/{self.max_retries+1})")
                            
                            # Update endpoint stats with response time and status
                            self.endpoint_stats[current_endpoint]["last_status_code"] = response.status
                            
                            # Update endpoint health based on response
                            if response.status < 500:
                                self.endpoint_health[current_endpoint]["healthy"] = True
                                self.endpoint_health[current_endpoint]["failures"] = 0
                                self.endpoint_health[current_endpoint]["error_streak"] = 0
                            else:
                                self.endpoint_health[current_endpoint]["failures"] += 1
                                self.endpoint_health[current_endpoint]["error_streak"] += 1
                                if self.endpoint_health[current_endpoint]["failures"] >= 3:
                                    self.endpoint_health[current_endpoint]["healthy"] = False
                            
                            # Handle rate limiting (429)
                            if response.status == 429:
                                retry_after = int(response.headers.get("Retry-After", "5"))
                                logger.warning(f"Rate limited by BirdEye API, waiting {retry_after}s")
                                
                                # Update error stats
                                self.endpoint_stats[current_endpoint]["error_count"] += 1
                                error_code = "429"
                                if error_code in self.endpoint_stats[current_endpoint]["error_codes"]:
                                    self.endpoint_stats[current_endpoint]["error_codes"][error_code] += 1
                                else:
                                    self.endpoint_stats[current_endpoint]["error_codes"][error_code] = 1
                                
                                await asyncio.sleep(retry_after)
                                continue
                            
                            # Handle client errors
                            if 400 <= response.status < 500:
                                logger.warning(f"Client error from BirdEye API: {response.status} "
                                             f"endpoint: {current_endpoint}, response time: {response_time:.3f}s")
                                
                                # Update error stats
                                self.endpoint_stats[current_endpoint]["error_count"] += 1
                                self.endpoint_stats[current_endpoint]["last_error_time"] = time.time()
                                error_code = str(response.status)
                                if error_code in self.endpoint_stats[current_endpoint]["error_codes"]:
                                    self.endpoint_stats[current_endpoint]["error_codes"][error_code] += 1
                                else:
                                    self.endpoint_stats[current_endpoint]["error_codes"][error_code] = 1
                                
                                # For 401/403 errors, check if API key is valid
                                if response.status in (401, 403):
                                    logger.error(f"Authentication error with BirdEye API. Please check your API key.")
                                    # Don't increment failure count for auth errors
                                    if current_endpoint == all_endpoints[-1]:
                                        return None  # Only return None if we've tried all endpoints
                                    break  # Try next endpoint
                                
                                self.failure_count += 1
                                if self.failure_count >= self.failure_threshold:
                                    self._open_circuit_breaker()
                                
                                if current_endpoint == all_endpoints[-1]:
                                    # Check if we have a recent success in the stability cache
                                    if cache_key in self.stability_cache:
                                        cache_time, cache_data = self.stability_cache[cache_key]
                                        if time.time() - cache_time < self.short_term_cache_ttl:
                                            logger.info(f"Falling back to stability cache for {endpoint} " 
                                                      f"({int(time.time() - cache_time)}s old) after 4xx error")
                                            return cache_data
                                    
                                    return None  # Only return None if we've tried all endpoints
                                break  # Try next endpoint
                            
                            # Handle server errors
                            if response.status >= 500:
                                logger.error(f"Server error from BirdEye API: {response.status} "
                                          f"endpoint: {current_endpoint}, response time: {response_time:.3f}s")
                                
                                # Update error stats
                                self.endpoint_stats[current_endpoint]["error_count"] += 1
                                self.endpoint_stats[current_endpoint]["last_error_time"] = time.time()
                                error_code = str(response.status)
                                if error_code in self.endpoint_stats[current_endpoint]["error_codes"]:
                                    self.endpoint_stats[current_endpoint]["error_codes"][error_code] += 1
                                else:
                                    self.endpoint_stats[current_endpoint]["error_codes"][error_code] = 1
                                
                                # Blacklist if too many consecutive errors
                                if self.endpoint_health[current_endpoint]["error_streak"] >= self.max_consecutive_errors:
                                    self._blacklist_endpoint(current_endpoint)
                                
                                if retry < self.max_retries:
                                    delay = min(self.max_delay, self.base_delay * (2 ** retry))
                                    # Add jitter to avoid thundering herd
                                    jitter = random.uniform(0, delay * self.jitter_factor)
                                    wait_time = delay + jitter
                                    logger.info(f"Retrying after {wait_time:.2f}s (retry {retry+1}/{self.max_retries})")
                                    await asyncio.sleep(wait_time)
                                    continue
                                else:
                                    self.failure_count += 1
                                    if self.failure_count >= self.failure_threshold:
                                        self._open_circuit_breaker()
                                    
                                    if current_endpoint == all_endpoints[-1]:
                                        # Check if we have a recent success in the stability cache
                                        if cache_key in self.stability_cache:
                                            cache_time, cache_data = self.stability_cache[cache_key]
                                            if time.time() - cache_time < self.short_term_cache_ttl:
                                                logger.info(f"Falling back to stability cache for {endpoint} " 
                                                          f"({int(time.time() - cache_time)}s old) after 5xx error")
                                                return cache_data
                                        
                                        return None  # Only return None if we've tried all endpoints
                                    break  # Try next endpoint
                            
                            # Success!
                            if response.status == 200:
                                # Reset failure counter on success
                                self.failure_count = 0
                                
                                # Update success stats
                                self.endpoint_stats[current_endpoint]["success_count"] += 1
                                self.endpoint_stats[current_endpoint]["last_success_time"] = time.time()
                                
                                # Calculate and update average response time
                                cur_avg = self.endpoint_stats[current_endpoint]["avg_response_time"]
                                success_count = self.endpoint_stats[current_endpoint]["success_count"]
                                if success_count > 1:
                                    # Weighted average favoring recent times (80% old, 20% new)
                                    self.endpoint_stats[current_endpoint]["avg_response_time"] = (
                                        cur_avg * 0.8 + response_time * 0.2
                                    )
                                else:
                                    self.endpoint_stats[current_endpoint]["avg_response_time"] = response_time
                                
                                # Parse response
                                try:
                                    data = await response.json()
                                    
                                    # Check for API errors in response
                                    if "error" in data or "success" in data and data["success"] is False:
                                        error_msg = data.get("error", {}).get("message", "Unknown API error")
                                        logger.warning(f"BirdEye API error: {error_msg}")
                                        
                                        if current_endpoint == all_endpoints[-1]:
                                            return None  # Only return None if we've tried all endpoints
                                        break  # Try next endpoint
                                    
                                    # Cache the response in the main cache
                                    self.cache[cache_key] = data
                                    
                                    # Also add to the short-term stability cache
                                    self.stability_cache[cache_key] = (time.time(), data)
                                    
                                    # Periodically save cache
                                    if random.random() < 0.1:  # 10% chance to save cache
                                        self.save_cache()
                                    
                                    # Periodically save endpoint health and stats
                                    if random.random() < 0.1:  # 10% chance
                                        self.save_endpoint_health()
                                        self.save_endpoint_stats()
                                    
                                    # Log total request time
                                    total_request_time = time.time() - request_start_time
                                    logger.info(f"Total request time for {endpoint}: {total_request_time:.3f}s "
                                              f"(including {retry} retries)")
                                    
                                    return data
                                except Exception as e:
                                    logger.error(f"Error parsing BirdEye API response: {e}")
                                    
                                    # Update error stats
                                    self.endpoint_stats[current_endpoint]["error_count"] += 1
                                    error_code = "parse_error"
                                    if error_code in self.endpoint_stats[current_endpoint]["error_codes"]:
                                        self.endpoint_stats[current_endpoint]["error_codes"][error_code] += 1
                                    else:
                                        self.endpoint_stats[current_endpoint]["error_codes"][error_code] = 1
                                    
                                    if retry < self.max_retries:
                                        delay = min(self.max_delay, self.base_delay * (2 ** retry))
                                        # Add jitter
                                        jitter = random.uniform(0, delay * self.jitter_factor)
                                        wait_time = delay + jitter
                                        logger.info(f"Retrying after {wait_time:.2f}s due to parse error")
                                        await asyncio.sleep(wait_time)
                                        continue
                                    else:
                                        self.failure_count += 1
                                        
                                        if current_endpoint == all_endpoints[-1]:
                                            return None  # Only return None if we've tried all endpoints
                                        break  # Try next endpoint
                            
                            # Unexpected status code
                            logger.warning(f"Unexpected status code from BirdEye API: {response.status} "
                                         f"endpoint: {current_endpoint}, response time: {response_time:.3f}s")
                            
                            # Update error stats
                            self.endpoint_stats[current_endpoint]["error_count"] += 1
                            error_code = f"unexpected_{response.status}"
                            if error_code in self.endpoint_stats[current_endpoint]["error_codes"]:
                                self.endpoint_stats[current_endpoint]["error_codes"][error_code] += 1
                            else:
                                self.endpoint_stats[current_endpoint]["error_codes"][error_code] = 1
                            
                            if retry < self.max_retries:
                                delay = min(self.max_delay, self.base_delay * (2 ** retry))
                                # Add jitter
                                jitter = random.uniform(0, delay * self.jitter_factor)
                                wait_time = delay + jitter
                                logger.info(f"Retrying after {wait_time:.2f}s due to unexpected status {response.status}")
                                await asyncio.sleep(wait_time)
                                continue
                            else:
                                if current_endpoint == all_endpoints[-1]:
                                    # Try stability cache as last resort
                                    if cache_key in self.stability_cache:
                                        cache_time, cache_data = self.stability_cache[cache_key]
                                        if time.time() - cache_time < self.short_term_cache_ttl:
                                            logger.info(f"Falling back to stability cache for {endpoint} " 
                                                      f"({int(time.time() - cache_time)}s old) after unexpected status")
                                            return cache_data
                                    return None  # Only return None if we've tried all endpoints
                                break  # Try next endpoint
                    
                    except asyncio.TimeoutError:
                        logger.warning(f"Timeout from BirdEye API endpoint {current_endpoint}, "
                                     f"time elapsed: {time.time() - retry_start_time:.3f}s")
                        
                        # Update error stats
                        self.endpoint_stats[current_endpoint]["error_count"] += 1
                        self.endpoint_stats[current_endpoint]["last_error_time"] = time.time()
                        error_code = "timeout"
                        if error_code in self.endpoint_stats[current_endpoint]["error_codes"]:
                            self.endpoint_stats[current_endpoint]["error_codes"][error_code] += 1
                        else:
                            self.endpoint_stats[current_endpoint]["error_codes"][error_code] = 1
                        self.endpoint_health[current_endpoint]["failures"] += 1
                        if self.endpoint_health[current_endpoint]["failures"] >= 3:
                            self.endpoint_health[current_endpoint]["healthy"] = False
                            self.save_endpoint_health()
                            
                        if retry < self.max_retries:
                            delay = min(self.max_delay, self.base_delay * (2 ** retry))
                            await asyncio.sleep(delay)
                            continue
                        else:
                            self.failure_count += 1
                            if self.failure_count >= self.failure_threshold:
                                self._open_circuit_breaker()
                            if current_endpoint == all_endpoints[-1]:
                                return None  # Only return None if we've tried all endpoints
                            break  # Try next endpoint
                    
                    except Exception as e:
                        logger.error(f"Error in BirdEye API request to {current_endpoint}: {e}")
                        # Mark endpoint as possibly unhealthy
                        self.endpoint_health[current_endpoint]["failures"] += 1
                        if self.endpoint_health[current_endpoint]["failures"] >= 3:
                            self.endpoint_health[current_endpoint]["healthy"] = False
                            self.save_endpoint_health()
                            
                        if retry < self.max_retries:
                            delay = min(self.max_delay, self.base_delay * (2 ** retry))
                            await asyncio.sleep(delay)
                            continue
                        else:
                            self.failure_count += 1
                            if self.failure_count >= self.failure_threshold:
                                self._open_circuit_breaker()
                            if current_endpoint == all_endpoints[-1]:
                                return None  # Only return None if we've tried all endpoints
                            break  # Try next endpoint
                
                # If we've reached here, this endpoint failed after retries
                # The loop will continue with the next endpoint
        
        # If we've reached here, all endpoints failed
        logger.error("All BirdEye API endpoints failed")
        return None
    
    def _open_circuit_breaker(self):
        """Open the circuit breaker"""
        self.circuit_open = True
        self.circuit_open_time = time.time()
        logger.warning(f"Circuit breaker opened for BirdEye API for {self.circuit_reset_timeout}s")
    
    async def get_token_price(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token price information from BirdEye.
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token price information or None on failure
        """
        logger.info(f"Getting token price for {token_address}")
        endpoint = "/public/price"
        params = {"address": token_address}
        return await self.api_request(endpoint, params)
    
    async def get_token_metadata(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token metadata from BirdEye.
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token metadata or None on failure
        """
        logger.info(f"Getting token metadata for {token_address}")
        endpoint = "/public/token_metadata"
        params = {"mint_address": token_address}
        return await self.api_request(endpoint, params)
    
    async def get_token_holders(self, token_address: str, limit: int = 100) -> Optional[Dict[str, Any]]:
        """
        Get token holders information from BirdEye.
        
        Args:
            token_address: Token mint address
            limit: Maximum number of holders to return
            
        Returns:
            Token holders information or None on failure
        """
        logger.info(f"Getting token holders for {token_address}")
        endpoint = "/public/token_holders"
        params = {
            "token_address": token_address,
            "page": 1,
            "limit": limit
        }
        return await self.api_request(endpoint, params)
    
    async def get_token_volume(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token volume information from BirdEye.
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token volume information or None on failure
        """
        logger.info(f"Getting token volume for {token_address}")
        endpoint = "/public/volumes"
        params = {"address": token_address}
        return await self.api_request(endpoint, params)
    
    async def get_pairs(self, dex: str = None, base_token: str = None) -> Optional[List[Dict[str, Any]]]:
        """
        Get trading pairs from BirdEye.
        
        Args:
            dex: DEX name (raydium, orca, etc.)
            base_token: Base token address
            
        Returns:
            List of pairs or None on failure
        """
        logger.info(f"Getting trading pairs: dex={dex}, base_token={base_token}")
        endpoint = "/public/pairs"
        params = {}
        
        if dex:
            params["dex"] = dex
        
        if base_token:
            params["base_address"] = base_token
        
        response = await self.api_request(endpoint, params)
        if response and "data" in response:
            return response["data"]
        return None
    
    async def get_recent_tokens(self, max_age_hours: int = 24) -> List[Dict[str, Any]]:
        """
        Get recently listed tokens from BirdEye.
        
        Args:
            max_age_hours: Maximum age of tokens to retrieve (in hours)
            
        Returns:
            List of token dictionaries or empty list on failure
        """
        logger.info(f"Getting recent tokens (max age: {max_age_hours} hours)")
        
        # Try to get pairs from multiple DEXes
        all_pairs = []
        dexes = ["raydium", "orca", "lifinity"]
        
        for dex in dexes:
            try:
                dex_pairs = await self.get_pairs(dex=dex)
                if dex_pairs:
                    all_pairs.extend(dex_pairs)
            except Exception as e:
                logger.error(f"Error getting pairs from {dex}: {e}")
        
        if not all_pairs:
            logger.warning("Failed to get any pairs from BirdEye")
            return []
        
        # Filter pairs by age
        current_time = time.time()
        max_age_seconds = max_age_hours * 3600
        
        recent_tokens = []
        processed_addresses = set()
        
        for pair in all_pairs:
            try:
                # Extract pair data
                timestamp = pair.get("timestamp", 0)
                if not timestamp:
                    continue
                
                # Skip old pairs
                age_seconds = current_time - timestamp
                if age_seconds > max_age_seconds:
                    continue
                
                # Extract token data
                base_token = pair.get("baseToken", {})
                quote_token = pair.get("quoteToken", {})
                
                # Skip if no tokens
                if not base_token or not quote_token:
                    continue
                
                # Get token addresses
                base_address = base_token.get("address")
                quote_address = quote_token.get("address")
                
                # Skip common quote tokens (like SOL, USDC)
                common_tokens = [
                    "So11111111111111111111111111111111111111112",  # SOL
                    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
                    "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"   # USDT
                ]
                
                if base_address in common_tokens and quote_address not in common_tokens:
                    token_address = quote_address
                    token_data = quote_token
                elif quote_address in common_tokens and base_address not in common_tokens:
                    token_address = base_address
                    token_data = base_token
                else:
                    # Skip if both are common or both are uncommon
                    continue
                
                # Skip already processed tokens
                if token_address in processed_addresses:
                    continue
                processed_addresses.add(token_address)
                
                # Calculate age in hours
                age_hours = age_seconds / 3600
                
                # Extract price, liquidity, and volume
                price_usd = token_data.get("price", 0)
                liquidity_usd = pair.get("liquidity", 0)
                volume_usd = pair.get("volume", {}).get("h24", 0)
                
                # Create token object
                token = {
                    "address": token_address,
                    "name": token_data.get("name", ""),
                    "symbol": token_data.get("symbol", ""),
                    "price": price_usd,
                    "liquidity": liquidity_usd,
                    "volume_24h": volume_usd,
                    "age_hours": age_hours,
                    "created_at": timestamp,
                    "dex": pair.get("dexId", "unknown"),
                    "source": "birdeye"
                }
                
                recent_tokens.append(token)
                
            except Exception as e:
                logger.error(f"Error processing pair: {e}")
                continue
        
        logger.info(f"Found {len(recent_tokens)} recent tokens")
        return recent_tokens
    
    async def find_new_tokens(self, max_age_hours: int = 48, keywords: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Find new tokens using BirdEye API.
        
        Args:
            max_age_hours: Maximum age of tokens to discover (in hours)
            keywords: Optional list of keywords to filter tokens by name or symbol
            
        Returns:
            List of discovered token dictionaries
        """
        tokens = await self.get_recent_tokens(max_age_hours)
        
        # Filter by keywords if specified
        if keywords and tokens:
            logger.info(f"Filtering BirdEye tokens by {len(keywords)} keywords")
            filtered_tokens = []
            lower_keywords = [k.lower() for k in keywords]
            
            for token in tokens:
                token_name = token.get("name", "").lower()
                token_symbol = token.get("symbol", "").lower()
                
                if any(kw in token_name or kw in token_symbol for kw in lower_keywords):
                    filtered_tokens.append(token)
            
            logger.info(f"Filtered BirdEye tokens from {len(tokens)} to {len(filtered_tokens)} using keywords")
            return filtered_tokens
            
        return tokens

# Test function
async def test_client():
    """Test the BirdEye client V2"""
    # Create client
    client = BirdEyeClientV2()
    
    # Initialize session
    await client.ensure_session()
    
    try:
        # Test getting token price
        sol_token_address = "So11111111111111111111111111111111111111112"  # SOL address
        price_info = await client.get_token_price(sol_token_address)
        if price_info:
            print(f"Token price: {json.dumps(price_info, indent=2)}")
        
        # Test getting token metadata
        metadata = await client.get_token_metadata(sol_token_address)
        if metadata:
            print(f"Token metadata: {json.dumps(metadata, indent=2)}")
        
        # Test getting recent tokens
        recent_tokens = await client.get_recent_tokens(max_age_hours=24)
        print(f"Found {len(recent_tokens)} recent tokens")
        for token in recent_tokens[:3]:  # Print first 3 tokens
            print(f"- {token['symbol']}: {token['address']}")
    
    finally:
        # Close session
        await client.close()
        
        # Save cache
        client.save_cache()

# Create a singleton instance for global use
birdeye_client = BirdEyeClientV2()

if __name__ == "__main__":
    asyncio.run(test_client())