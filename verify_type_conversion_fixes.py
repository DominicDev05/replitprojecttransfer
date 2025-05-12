#!/usr/bin/env python3
"""
Verify Type Conversion Fixes

This script tests the robustness of our type conversion utilities to ensure they properly handle
various edge cases and inconsistent data formats from APIs.
"""

import logging
import json
import time
from typing import Dict, Any, List

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("verify_fixes")

# Import our conversion utilities
try:
    from utils.conversion import (
        safe_int, safe_float, safe_bool, safe_str,
        convert_market_cap, normalize_dict, get_safe_nested_value
    )
    logger.info("Successfully imported conversion utilities")
except ImportError as e:
    logger.error(f"Failed to import conversion utilities: {e}")
    raise

def test_safe_int():
    """Test the safe_int function with various input types"""
    test_cases = [
        (123, 123),              # Regular integer
        ("456", 456),            # String integer
        ("789.5", 789),          # String float (should be converted to int)
        ("1,234,567", 1234567),  # Formatted number with commas
        (None, 0),               # None value
        ("abc", 0),              # Invalid string
        ("", 0),                 # Empty string
        (True, 1),               # Boolean true
        (False, 0),              # Boolean false
        ([1, 2, 3], 0),          # List (should return default)
        ({"a": 1}, 0),           # Dict (should return default)
    ]
    
    for value, expected in test_cases:
        result = safe_int(value)
        logger.info(f"safe_int({value!r}) = {result} (expected: {expected})")
        assert result == expected, f"safe_int({value!r}) returned {result}, expected {expected}"
    
    # Test with custom default value
    assert safe_int(None, default=42) == 42, "Custom default value test failed"
    logger.info("All safe_int tests passed")

def test_safe_float():
    """Test the safe_float function with various input types"""
    test_cases = [
        (123, 123.0),            # Integer
        (123.45, 123.45),        # Float
        ("456", 456.0),          # String integer
        ("789.5", 789.5),        # String float
        ("1,234.56", 1234.56),   # Formatted number with commas
        (None, 0.0),             # None value
        ("abc", 0.0),            # Invalid string
        ("", 0.0),               # Empty string
        (True, 1.0),             # Boolean true
        (False, 0.0),            # Boolean false
        ([1, 2, 3], 0.0),        # List (should return default)
        ({"a": 1}, 0.0),         # Dict (should return default)
    ]
    
    for value, expected in test_cases:
        result = safe_float(value)
        logger.info(f"safe_float({value!r}) = {result} (expected: {expected})")
        assert result == expected, f"safe_float({value!r}) returned {result}, expected {expected}"
    
    # Test with custom default value
    assert safe_float(None, default=42.5) == 42.5, "Custom default value test failed"
    logger.info("All safe_float tests passed")

def test_convert_market_cap():
    """Test the convert_market_cap function with various formats"""
    test_cases = [
        (123, 123),                  # Integer
        (123.45, 123),               # Float
        ("456", 456),                # String integer
        ("789.5", 789),              # String float
        ("1,234,567", 1234567),      # Formatted number with commas
        ("$1,234,567", 1234567),     # With currency symbol
        ("$1.2M", 1200000),          # With currency symbol and M suffix
        ("1.5B", 1500000000),        # With B suffix
        ("2.5K", 2500),              # With K suffix
        ("3T", 3000000000000),       # With T suffix
        ("€1,234,567", 1234567),     # Euro symbol
        ("£1,234,567", 1234567),     # Pound symbol
        ("¥1,234,567", 1234567),     # Yen symbol
        (None, 0),                   # None value
        ("abc", 0),                  # Invalid string
        ("", 0),                     # Empty string
        ([1, 2, 3], 0),              # List (should return default)
        ({"a": 1}, 0),               # Dict (should return default)
    ]
    
    for value, expected in test_cases:
        result = convert_market_cap(value)
        logger.info(f"convert_market_cap({value!r}) = {result} (expected: {expected})")
        assert result == expected, f"convert_market_cap({value!r}) returned {result}, expected {expected}"
    
    # Test with custom default value
    assert convert_market_cap(None, default=42) == 42, "Custom default value test failed"
    logger.info("All convert_market_cap tests passed")

