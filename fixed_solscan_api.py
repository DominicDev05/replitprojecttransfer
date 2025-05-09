#!/usr/bin/env python3
"""
Fixed SolScan API Implementation

This module provides an optimized SolScan API client with:
- Updated API endpoints
- Enhanced error handling
- Proxy support for avoiding IP blocks
- Robust retry logic with exponential backoff
"""

import os
import sys
import time
import json
import random
import asyncio
import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime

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

# Popular user agent strings to rotate through
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15"
]

class FixedSolscanClient:
    """Enhanced SolScan API client with improved reliability"""
    
    # Updated endpoint configurations
    V1_ENDPOINTS = [
        # Regular endpoints
        {
            "name": "token_meta_v1",
            "url": "https://public-api.solscan.io/token/meta",
            "params_key": "tokenAddress",
            "data_paths": ["data", "tokenInfo"],
            "requires_auth": True,
            "auth_type": "header",  # header-based auth
            "auth_header": "token"
        },
        # Updated v1.0 endpoints
        {
            "name": "token_meta_v1_0",
            "url": "https://public-api.solscan.io/v1.0/token/meta",
            "params_key": "tokenAddress",
            "data_paths": ["data", "tokenInfo"],
            "requires_auth": True,
            "auth_type": "header",
            "auth_header": "token"
        },
        # Explorer API
        {
            "name": "explorer_token",
            "url": "https://explorer-api.mainnet-beta.solana.com/address/{token_address}/tokens",
            "params_key": None,
            "data_paths": ["tokens", 0],
            "requires_auth": False
        }
    ]
    
    V2_ENDPOINTS = [
        {
            "name": "token_meta_v2",
            "url": "https://api.solscan.io/v2/token/meta",
            "params_key": "token",
            "data_paths": ["data"],
            "requires_auth": True,
            "auth_type": "bearer"  # Bearer token auth
        },
        {
            "name": "token_holders_v2",
            "url": "https://api.solscan.io/v2/token/holders",
            "params_key": "token",
            "limit_param": "limit",
            "offset_param": "offset",
            "data_paths": ["data", "items"],
            "requires_auth": True,
            "auth_type": "bearer"
        }
    ]
    
    # Fallback to alternative sources
    FALLBACK_ENDPOINTS = [
        # SolanaFM API
        {
            "name": "solanafm_token",
            "url": "https://api.solana.fm/v0/tokens",
            "params_key": "address",
            "data_paths": ["result", "data"],
            "requires_auth": False
        },
        # Helius API
        {
            "name": "helius_token",
            "url": "https://api.helius.xyz/v0/tokens",
            "params_key": "address",
            "data_paths": ["tokens", 0],
            "requires_auth": True,
            "auth_type": "param",
            "auth_param": "api-key",
            "auth_env": "HELIUS_API_KEY"
        }
    ]
    
    def __init__(self, api_key=None, use_proxy=False):
        """
        Initialize the enhanced SolScan client
        
        Args:
            api_key: SolScan API key (optional, will use env var if not provided)
            use_proxy: Whether to use proxy to avoid IP blocks
        """
        # Get API key from argument or environment
        self.api_key = api_key or os.environ.get("SOLSCAN_API_KEY")
        self.use_proxy = use_proxy
        
        # Proxies to use for requests (if enabled)
        if self.use_proxy:
            self.proxies = [
                None,  # Direct connection (default)
                "http://localhost:8118"  # Local proxy (if configured)
            ]
        else:
            self.proxies = [None]  # Only use direct connection
        
        # Session pool
        self.session = None
        
        # Rate limiting and retry logic
        self.last_request_time = 0
        self.min_request_interval = 1.0  # Start conservative
        self.max_retries = 5
        self.retry_delay_base = 2
        self.max_retry_delay = 30  # Maximum 30s backoff
        
        # Endpoint circuit breakers
        self.failed_endpoints = {}
        self.circuit_breaker_threshold = 3
        self.circuit_reset_time = 300  # 5 minutes
        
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
            # Configure timeout (important for preventing hanging requests)
            timeout = ClientTimeout(total=10, connect=5)
            
            # Create session with custom configuration
            connector = aiohttp.TCPConnector(
                limit=10,  # Connection pool size
                ttl_dns_cache=300,  # DNS cache TTL
                ssl=False  # No SSL verification to avoid cert issues
            )
            
            self.session = ClientSession(
                timeout=timeout,
                connector=connector
            )
        
        return self.session
    
    def _get_random_user_agent(self) -> str:
        """
        Get a random user agent from the list
        
        Returns:
            Random user agent string
        """
        return random.choice(USER_AGENTS)
    
    def _make_headers(self, endpoint: Optional[Dict] = None) -> Dict[str, str]:
        """
        Create request headers with auth and anti-blocking measures
        
        Args:
            endpoint: Endpoint configuration
            
        Returns:
            Headers dictionary
        """
        headers = {
            "User-Agent": self._get_random_user_agent(),
            "Accept": "application/json",
            "Origin": "https://solscan.io",
            "Referer": "https://solscan.io/",
            "Cache-Control": "no-cache",
            # Additional headers to look more like a browser
            "Accept-Language": "en-US,en;q=0.9",
            "DNT": "1",  # Do Not Track
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-site",
            "Sec-Ch-Ua": '"Google Chrome";v="119", "Chromium";v="119", "Not?A_Brand";v="24"',
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"Windows"'
        }
        
        # Add authentication if needed
        if endpoint and endpoint.get("requires_auth") and self.api_key:
            auth_type = endpoint.get("auth_type")
            
            if auth_type == "bearer":
                # Bearer token authentication
                headers["Authorization"] = f"Bearer {self.api_key}"
            elif auth_type == "header":
                # Header-based authentication
                auth_header = endpoint.get("auth_header", "token")
                headers[auth_header] = self.api_key
        
        return headers
    
    async def _wait_for_rate_limit(self) -> None:
        """Wait to respect rate limits"""
        now = time.time()
        time_since_last = now - self.last_request_time
        
        if time_since_last < self.min_request_interval:
            await asyncio.sleep(self.min_request_interval - time_since_last)
        
        self.last_request_time = time.time()
    
    def _is_endpoint_circuit_open(self, endpoint_name: str) -> bool:
        """
        Check if circuit breaker is open for an endpoint
        
        Args:
            endpoint_name: Name of the endpoint
            
        Returns:
            True if circuit is open (endpoint should be avoided)
        """
        if endpoint_name not in self.failed_endpoints:
            return False
        
        failures, last_failure_time = self.failed_endpoints[endpoint_name]
        
        # Check if enough time has passed to reset circuit
        if time.time() - last_failure_time > self.circuit_reset_time:
            del self.failed_endpoints[endpoint_name]
            return False
        
        # Open circuit if failures exceed threshold
        return failures >= self.circuit_breaker_threshold
    
    def _record_endpoint_failure(self, endpoint_name: str) -> None:
        """
        Record an endpoint failure for circuit breaker
        
        Args:
            endpoint_name: Name of the endpoint
        """
        now = time.time()
        
        if endpoint_name in self.failed_endpoints:
            failures, _ = self.failed_endpoints[endpoint_name]
            self.failed_endpoints[endpoint_name] = (failures + 1, now)
        else:
            self.failed_endpoints[endpoint_name] = (1, now)
        
        # Log if circuit now open
        if self._is_endpoint_circuit_open(endpoint_name):
            logger.warning(f"Circuit breaker activated for endpoint {endpoint_name} (will be skipped for {self.circuit_reset_time}s)")
    
    def _record_endpoint_success(self, endpoint_name: str) -> None:
        """
        Record an endpoint success for circuit breaker
        
        Args:
            endpoint_name: Name of the endpoint
        """
        # Reset failure count on success
        if endpoint_name in self.failed_endpoints:
            del self.failed_endpoints[endpoint_name]
    
    async def _make_request(self, endpoint: Dict, token_address: str, **kwargs) -> Tuple[bool, Optional[Dict]]:
        """
        Make a request to an endpoint with retries and backoff
        
        Args:
            endpoint: Endpoint configuration
            token_address: Token address
            **kwargs: Additional parameters
            
        Returns:
            Tuple of (success, response_data)
        """
        endpoint_name = endpoint.get("name", endpoint.get("url"))
        
        # Skip if circuit breaker is open
        if self._is_endpoint_circuit_open(endpoint_name):
            logger.debug(f"Skipping endpoint {endpoint_name} (circuit open)")
            return False, None
        
        # Respect rate limits
        await self._wait_for_rate_limit()
        self.request_count += 1
        
        # Select proxy (if enabled)
        proxy = random.choice(self.proxies) if self.use_proxy else None
        
        # Process URL for token address
        url = endpoint["url"]
        if "{token_address}" in url:
            url = url.replace("{token_address}", token_address)
        
        # Process parameters
        params = {}
        if endpoint.get("params_key"):
            params[endpoint["params_key"]] = token_address
        
        # Add additional parameters
        params.update(kwargs)
        
        # Add auth as parameter if needed
        if endpoint.get("requires_auth") and endpoint.get("auth_type") == "param":
            auth_param = endpoint.get("auth_param", "token")
            auth_env = endpoint.get("auth_env")
            
            # Get API key from specific env var if specified
            api_key = os.environ.get(auth_env) if auth_env else self.api_key
            
            if api_key:
                params[auth_param] = api_key
        
        # Attempt with retries
        retry_count = 0
        
        while retry_count <= self.max_retries:
            try:
                # Ensure session
                session = await self.ensure_session()
                
                # Make request
                headers = self._make_headers(endpoint)
                
                async with session.get(
                    url,
                    params=params,
                    headers=headers,
                    proxy=proxy,
                    raise_for_status=False  # Don't raise exceptions for HTTP errors
                ) as response:
                    status = response.status
                    
                    # Success
                    if status == 200:
                        try:
                            data = await response.json()
                            
                            # Extract data using paths
                            if "data_paths" in endpoint:
                                result = data
                                for path in endpoint["data_paths"]:
                                    if isinstance(result, dict) and path in result:
                                        result = result[path]
                                    elif isinstance(result, list) and isinstance(path, int) and len(result) > path:
                                        result = result[path]
                                    else:
                                        result = None
                                        break
                                
                                # If we failed to extract data, return the full response
                                data = result if result is not None else data
                            
                            # Record success
                            self._record_endpoint_success(endpoint_name)
                            self.success_count += 1
                            
                            # Reduce request interval on success (but not below minimum)
                            self.min_request_interval = max(0.5, self.min_request_interval * 0.9)
                            
                            return True, data
                            
                        except (json.JSONDecodeError, ValueError) as e:
                            logger.warning(f"JSON parsing error from {endpoint_name}: {e}")
                    
                    # Rate limiting (handle specifically)
                    elif status == 429:
                        logger.warning(f"Rate limited by {endpoint_name} (retry {retry_count+1}/{self.max_retries})")
                        
                        # Increase request interval on rate limiting
                        self.min_request_interval = min(10.0, self.min_request_interval * 1.5)
                        
                        # Use longer backoff for rate limits
                        retry_delay = min(self.max_retry_delay, self.retry_delay_base ** (retry_count + 1))
                        await asyncio.sleep(retry_delay)
                        
                    # Cloudflare timeouts (handle specifically)
                    elif status in (522, 524):
                        logger.warning(f"Cloudflare timeout ({status}) from {endpoint_name} (retry {retry_count+1}/{self.max_retries})")
                        
                        # Use even longer backoff for Cloudflare issues
                        retry_delay = min(self.max_retry_delay, self.retry_delay_base ** (retry_count + 2))
                        await asyncio.sleep(retry_delay)
                        
                    # Forbidden (auth issue)
                    elif status == 403:
                        logger.warning(f"Forbidden (403) from {endpoint_name} - possible auth or IP issue")
                        
                        # Try a different proxy if available
                        if self.use_proxy and len(self.proxies) > 1:
                            proxy = random.choice([p for p in self.proxies if p != proxy])
                            
                        # Only retry a few times for auth issues
                        if retry_count >= 1:
                            self._record_endpoint_failure(endpoint_name)
                            break
                            
                    # Not found
                    elif status == 404:
                        logger.warning(f"Not found (404) from {endpoint_name} - endpoint may be deprecated")
                        self._record_endpoint_failure(endpoint_name)
                        break
                        
                    # Other server errors
                    elif status >= 500:
                        logger.warning(f"Server error ({status}) from {endpoint_name} (retry {retry_count+1}/{self.max_retries})")
                        
                    # Client errors (not retryable)
                    elif status >= 400:
                        logger.warning(f"Client error ({status}) from {endpoint_name}")
                        self._record_endpoint_failure(endpoint_name)
                        break
                    
                    # Add jitter to retry delay
                    retry_delay = min(self.max_retry_delay, self.retry_delay_base ** retry_count)
                    jitter = random.uniform(0.75, 1.25)
                    await asyncio.sleep(retry_delay * jitter)
                    
            except asyncio.TimeoutError:
                logger.warning(f"Request timeout for {endpoint_name} (retry {retry_count+1}/{self.max_retries})")
                
            except Exception as e:
                logger.warning(f"Request error for {endpoint_name}: {e}")
                
            # Increment retry counter
            retry_count += 1
            self.retry_count += 1
        
        # All retries failed
        self.error_count += 1
        return False, None
    
    async def get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token information using the best available endpoint
        
        Args:
            token_address: Token address
            
        Returns:
            Token information or None if not found
        """
        # Try all endpoint groups in sequence
        for endpoint_group in [self.V2_ENDPOINTS, self.V1_ENDPOINTS, self.FALLBACK_ENDPOINTS]:
            for endpoint in endpoint_group:
                success, data = await self._make_request(endpoint, token_address)
                
                if success and data:
                    # Normalize response
                    normalized = self._normalize_token_data(data, token_address)
                    return normalized
        
        logger.warning(f"Failed to get token info for {token_address} from all endpoints")
        return None
    
    async def get_token_holders(self, token_address: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get token holders
        
        Args:
            token_address: Token address
            limit: Maximum number of holders to return
            
        Returns:
            List of token holders
        """
        # Find holder-specific endpoints
        holder_endpoints = [
            # V2 endpoint
            next((ep for ep in self.V2_ENDPOINTS if ep.get("name") == "token_holders_v2"), None)
        ]
        
        # Add fallback holder endpoints
        holder_fallbacks = [
            {
                "name": "holders_v1",
                "url": "https://public-api.solscan.io/token/holders",
                "params_key": "tokenAddress",
                "limit_param": "limit",
                "offset_param": "offset",
                "data_paths": [],
                "requires_auth": True,
                "auth_type": "header",
                "auth_header": "token"
            }
        ]
        
        # Combine endpoints
        holder_endpoints = [ep for ep in holder_endpoints if ep] + holder_fallbacks
        
        # Try each endpoint
        for endpoint in holder_endpoints:
            # Add limit and offset parameters
            kwargs = {}
            if "limit_param" in endpoint:
                kwargs[endpoint["limit_param"]] = limit
            if "offset_param" in endpoint:
                kwargs[endpoint["offset_param"]] = 0
                
            success, data = await self._make_request(endpoint, token_address, **kwargs)
            
            if success and data:
                # Normalize response
                if isinstance(data, list):
                    return self._normalize_holders(data, token_address)
                elif isinstance(data, dict) and "items" in data:
                    return self._normalize_holders(data["items"], token_address)
                    
        # Try getting holders from SolanaFM as fallback
        for endpoint in self.FALLBACK_ENDPOINTS:
            if "solanafm" in endpoint.get("name", ""):
                # Adjust URL for holders
                holder_endpoint = endpoint.copy()
                holder_endpoint["url"] = f"https://api.solana.fm/v0/tokens/{token_address}/holders"
                holder_endpoint["params_key"] = None
                holder_endpoint["data_paths"] = ["result", "data"]
                
                # Make request
                success, data = await self._make_request(holder_endpoint, token_address, limit=limit)
                
                if success and data:
                    return self._normalize_holders(data, token_address)
        
        logger.warning(f"Failed to get holders for {token_address}")
        return []
    
    def _normalize_token_data(self, data: Any, token_address: str) -> Dict[str, Any]:
        """
        Normalize token data from different sources
        
        Args:
            data: Raw token data
            token_address: Token address
            
        Returns:
            Normalized token data
        """
        # Handle various data formats
        if isinstance(data, list) and len(data) > 0:
            data = data[0]
        
        if not isinstance(data, dict):
            return {
                "address": token_address,
                "symbol": "UNKNOWN",
                "name": "Unknown Token",
                "decimals": 9
            }
        
        # Extract common fields with fallbacks
        symbol = data.get("symbol", data.get("tokenSymbol", "UNKNOWN"))
        name = data.get("name", data.get("tokenName", data.get("displayName", "Unknown Token")))
        decimals = data.get("decimals", 9)
        
        # Extract extended data if available
        supply = data.get("supply", data.get("totalSupply", 0))
        holder_count = data.get("holderCount", data.get("holders", 0))
        verified = data.get("verified", False)
        
        return {
            "address": token_address,
            "symbol": symbol,
            "name": name,
            "decimals": decimals,
            "supply": supply,
            "holder_count": holder_count,
            "verified": verified
        }
    
    def _normalize_holders(self, holders: List[Dict], token_address: str) -> List[Dict[str, Any]]:
        """
        Normalize holder data
        
        Args:
            holders: Raw holder data
            token_address: Token address
            
        Returns:
            Normalized holder data
        """
        normalized = []
        
        for holder in holders:
            if not isinstance(holder, dict):
                continue
                
            # Extract data with multiple possible field names
            address = holder.get("address", holder.get("owner", holder.get("account", "Unknown")))
            amount = holder.get("amount", holder.get("balance", holder.get("lamports", 0)))
            percentage = holder.get("percentage", holder.get("share", 0))
            
            # Try to convert percentage to float
            try:
                percentage = float(percentage)
            except (ValueError, TypeError):
                percentage = 0
            
            normalized.append({
                "address": address,
                "amount": amount,
                "percentage": percentage
            })
        
        # Sort by percentage (highest first)
        normalized.sort(key=lambda h: h["percentage"], reverse=True)
        
        return normalized
    
    async def verify_token(self, token_address: str) -> Dict[str, Any]:
        """
        Verify a token and collect its information
        
        Args:
            token_address: Token address
            
        Returns:
            Token verification result
        """
        # Default verification result
        result = {
            "address": token_address,
            "verified": False,
            "name": None,
            "symbol": None,
            "decimals": None,
            "supply": None,
            "holder_count": None,
            "top_holder_percentage": None,
            "error": None
        }
        
        # Get token metadata
        info = await self.get_token_info(token_address)
        
        if not info:
            result["error"] = "Failed to get token information"
            return result
        
        # Update result with metadata
        result.update({
            "verified": info.get("verified", False),
            "name": info.get("name"),
            "symbol": info.get("symbol"),
            "decimals": info.get("decimals"),
            "supply": info.get("supply"),
            "holder_count": info.get("holder_count")
        })
        
        # Get token holders
        holders = await self.get_token_holders(token_address, limit=5)
        
        if holders and len(holders) > 0:
            # Calculate top holder percentage
            top_holder = max(holders, key=lambda h: h.get("percentage", 0))
            result["top_holder_percentage"] = top_holder.get("percentage", 0)
        
        return result
    
    def get_metrics(self) -> Dict[str, Any]:
        """
        Get metrics about the client
        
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
                "success_rate": success_rate
            },
            "rate_limiting": {
                "min_interval": self.min_request_interval
            },
            "circuit_breaker": {
                "open_circuits": list(self.failed_endpoints.keys())
            }
        }
    
    async def close(self):
        """Close the client session"""
        if self.session and not self.session.closed:
            await self.session.close()

async def test_client():
    """Test the fixed SolScan client"""
    logger.info("Testing Fixed SolScan Client")
    
    # Initialize client
    client = FixedSolscanClient(use_proxy=False)
    
    try:
        # Test with Wrapped SOL
        sol_address = "So11111111111111111111111111111111111111112"
        logger.info(f"Testing with Wrapped SOL: {sol_address}")
        
        # Test token info
        logger.info("Getting token info...")
        info = await client.get_token_info(sol_address)
        
        if info:
            logger.info(f"✅ Got token info: {info.get('name')} ({info.get('symbol')})")
        else:
            logger.error("❌ Failed to get token info")
        
        # Test holders
        logger.info("Getting token holders...")
        holders = await client.get_token_holders(sol_address, limit=3)
        
        if holders:
            logger.info(f"✅ Got {len(holders)} holders")
            for i, holder in enumerate(holders[:3]):
                logger.info(f"  Holder {i+1}: {holder.get('address')[:10]}... ({holder.get('percentage')}%)")
        else:
            logger.warning("⚠️ Failed to get holders")
        
        # Test verification
        logger.info("Verifying token...")
        verification = await client.verify_token(sol_address)
        
        if "error" not in verification or not verification["error"]:
            logger.info(f"✅ Verification successful")
            logger.info(f"  Name: {verification.get('name')}")
            logger.info(f"  Symbol: {verification.get('symbol')}")
            logger.info(f"  Verified: {verification.get('verified')}")
            logger.info(f"  Top holder: {verification.get('top_holder_percentage')}%")
        else:
            logger.error(f"❌ Verification failed: {verification.get('error')}")
        
        # Get metrics
        metrics = client.get_metrics()
        logger.info(f"Client metrics: {json.dumps(metrics, indent=2)}")
        
        return info is not None
    
    finally:
        await client.close()

if __name__ == "__main__":
    import sys
    success = asyncio.run(test_client())
    sys.exit(0 if success else 1)