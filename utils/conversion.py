"""
Safe Conversion Utilities

This module provides utility functions for safely converting values between types
with proper error handling.
"""

import logging

logger = logging.getLogger(__name__)

def safe_int(value, default=0):
    """
    Safely convert a value to int. Return default if conversion fails.
    Handles both ValueError (e.g., 'abc') and TypeError (e.g., None).
    
    Args:
        value: The value to convert to integer
        default: Default value to return if conversion fails
        
    Returns:
        Converted integer or default value if conversion fails
    """
    try:
        return int(value)
    except (ValueError, TypeError):
        logger.debug(f"Failed to convert value to int: {value} (type: {type(value)}), using default: {default}")
        return default

def safe_float(value, default=0.0):
    """
    Safely convert a value to float. Return default if conversion fails.
    Handles both ValueError (e.g., 'abc') and TypeError (e.g., None).
    
    Args:
        value: The value to convert to float
        default: Default value to return if conversion fails
        
    Returns:
        Converted float or default value if conversion fails
    """
    try:
        return float(value)
    except (ValueError, TypeError):
        logger.debug(f"Failed to convert value to float: {value} (type: {type(value)}), using default: {default}")
        return default

def safe_bool(value, default=False):
    """
    Safely convert a value to bool. Return default if conversion fails.
    
    Args:
        value: The value to convert to boolean
        default: Default value to return if conversion fails
        
    Returns:
        Converted boolean or default value if conversion fails
    """
    if isinstance(value, bool):
        return value
    
    try:
        # Handle string representations
        if isinstance(value, str):
            lowered = value.lower().strip()
            if lowered in ('true', 't', 'yes', 'y', '1'):
                return True
            elif lowered in ('false', 'f', 'no', 'n', '0'):
                return False
            raise ValueError(f"Cannot convert string '{value}' to bool")
            
        # Handle numeric values
        if isinstance(value, (int, float)):
            return bool(value)
            
        # Handle other cases
        return bool(value)
    except Exception:
        logger.debug(f"Failed to convert value to bool: {value} (type: {type(value)}), using default: {default}")
        return default