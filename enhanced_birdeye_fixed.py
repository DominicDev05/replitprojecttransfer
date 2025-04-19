"""
Enhanced BirdEye API Client - Fixed Version

This module provides a more robust implementation of the BirdEye API client
with support for multiple alternative endpoints and proper rate limiting.
"""

import os
import time
import json
import random
import logging
from typing import Dict, List, Any, Optional, Tuple

# Get BirdEye API key from environment
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "92bffd0284fa49a183d9fbabcaa71b83")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Constants
DEFAULT_TIMEOUT = 10.0  # seconds
CACHE_TTL = 300  # 5 minutes

class EnhancedBirdEyeClient:
    """
    Enhanced BirdEye API client with multiple endpoint options and fallback
    """
    
    # Primary endpoints that are known to work
    PRIMARY_ENDPOINTS = [
        {
            "url": "https://public-api.birdeye.so/defi/price",
            "params": {"address": "{token}"},
            "data_path": "data.value"
        }
    ]
    
    # Alternative endpoints to try if primary ones fail
    ALTERNATIVE_ENDPOINTS = [
        {
            "url": "https://public-api.birdeye.so/public/price",
            "params": {"address": "{token}"},
            "data_path": "data.value"
        },
        {
            "url": "https://api.birdeye.so/defi/price",
            "params": {"address": "{token}"},
            "data_path": "data.value"
        }
    ]
    
    # Discovery endpoints
    DISCOVERY_ENDPOINTS = [
        {
            "url": "https://public-api.birdeye.so/defi/tokenlist",
            "params": {"offset": 0, "limit": "{limit}"},
            "data_path": "data.tokens"
        },
        {
            "url": "https://public-api.birdeye.so/public/token_list",
            "params": {"offset": 0, "limit": "{limit}"},
            "data_path": "data.tokens"
        }
    ]
    
    def __init__(self, api_key: str = BIRDEYE_API_KEY):
        """Initialize the client with API key"""
        self.api_key = api_key
        self.base_headers = {"x-api-key": self.api_key}
    
    async def __aenter__(self):
        """Create session on enter"""
        # No need to create a session as we're using rate_limited_request
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Close session on exit"""
        # No need to close session as we're using rate_limited_request
        pass
    
    async def _make_request(self, url: str, method: str = "GET", 
                          headers: Dict = None, params: Dict = None, 
                          data: Dict = None) -> Tuple[bool, Any]:
        """
        Make HTTP request with rate limiting, caching, and retry logic
        
        Parameters:
        - url: Request URL
        - method: HTTP method
        - headers: Request headers
        - params: URL parameters
        - data: Request body data
        
        Returns:
        - Tuple of (success, data)
        """
        from rate_limited_api import rate_limited_request
        
        # Set default headers if none provided
        if headers is None:
            headers = self.base_headers.copy()
        else:
            # Merge with base headers
            merged_headers = self.base_headers.copy()
            merged_headers.update(headers)
            headers = merged_headers
        
        # Make the request using our rate limited API
        success, response_data = await rate_limited_request(
            api_name="birdeye",
            url=url,
            method=method,
            headers=headers,
            params=params,
            data=data,
            cache_ttl=CACHE_TTL,
            max_retries=2
        )
        
        return success, response_data
    
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get current price of a token
        
        Parameters:
        - token_address: Token address/mint
        
        Returns:
        - Current price as float or None if failed
        """
        # Try primary endpoints first
        for endpoint in self.PRIMARY_ENDPOINTS:
            url = endpoint["url"]
            params = {k: v.format(token=token_address) if isinstance(v, str) else v 
                    for k, v in endpoint["params"].items()}
            
            success, data = await self._make_request(url, params=params)
            
            if success and isinstance(data, dict) and "data" in data:
                try:
                    price_value = data["data"].get("value")
                    if price_value is not None:
                        try:
                            price = float(price_value)
                            return price
                        except (ValueError, TypeError):
                            logger.warning(f"Failed to convert price to float: {price_value}")
                except Exception as e:
                    logger.warning(f"Error extracting price from response: {e}")
        
        # If primary endpoints fail, try alternatives
        for endpoint in self.ALTERNATIVE_ENDPOINTS:
            url = endpoint["url"]
            params = {k: v.format(token=token_address) if isinstance(v, str) else v 
                    for k, v in endpoint["params"].items()}
            
            success, data = await self._make_request(url, params=params)
            
            if success and isinstance(data, dict) and "data" in data:
                try:
                    price_value = data["data"].get("value")
                    if price_value is not None:
                        try:
                            price = float(price_value)
                            return price
                        except (ValueError, TypeError):
                            logger.warning(f"Failed to convert price to float: {price_value}")
                except Exception as e:
                    logger.warning(f"Error extracting price from response: {e}")
        
        # If all endpoints fail, return None
        return None
    
    async def get_token_details(self, token_address: str) -> Optional[Dict]:
        """
        Get detailed information about a specific token
        
        Parameters:
        - token_address: Token address/mint
        
        Returns:
        - Dictionary with token details or None if failed
        """
        # First, get the price
        price = await self.get_token_price(token_address)
        
        # If we can't get the price, we can't get other details
        if price is None:
            return None
        
        # Create a minimal token details object based on the price
        token_details = {
            "address": token_address,
            "price": price,
            "symbol": "",  # We don't have this info yet
            "name": "",    # We don't have this info yet
            "timestamp": int(time.time() * 1000)
        }
        
        # Try to get more details from different endpoints
        detail_endpoints = [
            {"url": "https://public-api.birdeye.so/defi/token_list/info", "params": {"address": token_address}},
            {"url": "https://public-api.birdeye.so/public/token_info", "params": {"address": token_address}},
            {"url": "https://public-api.birdeye.so/defi/token", "params": {"address": token_address}}
        ]
        
        for endpoint in detail_endpoints:
            url = endpoint["url"]
            params = endpoint["params"]
            
            try:
                success, data = await self._make_request(url, params=params)
                
                if success and isinstance(data, dict) and "data" in data:
                    token_info = data.get("data", {})
                    
                    if token_info and isinstance(token_info, dict):
                        # Update token details with any available info
                        token_details.update({
                            "symbol": token_info.get("symbol", token_details.get("symbol", "")),
                            "name": token_info.get("name", token_details.get("name", "")),
                            "decimals": token_info.get("decimals", token_details.get("decimals", 9)),
                            "supply": token_info.get("supply", token_details.get("supply", 0)),
                            "holders": token_info.get("holders", token_details.get("holders", 0)),
                            "volume_24h": token_info.get("volume24h", token_details.get("volume_24h", 0)),
                            "liquidity": token_info.get("liquidity", token_details.get("liquidity", 0)),
                            "market_cap": token_info.get("mc", token_details.get("market_cap", 0))
                        })
                        
                        # If we got some basic info, consider it a success
                        if token_details.get("symbol") or token_details.get("name"):
                            break
            except Exception as e:
                logger.warning(f"Error fetching token details from {url}: {e}")
                
        # If we couldn't get symbol or name, try to extract from on-chain data (this would require solana APIs)
        # For now, we'll just use the token address to create a basic identifier
        if not token_details.get("symbol") and not token_details.get("name"):
            token_details["symbol"] = token_address[:4]  # First 4 chars of address
            token_details["name"] = f"Token {token_address[:8]}"  # First 8 chars of address
        
        return token_details
    
    async def discover_tokens(self, limit: int = 100, max_age_hours: int = 48) -> List[Dict]:
        """
        Discover recently listed tokens
        
        Parameters:
        - limit: Maximum number of tokens to return
        - max_age_hours: Maximum age of tokens in hours
        
        Returns:
        - List of token data
        """
        discovered_tokens = []
        
        # Try each discovery endpoint
        for endpoint in self.DISCOVERY_ENDPOINTS:
            url = endpoint["url"]
            params = {k: v.format(limit=limit) if isinstance(v, str) else v 
                     for k, v in endpoint["params"].items()}
            
            success, data = await self._make_request(url, params=params)
            
            if success and isinstance(data, dict) and "data" in data:
                try:
                    # Extract tokens based on data path
                    tokens_data = data.get("data", {}).get("tokens", [])
                    
                    if tokens_data and isinstance(tokens_data, list):
                        # Normalize token data
                        normalized_tokens = self._normalize_token_data(tokens_data)
                        
                        # Filter by age
                        filtered_tokens = self._filter_by_age(normalized_tokens, max_age_hours)
                        
                        if filtered_tokens:
                            discovered_tokens.extend(filtered_tokens)
                            if len(discovered_tokens) >= limit:
                                discovered_tokens = discovered_tokens[:limit]
                                break
                except Exception as e:
                    logger.warning(f"Error processing discovery results: {e}")
        
        # Return discovered tokens
        return discovered_tokens
    
    def _normalize_token_data(self, tokens: List[Dict]) -> List[Dict]:
        """
        Normalize token data from different API formats
        
        Parameters:
        - tokens: Raw token data from API
        
        Returns:
        - List of normalized token data
        """
        normalized = []
        
        for token in tokens:
            if not isinstance(token, dict):
                continue
                
            normalized_token = {
                "address": token.get("address", token.get("mint", "")),
                "symbol": token.get("symbol", ""),
                "name": token.get("name", ""),
                "price": float(token.get("price", 0)),
                "liquidity": float(token.get("liquidity", 0)),
                "volume_24h": float(token.get("volume24h", 0)),
                "market_cap": float(token.get("mc", 0)),
                "created_at": token.get("created_at", int(time.time() * 1000)),
                "holders": token.get("holders", 0)
            }
            
            # If address is missing, skip
            if not normalized_token["address"]:
                continue
                
            normalized.append(normalized_token)
            
        return normalized
    
    def _filter_by_age(self, tokens: List[Dict], max_age_hours: int) -> List[Dict]:
        """
        Filter tokens by age
        
        Parameters:
        - tokens: List of token data
        - max_age_hours: Maximum age in hours
        
        Returns:
        - Filtered list of tokens
        """
        # Convert max_age_hours to milliseconds
        max_age_ms = max_age_hours * 60 * 60 * 1000
        current_time = int(time.time() * 1000)
        
        filtered = []
        
        for token in tokens:
            created_at = token.get("created_at", 0)
            
            # Skip tokens without creation timestamp
            if not created_at:
                continue
                
            age_ms = current_time - created_at
            
            if age_ms <= max_age_ms:
                filtered.append(token)
        
        return filtered
    
    async def check_token_safety(self, token_address: str) -> Dict:
        """
        Check token safety using various signals
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - Safety check results
        """
        # Initialize safety result
        safety_result = {
            "is_safe": False,
            "risk_level": 5,  # Default to high risk
            "risk_factors": [],
            "checks_passed": [],
            "checks_failed": [],
            "token_details": {}
        }
        
        # Get token details
        token_details = await self.get_token_details(token_address)
        
        if not token_details:
            safety_result["risk_factors"].append("Failed to retrieve token details")
            safety_result["checks_failed"].append("token_details")
            return safety_result
        
        safety_result["token_details"] = token_details
        
        # Simple check: token has price
        if token_details.get("price", 0) > 0:
            safety_result["checks_passed"].append("has_price")
        else:
            safety_result["checks_failed"].append("has_price")
            safety_result["risk_factors"].append("Token has no price")
        
        # Simple check: token has liquidity
        if token_details.get("liquidity", 0) > 10000:  # $10K minimum liquidity
            safety_result["checks_passed"].append("has_liquidity")
        else:
            safety_result["checks_failed"].append("has_liquidity")
            safety_result["risk_factors"].append("Token has low liquidity")
        
        # Simple check: token has holders
        if token_details.get("holders", 0) > 100:  # 100+ holders
            safety_result["checks_passed"].append("has_holders")
        else:
            safety_result["checks_failed"].append("has_holders")
            safety_result["risk_factors"].append("Token has few holders")
        
        # Calculate risk level based on checks passed/failed
        checks_passed = len(safety_result["checks_passed"])
        checks_total = checks_passed + len(safety_result["checks_failed"])
        
        if checks_passed == checks_total:
            # All checks passed
            safety_result["risk_level"] = 1  # Low risk
            safety_result["is_safe"] = True
        elif checks_passed >= checks_total * 0.7:
            # 70%+ checks passed
            safety_result["risk_level"] = 2  # Moderate risk
            safety_result["is_safe"] = True
        elif checks_passed >= checks_total * 0.5:
            # 50%+ checks passed
            safety_result["risk_level"] = 3  # Medium risk
            safety_result["is_safe"] = False
        elif checks_passed >= checks_total * 0.3:
            # 30%+ checks passed
            safety_result["risk_level"] = 4  # High risk
            safety_result["is_safe"] = False
        else:
            # <30% checks passed
            safety_result["risk_level"] = 5  # Very high risk
            safety_result["is_safe"] = False
        
        return safety_result