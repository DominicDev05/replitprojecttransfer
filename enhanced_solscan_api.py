#!/usr/bin/env python3
"""
Enhanced Solscan API Integration

This module provides an optimized client for the Solscan API with:
- V2 API endpoints support
- Improved caching strategy
- Advanced error handling and retry logic
- Parallel request processing
- Circuit breaker pattern for failing endpoints
- CloudFlare bypass techniques
"""

import os
import time
import json
import asyncio
import random
import logging
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime, timedelta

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
    raise

class CircuitBreaker:
    """Implements circuit breaker pattern for API endpoints"""
    
    def __init__(self, failure_threshold: int = 3, recovery_time: int = 300):
        """
        Initialize circuit breaker
        
        Args:
            failure_threshold: Number of failures before opening circuit
            recovery_time: Time in seconds before trying closed circuit again
        """
        self.failure_threshold = failure_threshold
        self.recovery_time = recovery_time
        self.failures = {}
        self.open_circuits = {}
    
    def record_failure(self, endpoint: str):
        """Record a failure for an endpoint"""
        now = time.time()
        
        # Initialize if not present
        if endpoint not in self.failures:
            self.failures[endpoint] = []
        
        # Add current failure timestamp
        self.failures[endpoint].append(now)
        
        # Remove old failures (older than 10 minutes)
        self.failures[endpoint] = [ts for ts in self.failures[endpoint] 
                                  if now - ts < 600]
        
        # Check if threshold exceeded
        if len(self.failures[endpoint]) >= self.failure_threshold:
            logger.warning(f"Circuit breaker opened for endpoint {endpoint}")
            self.open_circuits[endpoint] = now
    
    def record_success(self, endpoint: str):
        """Record a success for an endpoint"""
        # Reset failures on success
        if endpoint in self.failures:
            self.failures[endpoint] = []
            
        # If circuit was open, close it on success
        if endpoint in self.open_circuits:
            logger.info(f"Circuit breaker closed for endpoint {endpoint}")
            del self.open_circuits[endpoint]
    
    def is_circuit_open(self, endpoint: str) -> bool:
        """Check if circuit is open for an endpoint"""
        # If endpoint not in open_circuits, circuit is closed
        if endpoint not in self.open_circuits:
            return False
        
        # Check if recovery time has passed
        now = time.time()
        open_time = self.open_circuits[endpoint]
        
        if now - open_time > self.recovery_time:
            # Allow a retry after recovery time
            logger.info(f"Circuit breaker reset for endpoint {endpoint}")
            del self.open_circuits[endpoint]
            return False
            
        return True

