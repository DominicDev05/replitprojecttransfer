#!/usr/bin/env python3
"""
Update Security Verification Module

This script updates the security verification module with the fixed version to resolve import errors.
"""

import os
import sys
import shutil
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("update_security_verification")

def backup_file(path):
    """Create a backup of a file"""
    if os.path.exists(path):
        backup_path = path + ".bak"
        logger.info(f"Creating backup of {path} to {backup_path}")
        shutil.copy2(path, backup_path)
        return True
    return False

def update_verification_module():
    """Update the security verification module"""
    # Paths
    original_path = "./security_verification.py"
    fixed_path = "./security_verification_fixed.py"
    
    # Check that files exist
    if not os.path.exists(fixed_path):
        logger.error(f"Fixed module not found at {fixed_path}")
        return False
    
    # Create backup of original file
    if os.path.exists(original_path):
        backup_file(original_path)
    
    # Replace original with fixed version
    try:
        logger.info(f"Replacing {original_path} with {fixed_path}")
        shutil.copy2(fixed_path, original_path)
        logger.info("Security verification module updated successfully")
        return True
    except Exception as e:
        logger.error(f"Error updating security verification module: {str(e)}")
        return False

if __name__ == "__main__":
    logger.info("Starting security verification module update...")
    
    if update_verification_module():
        logger.info("Security verification module updated successfully")
        sys.exit(0)
    else:
        logger.error("Failed to update security verification module")
        sys.exit(1)