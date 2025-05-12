"""
API Data Handler

This module provides standardized functions for handling data from various APIs
consistently with strong type checking and conversion.
"""

import logging
from typing import Any, Dict, List, Optional, Union, Callable
import inspect

# Import existing conversion utilities
from utils.conversion import (
    safe_int, safe_float, safe_bool, safe_str, 
    normalize_dict, convert_market_cap, get_safe_nested_value
)

# Setup logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# Don't use TypeVar as it's causing type issues

class APIDataHandler:
    """
    Standardized API data handling with consistent type conversion
    """
    
    @staticmethod
    def process_response(
        response_data: Any, 
        data_path: Optional[List[str]] = None,
        expected_type: Optional[type] = None
    ) -> Any:
        """
        Process an API response with standardized error handling
        
        Args:
            response_data: Raw API response data
            data_path: List of keys to navigate to target data
            expected_type: Expected type of the result
            
        Returns:
            Processed data of expected type or None if not available
        """
        try:
            # Handle None responses
            if response_data is None:
                logger.debug("API response is None")
                return None
                
            # Extract nested data if path provided
            if data_path:
                result = get_safe_nested_value(response_data, data_path)
            else:
                result = response_data
                
            # Validate type if expected_type provided
            if expected_type and result is not None:
                if not isinstance(result, expected_type):
                    logger.warning(
                        f"Type mismatch in API response: expected {expected_type.__name__}, "
                        f"got {type(result).__name__}"
                    )
                    # Try to convert types
                    if expected_type == int:
                        result = safe_int(result)
                    elif expected_type == float:
                        result = safe_float(result)
                    elif expected_type == bool:
                        result = safe_bool(result)
                    elif expected_type == str:
                        result = safe_str(result)
                    elif expected_type == dict and isinstance(result, (list, tuple)) and len(result) > 0:
                        # Handle case where result is a list but dict expected - take first item
                        logger.warning(f"Converting list to dict - taking first item from list of {len(result)} items")
                        result = result[0] if isinstance(result[0], dict) else {"value": result[0]}
                    elif expected_type == list and isinstance(result, dict):
                        # Handle case where result is a dict but list expected
                        logger.warning("Converting dict to list")
                        result = [result]
                        
            return result
        except Exception as e:
            logger.error(f"Error processing API response: {str(e)}")
            # Return appropriate default value based on expected type
            if expected_type == int:
                return 0
            elif expected_type == float:
                return 0.0
            elif expected_type == bool:
                return False
            elif expected_type == str:
                return ""
            elif expected_type == list:
                return []
            elif expected_type == dict:
                return {}
            return None
    
    @staticmethod
    def safe_api_call(func):
        """
        Decorator to add consistent error handling to API calls
        
        This decorator:
        1. Adds standard try/except with detailed error logging
        2. Returns default values for the function's return type on error
        3. Ensures consistent handling of None values
        
        Args:
            func: API function to decorate
            
        Returns:
            Decorated function with enhanced error handling
        """
        # Try to get return type hint, but don't rely on it
        try:
            return_type = inspect.signature(func).return_annotation
            if return_type is inspect.Signature.empty:
                return_type = Any
        except Exception:
            return_type = Any
        
        async def wrapper(*args, **kwargs):
            try:
                result = await func(*args, **kwargs)
                return result
            except Exception as e:
                # Get calling function name for better logging
                module = func.__module__
                name = func.__qualname__
                
                # Log detailed error information
                logger.error(f"Error in {module}.{name}: {str(e)}")
                
                # Return appropriate default based on return type
                if return_type is list or str(return_type).startswith("list"):
                    return []
                elif return_type is dict or str(return_type).startswith("dict"):
                    return {}
                elif return_type is int:
                    return 0
                elif return_type is float:
                    return 0.0
                elif return_type is str:
                    return ""
                elif return_type is bool:
                    return False
                return None
                
        return wrapper
    
    @staticmethod
    def normalize_token_data(data: Dict[str, Any], source: str) -> Dict[str, Any]:
        """
        Normalize token data from different API sources to a consistent format
        
        Args:
            data: Raw token data from API
            source: Source of the data ('helius', 'birdeye', 'dexscreener', 'solscan', 'jupiter')
            
        Returns:
            Normalized token data
        """
        if not data:
            return {}
            
        normalized = {
            "source": source,
            "address": None,
            "symbol": None,
            "name": None,
            "price_usd": 0.0,
            "market_cap": 0,
            "volume_24h": 0,
            "liquidity": 0,
            "created_at": None,
            "holders": [],
            "holder_count": 0
        }
        
        # Extract address field based on source format
        address_field = {
            "helius": "address",
            "birdeye": "address",
            "dexscreener": "address",
            "solscan": "mintAddress",
            "jupiter": "address"
        }.get(source, "address")
        
        normalized["address"] = data.get(address_field, data.get("address"))
        
        # Map source-specific fields to normalized format
        if source == "helius":
            normalized.update({
                "symbol": safe_str(data.get("symbol", "")),
                "name": safe_str(data.get("name", "")),
                "holder_count": safe_int(data.get("holderCount", 0)),
                "supply": safe_str(data.get("supply", "0")),
                # Ensure holders is a list even if API returns unexpected type
                "holders": data.get("largestAccounts", []) if isinstance(data.get("largestAccounts"), list) else []
            })
        elif source == "birdeye":
            normalized.update({
                "symbol": safe_str(data.get("symbol", "")),
                "name": safe_str(data.get("name", "")),
                "price_usd": safe_float(data.get("price_usd", 0.0)),
                "market_cap": convert_market_cap(data.get("market_cap", 0)),
                "volume_24h": safe_float(data.get("volume_24h", 0.0)),
                "created_at": data.get("created_at")
            })
        elif source == "dexscreener":
            normalized.update({
                "symbol": safe_str(data.get("symbol", "")),
                "name": safe_str(data.get("name", "")),
                "price_usd": safe_float(data.get("priceUsd", 0.0)),
                "market_cap": convert_market_cap(data.get("marketCap", 0)),
                "volume_24h": safe_float(data.get("volume24h", 0.0)),
                "liquidity": safe_float(data.get("liquidity", 0.0)),
                "created_at": data.get("pairCreatedAt")
            })
        elif source == "solscan":
            normalized.update({
                "symbol": safe_str(data.get("symbol", "")),
                "name": safe_str(data.get("name", "")),
                "supply": safe_str(data.get("supply", "0")),
                "holder_count": safe_int(data.get("holderCount", 0))
            })
        
        # Add logging for type debugging
        if logger.level <= logging.DEBUG:
            for key, value in normalized.items():
                if key in ["address", "symbol", "name", "supply", "price_usd", "market_cap", "volume_24h"]:
                    logger.debug(f"Normalized {key}: {value} (type: {type(value).__name__})")
                    
        return normalized
    
    @staticmethod
    def safe_access(data: Dict[str, Any], key_path: Union[str, List[str]], default: Any = None) -> Any:
        """
        Safely access nested data in dictionaries with path support
        
        Args:
            data: Dictionary to access
            key_path: Either a dot-separated string or list of keys representing the path
            default: Default value to return if path doesn't exist
            
        Returns:
            Value at the path or default
        """
        if not data:
            return default
            
        if isinstance(key_path, str):
            key_path = key_path.split('.')
            
        current = data
        for key in key_path:
            if not isinstance(current, dict) or key not in current:
                return default
            current = current[key]
            
        return current
    
    @staticmethod
    def standardize_token_address(token_address: str) -> str:
        """
        Standardize a token address to the canonical format
        
        Args:
            token_address: Token address in any format
            
        Returns:
            Standardized token address
        """
        if not token_address:
            return ""
            
        # Remove any prefixes (like 'solana:')
        if ':' in token_address:
            token_address = token_address.split(':')[-1]
            
        # Remove any whitespace
        token_address = token_address.strip()
        
        # Return the standardized address
        return token_address