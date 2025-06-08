#!/usr/bin/env python3
"""
Fix for Integrate Expanded Discovery

This script fixes the syntax errors in the integrate_expanded_discovery.py file.
"""

import os
import re

def fix_file():
    """Fix the integrate_expanded_discovery.py file"""
    filepath = "integrate_expanded_discovery.py"
    
    # Check if file exists
    if not os.path.exists(filepath):
        print(f"File {filepath} not found")
        return False
    
    # Read file content
    with open(filepath, "r") as f:
        content = f.read()
    
    # Fix the script_content string
    # We need to fix the triple quotes in the script content
    # The easiest way is to extract the script content and replace it
    pattern = r'script_content = """(.*?)"""'
    script_content_match = re.search(pattern, content, re.DOTALL)
    
    if not script_content_match:
        print("Script content not found")
        return False
    
    script_content = script_content_match.group(1)
    
    # Fix the script content by properly escaping triple quotes
    fixed_script_content = script_content.replace('"""', '\\"\\"\\"')
    
    # Replace the script content in the original file
    fixed_content = content.replace(script_content_match.group(0), f'script_content = """{fixed_script_content}"""')
    
    # Write fixed content back to file
    with open(filepath, "w") as f:
        f.write(fixed_content)
    
    print(f"Fixed {filepath}")
    return True

if __name__ == "__main__":
    fix_file()