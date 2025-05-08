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
        Get token information from Solscan API with enhanced fallback and retry logic
        
        Args:
            token_address: Token address to check
            
        Returns:
            Token information or None if not found
        """
        # Implement an improved fallback system with retry logic
        token_data = None
        
        # Add logging to track API attempts
        logger.info(f"Fetching token info for {token_address} from Solscan")
        
        # Track which endpoints we've tried
        tried_endpoints = set()
        retry_count = 0
        max_retries = 3  # Limit total retries across all endpoints
        
        # First try the primary endpoints
        endpoints_to_try = self.PRIMARY_ENDPOINTS.copy()
        
        # If we've exhausted primary endpoints, try fallbacks
        while (not token_data and 
               endpoints_to_try and 
               retry_count < max_retries):
            
            # Get the next endpoint to try
            endpoint = endpoints_to_try.pop(0)
            endpoint_id = endpoint["url"] + endpoint.get("params_key", "")
            
            if endpoint_id in tried_endpoints:
                continue
                
            tried_endpoints.add(endpoint_id)
            
            try:
                # Prepare the request URL and parameters
                url = endpoint["url"]
                params = {endpoint["params_key"]: token_address}
                
                # Add API key if needed
                if endpoint.get("requires_api_key", False):
                    api_key_param = endpoint.get("api_key_param", "token")
                    api_key = None
                    
                    # Check if we need a specific API key
                    api_key_env = endpoint.get("api_key_env")
                    if api_key_env:
                        api_key = os.environ.get(api_key_env)
                    else:
                        api_key = self.api_key
                        
                    if api_key:
                        params[api_key_param] = api_key
                
                # Add delay to respect rate limits
                await asyncio.sleep(0.5)
                
                # Make the HTTP request with proper headers
                headers = self._make_headers(randomize=True)
                async with aiohttp.ClientSession() as session:
                    # Add timeout to prevent hanging
                    timeout = aiohttp.ClientTimeout(total=10)
                    async with session.get(url, params=params, headers=headers, timeout=timeout) as response:
                        if response.status == 200:
                            # Successful response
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
                                logger.info(f"Successfully got token info for {token_address} from {url}")
                                break
                                
                        elif response.status == 429:
                            # Rate limited, back off and retry later
                            retry_count += 1
                            logger.warning(f"Rate limited by Solscan API endpoint {url}. Retrying after backoff.")
                            # Put this endpoint at the end of the queue
                            endpoints_to_try.append(endpoint)
                            # Back off exponentially 
                            await asyncio.sleep(2 ** retry_count)
                            
                        elif response.status == 522:
                            # Cloudflare timeout, common with Solscan
                            retry_count += 1
                            logger.warning(f"Cloudflare timeout (522) from Solscan API endpoint {url}. Retrying after backoff.")
                            # Put this endpoint at the end of the queue
                            endpoints_to_try.append(endpoint)
                            # Use a longer backoff for 522 errors
                            await asyncio.sleep(3 ** retry_count)
                            
                        else:
                            # Other error, log and continue to next endpoint
                            logger.warning(f"Error from Solscan API endpoint {url}: HTTP {response.status}")
                            error_text = await response.text()
                            logger.debug(f"Response body: {error_text[:200]}...")
                            
            except asyncio.TimeoutError:
                logger.warning(f"Request timeout for Solscan API endpoint {endpoint['url']}")
                retry_count += 1
                # Add back to the queue if we haven't hit max retries
                if retry_count < max_retries:
                    endpoints_to_try.append(endpoint)
                    
            except Exception as e:
                logger.warning(f"Error getting token info from endpoint {endpoint['url']}: {str(e)}")
                continue
        
        # If primary endpoints failed, try fallbacks
        if not token_data and not endpoints_to_try:
            logger.warning(f"All primary endpoints failed for {token_address}, trying fallbacks")
            # Reset for fallback attempts
            retry_count = 0
            endpoints_to_try = self.FALLBACK_ENDPOINTS.copy()
            # Try again with fallbacks using the same logic
            # This could be extracted to a method, but keeping inline for clarity
            while (not token_data and 
                   endpoints_to_try and 
                   retry_count < max_retries):
                
                # Get the next endpoint to try
                endpoint = endpoints_to_try.pop(0)
                endpoint_id = endpoint["url"] + endpoint.get("params_key", "")
                
                if endpoint_id in tried_endpoints:
                    continue
                    
                tried_endpoints.add(endpoint_id)
                
                try:
                    # Prepare the request URL and parameters
                    url = endpoint["url"]
                    params = {endpoint["params_key"]: token_address}
                    
                    # Add API key if needed
                    if endpoint.get("requires_api_key", False):
                        api_key_param = endpoint.get("api_key_param", "token")
                        api_key = None
                        
                        # Check if we need a specific API key
                        api_key_env = endpoint.get("api_key_env")
                        if api_key_env:
                            api_key = os.environ.get(api_key_env)
                        else:
                            api_key = self.api_key
                            
                        if api_key:
                            params[api_key_param] = api_key
                    
                    # Add delay to respect rate limits
                    await asyncio.sleep(0.5)
                    
                    # Make the HTTP request with proper headers
                    headers = self._make_headers(randomize=True)
                    async with aiohttp.ClientSession() as session:
                        # Add timeout to prevent hanging
                        timeout = aiohttp.ClientTimeout(total=10)
                        async with session.get(url, params=params, headers=headers, timeout=timeout) as response:
                            if response.status == 200:
                                # Successful response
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
                                    logger.info(f"Successfully got token info for {token_address} from fallback {url}")
                                    break
                                    
                            elif response.status == 429:
                                # Rate limited, back off and retry later
                                retry_count += 1
                                logger.warning(f"Rate limited by fallback API endpoint {url}. Retrying after backoff.")
                                # Put this endpoint at the end of the queue
                                endpoints_to_try.append(endpoint)
                                # Back off exponentially 
                                await asyncio.sleep(2 ** retry_count)
                                
                            elif response.status == 522:
                                # Cloudflare timeout, common with Solscan
                                retry_count += 1
                                logger.warning(f"Cloudflare timeout (522) from fallback API endpoint {url}. Retrying after backoff.")
                                # Put this endpoint at the end of the queue
                                endpoints_to_try.append(endpoint)
                                # Use a longer backoff for 522 errors
                                await asyncio.sleep(3 ** retry_count)
                                
                            else:
                                # Other error, log and continue to next endpoint
                                logger.warning(f"Error from fallback API endpoint {url}: HTTP {response.status}")
                                
                except asyncio.TimeoutError:
                    logger.warning(f"Request timeout for fallback API endpoint {endpoint['url']}")
                    retry_count += 1
                    # Add back to the queue if we haven't hit max retries
                    if retry_count < max_retries:
                        endpoints_to_try.append(endpoint)
                        
                except Exception as e:
                    logger.warning(f"Error getting token info from fallback endpoint {endpoint['url']}: {str(e)}")
                    continue
                
        # If all endpoints failed, return a minimal valid structure instead of None
        if not token_data:
            logger.warning(f"Failed to get token info for {token_address} from all {len(tried_endpoints)} attempted endpoints")
            # Return a minimal token structure to prevent downstream errors
            token_data = {
                "address": token_address,
                "found": False,
                "symbol": "UNKNOWN",
                "name": "Unknown Token",
                "decimals": 9
            }
        
        # Always ensure we return a dict to prevent type errors
        if not isinstance(token_data, dict):
            token_data = {"data": token_data, "address": token_address}
                
        return token_data
        
    async def get_token_holders(self, token_address: str, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Get token holders from Solscan with improved error handling and fallbacks
        
        Args:
            token_address: Token address to check
            limit: Maximum number of holders to return
            
        Returns:
            List of token holders with their details
        """
        # List of holder endpoints to try
        holder_endpoints = [
            # Primary endpoint
            {
                "url": "https://public-api.solscan.io/token/holders",
                "params_key": "tokenAddress",
                "limit_param": "limit",
                "offset_param": "offset"
            },
            # Fallback endpoints
            {
                "url": "https://api.solscan.io/token/holders",
                "params_key": "token",
                "limit_param": "limit",
                "offset_param": "offset"
            },
            {
                "url": "https://api-mainnet.solscan.io/token/holders",
                "params_key": "token",
                "limit_param": "limit",
                "offset_param": "offset"
            }
        ]
        
        # Initialize holders list
        holders = []
        logger.info(f"Fetching token holders for {token_address} from Solscan")
        
        # Try each endpoint with retry logic
        for endpoint in holder_endpoints:
            if holders:  # If we already got holders from a previous endpoint, stop
                break
                
            retry_count = 0
            max_retries = 3
            
            while retry_count < max_retries and not holders:
                try:
                    # Prepare request URL and parameters
                    url = endpoint["url"]
                    params = {
                        endpoint["params_key"]: token_address,
                        endpoint["limit_param"]: limit,
                        endpoint["offset_param"]: 0
                    }
                    
                    # Add API key if available
                    if self.api_key:
                        params["token"] = self.api_key
                    
                    # Add delay to respect rate limits
                    await asyncio.sleep(0.5)
                    
                    # Make the HTTP request with proper headers and timeout
                    headers = self._make_headers(randomize=True)
                    async with aiohttp.ClientSession() as session:
                        timeout = aiohttp.ClientTimeout(total=10)
                        async with session.get(url, params=params, headers=headers, timeout=timeout) as response:
                            if response.status == 200:
                                data = await response.json()
                                
                                # Check if we got a valid list of holders
                                if isinstance(data, list) and len(data) > 0:
                                    holders = data
                                    logger.info(f"Successfully got {len(holders)} token holders for {token_address} from {url}")
                                    break
                                elif isinstance(data, dict) and "data" in data and isinstance(data["data"], list):
                                    # Some endpoints return a dict with a data field
                                    holders = data["data"]
                                    logger.info(f"Successfully got {len(holders)} token holders for {token_address} from {url}")
                                    break
                                else:
                                    logger.warning(f"Got response from {url} but no valid holder data")
                                    
                            elif response.status == 429:
                                # Rate limited, back off and retry
                                retry_count += 1
                                logger.warning(f"Rate limited by Solscan API for holders, retrying in {2**retry_count}s")
                                await asyncio.sleep(2 ** retry_count)
                                
                            elif response.status == 522:
                                # Cloudflare timeout
                                retry_count += 1
                                logger.warning(f"Cloudflare timeout from Solscan API for holders, retrying in {3**retry_count}s")
                                await asyncio.sleep(3 ** retry_count)
                                
                            else:
                                # Other error, log and continue to next endpoint
                                logger.warning(f"Error from Solscan API for holders, HTTP {response.status}")
                                # No need to retry this endpoint
                                break
                                
                except asyncio.TimeoutError:
                    retry_count += 1
                    logger.warning(f"Request timeout for Solscan API holders endpoint {endpoint['url']}, retry {retry_count}")
                    await asyncio.sleep(retry_count * 2)
                    
                except Exception as e:
                    logger.warning(f"Error getting token holders from {endpoint['url']}: {str(e)}")
                    break  # Move to next endpoint
        
        # Process and normalize holders data
        normalized_holders = []
        for holder in holders:
            if not isinstance(holder, dict):
                continue
                
            # Extract standard holder fields
            address = holder.get("owner") or holder.get("address") or ""
            amount = holder.get("amount") or holder.get("lamports") or "0"
            percentage = holder.get("percentage") or holder.get("share") or 0.0
            
            # Convert percentage to float if it's a string
            if isinstance(percentage, str):
                try:
                    percentage = float(percentage.replace("%", ""))
                except:
                    percentage = 0.0
            
            normalized_holder = {
                "address": address,
                "amount": amount,
                "percentage": percentage,
                # Include the original data for reference
                "raw_data": holder
            }
            normalized_holders.append(normalized_holder)
            
        if not normalized_holders:
            logger.warning(f"Could not fetch any token holders for {token_address} from any endpoint")
            
        return normalized_holders
    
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
                
        except asyncio.TimeoutError as e:
            # Timeout errors - similar to 522 but from the client side
            logger.error(f"Timeout error to API endpoint: {str(e)}")
            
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
            custom_headers_dict = endpoint.get("custom_headers")
            if custom_headers_dict and isinstance(custom_headers_dict, dict):
                custom_headers = self._make_headers()
                for key, value in custom_headers_dict.items():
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