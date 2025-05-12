"""
Test Conversion Utilities

This module tests the safe conversion utility functions.
"""

import unittest
import sys
import os

# Add parent directory to path for imports
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, parent_dir)

# Import directly using relative path
try:
    from utils.conversion import safe_int, safe_float, safe_bool
except ModuleNotFoundError:
    # Alternative import approach for testing
    sys.path.insert(0, os.path.join(parent_dir, 'utils'))
    from conversion import safe_int, safe_float, safe_bool

class TestConversion(unittest.TestCase):
    """Test safe conversion utility functions"""
    
    def test_safe_int(self):
        """Test safe_int function with various inputs"""
        # Valid integer conversions
        self.assertEqual(safe_int("123"), 123)
        self.assertEqual(safe_int(45), 45)
        self.assertEqual(safe_int(" 678 "), 678)
        self.assertEqual(safe_int("-90"), -90)
        
        # Invalid conversions with default
        self.assertEqual(safe_int("invalid"), 0)
        self.assertEqual(safe_int(None), 0)
        self.assertEqual(safe_int(""), 0)
        self.assertEqual(safe_int("abc", default=5), 5)
        self.assertEqual(safe_int(None, default=-1), -1)
        
        # Float to int conversion
        self.assertEqual(safe_int(123.45), 123)
        self.assertEqual(safe_int("123.45"), 123)
    
    def test_safe_float(self):
        """Test safe_float function with various inputs"""
        # Valid float conversions
        self.assertEqual(safe_float("123.45"), 123.45)
        self.assertEqual(safe_float(45.67), 45.67)
        self.assertEqual(safe_float(" 678.9 "), 678.9)
        self.assertEqual(safe_float("-90.5"), -90.5)
        self.assertEqual(safe_float("123"), 123.0)
        
        # Invalid conversions with default
        self.assertEqual(safe_float("invalid"), 0.0)
        self.assertEqual(safe_float(None), 0.0)
        self.assertEqual(safe_float(""), 0.0)
        self.assertEqual(safe_float("abc", default=5.5), 5.5)
        self.assertEqual(safe_float(None, default=-1.1), -1.1)
    
    def test_safe_bool(self):
        """Test safe_bool function with various inputs"""
        # Valid boolean conversions
        self.assertEqual(safe_bool(True), True)
        self.assertEqual(safe_bool(False), False)
        self.assertEqual(safe_bool("true"), True)
        self.assertEqual(safe_bool("True"), True)
        self.assertEqual(safe_bool("false"), False)
        self.assertEqual(safe_bool("False"), False)
        self.assertEqual(safe_bool("yes"), True)
        self.assertEqual(safe_bool("no"), False)
        self.assertEqual(safe_bool("1"), True)
        self.assertEqual(safe_bool("0"), False)
        self.assertEqual(safe_bool(1), True)
        self.assertEqual(safe_bool(0), False)
        
        # Invalid conversions with default
        self.assertEqual(safe_bool("invalid"), False)
        self.assertEqual(safe_bool(None), False)
        self.assertEqual(safe_bool(""), False)
        self.assertEqual(safe_bool("abc", default=True), True)
        self.assertEqual(safe_bool(None, default=True), True)

if __name__ == "__main__":
    unittest.main()