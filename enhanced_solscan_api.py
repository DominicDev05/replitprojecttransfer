"""
Enhanced Solscan API Client

This module provides an enhanced version of the Solscan API client 
with improved error handling, caching, and reliability features.
Works alongside the GoPlus security API integration.
"""

import os
import time
import json
import logging
import asyncio
from typing import Dict, List, Any, Optional, Tuple, Union
import aiohttp
from aiohttp.client_exceptions import ClientError, ClientResponseError, ServerTimeoutError
from datetime import datetime, timedelta

# Get SolScan API key from environment
SOLSCAN_API_KEY = os.environ.get('SOLSCAN_API_KEY', '')

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Constants
DEFAULT_TIMEOUT = 20  # Default timeout in seconds
MAX_RETRIES = 3  # Maximum number of retries for API calls
RETRY_DELAY = 1.5  # Delay between retries in seconds
CACHE_TTL = 1800  # Cache time-to-live in seconds (30 minutes)
SOLSCAN_BASE_URL = "https://api.solscan.io"

class EnhancedSolscanClient:
    """
    Enhanced Solscan API client with improved error handling, 
    caching, and reliability features.
    """
    
    def __init__(self, api_key: Optional[str] = None, max_retries: int = MAX_RETRIES):
        """
        Initialize the enhanced Solscan client
        
        Args:
            api_key: SolScan API key (optional, defaults to env var)
            max_retries: Maximum number of retries for API calls
        """
        self.api_key = api_key or SOLSCAN_API_KEY
        self.max_retries = max_retries
        self._session = None
        self._cache = {}  # Simple memory cache
        
        # Track API health/status
        self.api_status = "unknown"
        self.last_successful_call = None
        self.error_count = 0
        
        # Initialization message
        if self.api_key:
            logger.info("Enhanced Solscan client initialized with API key")
        else:
            logger.warning("Enhanced Solscan client initialized without API key")
    
    async def ensure_session(self) -> aiohttp.ClientSession:
        """Ensure we have an active session"""
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=DEFAULT_TIMEOUT)
            self._session = aiohttp.ClientSession(timeout=timeout)
        return self._session
    
    async def close(self):
        """Close the session"""
        if self._session and not self._session.closed:
            await self._session.close()
            self._session = None
    
    def _get_cache_key(self, endpoint: str, params: Dict = None) -> str:
        """Generate a cache key for an API request"""
        if params:
            param_str = json.dumps(params, sort_keys=True)
            return f"{endpoint}:{param_str}"
        return endpoint
    
    def _get_cached_data(self, cache_key: str) -> Tuple[bool, Any]:
        """
        Get data from cache if available and valid
        
        Returns:
            Tuple of (cache_hit, data)
        """
        if cache_key in self._cache:
            entry = self._cache[cache_key]
            if entry["expires_at"] > datetime.now():
                return True, entry["data"]
        return False, None
    
    def _cache_data(self, cache_key: str, data: Any, ttl: int = CACHE_TTL):
        """Cache API response data"""
        self._cache[cache_key] = {
            "data": data,
            "expires_at": datetime.now() + timedelta(seconds=ttl)
        }
    
    async def _make_api_call(
        self, 
        endpoint: str, 
        params: Dict = None, 
        method: str = "GET", 
        use_cache: bool = True,
        cache_ttl: int = CACHE_TTL
    ) -> Dict:
        """
        Make an API call with retries and caching
        
        Args:
            endpoint: API endpoint path
            params: Query parameters
            method: HTTP method (GET, POST)
            use_cache: Whether to use cached data if available
            cache_ttl: How long to cache the response
            
        Returns:
            API response data
        
        Raises:
            Exception on API error after retries
        """
        # Check cache if applicable
        if use_cache:
            cache_key = self._get_cache_key(endpoint, params)
            cache_hit, cached_data = self._get_cached_data(cache_key)
            if cache_hit:
                return cached_data
        
        session = await self.ensure_session()
        url = f"{SOLSCAN_BASE_URL}{endpoint}"
        
        headers = {}
        if self.api_key:
            headers["token"] = self.api_key
        
        for attempt in range(self.max_retries):
            try:
                if method.upper() == "GET":
                    async with session.get(url, params=params, headers=headers) as response:
                        if response.status == 200:
                            data = await response.json()
                            # Update status tracking
                            self.api_status = "healthy"
                            self.last_successful_call = datetime.now()
                            self.error_count = 0
                            
                            # Cache the successful response
                            if use_cache:
                                self._cache_data(cache_key, data, cache_ttl)
                            
                            return data
                        
                        # Handle common error cases
                        if response.status == 429:
                            logger.warning(f"Rate limited by SolScan API, retrying in {RETRY_DELAY * (attempt + 1)}s")
                            await asyncio.sleep(RETRY_DELAY * (attempt + 1))
                            continue
                            
                        if response.status == 403:
                            logger.error("SolScan API authentication error - invalid API key")
                            self.api_status = "auth_error"
                            raise Exception("SolScan API authentication error - invalid API key")
                            
                        # Generic error handling
                        error_text = await response.text()
                        logger.error(f"SolScan API error: {response.status} - {error_text}")
                        
                        # Update status tracking
                        self.error_count += 1
                        if self.error_count > 5:
                            self.api_status = "degraded"
                        
                        # Try again with backoff
                        await asyncio.sleep(RETRY_DELAY * (attempt + 1))
                
                elif method.upper() == "POST":
                    async with session.post(url, json=params, headers=headers) as response:
                        if response.status == 200:
                            data = await response.json()
                            # Update status tracking
                            self.api_status = "healthy"
                            self.last_successful_call = datetime.now()
                            self.error_count = 0
                            
                            # Cache the successful response
                            if use_cache:
                                self._cache_data(cache_key, data, cache_ttl)
                            
                            return data
                        
                        # Handle errors as above
                        if response.status == 429:
                            logger.warning(f"Rate limited by SolScan API, retrying in {RETRY_DELAY * (attempt + 1)}s")
                            await asyncio.sleep(RETRY_DELAY * (attempt + 1))
                            continue
                        
                        # Generic error handling
                        error_text = await response.text()
                        logger.error(f"SolScan API error: {response.status} - {error_text}")
                        
                        # Update status tracking
                        self.error_count += 1
                        if self.error_count > 5:
                            self.api_status = "degraded"
                        
                        # Try again with backoff
                        await asyncio.sleep(RETRY_DELAY * (attempt + 1))
            
            except (ClientError, asyncio.TimeoutError, ServerTimeoutError) as e:
                logger.warning(f"SolScan API connection error on attempt {attempt+1}: {str(e)}")
                self.error_count += 1
                
                if self.error_count > 5:
                    self.api_status = "degraded"
                elif self.error_count > 10:
                    self.api_status = "down"
                
                # Last attempt failed
                if attempt == self.max_retries - 1:
                    logger.error(f"SolScan API failed after {self.max_retries} attempts: {str(e)}")
                    raise Exception(f"SolScan API failed after {self.max_retries} attempts: {str(e)}")
                
                # Try again with backoff
                await asyncio.sleep(RETRY_DELAY * (attempt + 1))
        
        # If we got here, all attempts failed
        raise Exception(f"SolScan API call failed after {self.max_retries} attempts")
    
    async def get_token_metadata(self, token_address: str) -> Dict:
        """
        Get token metadata from SolScan
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token metadata
        """
        endpoint = f"/token/meta"
        params = {"token": token_address}
        try:
            return await self._make_api_call(endpoint, params, use_cache=True, cache_ttl=3600)
        except Exception as e:
            logger.error(f"Error getting token metadata for {token_address}: {e}")
            return {"success": False, "error": str(e)}
    
    async def get_token_holders(self, token_address: str, limit: int = 10) -> Dict:
        """
        Get token holder information
        
        Args:
            token_address: Token mint address
            limit: Maximum number of holders to return
            
        Returns:
            Token holder data
        """
        endpoint = f"/token/holders"
        params = {"token": token_address, "limit": limit}
        try:
            return await self._make_api_call(endpoint, params, use_cache=True, cache_ttl=3600)
        except Exception as e:
            logger.error(f"Error getting token holders for {token_address}: {e}")
            return {"success": False, "error": str(e)}
    
    async def get_token_market(self, token_address: str) -> Dict:
        """
        Get token market information
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token market data
        """
        endpoint = f"/token/market"
        params = {"token": token_address}
        try:
            return await self._make_api_call(endpoint, params, use_cache=True, cache_ttl=300)
        except Exception as e:
            logger.error(f"Error getting token market for {token_address}: {e}")
            return {"success": False, "error": str(e)}
    
    async def get_token_supply(self, token_address: str) -> Dict:
        """
        Get token supply information
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token supply data
        """
        endpoint = f"/token/supply"
        params = {"token": token_address}
        try:
            return await self._make_api_call(endpoint, params, use_cache=True, cache_ttl=3600)
        except Exception as e:
            logger.error(f"Error getting token supply for {token_address}: {e}")
            return {"success": False, "error": str(e)}
    
    async def search_tokens(self, query: str, limit: int = 10) -> Dict:
        """
        Search for tokens by name or symbol
        
        Args:
            query: Search query string
            limit: Maximum number of results
            
        Returns:
            Search results
        """
        endpoint = f"/token/search"
        params = {"query": query, "limit": limit}
        try:
            return await self._make_api_call(endpoint, params, use_cache=True, cache_ttl=600)
        except Exception as e:
            logger.error(f"Error searching for tokens '{query}': {e}")
            return {"success": False, "error": str(e)}
    
    async def get_transactions(self, token_address: str, limit: int = 10) -> Dict:
        """
        Get token transactions
        
        Args:
            token_address: Token mint address
            limit: Maximum number of transactions
            
        Returns:
            Transaction data
        """
        endpoint = f"/token/txs"
        params = {"token": token_address, "limit": limit}
        try:
            return await self._make_api_call(endpoint, params, use_cache=True, cache_ttl=300)
        except Exception as e:
            logger.error(f"Error getting transactions for {token_address}: {e}")
            return {"success": False, "error": str(e)}
    
    def get_status(self) -> Dict:
        """
        Get the current status of the SolScan API
        
        Returns:
            Status information
        """
        return {
            "status": self.api_status,
            "last_successful_call": self.last_successful_call,
            "error_count": self.error_count,
            "has_api_key": bool(self.api_key)
        }

# For testing
async def main():
    """Test the enhanced SolScan client"""
    client = EnhancedSolscanClient()
    try:
        # Test with BONK token
        bonk_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        
        # Get metadata
        metadata = await client.get_token_metadata(bonk_address)
        print(f"Token metadata: {json.dumps(metadata, indent=2)}")
        
        # Get market info
        market = await client.get_token_market(bonk_address)
        print(f"Token market: {json.dumps(market, indent=2)}")
        
        # Get status
        print(f"API status: {client.get_status()}")
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(main())