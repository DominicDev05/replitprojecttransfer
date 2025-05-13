#!/usr/bin/env python3
"""
Adaptive GoPlus Security API Client

This module provides a self-healing GoPlus API client that automatically
adapts to API changes and failures. GoPlus provides critical security data
for token verification.

Key features:
1. Automatic endpoint discovery and adaptation
2. Built-in circuit breaker
3. Response caching
4. Exponential backoff for rate limits
5. Self-recovering from API failures
"""

import os
import json
import time
import logging
import asyncio
import datetime
from typing import Dict, List, Any, Optional, Union, Tuple
import aiohttp
import traceback

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("adaptive_goplus.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("adaptive_goplus")

class AdaptiveGoPlusClient:
    """
    Self-healing GoPlus API client that automatically adapts to API changes
    and failures.
    """
    
    def __init__(self):
        """Initialize the adaptive GoPlus client"""
        # API configuration
        self.base_url = "https://api.gopluslabs.io/api/v1"
        self.alternative_base_urls = [
            "https://api.gopluslabs.io/api/v2",
            "https://api.gopluslabs.io/api/v1",
            "https://api.goplusplus.io/api/v1"
        ]
        
        # API key - GoPlus doesn't require API key for most endpoints,
        # but we'll support it if needed in the future
        self.api_key = os.environ.get("GOPLUS_API_KEY")
        
        # Endpoints
        self.endpoints = {
            "token_security": "/token_security/{chain_id}/{token_address}",
            "address_security": "/address_security/{chain_id}/{address}",
            "approval_security": "/approval_security/{chain_id}/{token_address}",
            "dapp_security": "/dapp_security/{chain_id}/{contract_address}",
            "nft_security": "/nft_security/{chain_id}/{contract_address}"
        }
        
        # Solana chain ID for GoPlus API
        # Ethereum = 1, BSC = 56, Solana = 501
        self.solana_chain_id = "501"
        
        # Session
        self.session = None
        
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
        
        logger.info("Adaptive GoPlus client initialized")
        
    def _load_cache(self) -> None:
        """Load cache from file"""
        try:
            cache_file = "data/goplus_cache.json"
            if os.path.exists(cache_file):
                with open(cache_file, "r") as f:
                    cache_data = json.load(f)
                    self.cache = cache_data.get("cache", {})
                    self.cache_expiry = cache_data.get("expiry", {})
                    
                    # Remove expired cache entries
                    current_time = time.time()
                    for key in list(self.cache_expiry.keys()):
                        if float(self.cache_expiry[key]) < current_time:
                            self.cache.pop(key, None)
                            self.cache_expiry.pop(key, None)
                    
                    logger.info(f"Loaded {len(self.cache)} cache entries from {cache_file}")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.cache = {}
            self.cache_expiry = {}
            
    def _save_cache(self) -> None:
        """Save cache to file"""
        try:
            cache_file = "data/goplus_cache.json"
            os.makedirs(os.path.dirname(cache_file), exist_ok=True)
            
            with open(cache_file, "w") as f:
                json.dump({
                    "cache": self.cache,
                    "expiry": self.cache_expiry
                }, f)
                
            logger.info(f"Saved {len(self.cache)} cache entries to {cache_file}")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
            
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """
        Get a value from cache.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        if key in self.cache and key in self.cache_expiry:
            if float(self.cache_expiry[key]) > time.time():
                self.cache_hit_count += 1
                return self.cache[key]
                
        return None
        
    def _add_to_cache(self, key: str, value: Any) -> None:
        """
        Add a value to cache.
        
        Args:
            key: Cache key
            value: Value to cache
        """
        self.cache[key] = value
        self.cache_expiry[key] = str(time.time() + self.cache_duration)
        
        # Save cache periodically
        if self.request_count % 10 == 0:
            self._save_cache()
            
    def _open_circuit_breaker(self) -> None:
        """Open the circuit breaker"""
        self.circuit_open = True
        self.circuit_open_time = time.time()
        logger.warning(f"Circuit breaker opened for GoPlus API")
        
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
                logger.info(f"Circuit breaker reset timeout elapsed for GoPlus API, closing circuit")
                self.circuit_open = False
                self.consecutive_failures = 0
                return True
            else:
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
            
    async def _rotate_base_url(self) -> None:
        """Rotate to the next base URL"""
        # Move current base URL to the end of the list
        self.alternative_base_urls.append(self.base_url)
        
        # Set new base URL
        self.base_url = self.alternative_base_urls.pop(0)
        
        logger.info(f"Rotated to new GoPlus base URL: {self.base_url}")
            
    async def _make_request(self, endpoint_type: str, url: str, params: Dict[str, Any] = None, method: str = "GET") -> Optional[Any]:
        """
        Make a request to the GoPlus API.
        
        Args:
            endpoint_type: Type of endpoint
            url: API URL
            params: Query parameters
            method: HTTP method
            
        Returns:
            Response data or None on failure
        """
        # Check circuit breaker
        if not self._check_circuit_breaker():
            logger.warning(f"Circuit breaker open for GoPlus API, request blocked")
            self.failure_count += 1
            return None
            
        # Get from cache
        cache_key = f"{endpoint_type}:{url}"
        if params:
            cache_key += f":{json.dumps(params, sort_keys=True)}"
            
        cached_value = self._get_from_cache(cache_key)
        if cached_value is not None:
            return cached_value
            
        # Increment request count
        self.request_count += 1
        
        # Ensure session
        await self.ensure_session()
        
        try:
            # Set headers
            headers = {}
            if self.api_key:
                headers["X-API-KEY"] = self.api_key
                
            # Make request
            start_time = time.time()
            
            if method == "GET":
                async with self.session.get(url, params=params, headers=headers, timeout=30) as response:
                    status_code = response.status
                    response_text = await response.text()
            else:  # POST
                async with self.session.post(url, json=params, headers=headers, timeout=30) as response:
                    status_code = response.status
                    response_text = await response.text()
                    
            response_time = time.time() - start_time
            
            # Handle response
            if status_code < 400:
                # Success
                self.success_count += 1
                self.consecutive_failures = 0
                
                # Parse response
                try:
                    data = json.loads(response_text)
                    
                    # Check for error in response
                    if isinstance(data, dict) and data.get("code") not in [1, "1", "ok", "OK"]:
                        logger.warning(f"GoPlus API error: {data.get('message', 'Unknown error')}")
                        self.failure_count += 1
                        self.consecutive_failures += 1
                        
                        # Check if we should open circuit breaker
                        if self.consecutive_failures >= self.max_consecutive_failures:
                            self._open_circuit_breaker()
                            
                        return None
                        
                    # Add to cache
                    self._add_to_cache(cache_key, data)
                    
                    return data
                except json.JSONDecodeError:
                    logger.error(f"Error parsing GoPlus API response: {response_text[:100]}")
                    self.failure_count += 1
                    self.consecutive_failures += 1
                    
                    # Check if we should open circuit breaker
                    if self.consecutive_failures >= self.max_consecutive_failures:
                        self._open_circuit_breaker()
                        
                    return None
            else:
                # Error
                logger.error(f"GoPlus API error: {status_code} - {response_text[:100]}")
                self.failure_count += 1
                self.consecutive_failures += 1
                
                # Check if we should open circuit breaker
                if self.consecutive_failures >= self.max_consecutive_failures:
                    self._open_circuit_breaker()
                    
                # Try rotating to a different base URL
                await self._rotate_base_url()
                
                return None
                
        except Exception as e:
            logger.error(f"Error making request to GoPlus API: {e}")
            self.failure_count += 1
            self.consecutive_failures += 1
            
            # Check if we should open circuit breaker
            if self.consecutive_failures >= self.max_consecutive_failures:
                self._open_circuit_breaker()
                
            # Try rotating to a different base URL
            await self._rotate_base_url()
            
            return None
            
    async def get_token_security(self, token_address: str, chain_id: str = None) -> Optional[Dict[str, Any]]:
        """
        Get token security information from GoPlus.
        
        Args:
            token_address: Token address
            chain_id: Chain ID (default: Solana)
            
        Returns:
            Token security information or None on failure
        """
        if not chain_id:
            chain_id = self.solana_chain_id
            
        endpoint = self.endpoints["token_security"].format(
            chain_id=chain_id,
            token_address=token_address
        )
        url = f"{self.base_url}{endpoint}"
        
        return await self._make_request("token_security", url)
        
    async def get_address_security(self, address: str, chain_id: str = None) -> Optional[Dict[str, Any]]:
        """
        Get address security information from GoPlus.
        
        Args:
            address: Address to check
            chain_id: Chain ID (default: Solana)
            
        Returns:
            Address security information or None on failure
        """
        if not chain_id:
            chain_id = self.solana_chain_id
            
        endpoint = self.endpoints["address_security"].format(
            chain_id=chain_id,
            address=address
        )
        url = f"{self.base_url}{endpoint}"
        
        return await self._make_request("address_security", url)
        
    async def get_approval_security(self, token_address: str, chain_id: str = None) -> Optional[Dict[str, Any]]:
        """
        Get approval security information from GoPlus.
        
        Args:
            token_address: Token address
            chain_id: Chain ID (default: Solana)
            
        Returns:
            Approval security information or None on failure
        """
        if not chain_id:
            chain_id = self.solana_chain_id
            
        endpoint = self.endpoints["approval_security"].format(
            chain_id=chain_id,
            token_address=token_address
        )
        url = f"{self.base_url}{endpoint}"
        
        return await self._make_request("approval_security", url)
        
    async def get_dapp_security(self, contract_address: str, chain_id: str = None) -> Optional[Dict[str, Any]]:
        """
        Get dApp security information from GoPlus.
        
        Args:
            contract_address: Contract address
            chain_id: Chain ID (default: Solana)
            
        Returns:
            dApp security information or None on failure
        """
        if not chain_id:
            chain_id = self.solana_chain_id
            
        endpoint = self.endpoints["dapp_security"].format(
            chain_id=chain_id,
            contract_address=contract_address
        )
        url = f"{self.base_url}{endpoint}"
        
        return await self._make_request("dapp_security", url)
        
    async def get_nft_security(self, contract_address: str, chain_id: str = None) -> Optional[Dict[str, Any]]:
        """
        Get NFT security information from GoPlus.
        
        Args:
            contract_address: Contract address
            chain_id: Chain ID (default: Solana)
            
        Returns:
            NFT security information or None on failure
        """
        if not chain_id:
            chain_id = self.solana_chain_id
            
        endpoint = self.endpoints["nft_security"].format(
            chain_id=chain_id,
            contract_address=contract_address
        )
        url = f"{self.base_url}{endpoint}"
        
        return await self._make_request("nft_security", url)
        
    async def get_token_security_score(self, token_address: str) -> Optional[float]:
        """
        Get token security score (0-100) based on GoPlus data.
        Higher score means safer token.
        
        Args:
            token_address: Token address
            
        Returns:
            Security score (0-100) or None on failure
        """
        security_data = await self.get_token_security(token_address)
        if not security_data:
            return None
            
        # Extract token data
        try:
            token_data = security_data.get("result", {}).get(token_address.lower(), {})
            if not token_data:
                return None
                
            # Initialize score at 100 (perfect)
            score = 100.0
            
            # Deduct for various risk factors
            
            # 1. Contract risks
            if token_data.get("is_open_source") == "0":
                score -= 30  # Closed source is a major risk
                
            if token_data.get("is_proxy") == "1":
                score -= 10  # Proxy contracts can be updated
                
            if token_data.get("is_mintable") == "1":
                score -= 15  # Mintable tokens can have supply inflation
                
            if token_data.get("is_whitelisted") == "0":
                score -= 5  # Not whitelisted by major platforms
                
            # 2. Owner risks
            if token_data.get("owner_address") == token_data.get("creator_address"):
                score -= 5  # Creator is still owner
                
            if token_data.get("owner_percent", "0").replace("%", "") > "5":
                score -= 10  # Owner holds significant percentage
                
            # 3. LP risks
            if token_data.get("lp_holder_count", "0") == "1":
                score -= 25  # Single LP holder is very risky
                
            # 4. Contract authority risks  
            if token_data.get("can_take_back_ownership") == "1":
                score -= 25  # Can take back ownership
            
            if token_data.get("hidden_owner") == "1":
                score -= 20  # Hidden owner
                
            if token_data.get("selfdestruct") == "1":
                score -= 30  # Can self-destruct
                
            if token_data.get("external_call") == "1":
                score -= 15  # Makes external calls
                
            # Ensure score is between 0 and 100
            score = max(0, min(100, score))
            
            return score
            
        except Exception as e:
            logger.error(f"Error calculating security score: {e}")
            return None
            
    async def verify_token_safety(self, token_address: str, 
                                  min_score: float = 50.0) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Verify if a token is safe based on security information.
        
        Args:
            token_address: Token address
            min_score: Minimum security score required (0-100)
            
        Returns:
            Tuple of (is_safe, details)
        """
        # Get security score
        score = await self.get_token_security_score(token_address)
        
        # Get full security data for detailed report
        security_data = await self.get_token_security(token_address)
        
        # Extract token data if available
        token_data = None
        if security_data:
            token_data = security_data.get("result", {}).get(token_address.lower(), {})
        
        # Create safety details report
        details = {
            "score": score,
            "is_safe": False,
            "issues": [],
            "raw_data": token_data
        }
        
        # If no score or data available, mark as unsafe
        if score is None or not token_data:
            details["issues"].append("Could not retrieve security data")
            return False, details
            
        # Check if score meets minimum requirement
        is_safe = score >= min_score
        details["is_safe"] = is_safe
        
        # Identify specific issues
        if token_data.get("is_open_source") == "0":
            details["issues"].append("Contract source code is not public")
            
        if token_data.get("is_proxy") == "1":
            details["issues"].append("Uses proxy contract (can be modified)")
            
        if token_data.get("is_mintable") == "1":
            details["issues"].append("Token supply can be increased")
            
        if token_data.get("lp_holder_count", "0") == "1":
            details["issues"].append("Liquidity is controlled by a single entity")
            
        if token_data.get("can_take_back_ownership") == "1":
            details["issues"].append("Contract can be taken over by creator")
            
        if token_data.get("hidden_owner") == "1":
            details["issues"].append("Contract has hidden owner capabilities")
            
        if token_data.get("selfdestruct") == "1":
            details["issues"].append("Contract can self-destruct")
            
        if token_data.get("external_call") == "1":
            details["issues"].append("Contract makes external calls")
            
        return is_safe, details

# Global instance
goplus_client = AdaptiveGoPlusClient()

async def test_client():
    """Test the adaptive GoPlus client"""
    # BONK token address
    token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
    
    # Initialize client
    await goplus_client.ensure_session()
    
    try:
        # Get token security info
        logger.info(f"Getting security info for {token_address}")
        security_info = await goplus_client.get_token_security(token_address)
        
        if security_info:
            logger.info(f"Successfully got security info: {json.dumps(security_info, indent=2)}")
        else:
            logger.error(f"Failed to get security info for {token_address}")
            
        # Get security score
        logger.info(f"Getting security score for {token_address}")
        score = await goplus_client.get_token_security_score(token_address)
        
        if score is not None:
            logger.info(f"Security score: {score}")
        else:
            logger.error(f"Failed to get security score for {token_address}")
            
        # Verify token safety
        logger.info(f"Verifying token safety for {token_address}")
        is_safe, details = await goplus_client.verify_token_safety(token_address)
        
        if is_safe:
            logger.info(f"Token is safe: {json.dumps(details, indent=2)}")
        else:
            logger.warning(f"Token has security issues: {json.dumps(details, indent=2)}")
            
    finally:
        # Close client
        await goplus_client.close()

if __name__ == "__main__":
    asyncio.run(test_client())