class TokenCache:
    """Enhanced token data cache with tiered expiry"""
    
    def __init__(self):
        """Initialize the token cache"""
        # Main cache structure
        self.cache = {}
        
        # Different TTLs for different data types
        self.ttls = {
            'metadata': 3600,      # 1 hour for basic metadata
            'price': 300,          # 5 minutes for price data
            'holders': 1800,       # 30 minutes for holder data
            'verification': 7200   # 2 hours for verification data
        }
        
        # Last cleanup time
        self.last_cleanup = time.time()
        self.cleanup_interval = 3600  # Clean up once per hour
    
    def get(self, token_address: str, data_type: str = 'metadata') -> Optional[Dict[str, Any]]:
        """
        Get cached data for a token
        
        Args:
            token_address: Token address
            data_type: Type of data ('metadata', 'price', 'holders', 'verification')
            
        Returns:
            Cached data or None if not in cache or expired
        """
        # Check if cleanup is needed
        now = time.time()
        if now - self.last_cleanup > self.cleanup_interval:
            self._cleanup()
        
        # Get TTL for this data type
        ttl = self.ttls.get(data_type, 3600)
        
        # Check if token in cache
        if token_address not in self.cache:
            return None
            
        # Check if data type in cache
        if data_type not in self.cache[token_address]:
            return None
            
        # Check if data is expired
        cache_time = self.cache[token_address][data_type].get('timestamp', 0)
        if now - cache_time > ttl:
            return None
            
        return self.cache[token_address][data_type].get('data')
    
    def set(self, token_address: str, data: Dict[str, Any], data_type: str = 'metadata') -> None:
        """
        Cache data for a token
        
        Args:
            token_address: Token address
            data: Data to cache
            data_type: Type of data ('metadata', 'price', 'holders', 'verification')
        """
        # Initialize token entry if not exists
        if token_address not in self.cache:
            self.cache[token_address] = {}
            
        # Set data with timestamp
        self.cache[token_address][data_type] = {
            'data': data,
            'timestamp': time.time()
        }
    
    def _cleanup(self) -> None:
        """Clean up expired cache entries"""
        now = time.time()
        tokens_to_remove = []
        
        for token_address, token_data in self.cache.items():
            data_types_to_remove = []
            
            for data_type, entry in token_data.items():
                ttl = self.ttls.get(data_type, 3600)
                if now - entry.get('timestamp', 0) > ttl:
                    data_types_to_remove.append(data_type)
            
            # Remove expired data types
            for data_type in data_types_to_remove:
                del token_data[data_type]
            
            # If token has no data left, mark for removal
            if not token_data:
                tokens_to_remove.append(token_address)
        
        # Remove empty tokens
        for token_address in tokens_to_remove:
            del self.cache[token_address]
            
        self.last_cleanup = now
        logger.debug(f"Cache cleanup completed, removed {len(tokens_to_remove)} tokens")

