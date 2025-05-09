#!/usr/bin/env python3
"""
Updated BirdEye API Integration

This module provides an updated BirdEye API client with:
- Support for new v2 API endpoints
- Enhanced error handling and retry logic
- Proper rate limiting
"""

import os
import sys
import time
import json
import asyncio
import logging
import random
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import aiohttp for async requests
try:
    import aiohttp
    from aiohttp import ClientSession, ClientTimeout, ClientError
except ImportError:
    logger.error("aiohttp not found. Please install it with 'pip install aiohttp'")
    sys.exit(1)

class UpdatedBirdEyeClient:
    """Updated BirdEye API client with support for new endpoints"""
    
    # Working API endpoints
    WORKING_ENDPOINTS = [
        # Token price endpoint (confirmed working)
        {
            "name": "token_price",
            "url": "https://public-api.birdeye.so/defi/price",
            "params_key": "address",
            "data_paths": []
        },
        # V2 token endpoint (need to test)
        {
            "name": "token_v2",
            "url": "https://public-api.birdeye.so/v2/token",
            "params_key": "address",
            "data_paths": ["data"]
        },
        # Newer tokens endpoint (need to test)
        {
            "name": "solana_tokens",
            "url": "https://public-api.birdeye.so/defi/tokens/solana",
            "params_key": None,
            "limit_param": "limit",
            "offset_param": "offset",
            "data_paths": ["data", "tokens"]
        }
    ]
    
    def __init__(self, api_key=None):
        """
        Initialize the updated BirdEye client
        
        Args:
            api_key: BirdEye API key (optional, will use env var if not provided)
        """
        # Get API key from argument or environment
        self.api_key = api_key or os.environ.get("BIRDEYE_API_KEY")
        
        if not self.api_key:
            logger.warning("No BirdEye API key provided, requests will likely fail")
        
        # Session management
        self.session = None
        
        # Enhanced rate limiting
        self.last_request_time = 0
        self.min_request_interval = 1.5  # seconds - start more conservatively
        self.daily_request_count = 0
        self.daily_request_limit = 8000  # More conservative limit
        self.last_day = None
        
        # Rate limit window tracking (per minute and per endpoint)
        self.request_timestamps = []
        self.endpoint_timestamps = {}
        self.requests_per_minute = 30  # Max requests per minute
        self.requests_per_endpoint = 10  # Max requests per minute per endpoint
        
        # Retry configuration
        self.max_retries = 3
        self.retry_delay_base = 2
        self.max_retry_delay = 15  # seconds
        
        # Endpoint status tracking
        self.endpoint_success = {}
        self.endpoint_failures = {}
        
        # Metrics
        self.request_count = 0
        self.success_count = 0
        self.error_count = 0
        self.retry_count = 0
    
    async def ensure_session(self) -> ClientSession:
        """
        Ensure an active session exists
        
        Returns:
            Active aiohttp session
        """
        if self.session is None or self.session.closed:
            timeout = ClientTimeout(total=30, connect=10)
            self.session = ClientSession(timeout=timeout)
        
        return self.session
    
    def _make_headers(self) -> Dict[str, str]:
        """
        Create request headers with API key
        
        Returns:
            Headers dictionary
        """
        headers = {
            "User-Agent": f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{random.randint(100, 120)}.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Content-Type": "application/json"
        }
        
        # Add API key header
        if self.api_key:
            headers["X-API-KEY"] = self.api_key
        
        return headers
    
    async def _wait_for_rate_limit(self, endpoint_name: str = "") -> bool:
        """
        Enhanced wait function to respect various rate limits
        
        Args:
            endpoint_name: The name of the endpoint being called
            
        Returns:
            True if request can proceed, False if rate limit exceeded
        """
        now = time.time()
        
        # Check daily limit
        today = time.strftime("%Y-%m-%d")
        if today != self.last_day:
            self.daily_request_count = 0
            self.last_day = today
            # Also clear timestamps older than 24 hours
            self.request_timestamps = [ts for ts in self.request_timestamps if now - ts < 86400]
            for ep in self.endpoint_timestamps:
                self.endpoint_timestamps[ep] = [ts for ts in self.endpoint_timestamps.get(ep, []) if now - ts < 86400]
        
        if self.daily_request_count >= self.daily_request_limit:
            logger.warning(f"Daily request limit of {self.daily_request_limit} exceeded")
            return False
        
        # Remove timestamps older than 1 minute
        minute_ago = now - 60
        self.request_timestamps = [ts for ts in self.request_timestamps if ts > minute_ago]
        
        # Check global rate limit (requests per minute)
        if len(self.request_timestamps) >= self.requests_per_minute:
            wait_time = 60 - (now - self.request_timestamps[0])
            if wait_time > 0:
                logger.warning(f"Rate limit approaching: waiting {wait_time:.2f}s for global rate limit")
                await asyncio.sleep(wait_time + random.uniform(0.1, 1.0))  # Add jitter
                return await self._wait_for_rate_limit(endpoint_name)  # Recursive check after waiting
        
        # Check endpoint-specific rate limit
        if endpoint_name:
            if endpoint_name not in self.endpoint_timestamps:
                self.endpoint_timestamps[endpoint_name] = []
            
            # Clean up old timestamps for this endpoint
            self.endpoint_timestamps[endpoint_name] = [
                ts for ts in self.endpoint_timestamps[endpoint_name] if ts > minute_ago
            ]
            
            # Check if endpoint is rate limited
            if len(self.endpoint_timestamps[endpoint_name]) >= self.requests_per_endpoint:
                wait_time = 60 - (now - self.endpoint_timestamps[endpoint_name][0])
                if wait_time > 0:
                    logger.warning(f"Rate limit approaching: waiting {wait_time:.2f}s for endpoint {endpoint_name}")
                    await asyncio.sleep(wait_time + random.uniform(0.1, 0.5))  # Add jitter
                    return await self._wait_for_rate_limit(endpoint_name)  # Recursive check after waiting
        
        # Respect per-request interval limit
        time_since_last = now - self.last_request_time
        if time_since_last < self.min_request_interval:
            wait_time = self.min_request_interval - time_since_last
            await asyncio.sleep(wait_time + random.uniform(0.05, 0.2))  # Add jitter
        
        # Update tracking
        current_time = time.time()
        self.last_request_time = current_time
        self.daily_request_count += 1
        self.request_timestamps.append(current_time)
        
        if endpoint_name:
            self.endpoint_timestamps.setdefault(endpoint_name, []).append(current_time)
        
        return True
    
    async def _make_request(self, endpoint: Dict, token_address: Optional[str] = None, **kwargs) -> Tuple[bool, Optional[Any]]:
        """
        Make a request to an endpoint with retries
        
        Args:
            endpoint: Endpoint configuration
            token_address: Token address (if applicable)
            **kwargs: Additional parameters
            
        Returns:
            Tuple of (success, response_data)
        """
        endpoint_name = endpoint.get("name", endpoint.get("url"))
        
        # Check if rate limit allows request
        if not await self._wait_for_rate_limit(endpoint_name):
            logger.warning(f"Rate limit prevented request to {endpoint_name}")
            return False, None
        
        # Track metrics
        self.request_count += 1
        
        # Process URL for token-specific endpoints
        url = endpoint["url"]
        if token_address and "/{address}" in url:
            url = url.replace("/{address}", f"/{token_address}")
        
        # Process parameters
        params = {}
        if token_address and endpoint.get("params_key"):
            params[endpoint["params_key"]] = token_address
        
        # Add limit and offset if applicable
        if "limit_param" in endpoint and "limit" in kwargs:
            params[endpoint["limit_param"]] = kwargs["limit"]
        if "offset_param" in endpoint and "offset" in kwargs:
            params[endpoint["offset_param"]] = kwargs["offset"]
        
        # Add additional parameters
        for key, value in kwargs.items():
            if key not in ["limit", "offset"]:
                params[key] = value
        
        # Retry logic
        retry_count = 0
        
        while retry_count <= self.max_retries:
            try:
                # Ensure session
                session = await self.ensure_session()
                
                # Make request
                headers = self._make_headers()
                
                async with session.get(url, params=params, headers=headers, raise_for_status=False) as response:
                    status = response.status
                    
                    # Success
                    if status == 200:
                        try:
                            data = await response.json()
                            
                            # Check for API error in response (sometimes API returns 200 with error)
                            if isinstance(data, dict) and data.get("error"):
                                error_msg = data.get("error") or "Unknown API error"
                                logger.warning(f"API error from {endpoint_name}: {error_msg}")
                                
                                # Record endpoint failure
                                self.endpoint_failures[endpoint_name] = self.endpoint_failures.get(endpoint_name, 0) + 1
                                
                                # Most errors are not retryable, but some might be
                                if "rate limit" in str(error_msg).lower() or "too many requests" in str(error_msg).lower():
                                    # Rate limited with a 200 status - back off
                                    self.min_request_interval = min(10.0, self.min_request_interval * 1.5)
                                    retry_count += 1
                                    await asyncio.sleep(min(self.max_retry_delay, self.retry_delay_base ** retry_count))
                                    continue
                                
                                # Not retryable API error
                                self.error_count += 1
                                return False, None
                            
                            # Extract data using paths if provided
                            if endpoint.get("data_paths"):
                                result = data
                                for path in endpoint["data_paths"]:
                                    if isinstance(result, dict) and path in result:
                                        result = result[path]
                                    elif isinstance(result, list) and isinstance(path, int) and len(result) > path:
                                        result = result[path]
                                    else:
                                        result = None
                                        break
                                
                                # If extraction failed, return the full response
                                if result is None:
                                    logger.debug(f"Could not extract data from {endpoint_name} using paths {endpoint['data_paths']}")
                                    result = data
                                
                                data = result
                            
                            # Record success
                            self.endpoint_success[endpoint_name] = self.endpoint_success.get(endpoint_name, 0) + 1
                            self.success_count += 1
                            
                            # Decrease request interval on success (but not below minimum)
                            self.min_request_interval = max(0.5, self.min_request_interval * 0.9)
                            
                            return True, data
                            
                        except (json.JSONDecodeError, ValueError) as e:
                            logger.warning(f"JSON parsing error from {endpoint_name}: {e}")
                            
                    # Rate limiting
                    elif status == 429:
                        logger.warning(f"Rate limited by {endpoint_name} (retry {retry_count+1}/{self.max_retries})")
                        
                        # Increase request interval
                        self.min_request_interval = min(10.0, self.min_request_interval * 1.5)
                        
                        # Back off
                        retry_delay = min(self.max_retry_delay, self.retry_delay_base ** (retry_count + 1))
                        await asyncio.sleep(retry_delay)
                        
                    # Not found - might be endpoint issue
                    elif status == 404:
                        logger.warning(f"Not found (404) from {endpoint_name} - endpoint may not exist")
                        
                        # Record endpoint failure
                        self.endpoint_failures[endpoint_name] = self.endpoint_failures.get(endpoint_name, 0) + 1
                        
                        # Not worth retrying
                        break
                        
                    # Authentication issue
                    elif status == 401 or status == 403:
                        logger.warning(f"Authentication error ({status}) from {endpoint_name} - check API key")
                        
                        # Record endpoint failure
                        self.endpoint_failures[endpoint_name] = self.endpoint_failures.get(endpoint_name, 0) + 1
                        
                        # Not worth retrying with same credentials
                        break
                        
                    # Server error (retry)
                    elif status >= 500:
                        logger.warning(f"Server error ({status}) from {endpoint_name} (retry {retry_count+1}/{self.max_retries})")
                        
                        # Delay and retry
                        retry_delay = min(self.max_retry_delay, self.retry_delay_base ** retry_count)
                        await asyncio.sleep(retry_delay)
                        
                    # Other error
                    else:
                        logger.warning(f"Error ({status}) from {endpoint_name}")
                        
                        # Record endpoint failure
                        self.endpoint_failures[endpoint_name] = self.endpoint_failures.get(endpoint_name, 0) + 1
                        
                        # Not retryable
                        break
                        
            except asyncio.TimeoutError:
                logger.warning(f"Request timeout for {endpoint_name} (retry {retry_count+1}/{self.max_retries})")
                
            except Exception as e:
                logger.warning(f"Request error for {endpoint_name}: {e}")
                
            # Increment retry counter
            retry_count += 1
            self.retry_count += 1
            
            # Add jitter to retry delay
            retry_delay = min(self.max_retry_delay, self.retry_delay_base ** retry_count)
            jitter = random.uniform(0.75, 1.25)
            await asyncio.sleep(retry_delay * jitter)
        
        # All retries failed
        self.error_count += 1
        return False, None
    
    async def get_token_price(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token price information
        
        Args:
            token_address: Token address
            
        Returns:
            Token price information or None if not found
        """
        # Find price endpoint
        price_endpoint = next((ep for ep in self.WORKING_ENDPOINTS if ep.get("name") == "token_price"), None)
        
        if not price_endpoint:
            logger.error("Price endpoint not configured")
            return None
        
        # Make request
        success, data = await self._make_request(price_endpoint, token_address)
        
        if success:
            return data
        
        return None
    
    async def get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed token information
        
        Args:
            token_address: Token address
            
        Returns:
            Token information or None if not found
        """
        # Try token v2 endpoint first
        token_endpoint = next((ep for ep in self.WORKING_ENDPOINTS if ep.get("name") == "token_v2"), None)
        
        if token_endpoint:
            # Modify URL to include token address
            modified_endpoint = token_endpoint.copy()
            modified_endpoint["url"] = f"{token_endpoint['url']}/{token_address}"
            modified_endpoint["params_key"] = None  # Address already in URL
            
            success, data = await self._make_request(modified_endpoint)
            
            if success:
                return data
        
        # Fall back to price endpoint for minimal info
        price_data = await self.get_token_price(token_address)
        
        if price_data:
            # Add token address to the response
            if isinstance(price_data, dict):
                price_data["address"] = token_address
            return price_data
        
        return None
    
    async def get_new_tokens(self, limit: int = 20, offset: int = 0) -> List[Dict[str, Any]]:
        """
        Get new tokens
        
        Args:
            limit: Maximum number of tokens to return
            offset: Pagination offset
            
        Returns:
            List of token information
        """
        # Try solana tokens endpoint
        tokens_endpoint = next((ep for ep in self.WORKING_ENDPOINTS if ep.get("name") == "solana_tokens"), None)
        
        if not tokens_endpoint:
            logger.error("Tokens endpoint not configured")
            return []
        
        # Make request
        success, data = await self._make_request(
            tokens_endpoint,
            limit=limit,
            offset=offset,
            sort_by="created_at",
            sort_type="desc"  # Newest first
        )
        
        if success and isinstance(data, list):
            return data
        
        if success and isinstance(data, dict) and "tokens" in data:
            return data["tokens"]
        
        return []
    
    async def enrich_token_data(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Enrich token data with price information
        
        Args:
            tokens: List of token dictionaries with 'address' field
            
        Returns:
            Enriched token list
        """
        enriched_tokens = []
        
        for token in tokens:
            address = token.get('address')
            if not address:
                continue
            
            # Copy token to avoid modifying the original
            enriched_token = token.copy()
            
            # Add price information if not already present
            if 'price' not in enriched_token:
                price_info = await self.get_token_price(address)
                
                if price_info:
                    enriched_token['price'] = price_info.get('price', 0)
                    enriched_token['price_change_24h'] = price_info.get('price_change_24h', 0)
                    enriched_token['volume_24h'] = price_info.get('volume_24h', 0)
                    enriched_token['market_cap'] = price_info.get('market_cap', 0)
                    enriched_token['price_source'] = 'birdeye'
            
            enriched_tokens.append(enriched_token)
        
        return enriched_tokens
    
    async def get_trending_tokens(self, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Get trending tokens from BirdEye
        
        Args:
            limit: Maximum number of tokens to return
            
        Returns:
            List of trending token data
        """
        # Trending tokens endpoint is not available in V3, use new tokens instead
        logger.info(f"Getting trending tokens (using new tokens as fallback), limit={limit}")
        return await self.get_new_tokens(limit)
        
    async def get_price_data(self, token_addresses: List[Any]) -> Dict[str, Dict[str, Any]]:
        """
        Get price data for multiple tokens at once
        
        Args:
            token_addresses: List of token addresses
            
        Returns:
            Dictionary mapping token addresses to price data
        """
        result = {}
        logger.info(f"Getting price data for {len(token_addresses)} tokens")
        
        # Find price endpoint for rate limiting identification
        price_endpoint = next((ep for ep in self.WORKING_ENDPOINTS if ep.get("name") == "token_price"), None)
        endpoint_name = price_endpoint.get("name", "token_price") if price_endpoint else "token_price"
        
        # Process in smaller batches with adaptive rate limiting
        batch_size = 10  # Reduced batch size for better rate limit handling
        for i in range(0, len(token_addresses), batch_size):
            batch = token_addresses[i:i+batch_size]
            
            # Process each token in the batch with intelligent delays
            for j, address in enumerate(batch):
                try:
                    # Check rate limits before each request, with endpoint-specific tracking
                    await self._wait_for_rate_limit(endpoint_name)
                    
                    price_data = await self.get_token_price(address)
                    if price_data:
                        result[address] = price_data
                    
                    # Add small adaptive delay within batch based on rate limit state
                    if j < len(batch) - 1:
                        # Calculate delay based on current rate limit state
                        delay = min(1.0, self.min_request_interval * 0.75)
                        # Add jitter to avoid synchronization
                        await asyncio.sleep(delay * random.uniform(0.8, 1.2))
                        
                except Exception as e:
                    logger.error(f"Error getting price data for {address}: {e}")
            
            # Add a larger delay between batches
            if i + batch_size < len(token_addresses):
                # Longer delay between batches with jitter
                batch_delay = min(2.0, self.min_request_interval * 1.5)
                await asyncio.sleep(batch_delay * random.uniform(0.9, 1.1))
                
        logger.info(f"Retrieved price data for {len(result)}/{len(token_addresses)} tokens")
        return result
    
    def get_metrics(self) -> Dict[str, Any]:
        """
        Get client metrics
        
        Returns:
            Metrics dictionary
        """
        success_rate = (self.success_count / self.request_count * 100) if self.request_count > 0 else 0
        
        return {
            "requests": {
                "total": self.request_count,
                "success": self.success_count,
                "error": self.error_count,
                "retry": self.retry_count,
                "success_rate": success_rate,
                "daily_count": self.daily_request_count,
                "daily_limit": self.daily_request_limit
            },
            "rate_limiting": {
                "min_interval": self.min_request_interval
            },
            "endpoints": {
                "success": self.endpoint_success,
                "failures": self.endpoint_failures
            }
        }
    
    async def close(self):
        """Close the client session"""
        if self.session and not self.session.closed:
            await self.session.close()

async def test_client():
    """Test the updated BirdEye client"""
    logger.info("Testing Updated BirdEye Client")
    
    # Initialize client
    client = UpdatedBirdEyeClient()
    
    try:
        # Test with Bonk token
        bonk_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        logger.info(f"Testing with Bonk token: {bonk_address}")
        
        # Test token price
        logger.info("Getting token price...")
        price_info = await client.get_token_price(bonk_address)
        
        if price_info:
            logger.info(f"✅ Got token price: ${price_info.get('price', 'N/A')}")
            logger.info(f"  24h change: {price_info.get('price_change_24h', 'N/A')}%")
        else:
            logger.error("❌ Failed to get token price")
        
        # Test token info
        logger.info("Getting token info...")
        token_info = await client.get_token_info(bonk_address)
        
        if token_info:
            logger.info(f"✅ Got token info")
            logger.info(f"  Data: {json.dumps(token_info, indent=2)[:200]}...")
        else:
            logger.warning("⚠️ Failed to get detailed token info")
        
        # Test new tokens
        logger.info("Getting new tokens...")
        new_tokens = await client.get_new_tokens(limit=5)
        
        if new_tokens:
            logger.info(f"✅ Got {len(new_tokens)} new tokens")
            for i, token in enumerate(new_tokens[:3]):
                logger.info(f"  Token {i+1}: {token.get('symbol', 'Unknown')} ({token.get('address', 'Unknown')[:10]}...)")
        else:
            logger.warning("⚠️ Failed to get new tokens")
        
        # Test enrichment
        logger.info("Testing token enrichment...")
        test_tokens = [
            {"address": bonk_address, "symbol": "BONK", "name": "Bonk"}
        ]
        
        enriched_tokens = await client.enrich_token_data(test_tokens)
        
        if enriched_tokens and len(enriched_tokens) > 0 and 'price' in enriched_tokens[0]:
            logger.info(f"✅ Successfully enriched token data")
            logger.info(f"  Price: ${enriched_tokens[0].get('price', 'N/A')}")
        else:
            logger.warning("⚠️ Failed to enrich token data")
        
        # Get metrics
        metrics = client.get_metrics()
        logger.info(f"Client metrics: {json.dumps(metrics, indent=2)}")
        
        return price_info is not None
    
    finally:
        await client.close()

if __name__ == "__main__":
    import sys
    success = asyncio.run(test_client())
    sys.exit(0 if success else 1)