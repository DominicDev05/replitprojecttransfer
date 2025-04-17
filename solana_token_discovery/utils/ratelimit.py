"""
Rate Limiter Module

Implements a token bucket algorithm for rate limiting API requests.
This module ensures API keys are not used beyond their rate limits,
preventing API throttling or blocking.
"""

import time
import asyncio
import random
from typing import Dict, Optional, Tuple, Any, Callable
import threading
from functools import wraps

from solana_token_discovery.config.settings import settings
from solana_token_discovery.utils.logger import Logger

logger = Logger("ratelimit")

class TokenBucket:
    """Token bucket rate limiter implementation"""
    
    def __init__(self, 
                 rate_limit: int, 
                 safety_factor: float = settings.api.rate_limit_safety_factor,
                 bucket_name: str = "default"):
        """
        Initialize token bucket.
        
        Args:
            rate_limit: Requests per minute
            safety_factor: Safety factor to apply to rate limit (0.0-1.0)
            bucket_name: Name of this token bucket (for debugging)
        """
        self.bucket_name = bucket_name
        # Convert rate_limit from requests/minute to tokens/second
        self.rate = (rate_limit * safety_factor) / 60.0
        self.tokens = rate_limit * safety_factor
        self.max_tokens = rate_limit * safety_factor
        self.last_time = time.time()
        self.lock = threading.RLock()
        
        logger.info(
            f"Created token bucket", 
            bucket=bucket_name, 
            rate_per_minute=rate_limit,
            adjusted_rate_per_minute=rate_limit * safety_factor
        )
    
    def _add_tokens(self) -> None:
        """Add tokens based on elapsed time"""
        now = time.time()
        time_passed = now - self.last_time
        self.last_time = now
        
        # Add tokens based on time passed
        new_tokens = time_passed * self.rate
        self.tokens = min(self.tokens + new_tokens, self.max_tokens)
        
    def has_capacity(self, tokens: int = 1) -> bool:
        """Check if bucket has capacity for tokens without consuming them"""
        with self.lock:
            self._add_tokens()
            return self.tokens >= tokens
    
    def consume(self, tokens: int = 1) -> bool:
        """Try to consume tokens from the bucket"""
        with self.lock:
            self._add_tokens()
            
            if self.tokens >= tokens:
                self.tokens -= tokens
                
                # Log at debug level when tokens are consumed
                current_capacity_pct = (self.tokens / self.max_tokens) * 100
                logger.debug(
                    f"Consumed tokens from bucket",
                    bucket=self.bucket_name,
                    tokens_consumed=tokens,
                    tokens_remaining=self.tokens,
                    capacity_percent=f"{current_capacity_pct:.1f}%"
                )
                
                return True
            
            # Log warning when request is denied due to rate limit
            logger.warning(
                f"Rate limit exceeded",
                bucket=self.bucket_name,
                tokens_requested=tokens,
                tokens_available=self.tokens
            )
            
            return False
    
    async def consume_async(self, tokens: int = 1) -> bool:
        """Async version of consume"""
        # Just wrap the synchronous method for now
        # In a real implementation, we might use asyncio.Lock() instead
        return self.consume(tokens)
    
    def wait_for_tokens(self, tokens: int = 1, timeout: Optional[float] = None) -> bool:
        """
        Wait until the requested number of tokens are available.
        
        Args:
            tokens: Number of tokens to consume
            timeout: Maximum time to wait in seconds
            
        Returns:
            True if tokens were consumed, False if timeout occurred
        """
        start_time = time.time()
        
        # Try to consume tokens
        if self.consume(tokens):
            return True
        
        # Calculate wait time (with jitter to prevent thundering herd)
        jitter = random.uniform(0.8, 1.2)  # 20% jitter
        tokens_needed = tokens - self.tokens
        wait_time = (tokens_needed / self.rate) * jitter
        
        # Check if wait time exceeds timeout
        if timeout is not None and wait_time > timeout:
            logger.warning(
                f"Timeout waiting for tokens",
                bucket=self.bucket_name,
                tokens_requested=tokens,
                tokens_available=self.tokens,
                wait_time=wait_time,
                timeout=timeout
            )
            return False
        
        # Wait for tokens
        logger.debug(
            f"Waiting for tokens",
            bucket=self.bucket_name,
            tokens_requested=tokens,
            tokens_available=self.tokens,
            wait_time=wait_time
        )
        
        time.sleep(wait_time)
        
        # Try again after waiting
        return self.consume(tokens)
    
    async def wait_for_tokens_async(self, tokens: int = 1, timeout: Optional[float] = None) -> bool:
        """Async version of wait_for_tokens"""
        start_time = time.time()
        
        # Try to consume tokens
        if await self.consume_async(tokens):
            return True
        
        # Calculate wait time (with jitter to prevent thundering herd)
        jitter = random.uniform(0.8, 1.2)  # 20% jitter
        tokens_needed = tokens - self.tokens
        wait_time = (tokens_needed / self.rate) * jitter
        
        # Check if wait time exceeds timeout
        if timeout is not None and wait_time > timeout:
            logger.warning(
                f"Timeout waiting for tokens",
                bucket=self.bucket_name,
                tokens_requested=tokens,
                tokens_available=self.tokens,
                wait_time=wait_time,
                timeout=timeout
            )
            return False
        
        # Wait for tokens
        logger.debug(
            f"Waiting for tokens async",
            bucket=self.bucket_name,
            tokens_requested=tokens,
            tokens_available=self.tokens,
            wait_time=wait_time
        )
        
        await asyncio.sleep(wait_time)
        
        # Try again after waiting
        return await self.consume_async(tokens)