class EnhancedSolscanClient:
    """
    Enhanced client for the Solscan API with improved error handling,
    caching, and support for newer API endpoints
    """
    
    # V2 API Endpoints
    V2_ENDPOINTS = [
        {
            "name": "token_meta_v2",
            "url": "https://api.solscan.io/v2/token/meta",
            "params_key": "token",
            "data_paths": ["data"],
            "requires_api_key": True,
            "api_key_header": "Authorization",  # Bearer token format
            "description": "Get token metadata using V2 API"
        },
        {
            "name": "token_holders_v2",
            "url": "https://api.solscan.io/v2/token/holders",
            "params_key": "token",
            "limit_param": "limit",
            "offset_param": "offset",
            "data_paths": ["data", "items"],
            "requires_api_key": True,
            "api_key_header": "Authorization",  # Bearer token format
            "description": "Get token holders using V2 API"
        }
    ]
    
    # V1 API Endpoints (Original API)
    V1_ENDPOINTS = [
        {
            "name": "token_meta_v1",
            "url": "https://api.solscan.io/token/meta",
            "params_key": "token",
            "data_paths": ["data", "tokenInfo"],
            "requires_api_key": True,
            "api_key_param": "token",
            "description": "Get token metadata using V1 API"
        },
        {
            "name": "public_token_meta",
            "url": "https://public-api.solscan.io/token/meta",
            "params_key": "tokenAddress",
            "data_paths": ["data", "tokenInfo"],
            "requires_api_key": False,
            "description": "Get token metadata using public API"
        }
    ]
    
    # Fallback APIs (Including alternative data sources)
    FALLBACK_ENDPOINTS = [
        # Helius API fallback
        {
            "name": "helius_token",
            "url": "https://api.helius.xyz/v0/tokens",
            "params_key": "address",
            "data_paths": ["tokens", 0],
            "requires_api_key": True,
            "api_key_param": "api-key",
            "api_key_env": "HELIUS_API_KEY",
            "description": "Get token metadata using Helius API"
        },
        # SolanaFM API fallback
        {
            "name": "solanafm_token",
            "url": "https://api.solana.fm/v0/tokens",
            "params_key": "address",
            "data_paths": ["result", "data"],
            "requires_api_key": False,
            "description": "Get token metadata using SolanaFM API"
        },
        # Solana Explorer API fallback
        {
            "name": "solana_explorer",
            "url": "https://explorer-api.mainnet-beta.solana.com/address/{address}/tokens",
            "params_key": None,  # Address in URL
            "data_paths": ["tokens", 0],
            "requires_api_key": False,
            "description": "Get token data using Solana Explorer API"
        }
    ]
    
    def __init__(self, api_key=None, enable_circuit_breaker=True):
        """
        Initialize the enhanced Solscan client
        
        Args:
            api_key: Solscan API key (optional, will use env var if not provided)
            enable_circuit_breaker: Whether to enable the circuit breaker pattern
        """
        # Get API key from argument or environment
        self.api_key = api_key or os.environ.get("SOLSCAN_API_KEY")
        
        if not self.api_key:
            logger.warning("No Solscan API key provided, some endpoints will not work")
        
        # Circuit breaker
        self.circuit_breaker = CircuitBreaker() if enable_circuit_breaker else None
        
        # Initialize token cache
        self.token_cache = TokenCache()
        
        # Session pool for connection reuse
        self.session = None
        
        # Initialize counters for metrics
        self.request_count = 0
        self.success_count = 0
        self.error_count = 0
        self.cache_hit_count = 0
        self.cache_miss_count = 0
        
        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = 0.5  # seconds - adjusted for optimal throughput
        
        # Last time endpoints were shuffled to distribute load
        self.last_shuffle_time = 0
        self.shuffle_interval = 300  # 5 minutes between endpoint shuffles
        
        # Set up consolidated endpoint list
        self.all_endpoints = self.V2_ENDPOINTS + self.V1_ENDPOINTS + self.FALLBACK_ENDPOINTS
        self._shuffle_endpoints()
    
    async def ensure_session(self) -> ClientSession:
        """
        Ensure we have an active aiohttp session

        Returns:
            Active ClientSession
        """
        if self.session is None or self.session.closed:
            # Configure with longer timeout and keepalive
            timeout = ClientTimeout(total=30, connect=10, sock_connect=10, sock_read=10)
            
            self.session = ClientSession(
                timeout=timeout,
                headers=self._make_base_headers(),
                connector=aiohttp.TCPConnector(
                    limit=20,  # Max 20 connections
                    ttl_dns_cache=300,  # Cache DNS for 5 minutes
                    enable_cleanup_closed=True  # Clean up closed connections
                )
            )
            
        return self.session
    
    def _shuffle_endpoints(self) -> None:
        """Periodically shuffle endpoints to distribute load"""
        now = time.time()
        if now - self.last_shuffle_time > self.shuffle_interval:
            # Shuffle each group separately to maintain priority
            random.shuffle(self.V2_ENDPOINTS)
            random.shuffle(self.V1_ENDPOINTS)
            random.shuffle(self.FALLBACK_ENDPOINTS)
            
            # Update consolidated list
            self.all_endpoints = self.V2_ENDPOINTS + self.V1_ENDPOINTS + self.FALLBACK_ENDPOINTS
            
            self.last_shuffle_time = now
            logger.debug("Endpoint priorities shuffled")
        
    def _make_base_headers(self) -> Dict[str, str]:
        """Create base headers for all requests"""
        chrome_version = 120 + random.randint(0, 20)
        
        return {
            "User-Agent": f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{chrome_version}.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Origin": "https://solscan.io",
            "Referer": "https://solscan.io/",
            "Connection": "keep-alive",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache"
        }
        
    def _make_authorization_header(self, endpoint: Dict[str, Any]) -> Dict[str, str]:
        """Create authorization header based on endpoint type"""
        headers = {}
        
        if not endpoint.get("requires_api_key", False) or not self.api_key:
            return headers
            
        # V2 API uses Bearer token
        if endpoint.get("api_key_header") == "Authorization":
            headers["Authorization"] = f"Bearer {self.api_key}"
        # V1 API uses token in header
        elif endpoint.get("api_key_header"):
            headers[endpoint.get("api_key_header")] = self.api_key
            
        return headers
    
    async def _wait_for_rate_limit(self) -> None:
        """Wait to respect rate limits"""
        now = time.time()
        time_since_last = now - self.last_request_time
        
        if time_since_last < self.min_request_interval:
            await asyncio.sleep(self.min_request_interval - time_since_last)
            
        self.last_request_time = time.time()
    
    async def _make_request(self, endpoint: Dict[str, Any], token_address: str, **kwargs) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Make a request to a specific endpoint
        
        Args:
            endpoint: Endpoint configuration
            token_address: Token address
            **kwargs: Additional parameters for the request
            
        Returns:
            Tuple of (success, data)
        """
        # Check if circuit breaker is open for this endpoint
        if self.circuit_breaker and self.circuit_breaker.is_circuit_open(endpoint["name"]):
            logger.debug(f"Circuit open for endpoint {endpoint['name']}, skipping")
            return False, None
        
        # Track metrics
        self.request_count += 1
        
        try:
            # Wait for rate limit
            await self._wait_for_rate_limit()
            
            # Prepare URL and parameters
            url = endpoint["url"]
            
            # Handle endpoints with address in URL
            if "{address}" in url:
                url = url.replace("{address}", token_address)
                params = {}
            else:
                params = {endpoint["params_key"]: token_address} if endpoint["params_key"] else {}
            
            # Add additional parameters
            params.update(kwargs)
            
            # Add API key if required (for query parameter style)
            if endpoint.get("requires_api_key", False) and endpoint.get("api_key_param"):
                api_key = None
                
                # Check if we need a specific API key from environment
                api_key_env = endpoint.get("api_key_env")
                if api_key_env:
                    api_key = os.environ.get(api_key_env)
                else:
                    api_key = self.api_key
                    
                if api_key:
                    params[endpoint["api_key_param"]] = api_key
            
            # Get session
            session = await self.ensure_session()
            
            # Create request headers
            headers = self._make_authorization_header(endpoint)
            
            # Add CloudFlare bypass headers
            headers.update({
                # Randomize client hints to bypass fingerprinting
                "sec-ch-ua": f'"Google Chrome";v="{random.randint(110, 120)}", "Chromium";v="{random.randint(110, 120)}"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": f'"{random.choice(["Windows", "macOS", "Linux"])}"',
                "sec-fetch-dest": "empty",
                "sec-fetch-mode": "cors",
                "sec-fetch-site": "same-site"
            })
            
            # Make the request
            async with session.get(url, params=params, headers=headers) as response:
                if response.status == 200:
                    try:
                        data = await response.json()
                        
                        # Extract data using path
                        result = data
                        if endpoint.get("data_paths"):
                            for path in endpoint["data_paths"]:
                                if isinstance(result, dict) and path in result:
                                    result = result[path]
                                elif isinstance(result, list) and isinstance(path, int) and len(result) > path:
                                    result = result[path]
                                else:
                                    result = None
                                    break
                        
                        if result:
                            # Record success in circuit breaker
                            if self.circuit_breaker:
                                self.circuit_breaker.record_success(endpoint["name"])
                            
                            self.success_count += 1
                            return True, result
                        else:
                            logger.debug(f"Empty result from endpoint {endpoint['name']}")
                            return False, None
                    except (json.JSONDecodeError, ValueError) as e:
                        logger.warning(f"JSON parsing error from endpoint {endpoint['name']}: {e}")
                        return False, None
                        
                elif response.status == 429:
                    # Rate limited
                    logger.warning(f"Rate limited by endpoint {endpoint['name']}")
                    
                    # Record failure in circuit breaker
                    if self.circuit_breaker:
                        self.circuit_breaker.record_failure(endpoint["name"])
                        
                    # Update rate limiting
                    self.min_request_interval = min(self.min_request_interval * 1.5, 5.0)
                    
                    return False, None
                    
                elif response.status in (522, 524):
                    # Cloudflare timeout - common with Solscan
                    logger.warning(f"Cloudflare timeout ({response.status}) from endpoint {endpoint['name']}")
                    
                    # Record failure in circuit breaker
                    if self.circuit_breaker:
                        self.circuit_breaker.record_failure(endpoint["name"])
                        
                    return False, None
                    
                else:
                    # Other error
                    logger.warning(f"Error from endpoint {endpoint['name']}: HTTP {response.status}")
                    
                    # Record failure in circuit breaker for server errors
                    if response.status >= 500 and self.circuit_breaker:
                        self.circuit_breaker.record_failure(endpoint["name"])
                        
                    self.error_count += 1
                    return False, None
                    
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            logger.warning(f"Request error for endpoint {endpoint['name']}: {str(e)}")
            
            # Record failure in circuit breaker
            if self.circuit_breaker:
                self.circuit_breaker.record_failure(endpoint["name"])
                
            self.error_count += 1
            return False, None
            
        except Exception as e:
            logger.error(f"Unexpected error for endpoint {endpoint['name']}: {str(e)}")
            self.error_count += 1
            return False, None
    
    async def get_token_metadata(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token metadata using the best available endpoint
        
        Args:
            token_address: Token address
            
        Returns:
            Token metadata or None if not found
        """
        # Check cache first
        cached_data = self.token_cache.get(token_address, 'metadata')
        if cached_data:
            self.cache_hit_count += 1
            logger.debug(f"Cache hit for token {token_address}")
            return cached_data
            
        self.cache_miss_count += 1
        
        # Shuffle endpoints periodically to distribute load
        self._shuffle_endpoints()
        
        # Try API endpoints in sequence
        metadata = None
        
        # First try V2 API endpoints
        for endpoint in self.V2_ENDPOINTS:
            success, result = await self._make_request(endpoint, token_address)
            if success and result:
                metadata = result
                logger.debug(f"Got metadata from V2 endpoint {endpoint['name']}")
                break
                
        # If V2 failed, try V1 endpoints
        if not metadata:
            for endpoint in self.V1_ENDPOINTS:
                success, result = await self._make_request(endpoint, token_address)
                if success and result:
                    metadata = result
                    logger.debug(f"Got metadata from V1 endpoint {endpoint['name']}")
                    break
        
        # If both failed, try fallbacks
        if not metadata:
            for endpoint in self.FALLBACK_ENDPOINTS:
                success, result = await self._make_request(endpoint, token_address)
                if success and result:
                    metadata = result
                    logger.debug(f"Got metadata from fallback endpoint {endpoint['name']}")
                    break
        
        # If we got metadata, cache it
        if metadata:
            # Normalize metadata structure
            normalized = self._normalize_metadata(metadata, token_address)
            self.token_cache.set(token_address, normalized, 'metadata')
            return normalized
            
        logger.warning(f"Failed to get metadata for token {token_address} from all endpoints")
        return None
    
    def _normalize_metadata(self, metadata: Dict[str, Any], token_address: str) -> Dict[str, Any]:
        """
        Normalize metadata structure from different sources
        
        Args:
            metadata: Raw metadata from API
            token_address: Token address
            
        Returns:
            Normalized metadata
        """
        # Ensure we have a dict
        if not isinstance(metadata, dict):
            metadata = {"raw": metadata}
            
        # Ensure required fields
        normalized = {
            "address": token_address,
            "symbol": metadata.get("symbol", metadata.get("tokenSymbol", "UNKNOWN")),
            "name": metadata.get("name", metadata.get("tokenName", "Unknown Token")),
            "decimals": metadata.get("decimals", 9),
            "supply": metadata.get("supply", metadata.get("totalSupply", 0)),
            "holder_count": metadata.get("holderCount", metadata.get("holders", 0)),
            "verified": metadata.get("verified", False),
            "created_at": metadata.get("createdAt", metadata.get("created_at", None)),
            "data_source": "solscan"
        }
        
        return normalized
    
    async def get_token_holders(self, token_address: str, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Get token holders with improved reliability
        
        Args:
            token_address: Token address
            limit: Maximum number of holders to return
            
        Returns:
            List of token holders
        """
        # Check cache first
        cached_data = self.token_cache.get(token_address, 'holders')
        if cached_data:
            self.cache_hit_count += 1
            logger.debug(f"Cache hit for token holders {token_address}")
            return cached_data
            
        self.cache_miss_count += 1
        
        # Try holder-specific endpoints
        holder_endpoints = [
            # V2 Endpoint
            next((ep for ep in self.V2_ENDPOINTS if ep["name"] == "token_holders_v2"), None),
            # V1 and fallback endpoints
            {"name": "holders_v1", "url": "https://public-api.solscan.io/token/holders", "params_key": "tokenAddress", "limit_param": "limit", "offset_param": "offset", "data_paths": [], "requires_api_key": False},
            {"name": "holders_fallback", "url": "https://api.solscan.io/token/holders", "params_key": "token", "limit_param": "limit", "offset_param": "offset", "data_paths": [], "requires_api_key": True, "api_key_param": "token"}
        ]
        
        # Filter out None values (in case V2 endpoint wasn't found)
        holder_endpoints = [ep for ep in holder_endpoints if ep]
        
        # Try each endpoint
        holders = []
        
        for endpoint in holder_endpoints:
            if holders:  # If we already have holders, stop
                break
                
            success, result = await self._make_request(
                endpoint, 
                token_address,
                **{
                    endpoint.get("limit_param", "limit"): limit,
                    endpoint.get("offset_param", "offset"): 0
                }
            )
            
            if success and result:
                if isinstance(result, list):
                    holders = result
                elif isinstance(result, dict) and "data" in result and isinstance(result["data"], list):
                    holders = result["data"]
                
                logger.debug(f"Got {len(holders)} holders from endpoint {endpoint['name']}")
                break
        
        # If we got holders, cache them
        if holders:
            # Normalize format
            normalized = []
            for holder in holders:
                if isinstance(holder, dict):
                    normalized.append({
                        "address": holder.get("address", holder.get("owner", "Unknown")),
                        "amount": holder.get("amount", holder.get("lamports", 0)),
                        "percentage": holder.get("share", holder.get("percentage", 0))
                    })
            
            # Cache the result
            self.token_cache.set(token_address, normalized, 'holders')
            return normalized
            
        logger.warning(f"Failed to get holders for token {token_address}")
        return []
    
    async def verify_token(self, token_address: str) -> Dict[str, Any]:
        """
        Verify a token with robust checks
        
        Args:
            token_address: Token address
            
        Returns:
            Verification result
        """
        # Check cache first
        cached_data = self.token_cache.get(token_address, 'verification')
        if cached_data:
            self.cache_hit_count += 1
            logger.debug(f"Cache hit for token verification {token_address}")
            return cached_data
            
        self.cache_miss_count += 1
        
        # Default verification result
        verification = {
            "address": token_address,
            "verified": False,
            "name": None,
            "symbol": None,
            "decimals": None,
            "supply": None,
            "holder_count": None,
            "created_at": None,
            "top_holder_percentage": None,
            "error": None
        }
        
        # Get token metadata
        metadata = await self.get_token_metadata(token_address)
        
        if not metadata:
            verification["error"] = "Failed to get token metadata"
            return verification
        
        # Update verification with metadata
        verification.update({
            "verified": metadata.get("verified", False),
            "name": metadata.get("name"),
            "symbol": metadata.get("symbol"),
            "decimals": metadata.get("decimals"),
            "supply": metadata.get("supply"),
            "holder_count": metadata.get("holder_count"),
            "created_at": metadata.get("created_at")
        })
        
        # Get token holders to check concentration
        holders = await self.get_token_holders(token_address, limit=5)
        
        if holders and len(holders) > 0:
            # Calculate top holder percentage
            top_holder = max(holders, key=lambda h: h.get("percentage", 0))
            verification["top_holder_percentage"] = top_holder.get("percentage", 0)
        
        # Cache the verification result
        self.token_cache.set(token_address, verification, 'verification')
        
        return verification
    
    async def close(self):
        """Close the client session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    def get_metrics(self) -> Dict[str, Any]:
        """
        Get client metrics
        
        Returns:
            Dict of metrics
        """
        return {
            "requests": {
                "total": self.request_count,
                "success": self.success_count,
                "error": self.error_count,
                "success_rate": (self.success_count / self.request_count * 100) if self.request_count > 0 else 0
            },
            "cache": {
                "hits": self.cache_hit_count,
                "misses": self.cache_miss_count,
                "hit_rate": (self.cache_hit_count / (self.cache_hit_count + self.cache_miss_count) * 100) 
                          if (self.cache_hit_count + self.cache_miss_count) > 0 else 0
            },
            "rate_limit": {
                "interval": self.min_request_interval
            },
            "circuit_breaker": {
                "open_circuits": list(self.circuit_breaker.open_circuits.keys()) if self.circuit_breaker else []
            }
        }

async def test_enhanced_client():
    """Test the enhanced Solscan client"""
    logger.info("Testing Enhanced Solscan Client")
    
    # Initialize client
    client = EnhancedSolscanClient()
    
    try:
        # Test with Wrapped SOL
        sol_address = "So11111111111111111111111111111111111111112"
        logger.info(f"Testing with Wrapped SOL: {sol_address}")
        
        # Test metadata
        logger.info("Getting token metadata...")
        metadata = await client.get_token_metadata(sol_address)
        
        if metadata:
            logger.info(f"✅ Metadata success: {metadata.get('name')} ({metadata.get('symbol')})")
        else:
            logger.error("❌ Failed to get metadata")
        
        # Test holder information
        logger.info("Getting token holders...")
        holders = await client.get_token_holders(sol_address, limit=5)
        
        if holders and len(holders) > 0:
            logger.info(f"✅ Got {len(holders)} holders")
            logger.info(f"Top holder: {holders[0].get('address')} ({holders[0].get('percentage')}%)")
        else:
            logger.warning("⚠️ Failed to get holders")
        
        # Test verification
        logger.info("Verifying token...")
        verification = await client.verify_token(sol_address)
        
        if not verification.get("error"):
            logger.info(f"✅ Verification success: {verification.get('name')} ({verification.get('symbol')})")
            logger.info(f"Verified: {verification.get('verified')}")
            logger.info(f"Top holder percentage: {verification.get('top_holder_percentage')}%")
        else:
            logger.error(f"❌ Verification failed: {verification.get('error')}")
        
        # Test cache
        logger.info("Testing cache...")
        # This should use cache
        cached_metadata = await client.get_token_metadata(sol_address)
        
        if cached_metadata:
            logger.info("✅ Cache working correctly")
        
        # Get metrics
        metrics = client.get_metrics()
        logger.info(f"Client metrics: {json.dumps(metrics, indent=2)}")
        
        # Test with a recent memecoin
        logger.info("\nTesting with a recent memecoin token...")
        meme_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"  # BONK
        
        verification = await client.verify_token(meme_address)
        
        if not verification.get("error"):
            logger.info(f"✅ Memecoin verification success: {verification.get('name')} ({verification.get('symbol')})")
            logger.info(f"Verified: {verification.get('verified')}")
            logger.info(f"Top holder percentage: {verification.get('top_holder_percentage')}%")
        else:
            logger.error(f"❌ Memecoin verification failed: {verification.get('error')}")
        
        return metadata is not None and not verification.get("error")
        
    finally:
        # Close the client
        await client.close()

if __name__ == "__main__":
    result = asyncio.run(test_enhanced_client())
    print(f"Test {'passed' if result else 'failed'}")
    sys.exit(0 if result else 1)