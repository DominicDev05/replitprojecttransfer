"""
Solscan API Integration

This module provides functions for verifying tokens using Solscan API with multiple endpoint fallbacks
and proper error handling to address 404 errors.
"""

import os
import time
import json
import asyncio
import logging
import random
from typing import Dict, Any, Optional, List

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import aiohttp for async requests
try:
    import aiohttp
except ImportError:
    logger.error("aiohttp not found. Please install it with 'pip install aiohttp'")
    raise

class SolscanClient:
    """Client for verifying Solana tokens using Solscan API with enhanced error handling"""
    
    async def get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token information from Solscan API
        
        Args:
            token_address: Token address to check
            
        Returns:
            Token information or None if not found
        """
        # Implement a basic fallback system
        token_data = None
        
        # Try each API endpoint until we get data
        for endpoint in self.PRIMARY_ENDPOINTS:
            try:
                # Prepare the request URL and parameters
                url = endpoint["url"]
                params = {endpoint["params_key"]: token_address}
                
                # Make the HTTP request
                async with aiohttp.ClientSession() as session:
                    async with session.get(url, params=params) as response:
                        if response.status == 200:
                            data = await response.json()
                            
                            # Extract the relevant data using the path
                            result = data
                            for path in endpoint["data_paths"]:
                                if isinstance(result, dict) and path in result:
                                    result = result[path]
                                else:
                                    result = None
                                    break
                                    
                            if result:
                                token_data = result
                                break
            except Exception as e:
                logger.warning(f"Error getting token info from endpoint {url}: {str(e)}")
                continue
                
        return token_data
        
    async def get_token_holders(self, token_address: str, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Get token holders from Solscan
        
        Args:
            token_address: Token address to check
            limit: Maximum number of holders to return
            
        Returns:
            List of token holders with their details
        """
        # Basic implementation to return empty list
        # In a real implementation, this would query Solscan's holders API
        holders = []
        
        # Attempt to get token holders from various endpoints
        try:
            # URL for token holders
            holder_url = "https://public-api.solscan.io/token/holders"
            params = {"tokenAddress": token_address, "limit": limit, "offset": 0}
            
            # Make the HTTP request
            async with aiohttp.ClientSession() as session:
                async with session.get(holder_url, params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        if isinstance(data, list):
                            holders = data
        except Exception as e:
            logger.warning(f"Error getting token holders: {str(e)}")
            
        return holders
    
    # Primary API endpoints with multiple mirrors
    PRIMARY_ENDPOINTS = [
        {
            "url": "https://api.solscan.io/token/meta",
            "params_key": "token",
            "data_paths": ["data", "tokenInfo"]
        },
        {
            "url": "https://public-api.solscan.io/token/meta",
            "params_key": "tokenAddress",
            "data_paths": ["data", "tokenInfo"]
        },
        {
            "url": "https://api-mainnet.solscan.io/token/meta",
            "params_key": "token",
            "data_paths": ["data", "tokenInfo"]
        }
    ]
    
    # Alternative (fallback) endpoints with multiple approaches
    FALLBACK_ENDPOINTS = [
        {
            "url": "https://api.solscan.io/account",
            "params_key": "address",
            "data_paths": ["data", "tokenInfo"]
        },
        {
            "url": "https://public-api.solscan.io/account",
            "params_key": "address",
            "data_paths": ["data", "tokenInfo"]
        },
        {
            "url": "https://api-mainnet.solscan.io/account",
            "params_key": "address",
            "data_paths": ["data", "tokenInfo"]
        },
        # Extended fallbacks
        {
            "url": "https://api.solscan.io/token",
            "params_key": "token",
            "data_paths": ["data"]
        },
        {
            "url": "https://public-api.solscan.io/token",
            "params_key": "tokenAddress",
            "data_paths": ["data"]
        },
        # External API fallbacks (Helius API)
        {
            "url": "https://api.helius.xyz/v0/tokens",
            "params_key": "address",
            "data_paths": ["tokens", 0],
            "requires_api_key": True,
            "api_key_param": "api-key",
            "api_key_env": "HELIUS_API_KEY"
        },
        # SolanaFM API fallback
        {
            "url": "https://api.solana.fm/v0/tokens",
            "params_key": "address",
            "data_paths": ["result", "data"],
            "requires_api_key": False
        }
    ]
    
    def __init__(self, api_key=None):
        """
        Initialize the Solscan client
        
        Parameters:
        - api_key: Solscan API key (optional, will use env var if not provided)
        """
        # Get API key from argument or environment
        self.api_key = api_key or os.environ.get("SOLSCAN_API_KEY")
        
        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = 1.0  # seconds
        
        # Retry configuration - increase max retries and randomize backoff
        self.max_retries = 5
        self.retry_delay_base = 2
        self.max_retry_delay = 15  # Maximum retry delay in seconds
        
        # Cache for token data
        self.token_cache = {}
        self.cache_expiry = {}
        self.cache_ttl = 300  # 5 minutes
    
    def _make_headers(self, randomize=False):
        """
        Create headers for API requests
        
        Parameters:
        - randomize: Whether to randomize the User-Agent
        
        Returns:
        - Dict of headers
        """
        # Base headers
        chrome_version = 120 + random.randint(0, 20) if randomize else 120
        
        headers = {
            "User-Agent": f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{chrome_version}.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Origin": "https://solscan.io",
            "Referer": "https://solscan.io/",
            "Connection": "keep-alive",
            "sec-ch-ua": f'"Google Chrome";v="{chrome_version}", "Not(A:Brand";v="8", "Chromium";v="{chrome_version}"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": "\"Windows\"",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-site"
        }
        
        # Add API key if available
        if self.api_key:
            headers["token"] = self.api_key
            
        return headers
    
    async def _rate_limit(self):
        """Enforce rate limiting"""
        now = time.time()
        elapsed = now - self.last_request_time
        
        if elapsed < self.min_request_interval:
            wait_time = self.min_request_interval - elapsed
            logger.debug(f"Rate limiting: waiting {wait_time:.2f}s")
            await asyncio.sleep(wait_time)
        
        self.last_request_time = time.time()
    
    async def _api_get(self, url, params=None, headers=None, retry_count=0):
        """
        Make a GET request to the API with retry logic
        
        Parameters:
        - url: API URL
        - params: URL parameters
        - headers: Request headers
        - retry_count: Current retry attempt
        
        Returns:
        - API response as JSON or None on error
        """
        # Wait for rate limit
        await self._rate_limit()
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, headers=headers or self._make_headers()) as response:
                    if response.status == 200:
                        # Try to parse as JSON
                        try:
                            data = await response.json()
                            return data
                        except Exception as e:
                            logger.error(f"Failed to parse JSON response: {str(e)}")
                            text = await response.text()
                            logger.error(f"Response text: {text[:100]}...")
                            return None
                    
                    elif response.status == 429:  # Rate limited
                        if retry_count < self.max_retries:
                            # Exponential backoff
                            wait_time = self.retry_delay_base ** (retry_count + 1) + random.uniform(0.1, 0.5)
                            logger.warning(f"Rate limited (429). Retrying in {wait_time:.2f}s (attempt {retry_count + 1}/{self.max_retries})")
                            await asyncio.sleep(wait_time)
                            # Retry
                            return await self._api_get(url, params, headers, retry_count + 1)
                        else:
                            logger.error(f"Max retries reached after rate limit (429)")
                            return None
                    
                    elif response.status == 404:  # Not found
                        logger.warning(f"Resource not found (404) from Solscan API: {url}")
                        # We'll handle this by trying alternative endpoints
                        return None
                    
                    elif response.status == 403:  # Forbidden
                        if retry_count < self.max_retries:
                            # Maybe our headers need adjustment
                            logger.warning(f"Access forbidden (403) from Solscan API. Adjusting headers and retrying...")
                            new_headers = headers or self._make_headers()
                            # Vary the User-Agent
                            new_headers["User-Agent"] = f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/{110 + random.randint(1, 20)}.0.0.0 Safari/537.36"
                            # Retry with new headers
                            wait_time = self.retry_delay_base ** (retry_count + 1)
                            await asyncio.sleep(wait_time)
                            return await self._api_get(url, params, new_headers, retry_count + 1)
                        else:
                            logger.error(f"Max retries reached after access forbidden (403)")
                            return None
                    
                    elif response.status == 522:  # Connection timed out (Cloudflare error)
                        logger.warning(f"Connection timeout (522) from Solscan API")
                        if retry_count < self.max_retries:
                            # Use a more aggressive backoff with jitter for 522 errors
                            wait_time = min(
                                self.max_retry_delay,
                                self.retry_delay_base ** (retry_count + 1) + random.uniform(1.0, 3.0)
                            )
                            logger.warning(f"Retrying after timeout in {wait_time:.2f}s (attempt {retry_count + 1}/{self.max_retries})")
                            await asyncio.sleep(wait_time)
                            # Use randomized headers to avoid rate limiting
                            new_headers = self._make_headers(randomize=True)
                            return await self._api_get(url, params, new_headers, retry_count + 1)
                        else:
                            logger.error(f"Max retries reached after connection timeouts (522)")
                            return None
                            
                    else:
                        logger.error(f"API error: {response.status}")
                        error_text = await response.text()
                        logger.error(f"Error response: {error_text[:200]}")
                        
                        if retry_count < self.max_retries:
                            # Apply a randomized backoff with jitter
                            base_wait = self.retry_delay_base ** (retry_count + 1)
                            jitter = random.uniform(0.5, 1.5)
                            wait_time = min(self.max_retry_delay, base_wait * jitter)
                            logger.warning(f"Retrying in {wait_time:.2f}s (attempt {retry_count + 1}/{self.max_retries})")
                            await asyncio.sleep(wait_time)
                            # Use randomized headers for consecutive failures
                            new_headers = self._make_headers(randomize=True) if retry_count > 0 else headers
                            return await self._api_get(url, params, new_headers, retry_count + 1)
                        else:
                            logger.error(f"Max retries reached")
                            return None
        
        except aiohttp.ClientConnectorError as e:
            # Network connectivity issues
            logger.error(f"Connection error to {url}: {str(e)}")
            
            if retry_count < self.max_retries:
                # Aggressive backoff with jitter for connection errors
                base_wait = self.retry_delay_base ** (retry_count + 1)
                jitter = random.uniform(1.0, 2.0)
                wait_time = min(self.max_retry_delay, base_wait * jitter)
                logger.warning(f"Retrying connection in {wait_time:.2f}s (attempt {retry_count + 1}/{self.max_retries})")
                await asyncio.sleep(wait_time)
                # Use randomized headers for network issues
                new_headers = self._make_headers(randomize=True)
                return await self._api_get(url, params, new_headers, retry_count + 1)
            else:
                logger.error(f"Max retries reached after connection errors")
                return None
                
        except aiohttp.ClientResponseError as e:
            # HTTP error responses
            logger.error(f"Response error from {url}: {e.status} - {e.message}")
            
            if retry_count < self.max_retries:
                wait_time = min(
                    self.max_retry_delay,
                    self.retry_delay_base ** (retry_count + 1) + random.uniform(0.5, 1.5)
                )
                logger.warning(f"Retrying after response error in {wait_time:.2f}s (attempt {retry_count + 1}/{self.max_retries})")
                await asyncio.sleep(wait_time)
                return await self._api_get(url, params, headers, retry_count + 1)
            else:
                logger.error(f"Max retries reached after response errors")
                return None
                
        except aiohttp.ClientTimeout as e:
            # Timeout errors - similar to 522 but from the client side
            logger.error(f"Timeout error to {url}: {str(e)}")
            
            if retry_count < self.max_retries:
                wait_time = min(
                    self.max_retry_delay,
                    self.retry_delay_base ** (retry_count + 1) + random.uniform(1.0, 3.0)
                )
                logger.warning(f"Retrying after timeout in {wait_time:.2f}s (attempt {retry_count + 1}/{self.max_retries})")
                await asyncio.sleep(wait_time)
                # Use randomized headers for timeout issues
                new_headers = self._make_headers(randomize=True)
                return await self._api_get(url, params, new_headers, retry_count + 1)
            else:
                logger.error(f"Max retries reached after timeouts")
                return None
                
        except Exception as e:
            # General exception handling
            logger.error(f"Unexpected exception in API call to {url}: {str(e)}")
            
            if retry_count < self.max_retries:
                # Apply a randomized backoff with jitter for general errors
                base_wait = self.retry_delay_base ** (retry_count + 1)
                jitter = random.uniform(0.5, 1.5)
                wait_time = min(self.max_retry_delay, base_wait * jitter)
                logger.warning(f"Retrying after error in {wait_time:.2f}s (attempt {retry_count + 1}/{self.max_retries})")
                await asyncio.sleep(wait_time)
                return await self._api_get(url, params, headers, retry_count + 1)
            else:
                logger.error(f"Max retries reached after exception")
                return None
    
    async def get_token_metadata(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token metadata with fallbacks to multiple endpoints
        
        Parameters:
        - token_address: Solana token address
        
        Returns:
        - Token metadata or None if not found
        """
        # Check cache first
        cache_key = f"metadata_{token_address}"
        if cache_key in self.token_cache and time.time() < self.cache_expiry.get(cache_key, 0):
            logger.debug(f"Using cached token metadata for {token_address}")
            return self.token_cache[cache_key]
        
        # Try primary endpoints first
        for endpoint in self.PRIMARY_ENDPOINTS:
            params = {endpoint["params_key"]: token_address}
            data = await self._api_get(endpoint["url"], params)
            
            if data:
                # Extract token data using data paths
                token_data = data
                for path in endpoint["data_paths"]:
                    if isinstance(token_data, dict) and path in token_data:
                        token_data = token_data[path]
                    else:
                        token_data = None
                        break
                
                if token_data:
                    logger.info(f"Successfully got token metadata for {token_address} from {endpoint['url']}")
                    
                    # Cache the result
                    self.token_cache[cache_key] = token_data
                    self.cache_expiry[cache_key] = time.time() + self.cache_ttl
                    
                    return token_data
        
        # If primary endpoints fail, try fallbacks
        logger.warning(f"Primary endpoints failed for {token_address}, trying fallbacks")
        
        for endpoint in self.FALLBACK_ENDPOINTS:
            # Prepare parameters
            params = {endpoint["params_key"]: token_address}
            
            # Add API key to params if required
            if endpoint.get("requires_api_key", False):
                api_key_env = endpoint.get("api_key_env")
                api_key_param = endpoint.get("api_key_param", "api-key")
                
                if api_key_env:
                    api_key = os.environ.get(api_key_env)
                    if api_key:
                        params[api_key_param] = api_key
                        logger.info(f"Using {api_key_env} for fallback API {endpoint['url']}")
                    else:
                        logger.warning(f"Required API key {api_key_env} not found in environment, skipping endpoint {endpoint['url']}")
                        continue
            
            # Special headers for this endpoint if needed
            custom_headers = None
            if endpoint.get("custom_headers"):
                custom_headers = self._make_headers()
                for key, value in endpoint.get("custom_headers").items():
                    custom_headers[key] = value
            
            # Make the API request
            logger.info(f"Trying fallback API: {endpoint['url']}")
            data = await self._api_get(endpoint["url"], params, custom_headers)
            
            if data:
                # Extract token data using data paths
                token_data = data
                for path in endpoint["data_paths"]:
                    if isinstance(token_data, dict) and path in token_data:
                        token_data = token_data[path]
                    elif isinstance(token_data, list) and isinstance(path, int) and len(token_data) > path:
                        token_data = token_data[path]
                    else:
                        token_data = None
                        break
                
                if token_data:
                    logger.info(f"Successfully got token metadata from fallback {endpoint['url']}")
                    
                    # Cache the result
                    self.token_cache[cache_key] = token_data
                    self.cache_expiry[cache_key] = time.time() + self.cache_ttl
                    
                    return token_data
        
        logger.warning(f"All endpoints failed for token {token_address}")
        return None
    
    async def verify_token(self, token_address: str) -> Dict[str, Any]:
        """
        Verify a token and get detailed information with fallbacks
        
        Parameters:
        - token_address: Solana token address
        
        Returns:
        - Token verification results
        """
        # Get token metadata
        metadata = await self.get_token_metadata(token_address)
        
        # Default result structure
        result = {
            "address": token_address,
            "verified": False,
            "name": None,
            "symbol": None,
            "decimals": None,
            "supply": None,
            "holders": None,
            "is_nft": False,
            "error": None
        }
        
        if not metadata:
            result["error"] = "Failed to get token metadata from all endpoints"
            return result
        
        # Extract verification data
        try:
            # Update result with metadata
            result.update({
                "verified": metadata.get("verified", False),
                "name": metadata.get("name"),
                "symbol": metadata.get("symbol"),
                "decimals": metadata.get("decimals"),
                "supply": metadata.get("supply"),
                "holders": metadata.get("holders"),
                "is_nft": metadata.get("isNft", False)
            })
            
            return result
        
        except Exception as e:
            logger.error(f"Error extracting token verification data: {str(e)}")
            result["error"] = f"Error processing metadata: {str(e)}"
            return result


async def test_solscan():
    """Test the Solscan client with a known token"""
    # Test with a known token (Example: Wrapped SOL)
    token_address = "So11111111111111111111111111111111111111112"
    
    client = SolscanClient()
    result = await client.verify_token(token_address)
    
    print(f"Token Verification Results:")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(test_solscan())