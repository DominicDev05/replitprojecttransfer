#!/usr/bin/env python3
"""
Quick Security Verification Test

This script provides a simpler test focused only on token security verification
to quickly validate our implementation.
"""

import os
import sys
import asyncio
import logging
from typing import Dict, Any, Optional, List, Tuple

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("security_test_quick")

# Import required modules
from universal_api_integration import UniversalAPIIntegration
from adaptive_goplus_client import AdaptiveGoPlusClient

async def test_token_security():
    """Test token security verification without the full API manager"""
    logger.info("Starting quick security verification test")
    
    # Initialize API clients
    logger.info("Initializing API clients")
    api = UniversalAPIIntegration()
    await api.initialize()
    
    # Define test token (BONK)
    token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
    
    # Test security verification
    logger.info(f"Testing security verification for {token_address}")
    is_safe, details = await api.verify_token_security(token_address)
    
    # Log results
    if is_safe:
        logger.info(f"✅ Token is considered safe with score {details.get('score', 'N/A')}")
    else:
        logger.warning(f"⚠️ Token has security issues with score {details.get('score', 'N/A')}")
        
    # Log issues
    if details and details.get('issues'):
        logger.info(f"Issues found: {', '.join(details['issues'])}")
        
    # Check fallback by simulating GoPlus failure
    logger.info("Testing fallback by simulating GoPlus failure")
    
    # Save original method
    original_verify = api.goplus_client.verify_token_safety
    
    # Mock failure
    async def mock_failure(*args, **kwargs):
        raise Exception("Simulated GoPlus failure")
        
    # Apply mock
    api.goplus_client.verify_token_safety = mock_failure
    
    # Test again
    logger.info(f"Testing security verification with simulated GoPlus failure")
    is_safe, details = await api.verify_token_security(token_address)
    
    # Log results
    if is_safe:
        logger.info(f"✅ Token is considered safe with score {details.get('score', 'N/A')}")
    else:
        logger.warning(f"⚠️ Token has security issues with score {details.get('score', 'N/A')}")
        
    # Log issues
    if details and details.get('issues'):
        logger.info(f"Issues found: {', '.join(details['issues'])}")
        
    # Check if alternative method was used
    method = details.get('method', 'Unknown')
    if method == 'alternative':
        logger.info("✅ Successfully fell back to alternative verification method")
    else:
        logger.error("❌ Failed to fall back to alternative verification method")
    
    # Restore original method
    api.goplus_client.verify_token_safety = original_verify
    
    # Shutdown
    logger.info("Shutting down API clients")
    await api.shutdown()
    
    logger.info("Test complete")

if __name__ == "__main__":
    asyncio.run(test_token_security())