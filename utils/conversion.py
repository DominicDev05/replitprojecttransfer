"""
Type Conversion Utilities

This module provides safe type conversion functions that handle edge cases
and inconsistent data formats from various APIs.
"""

import logging
from typing import Any, Dict, List, Optional, Union

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def safe_int(value: Any, default: int = 0) -> int:
    """
    Safely convert a value to an integer, returning a default if conversion fails
    
    Args:
        value: Value to convert to integer
        default: Default value to return if conversion fails
        
    Returns:
        Converted integer or default value
    """
    if value is None:
        return default
    
    # Handle boolean values directly
    if isinstance(value, bool):
        return 1 if value else 0
        
    try:
        return int(float(str(value).replace(',', '')))
    except (ValueError, TypeError):
        return default

def safe_float(value: Any, default: float = 0.0) -> float:
    """
    Safely convert a value to a float, returning a default if conversion fails
    
    Args:
        value: Value to convert to float
        default: Default value to return if conversion fails
        
    Returns:
        Converted float or default value
    """
    if value is None:
        return default
    
    # Handle boolean values directly
    if isinstance(value, bool):
        return 1.0 if value else 0.0
        
    try:
        return float(str(value).replace(',', ''))
    except (ValueError, TypeError):
        return default

def safe_bool(value: Any, default: bool = False) -> bool:
    """
    Safely convert a value to a boolean, returning a default if conversion fails
    
    Args:
        value: Value to convert to boolean
        default: Default value to return if conversion fails
        
    Returns:
        Converted boolean or default value
    """
    if value is None:
        return default
        
    if isinstance(value, bool):
        return value
        
    if isinstance(value, (int, float)):
        return bool(value)
        
    if isinstance(value, str):
        value = value.lower().strip()
        if value in ('true', 'yes', 'y', '1'):
            return True
        if value in ('false', 'no', 'n', '0'):
            return False
            
    return default

def safe_str(value: Any, default: str = '') -> str:
    """
    Safely convert a value to a string, returning a default if conversion fails
    
    Args:
        value: Value to convert to string
        default: Default value to return if conversion fails
        
    Returns:
        Converted string or default value
    """
    if value is None:
        return default
        
    try:
        return str(value)
    except (ValueError, TypeError):
        return default

def normalize_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalize data dictionary to ensure consistent data types for all values
    
    Args:
        data: Dictionary to normalize
        
    Returns:
        Normalized dictionary
    """
    normalized = {}
    
    for key, value in data.items():
        if value is None:
            normalized[key] = None
        elif isinstance(value, dict):
            normalized[key] = normalize_dict(value)
        elif isinstance(value, list):
            normalized[key] = [normalize_dict(item) if isinstance(item, dict) else item for item in value]
        else:
            normalized[key] = value
            
    return normalized

def convert_market_cap(market_cap: Any, default: int = 0) -> int:
    """
    Convert market cap value to integer, handling various formats
    
    Args:
        market_cap: Market cap value in various formats
        default: Default value to return if conversion fails
        
    Returns:
        Market cap as integer
    """
    if market_cap is None:
        return default
        
    if isinstance(market_cap, (int, float)):
        return int(market_cap)
        
    if not isinstance(market_cap, str):
        try:
            return safe_int(market_cap)
        except (ValueError, TypeError):
            return default
            
    # Handle string formats
    market_cap = market_cap.strip().lower()
    
    # Handle currency symbol prefixes
    for symbol in ('$', '€', '£', '¥'):
        if market_cap.startswith(symbol):
            market_cap = market_cap[len(symbol):]
            
    # Remove spaces and commas
    market_cap = market_cap.replace(' ', '').replace(',', '')
    
    # Handle K, M, B, T suffixes
    multipliers = {
        'k': 1_000,
        'm': 1_000_000,
        'b': 1_000_000_000,
        't': 1_000_000_000_000
    }
    
    for suffix, multiplier in multipliers.items():
        if market_cap.endswith(suffix):
            try:
                return int(float(market_cap[:-1]) * multiplier)
            except (ValueError, TypeError):
                return 0
                
    # Regular numeric conversion
    try:
        return int(float(market_cap))
    except (ValueError, TypeError):
        return 0

def get_safe_nested_value(data: Dict[str, Any], keys: List[str], default: Any = None) -> Any:
    """
    Safely retrieve a nested value from a dictionary using a list of keys
    
    Args:
        data: Dictionary to retrieve value from
        keys: List of keys to navigate the nested structure
        default: Default value to return if keys don't exist
        
    Returns:
        Retrieved value or default
    """
    if not data or not keys:
        return default
        
    current = data
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return default
        current = current[key]
        
    return current

def format_number(value: Union[int, float], precision: int = 2) -> str:
    """
    Format a number with thousands separators and specified precision
    
    Args:
        value: Number to format
        precision: Number of decimal places for float values
        
    Returns:
        Formatted number as string
    """
    if isinstance(value, int):
        return f"{value:,}"
    else:
        return f"{value:,.{precision}f}"