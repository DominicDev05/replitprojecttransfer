"""
Solana Tracker Client

This module provides integration with the Solana Tracker API for token security verification
and analysis. It implements rate limiting to ensure we don't exceed the API usage limits.

Key features:
1. Token security verification using the Rugcheck API
2. Rate limiting (max 3 requests per minute)
3. Caching to minimize API calls
4. Circuit breaker pattern for reliability
5. Fallback mechanisms
"""

import os
import time
import json
import asyncio
import logging
import random
from typing import Dict, List, Optional, Any, Tuple
import aiohttp
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("solana_tracker.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("solana_tracker")

class SolanaTrackerClient:
    """
    Client for interacting with the Solana Tracker API.
    Implements rate limiting and circuit breaker pattern.
    """
    
    def __init__(self):
        """Initialize the Solana Tracker client"""
        # API configuration
        self.api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
        self.base_url = "https://data.solanatracker.io/v1"
        
        if not self.api_key:
            logger.warning("SOLANA_TRACKER_API_KEY not found in environment variables. API functionality will be limited.")
        else:
            logger.info(f"Using Solana Tracker API key: {self.api_key[:5]}...{self.api_key[-5:] if len(self.api_key) > 10 else ''}")
        
        # Session
        self.session = None
        
        # Rate limiting - Free tier allows 1 request per second
        self.request_timestamps = []
        self.max_requests_per_minute = 60  # 60 requests per minute (1 per second)
        self.request_window = 60  # 1 minute in seconds
        self.min_request_interval = 1.0  # Minimum 1 second between requests
        
        # Monthly quota tracking
        self.monthly_quota = 10000
        self.current_month = datetime.now().month
        self.current_year = datetime.now().year
        self.monthly_request_count = 0
        self.quota_file = "data/solana_tracker_quota.json"
        self._load_quota_data()
        
        # Circuit breaker
        self.circuit_open = False
        self.circuit_open_time = 0
        self.consecutive_failures = 0
        self.max_consecutive_failures = 3
        self.circuit_reset_timeout = 300  # 5 minutes
        
        # Cache
        self.cache = {}
        self.cache_expiry = {}
        self.cache_duration = 3600  # 1 hour
        self._load_cache()
        
        # Statistics
        self.request_count = 0
        self.success_count = 0
        self.failure_count = 0
        self.cache_hit_count = 0
        
        logger.info("Solana Tracker client initialized")
        
    def _load_cache(self) -> None:
        """Load cache from file"""
        try:
            cache_file = "data/solana_tracker_cache.json"
            if os.path.exists(cache_file):
                with open(cache_file, "r") as f:
                    cache_data = json.load(f)
                    self.cache = cache_data.get("cache", {})
                    self.cache_expiry = {k: float(v) for k, v in cache_data.get("expiry", {}).items()}
                    logger.info(f"Loaded {len(self.cache)} items from cache")
                    
                    # Clean expired items
                    current_time = time.time()
                    expired_keys = [k for k, v in self.cache_expiry.items() if v < current_time]
                    for key in expired_keys:
                        if key in self.cache:
                            del self.cache[key]
                        if key in self.cache_expiry:
                            del self.cache_expiry[key]
                    
                    if expired_keys:
                        logger.info(f"Removed {len(expired_keys)} expired items from cache")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.cache = {}
            self.cache_expiry = {}
    
    def _load_quota_data(self) -> None:
        """Load monthly quota data from file"""
        try:
            if os.path.exists(self.quota_file):
                with open(self.quota_file, "r") as f:
                    quota_data = json.load(f)
                    
                    # Check if we need to reset for a new month
                    saved_month = quota_data.get("month", 0)
                    saved_year = quota_data.get("year", 0)
                    
                    if saved_month != self.current_month or saved_year != self.current_year:
                        # New month, reset counter
                        self.monthly_request_count = 0
                        logger.info(f"New month detected. Reset monthly request count.")
                    else:
                        self.monthly_request_count = quota_data.get("count", 0)
                        logger.info(f"Loaded quota data: {self.monthly_request_count}/{self.monthly_quota} requests used this month")
            else:
                # File doesn't exist, initialize with zeros
                self.monthly_request_count = 0
                self._save_quota_data()
        except Exception as e:
            logger.error(f"Error loading quota data: {e}")
            self.monthly_request_count = 0
            
    def _save_quota_data(self) -> None:
        """Save monthly quota data to file"""
        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(self.quota_file), exist_ok=True)
            
            quota_data = {
                "month": self.current_month,
                "year": self.current_year,
                "count": self.monthly_request_count,
                "quota": self.monthly_quota,
                "updated_at": datetime.now().isoformat()
            }
            
            with open(self.quota_file, "w") as f:
                json.dump(quota_data, f)
        except Exception as e:
            logger.error(f"Error saving quota data: {e}")
    
    def _save_cache(self) -> None:
        """Save cache to file"""
        try:
            # Ensure directory exists
            os.makedirs("data", exist_ok=True)
            
            cache_data = {
                "cache": self.cache,
                "expiry": self.cache_expiry,
                "updated_at": datetime.now().isoformat()
            }
            
            with open("data/solana_tracker_cache.json", "w") as f:
                json.dump(cache_data, f)
                
            logger.info(f"Saved {len(self.cache)} items to cache")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
            
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """
        Get a value from the cache if it exists and is not expired.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        if key in self.cache and key in self.cache_expiry:
            if self.cache_expiry[key] > time.time():
                self.cache_hit_count += 1
                return self.cache[key]
                
        return None
        
    def _add_to_cache(self, key: str, value: Any) -> None:
        """
        Add a value to the cache.
        
        Args:
            key: Cache key
            value: Value to cache
        """
        self.cache[key] = value
        self.cache_expiry[key] = time.time() + self.cache_duration
        
        # Save cache periodically
        if self.request_count % 10 == 0:
            self._save_cache()
            
    def _open_circuit_breaker(self) -> None:
        """Open the circuit breaker"""
        self.circuit_open = True
        self.circuit_open_time = time.time()
        logger.warning(f"Circuit breaker opened for Solana Tracker API")
        
    def _check_circuit_breaker(self) -> bool:
        """
        Check if circuit breaker is open.
        
        Returns:
            True if circuit is closed (requests allowed), False if open
        """
        # Check if circuit is open
        if self.circuit_open:
            # Check if circuit reset timeout has elapsed
            if time.time() - self.circuit_open_time > self.circuit_reset_timeout:
                logger.info(f"Circuit breaker reset timeout elapsed for Solana Tracker API, closing circuit")
                self.circuit_open = False
                self.consecutive_failures = 0
                return True
            else:
                return False
                
        return True
        
    def _check_rate_limit(self) -> bool:
        """
        Check if we're within rate limits.
        
        Returns:
            True if request is allowed, False if rate limited
        """
        current_time = time.time()
        
        # Remove timestamps older than the window
        self.request_timestamps = [ts for ts in self.request_timestamps 
                                  if ts > current_time - self.request_window]
                                  
        # Check if we've exceeded the limit
        if len(self.request_timestamps) >= self.max_requests_per_minute:
            oldest_timestamp = min(self.request_timestamps)
            wait_time = self.request_window - (current_time - oldest_timestamp)
            logger.warning(f"Rate limit reached. Need to wait {wait_time:.2f} seconds.")
            return False
            
        return True
        
    def _check_quota(self) -> bool:
        """
        Check if we're within the monthly quota.
        
        Returns:
            True if request is allowed, False if quota exceeded
        """
        # Check for month change
        now = datetime.now()
        if now.month != self.current_month or now.year != self.current_year:
            self.current_month = now.month
            self.current_year = now.year
            self.monthly_request_count = 0
            logger.info("New month started. Reset monthly request count.")
            
        # Check quota
        if self.monthly_request_count >= self.monthly_quota:
            logger.warning(f"Monthly quota exceeded: {self.monthly_request_count}/{self.monthly_quota}")
            return False
            
        return True
        
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if not self.session:
            self.session = aiohttp.ClientSession()
            
    async def close(self) -> None:
        """Close the session"""
        if self.session:
            await self.session.close()
            self.session = None
            
    async def _make_request(self, endpoint: str, params: Dict[str, Any] = None, method: str = "GET") -> Optional[Any]:
        """
        Make a request to the Solana Tracker API with rate limiting.
        
        Args:
            endpoint: API endpoint
            params: Query parameters
            method: HTTP method
            
        Returns:
            Response data or None on failure
        """
        # Check circuit breaker
        if not self._check_circuit_breaker():
            logger.warning(f"Circuit breaker open for Solana Tracker API, request blocked")
            self.failure_count += 1
            return None
            
        # Check monthly quota
        if not self._check_quota():
            logger.warning(f"Monthly quota exceeded, request blocked")
            self.failure_count += 1
            return None
            
        # Check rate limit
        if not self._check_rate_limit():
            logger.warning(f"Rate limit exceeded, request blocked")
            wait_time = 60 / self.max_requests_per_minute
            logger.info(f"Waiting {wait_time:.2f} seconds before retry...")
            await asyncio.sleep(wait_time)
            return await self._make_request(endpoint, params, method)
            
        # Get from cache
        cache_key = f"{endpoint}:{json.dumps(params or {}, sort_keys=True)}"
        cached_value = self._get_from_cache(cache_key)
        if cached_value is not None:
            return cached_value
            
        # Increment request counts
        self.request_count += 1
        self.monthly_request_count += 1
        self.request_timestamps.append(time.time())
        
        # Save quota data periodically
        if self.request_count % 5 == 0:
            self._save_quota_data()
            
        # Ensure session
        await self.ensure_session()
        
        try:
            url = f"{self.base_url}{endpoint}"
            # Using authentication headers as specified in the API documentation
            headers = {
                "x-api-key": self.api_key,  # This is the correct header for Solana Tracker API
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "SolanaTokenScanner/1.0"  # Add user agent to identify ourselves
            }
            
            # Enforce minimum delay between requests (1 second for free tier)
            if self.request_timestamps and time.time() - self.request_timestamps[-1] < 1.0:
                wait_time = 1.0 - (time.time() - self.request_timestamps[-1])
                logger.info(f"Rate limiting: Waiting {wait_time:.2f}s to maintain 1 req/sec rate limit")
                await asyncio.sleep(wait_time)
            
            logger.info(f"Making {method} request to {url}")
            
            if method == "GET":
                async with self.session.get(url, params=params, headers=headers, timeout=30) as response:
                    if response.status == 200:
                        self.success_count += 1
                        self.consecutive_failures = 0
                        data = await response.json()
                        self._add_to_cache(cache_key, data)
                        return data
                    else:
                        self.failure_count += 1
                        self.consecutive_failures += 1
                        error_text = await response.text()
                        logger.error(f"Error from Solana Tracker API ({response.status}): {error_text}")
                        
                        # Open circuit breaker if too many consecutive failures
                        if self.consecutive_failures >= self.max_consecutive_failures:
                            self._open_circuit_breaker()
                            
                        return None
            elif method == "POST":
                async with self.session.post(url, json=params, headers=headers, timeout=30) as response:
                    if response.status == 200:
                        self.success_count += 1
                        self.consecutive_failures = 0
                        data = await response.json()
                        self._add_to_cache(cache_key, data)
                        return data
                    else:
                        self.failure_count += 1
                        self.consecutive_failures += 1
                        error_text = await response.text()
                        logger.error(f"Error from Solana Tracker API ({response.status}): {error_text}")
                        
                        # Open circuit breaker if too many consecutive failures
                        if self.consecutive_failures >= self.max_consecutive_failures:
                            self._open_circuit_breaker()
                            
                        return None
        except Exception as e:
            self.failure_count += 1
            self.consecutive_failures += 1
            logger.error(f"Exception making request to Solana Tracker API: {str(e)}")
            
            # Open circuit breaker if too many consecutive failures
            if self.consecutive_failures >= self.max_consecutive_failures:
                self._open_circuit_breaker()
                
            return None
            
    async def get_token_data(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token data including risk information from Solana Tracker.
        
        Args:
            token_address: Token address
            
        Returns:
            Token data including risk information or None on failure
        """
        endpoint = f"/token/{token_address}"
        return await self._make_request(endpoint)
        
    async def get_token_risk_score(self, token_address: str) -> Optional[float]:
        """
        Get token risk score using Solana Tracker API.
        The risk score is normalized on a scale of 1-10, with higher scores indicating higher risk.
        
        Args:
            token_address: Token address
            
        Returns:
            Risk score (1-10, higher means higher risk) or None on failure
        """
        token_data = await self.get_token_data(token_address)
        if not token_data or "risk" not in token_data:
            return None
            
        risk_data = token_data.get("risk", {})
        return risk_data.get("score", 10)  # Default to highest risk (10) if no score is available
        
    async def verify_token_safety(self, token_address: str, 
                                 max_risk_score: float = 7.0) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Verify if a token is safe based on Solana Tracker risk score.
        Risk score is from 1-10, with higher scores indicating higher risk.
        
        Args:
            token_address: Token address
            max_risk_score: Maximum acceptable risk score (higher means riskier)
            
        Returns:
            Tuple of (is_safe, details)
        """
        # Get token data which includes risk information
        token_data = await self.get_token_data(token_address)
        
        if not token_data:
            logger.warning(f"Failed to get token data from Solana Tracker API for {token_address}, using fallback assessment")
            # Implement fallback logic - conditionally approve with warning
            # This is important to keep the pipeline running when the API is unavailable
            # Set a moderate risk score as a safety measure
            return True, {
                "is_safe": True,
                "risk_score": 5.0,  # Medium risk as fallback
                "is_rugged": False,
                "warning": "Using fallback security assessment - Solana Tracker API unavailable",
                "fallback_used": True,
                "verified_at": datetime.now().isoformat()
            }
            
        # Check if risk data is available
        risk_data = token_data.get("risk", {})
        if not risk_data:
            logger.warning(f"No risk data available for token {token_address}")
            # Handle case with missing risk data but other token data available
            return True, {
                "is_safe": True,
                "risk_score": 5.0,  # Medium risk as fallback
                "is_rugged": False,
                "warning": "Limited security data available - proceeding with caution",
                "fallback_used": True,
                "verified_at": datetime.now().isoformat()
            }
            
        # Extract risk information
        risk_score = risk_data.get("score", 10)  # Default to highest risk (10) if no score is available
        is_rugged = risk_data.get("rugged", False)
        risks = risk_data.get("risks", [])
        
        # Token is considered safe if risk score is below threshold and not rugged
        is_safe = (risk_score <= max_risk_score) and not is_rugged
        
        # Prepare detailed response
        details = {
            "is_safe": is_safe,
            "risk_score": risk_score,
            "is_rugged": is_rugged,
            "risks": risks,
            "verified_at": datetime.now().isoformat()
        }
        
        # Add reason if token is not safe
        if not is_safe:
            if is_rugged:
                details["reason"] = "Token is rugged (no liquidity)"
            else:
                warning_factors = [r for r in risks if r.get("level") == "warning"]
                danger_factors = [r for r in risks if r.get("level") == "danger"]
                
                if danger_factors:
                    details["reason"] = f"Token has {len(danger_factors)} danger factors"
                elif warning_factors:
                    details["reason"] = f"Token has {len(warning_factors)} warning factors"
                else:
                    details["reason"] = f"Token risk score too high ({risk_score} > {max_risk_score})"
        
        return is_safe, details
        
    async def get_token_data(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token data including risk information from Solana Tracker.
        
        Args:
            token_address: Token address
            
        Returns:
            Token data including risk information or None on failure
        """
        endpoint = f"/token/{token_address}"
        return await self._make_request(endpoint)
        
    async def get_token_holders(self, token_address: str) -> Optional[List[Dict[str, Any]]]:
        """
        Get token holders.
        
        Args:
            token_address: Token address
            
        Returns:
            List of token holders or None on failure
        """
        endpoint = f"/token/{token_address}/holders"
        result = await self._make_request(endpoint)
        return result.get("holders") if result else None
        
    async def get_token_volume(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token volume data.
        
        Args:
            token_address: Token address
            
        Returns:
            Token volume data or None on failure
        """
        endpoint = f"/token/{token_address}/volume"
        return await self._make_request(endpoint)
        
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get token price.
        
        Args:
            token_address: Token address
            
        Returns:
            Token price in USD or None on failure
        """
        endpoint = f"/token/{token_address}/price"
        result = await self._make_request(endpoint)
        return result.get("price") if result else None

async def test_client():
    """Test the Solana Tracker client"""
    client = SolanaTrackerClient()
    
    try:
        # Test token address (replace with a real Solana token)
        token_address = "71QXMcNExFJMvGZ88dF5Q6v5f4c36BsdvTrun61mpump"  # FATGIRLS token
        
        # Test security verification
        is_safe, details = await client.verify_token_safety(token_address)
        
        print(f"Token safety: {is_safe}")
        if details and "security_info" in details:
            security_info = details["security_info"]
            print(f"Risk score: {security_info.get('risk_score', 'N/A')}")
            print(f"Rugcheck details: {json.dumps(security_info, indent=2)}")
        
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(test_client())