class RateLimiter:
    """
    Centralized rate limiter for managing multiple token buckets
    corresponding to different API endpoints.
    """
    
    def __init__(self):
        """Initialize rate limiter with token buckets for each API"""
        self.buckets: Dict[str, TokenBucket] = {
            # Discovery pipeline API rate limiters
            "birdeye_discovery": TokenBucket(
                settings.api.birdeye_rate_limit,
                bucket_name="birdeye_discovery"
            ),
            "solscan_discovery": TokenBucket(
                settings.api.solscan_rate_limit,
                bucket_name="solscan_discovery"
            ),
            
            # Tracking pipeline API rate limiters
            "birdeye_tracking": TokenBucket(
                settings.api.birdeye_rate_limit,
                bucket_name="birdeye_tracking"
            ),
            "solscan_tracking": TokenBucket(
                settings.api.solscan_rate_limit,
                bucket_name="solscan_tracking"
            ),
            
            # Shared API rate limiters
            "tweetscout": TokenBucket(
                settings.api.tweetscout_rate_limit,
                bucket_name="tweetscout"
            ),
            "dex": TokenBucket(
                settings.api.dex_rate_limit,
                bucket_name="dex"
            )
        }
        
        logger.info(f"Initialized rate limiter with {len(self.buckets)} buckets")
    
    def get_bucket(self, api_name: str, pipeline: Optional[str] = None) -> TokenBucket:
        """
        Get a token bucket for a specific API and pipeline.
        
        Args:
            api_name: Name of the API (birdeye, solscan, tweetscout, dex)
            pipeline: Pipeline name (discovery, tracking)
            
        Returns:
            TokenBucket for the API/pipeline
        """
        # For shared APIs (tweetscout, dex) we use the API name as the bucket key
        if api_name in ["tweetscout", "dex"]:
            bucket_key = api_name
        else:
            # For API-specific buckets (birdeye, solscan) we include the pipeline
            if not pipeline:
                raise ValueError(f"Pipeline must be specified for API {api_name}")
            
            bucket_key = f"{api_name}_{pipeline}"
        
        if bucket_key not in self.buckets:
            raise ValueError(f"No bucket found for {api_name} (pipeline: {pipeline})")
        
        return self.buckets[bucket_key]
    
    def can_request(self, api_name: str, pipeline: Optional[str] = None, tokens: int = 1) -> bool:
        """
        Check if a request can be made without actually making it.
        
        Args:
            api_name: Name of the API
            pipeline: Pipeline name
            tokens: Number of tokens to consume
            
        Returns:
            True if the request is allowed, False otherwise
        """
        bucket = self.get_bucket(api_name, pipeline)
        return bucket.has_capacity(tokens)
    
    def request(self, api_name: str, pipeline: Optional[str] = None, tokens: int = 1) -> bool:
        """
        Request to consume tokens from the bucket.
        
        Args:
            api_name: Name of the API
            pipeline: Pipeline name
            tokens: Number of tokens to consume
            
        Returns:
            True if the request is allowed, False otherwise
        """
        try:
            bucket = self.get_bucket(api_name, pipeline)
            return bucket.consume(tokens)
        except ValueError as e:
            logger.error(f"Error in rate limiter", error=str(e))
            return False
    
    async def request_async(self, api_name: str, pipeline: Optional[str] = None, tokens: int = 1) -> bool:
        """Async version of request"""
        try:
            bucket = self.get_bucket(api_name, pipeline)
            return await bucket.consume_async(tokens)
        except ValueError as e:
            logger.error(f"Error in rate limiter", error=str(e))
            return False
    
    def wait_for_capacity(self, api_name: str, pipeline: Optional[str] = None, 
                         tokens: int = 1, timeout: Optional[float] = None) -> bool:
        """
        Wait until the bucket has capacity for the requested tokens.
        
        Args:
            api_name: Name of the API
            pipeline: Pipeline name
            tokens: Number of tokens to consume
            timeout: Maximum time to wait in seconds
            
        Returns:
            True if capacity became available, False if timeout occurred
        """
        try:
            bucket = self.get_bucket(api_name, pipeline)
            return bucket.wait_for_tokens(tokens, timeout)
        except ValueError as e:
            logger.error(f"Error in rate limiter", error=str(e))
            return False
    
    async def wait_for_capacity_async(self, api_name: str, pipeline: Optional[str] = None,
                                    tokens: int = 1, timeout: Optional[float] = None) -> bool:
        """Async version of wait_for_capacity"""
        try:
            bucket = self.get_bucket(api_name, pipeline)
            return await bucket.wait_for_tokens_async(tokens, timeout)
        except ValueError as e:
            logger.error(f"Error in rate limiter", error=str(e))
            return False

# Create a global rate limiter instance
rate_limiter = RateLimiter()

def rate_limited(api_name: str, pipeline: Optional[str] = None, tokens: int = 1,
                timeout: Optional[float] = None):
    """
    Decorator for rate-limiting functions.
    
    Args:
        api_name: Name of the API
        pipeline: Pipeline name
        tokens: Number of tokens to consume
        timeout: Maximum time to wait for tokens
        
    Returns:
        Decorated function
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Wait for rate limit to allow
            if not rate_limiter.wait_for_capacity(api_name, pipeline, tokens, timeout):
                raise RuntimeError(f"Rate limit exceeded for {api_name} (pipeline: {pipeline})")
            
            # Call the function
            return func(*args, **kwargs)
        
        # Create async wrapper if the function is async
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            # Wait for rate limit to allow
            if not await rate_limiter.wait_for_capacity_async(api_name, pipeline, tokens, timeout):
                raise RuntimeError(f"Rate limit exceeded for {api_name} (pipeline: {pipeline})")
            
            # Call the function
            return await func(*args, **kwargs)
        
        # Determine if the function is async or not
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return wrapper
    
    return decorator