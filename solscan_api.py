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
    
    # Primary API endpoints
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
        }
    ]
    
    # Alternative (fallback) endpoints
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
        
        # Retry configuration
        self.max_retries = 3
        self.retry_delay_base = 2
        
        # Cache for token data
        self.token_cache = {}
        self.cache_expiry = {}
        self.cache_ttl = 300  # 5 minutes
    
    def _make_headers(self):
        """Create headers for API requests"""
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Origin": "https://solscan.io",
            "Referer": "https://solscan.io/"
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
                    
                    else:
                        logger.error(f"API error: {response.status}")
                        error_text = await response.text()
                        logger.error(f"Error response: {error_text[:200]}")
                        
                        if retry_count < self.max_retries:
                            wait_time = self.retry_delay_base ** (retry_count + 1)
                            logger.warning(f"Retrying in {wait_time:.2f}s (attempt {retry_count + 1}/{self.max_retries})")
                            await asyncio.sleep(wait_time)
                            return await self._api_get(url, params, headers, retry_count + 1)
                        else:
                            logger.error(f"Max retries reached")
                            return None
        
        except Exception as e:
            logger.error(f"Exception in API call: {str(e)}")
            
            if retry_count < self.max_retries:
                wait_time = self.retry_delay_base ** (retry_count + 1)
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