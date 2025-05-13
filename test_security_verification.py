#!/usr/bin/env python3
"""
Test Security Verification

This script tests the security verification system with GoPlus and fallback mechanisms.
"""

import os
import sys
import json
import time
import asyncio
import logging
from typing import Dict, List, Any, Optional, Union, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("security_test.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("security_test")

# Check if the module exists in the path
sys.path.append('.')

# Import necessary modules
try:
    from api_self_healing_manager import api_manager
except ImportError:
    logger.error("Failed to import api_manager. Make sure api_self_healing_manager.py is in the path.")
    sys.exit(1)

async def test_security_verification():
    """Test security verification with GoPlus and fallback"""
    logger.info("Starting security verification test")
    
    # Start API manager
    logger.info("Starting API manager...")
    await api_manager.start()
    logger.info("API manager started")
    
    # Wait for API manager to initialize
    logger.info("Waiting for API manager to be ready...")
    await asyncio.sleep(3)
    
    # List of tokens to test
    tokens = [
        # BONK - a well-known token
        "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
        # A random token
        "AEDVzjLaMRfMVPnDde4rmxJdX6iyCEgP2YYYpsZyQ9ma",
    ]
    
    # Test each token
    for token_address in tokens:
        logger.info(f"Testing security verification for {token_address}")
        
        # Get token name first for better logging
        token_info = await api_manager.universal_api.get_token_info(token_address)
        token_name = token_info.get("name", "Unknown") if token_info else "Unknown"
        
        logger.info(f"Verifying token security for {token_name} ({token_address})")
        
        # Test with normal GoPlus verification
        is_safe, details = await api_manager.universal_api.verify_token_security(token_address)
        
        # Log results
        if is_safe:
            logger.info(f"✅ Token {token_name} is considered safe with score {details.get('score', 'N/A')}")
        else:
            logger.warning(f"⚠️ Token {token_name} has security issues with score {details.get('score', 'N/A')}")
            
        # Log issues if any
        if details and 'issues' in details and details['issues']:
            logger.info(f"Issues found: {', '.join(details['issues'])}")
            
        # Log method used (GoPlus or alternative)
        method = details.get('method', 'GoPlus' if 'raw_data' in details and 'token_info' not in details['raw_data'] else 'alternative')
        logger.info(f"Verification method used: {method}")
        
        # Show full details for debugging
        logger.debug(f"Full security details: {json.dumps(details, indent=2)}")
        
        # Pause between tokens to avoid rate limiting
        await asyncio.sleep(1)
    
    # Test with simulated GoPlus failure
    logger.info("Testing fallback mechanism by simulating GoPlus failure")
    
    # Save original method to restore later
    original_verify = api_manager.universal_api.goplus_client.verify_token_safety
    
    # Replace with a function that always fails
    async def mock_verify_failure(*args, **kwargs):
        raise Exception("Simulated GoPlus API failure")
    
    # Apply the mock
    api_manager.universal_api.goplus_client.verify_token_safety = mock_verify_failure
    
    # Test the first token with the mock failure
    token_address = tokens[0]
    token_info = await api_manager.universal_api.get_token_info(token_address)
    token_name = token_info.get("name", "Unknown") if token_info else "Unknown"
    
    logger.info(f"Verifying token security for {token_name} with simulated GoPlus failure")
    is_safe, details = await api_manager.universal_api.verify_token_security(token_address)
    
    # Log results
    if is_safe:
        logger.info(f"✅ Token {token_name} is considered safe with score {details.get('score', 'N/A')}")
    else:
        logger.warning(f"⚠️ Token {token_name} has security issues with score {details.get('score', 'N/A')}")
        
    # Log issues if any
    if details and 'issues' in details and details['issues']:
        logger.info(f"Issues found: {', '.join(details['issues'])}")
        
    # Verify that the alternative method was used
    method = details.get('method', 'Unknown')
    logger.info(f"Verification method used: {method}")
    if method == 'alternative':
        logger.info("✅ Successfully fell back to alternative verification method")
    else:
        logger.error("❌ Failed to fall back to alternative verification method")
    
    # Restore the original method
    api_manager.universal_api.goplus_client.verify_token_safety = original_verify
    
    # Check API health status
    logger.info("Checking API health status")
    health_status = api_manager.universal_api.get_api_health_status()
    
    # Log health status for each API
    for api_name, status in health_status.items():
        status_str = status.get("status", "unknown")
        logger.info(f"API {api_name} status: {status_str}")
    
    # Shutdown API manager
    logger.info("Shutting down API manager")
    await api_manager.stop()
    logger.info("Test complete")

if __name__ == "__main__":
    asyncio.run(test_security_verification())