def test_get_safe_nested_value():
    """Test the get_safe_nested_value function with various inputs"""
    test_data = {
        "a": {
            "b": {
                "c": 123,
                "d": "text",
                "e": None,
                "f": [1, 2, 3]
            }
        },
        "x": None,
        "y": [],
        "z": 456
    }
    
    test_cases = [
        (test_data, ["a", "b", "c"], None, 123),                # Regular nested path
        (test_data, ["a", "b", "d"], None, "text"),             # String value
        (test_data, ["a", "b", "e"], None, None),               # None value
        (test_data, ["a", "b", "f"], None, [1, 2, 3]),          # List value
        (test_data, ["a", "b", "missing"], None, None),         # Missing key
        (test_data, ["a", "missing", "c"], None, None),         # Missing intermediate key
        (test_data, ["x", "anything"], None, None),             # None intermediate value
        (test_data, ["y", 0], None, None),                      # Empty list intermediate value
        (test_data, ["z", "anything"], None, None),             # Non-dict intermediate value
        (test_data, [], None, None),                            # Empty path
        (None, ["a", "b", "c"], None, None),                    # None data
        (test_data, ["a", "b", "missing"], "default", "default"), # With custom default
    ]
    
    for data, keys, default, expected in test_cases:
        if default is None:
            result = get_safe_nested_value(data, keys)
        else:
            result = get_safe_nested_value(data, keys, default)
        logger.info(f"get_safe_nested_value(data, {keys!r}, {default!r}) = {result!r} (expected: {expected!r})")
        assert result == expected, f"get_safe_nested_value(data, {keys!r}, {default!r}) returned {result!r}, expected {expected!r}"
    
    logger.info("All get_safe_nested_value tests passed")

def test_normalize_dict():
    """Test the normalize_dict function with various inputs"""
    # Test case with nested dictionaries and lists
    test_data = {
        "a": 1,
        "b": "text",
        "c": None,
        "d": {
            "e": 2,
            "f": [3, 4, {"g": 5}]
        },
        "h": [6, {"i": 7}]
    }
    
    normalized = normalize_dict(test_data)
    logger.info(f"normalize_dict result: {normalized}")
    
    # Verify the structure is preserved and all values are of the expected types
    assert isinstance(normalized, dict), "Result should be a dictionary"
    assert "a" in normalized and normalized["a"] == 1, "Integer value should be preserved"
    assert "b" in normalized and normalized["b"] == "text", "String value should be preserved"
    assert "c" in normalized and normalized["c"] is None, "None value should be preserved"
    assert "d" in normalized and isinstance(normalized["d"], dict), "Nested dict should be preserved"
    assert "h" in normalized and isinstance(normalized["h"], list), "List should be preserved"
    assert len(normalized["h"]) == 2 and normalized["h"][0] == 6, "List values should be preserved"
    assert isinstance(normalized["h"][1], dict) and normalized["h"][1]["i"] == 7, "Nested dict in list should be preserved"
    
    logger.info("normalize_dict test passed")

def run_all_tests():
    """Run all verification tests"""
    logger.info("Starting verification of type conversion fixes")
    start_time = time.time()
    
    try:
        test_safe_int()
        test_safe_float()
        test_convert_market_cap()
        test_get_safe_nested_value()
        test_normalize_dict()
        
        elapsed = time.time() - start_time
        logger.info(f"All tests passed in {elapsed:.2f} seconds")
        
        print("\n===== TYPE CONVERSION FIXES VERIFICATION =====")
        print("✅ All tests passed successfully!")
        print(f"Elapsed time: {elapsed:.2f} seconds")
        print("==============================================")
        
        return True
    except AssertionError as e:
        elapsed = time.time() - start_time
        logger.error(f"Test failed: {e}")
        
        print("\n===== TYPE CONVERSION FIXES VERIFICATION =====")
        print(f"❌ Test failed: {e}")
        print(f"Elapsed time: {elapsed:.2f} seconds")
        print("==============================================")
        
        return False

def main():
    """Main function"""
    success = run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    exit(main())