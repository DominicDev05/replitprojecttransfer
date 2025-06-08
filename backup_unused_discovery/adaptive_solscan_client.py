#!/usr/bin/env python3
"""
Adaptive SolScan API Client

This module provides a self-healing SolScan API client that automatically adapts
to API endpoint changes and limitations, with fallback mechanisms when the
primary API endpoints are unavailable.
"""

import os
import json
import time
import random
import logging
import aiohttp
import asyncio
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("adaptive_solscan.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("adaptive_solscan")

class AdaptiveSolScanClient:
    """
    Self-healing SolScan client that adapts to API limitations and changes.
    """
    
    def __init__(self):
        """Initialize the adaptive SolScan client"""
        # API key
        self.api_key = os.environ.get("SOLSCAN_API_KEY")
        
        # Cache settings
        self.cache_dir = "solscan_cache"
        self.cache_file = os.path.join(self.cache_dir, "solscan_cache.json")
        self.cache_expiry = 3600  # 1 hour cache expiry
        self.cache = {}
        
        # Circuit breaker
        self.circuit_open = False
        self.circuit_open_time = 0
        self.circuit_reset_timeout = 300  # 5 minutes
        
        # API endpoints
        self.base_endpoints = [
            "https://api.solscan.io",
            "https://public-api.solscan.io",
            "https://solscan.io/api",
            "https://pro-api.solscan.io/v1.0"
        ]
        
        # Endpoint paths
        self.endpoint_paths = {
            "token_meta": "/token/meta",
            "token_holders": "/token/holders",
            "account_info": "/account",
            "transaction": "/transaction",
            "v2_token_meta": "/v2/token/meta"
        }
        
        # Request headers
        self.headers = {
            "Content-Type": "application/json",
            "User-Agent": "Solana-Token-Discovery/1.0"
        }
        
        if self.api_key:
            self.headers["token"] = self.api_key
        
        # Session
        self.session = None
        
        # Create cache directory if it doesn't exist
        os.makedirs(self.cache_dir, exist_ok=True)
        
        # Load cache
        self._load_cache()
        
        # Update API endpoints from config if available
        self._load_api_endpoints()
    
    def _load_cache(self) -> None:
        """Load cache from file"""
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, "r") as f:
                    self.cache = json.load(f)
                    
                # Remove expired cache entries
                now = time.time()
                for key in list(self.cache.keys()):
                    if self.cache[key]["expires"] < now:
                        del self.cache[key]
                
                logger.info(f"Loaded {len(self.cache)} SolScan cache entries")
        except Exception as e:
            logger.error(f"Error loading SolScan cache: {e}")
            self.cache = {}
    
    def _save_cache(self) -> None:
        """Save cache to file"""
        try:
            with open(self.cache_file, "w") as f:
                json.dump(self.cache, f)
        except Exception as e:
            logger.error(f"Error saving SolScan cache: {e}")
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """
        Get a value from cache.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        if key in self.cache:
            if self.cache[key]["expires"] > time.time():
                logger.info(f"Cache hit for {key}")
                return self.cache[key]["data"]
            else:
                # Remove expired cache entry
                del self.cache[key]
                self._save_cache()
                
        return None
    
    def _add_to_cache(self, key: str, value: Any) -> None:
        """
        Add a value to cache.
        
        Args:
            key: Cache key
            value: Value to cache
        """
        self.cache[key] = {
            "data": value,
            "expires": time.time() + self.cache_expiry
        }
        self._save_cache()
    
    def _load_api_endpoints(self) -> None:
        """Load API endpoints from config"""
        try:
            api_endpoints_file = os.path.join("data", "api_endpoints.json")
            
            if os.path.exists(api_endpoints_file):
                with open(api_endpoints_file, "r") as f:
                    endpoints_data = json.load(f)
                    
                    if "solscan" in endpoints_data and "base_urls" in endpoints_data["solscan"]:
                        # Extract base URLs
                        base_urls = endpoints_data["solscan"]["base_urls"]
                        
                        if base_urls:
                            # Update base endpoints with working ones first
                            self.base_endpoints = list(dict.fromkeys(base_urls + self.base_endpoints))
                            logger.info(f"Updated SolScan base endpoints from config: {self.base_endpoints}")
        except Exception as e:
            logger.error(f"Error loading API endpoints: {e}")
    
    def _open_circuit_breaker(self) -> None:
        """Open the circuit breaker"""
        self.circuit_open = True
        self.circuit_open_time = time.time()
        logger.warning("SolScan circuit breaker opened")
    
    def _check_circuit_breaker(self) -> bool:
        """
        Check if circuit breaker is open.
        
        Returns:
            True if circuit is closed (requests allowed), False if open
        """
        if self.circuit_open:
            # Check if enough time has passed to reset
            if time.time() - self.circuit_open_time > self.circuit_reset_timeout:
                # Reset circuit breaker
                self.circuit_open = False
                logger.info("SolScan circuit breaker reset")
                return True
            else:
                return False
        else:
            return True
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(headers=self.headers)
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    async def _make_request(self, endpoint_type: str, params: Dict[str, Any] = {}, retry_count: int = 0) -> Optional[Any]:
        """
        Make a request to the SolScan API.
        
        Args:
            endpoint_type: Type of endpoint
            params: Query parameters
            retry_count: Number of retries
            
        Returns:
            Response data or None on failure
        """
        # Check if circuit breaker is open
        if not self._check_circuit_breaker():
            logger.warning("SolScan circuit breaker is open, skipping request")
            return None
        
        # Ensure session
        await self.ensure_session()
        
        # Try each base endpoint
        for i, base_url in enumerate(self.base_endpoints):
            # Get endpoint path
            path = self.endpoint_paths.get(endpoint_type)
            
            if not path:
                logger.error(f"Unknown endpoint type: {endpoint_type}")
                return None
            
            # Special case for v2 token meta
            if endpoint_type == "v2_token_meta" and "v2" not in base_url:
                continue
            
            # Build URL
            url = f"{base_url}{path}"
            
            try:
                # Set longer timeout for SolScan
                timeout = aiohttp.ClientTimeout(total=15)
                
                # Make request
                async with self.session.get(url, params=params, timeout=timeout) as response:
                    # Handle rate limits
                    if response.status == 429:
                        logger.warning(f"Rate limited by SolScan: {url}")
                        
                        # Try next endpoint or wait if last endpoint
                        if i == len(self.base_endpoints) - 1 and retry_count < 3:
                            # Exponential backoff
                            wait_time = (2 ** retry_count) * (random.random() + 0.5)
                            logger.info(f"Retrying in {wait_time:.1f} seconds...")
                            await asyncio.sleep(wait_time)
                            return await self._make_request(endpoint_type, params, retry_count + 1)
                        else:
                            continue
                    
                    # Handle auth errors
                    elif response.status in [401, 403]:
                        logger.warning(f"Authentication error with SolScan: {url}")
                        
                        # If we have an API key and not using it yet
                        if self.api_key and "token" not in self.headers:
                            self.headers["token"] = self.api_key
                            logger.info("Added API key to headers")
                            
                            # Retry with API key
                            if retry_count < 2:
                                return await self._make_request(endpoint_type, params, retry_count + 1)
                        
                        # Try next endpoint
                        continue
                    
                    # Handle not found
                    elif response.status == 404:
                        logger.warning(f"Not found in SolScan: {url}")
                        
                        # Try next endpoint
                        continue
                    
                    # Handle successful response
                    elif response.status < 400:
                        # Get response data
                        data = await response.json()
                        
                        # Remember this base URL as it's working
                        if base_url != self.base_endpoints[0]:
                            # Move this base URL to the top
                            self.base_endpoints.remove(base_url)
                            self.base_endpoints.insert(0, base_url)
                            logger.info(f"Moved {base_url} to top of SolScan endpoints")
                        
                        return data
                    
                    # Handle other errors
                    else:
                        logger.warning(f"SolScan API error: {response.status} - {url}")
                        
                        # Try next endpoint
                        continue
            
            except asyncio.TimeoutError:
                logger.warning(f"SolScan request timed out: {url}")
                
                # Try next endpoint
                continue
            
            except Exception as e:
                logger.error(f"Error making SolScan request to {url}: {str(e)}")
                
                # Try next endpoint
                continue
        
        # If we get here, all endpoints failed
        if retry_count < 2:
            # Retry once more after a pause
            wait_time = 2 + random.random()
            logger.info(f"All SolScan endpoints failed, retrying in {wait_time:.1f} seconds...")
            await asyncio.sleep(wait_time)
            return await self._make_request(endpoint_type, params, retry_count + 1)
        else:
            # Open circuit breaker
            self._open_circuit_breaker()
            logger.error("All SolScan endpoints failed, giving up")
            return None
    
    async def get_token_metadata(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token metadata from SolScan.
        
        Args:
            token_address: Token address
            
        Returns:
            Token metadata or None on failure
        """
        # Check cache
        cache_key = f"token_meta_{token_address}"
        cached_data = self._get_from_cache(cache_key)
        
        if cached_data:
            return cached_data
        
        # Try v1 endpoint first
        params = {"tokenAddress": token_address}
        data = await self._make_request("token_meta", params)
        
        # If that fails, try v2 endpoint
        if not data:
            params = {"address": token_address}
            data = await self._make_request("v2_token_meta", params)
        
        # If direct API calls fail, try fallback
        if not data:
            logger.info(f"Primary API failed for token metadata, trying fallback for {token_address}")
            try:
                # Import here to avoid circular imports
                from api_fallback_manager import get_fallback_manager
                
                # Get fallback manager
                fallback_manager = get_fallback_manager()
                
                # Try fallback
                data = await fallback_manager.get_fallback("solscan", "get_token_metadata", token_address)
                logger.info(f"Fallback result for {token_address}: {'Success' if data else 'Failed'}")
                
            except Exception as e:
                logger.error(f"Error using fallback for token metadata: {e}")
        
        # If data is returned, cache it
        if data:
            self._add_to_cache(cache_key, data)
        
        return data
    
    async def get_token_holders(self, token_address: str, limit: int = 10, offset: int = 0) -> Optional[Dict[str, Any]]:
        """
        Get token holders from SolScan.
        
        Args:
            token_address: Token address
            limit: Number of holders to return
            offset: Offset for pagination
            
        Returns:
            Token holders or None on failure
        """
        # Check cache
        cache_key = f"token_holders_{token_address}_{limit}_{offset}"
        cached_data = self._get_from_cache(cache_key)
        
        if cached_data:
            return cached_data
        
        # Make request
        params = {
            "tokenAddress": token_address,
            "limit": limit,
            "offset": offset
        }
        
        data = await self._make_request("token_holders", params)
        
        # If direct API calls fail, try fallback
        if not data:
            logger.info(f"Primary API failed for token holders, trying fallback for {token_address}")
            try:
                # Import here to avoid circular imports
                from api_fallback_manager import get_fallback_manager
                
                # Get fallback manager
                fallback_manager = get_fallback_manager()
                
                # Try fallback
                data = await fallback_manager.get_fallback("solscan", "get_token_holders", token_address, limit)
                logger.info(f"Fallback result for holders of {token_address}: {'Success' if data else 'Failed'}")
                
            except Exception as e:
                logger.error(f"Error using fallback for token holders: {e}")
        
        # If data is returned, cache it
        if data:
            self._add_to_cache(cache_key, data)
        
        return data
    
    async def get_account_info(self, account_address: str) -> Optional[Dict[str, Any]]:
        """
        Get account information from SolScan.
        
        Args:
            account_address: Account address
            
        Returns:
            Account information or None on failure
        """
        # Check cache
        cache_key = f"account_info_{account_address}"
        cached_data = self._get_from_cache(cache_key)
        
        if cached_data:
            return cached_data
        
        # Make request
        params = {"account": account_address}
        data = await self._make_request("account_info", params)
        
        # If data is returned, cache it
        if data:
            self._add_to_cache(cache_key, data)
        
        return data
    
    async def get_transaction(self, tx_signature: str) -> Optional[Dict[str, Any]]:
        """
        Get transaction information from SolScan.
        
        Args:
            tx_signature: Transaction signature
            
        Returns:
            Transaction information or None on failure
        """
        # Check cache
        cache_key = f"transaction_{tx_signature}"
        cached_data = self._get_from_cache(cache_key)
        
        if cached_data:
            return cached_data
        
        # Make request
        params = {"tx": tx_signature}
        data = await self._make_request("transaction", params)
        
        # If data is returned, cache it
        if data:
            self._add_to_cache(cache_key, data)
        
        return data
    
    async def is_token_verified(self, token_address: str) -> bool:
        """
        Check if a token is verified on SolScan.
        
        Args:
            token_address: Token address
            
        Returns:
            True if token is verified, False otherwise
        """
        # Get token metadata
        metadata = await self.get_token_metadata(token_address)
        
        if metadata:
            # Check for verification status
            verification = metadata.get("tag", {}).get("verification")
            if verification in ["verified", "community"]:
                return True
            
        # If direct API verification fails, try fallback
        if not metadata or "verification" not in str(metadata):
            logger.info(f"Primary API failed for token verification, trying fallback for {token_address}")
            try:
                # Import here to avoid circular imports
                from api_fallback_manager import get_fallback_manager
                
                # Get fallback manager
                fallback_manager = get_fallback_manager()
                
                # Try fallback
                is_verified = await fallback_manager.get_fallback("solscan", "is_token_verified", token_address)
                logger.info(f"Fallback verification result for {token_address}: {is_verified}")
                
                return bool(is_verified)
                
            except Exception as e:
                logger.error(f"Error using fallback for token verification: {e}")
        
        return False
    
    async def get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get comprehensive token information from SolScan.
        
        Args:
            token_address: Token address
            
        Returns:
            Token information or None on failure
        """
        # Get token metadata
        metadata = await self.get_token_metadata(token_address)
        
        if not metadata:
            return None
        
        # Get token holders
        holders = await self.get_token_holders(token_address, limit=5)
        
        # Combine information
        info = {
            "address": token_address,
            "metadata": metadata,
            "holders": holders if holders else [],
            "verified": metadata.get("tag", {}).get("verification") == "verified"
        }
        
        return info

async def test_client():
    """Test the adaptive SolScan client"""
    client = AdaptiveSolScanClient()
    
    # Test with a well-known token (BONK)
    token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
    
    # Get token info
    info = await client.get_token_info(token_address)
    
    if info:
        print(f"Token info for {token_address}:")
        print(f"Name: {info['metadata'].get('name', 'Unknown')}")
        print(f"Symbol: {info['metadata'].get('symbol', 'Unknown')}")
        print(f"Verified: {info['verified']}")
        print(f"Holders: {len(info['holders'])}")
    else:
        print(f"Failed to get token info for {token_address}")
    
    # Close the client
    await client.close()

if __name__ == "__main__":
    asyncio.run(test_client())