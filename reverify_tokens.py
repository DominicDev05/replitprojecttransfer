#!/usr/bin/env python3
"""
Re-verify Token Utility

This script will force re-verification of specific tokens with the updated social verification thresholds.
"""

import asyncio
import json
import os
import sys
import logging
from typing import Dict, Any, List

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("reverify_tokens")

# Import necessary modules
from enhanced_social_verification import EnhancedSocialVerifier
from enhanced_security_verification import EnhancedSecurityVerifier

# Constants
TOKEN_REGISTRY_FILE = "data/token_registry.json"
SOCIAL_CACHE_FILE = "data/social_cache.json"

async def main():
    """Main entry point"""
    # Load token registry
    with open(TOKEN_REGISTRY_FILE, "r") as f:
        token_registry = json.load(f)
    
    logger.info(f"Loaded token registry with {len(token_registry)} tokens")
    
    # Create verifiers
    social_verifier = EnhancedSocialVerifier()
    security_verifier = EnhancedSecurityVerifier()
    
    # Force reload API keys
    logger.info("Checking environment for API keys")
    tweetscout_api_key = os.environ.get("TWEETSCOUT_API_KEY", "")
    if tweetscout_api_key:
        logger.info(f"Found TweetScout API key: {tweetscout_api_key[:6]}...")
    else:
        logger.warning("TweetScout API key not found in environment!")
    
    # Target tokens
    target_tokens = [
        "47CsNM9ySEK4RMZDQij5vDJ7hnHR9D8M25q7yfPppump"  # Woolly token
    ]
    
    # Clean up cache for target tokens
    if os.path.exists(SOCIAL_CACHE_FILE):
        try:
            with open(SOCIAL_CACHE_FILE, "r") as f:
                cache_data = json.load(f)
            
            # Remove cache entries for target tokens
            for token_address in target_tokens:
                token_symbol = token_registry.get(token_address, {}).get("symbol", "")
                if token_symbol:
                    cache_key = f"social:{token_symbol}"
                    if cache_key in cache_data:
                        logger.info(f"Removing cache entry for {token_symbol}")
                        del cache_data[cache_key]
            
            # Save updated cache
            with open(SOCIAL_CACHE_FILE, "w") as f:
                json.dump(cache_data, f)
                
            logger.info(f"Updated social cache file")
        except Exception as e:
            logger.error(f"Error updating cache: {e}")
    
    # Re-verify target tokens
    for token_address in target_tokens:
        if token_address not in token_registry:
            logger.warning(f"Token {token_address} not found in registry")
            continue
        
        token_data = token_registry[token_address]
        token_symbol = token_data.get("symbol", "")
        token_name = token_data.get("name", "")
        
        logger.info(f"Re-verifying token: {token_symbol} ({token_name}) - {token_address}")
        
        # Check current verification status
        security_result = token_data.get("security_verification_result", "unknown")
        social_result = token_data.get("social_verification_result", "unknown")
        
        logger.info(f"Current verification results: Security={security_result}, Social={social_result}")
        
        # Prepare token for verification
        token_for_verification = {
            "address": token_address,
            "symbol": token_symbol,
            "name": token_name
        }
        
        # Re-verify social metrics
        await social_verifier.ensure_session()
        result = await social_verifier._verify_token_social(token_for_verification)
        
        # Update token registry
        passed = result.get("passed", False)
        reason = result.get("reason", "")
        social_info = result.get("social_info", {})
        
        new_social_result = "passed" if passed else f"rejected: {reason}"
        
        logger.info(f"New social verification result: {new_social_result}")
        logger.info(f"Social metrics: {social_info}")
        
        # Update processing history
        token_data["processing_history"].append({
            "timestamp": int(asyncio.get_event_loop().time()),
            "action": "process",
            "process": "social_verification",
            "result": new_social_result
        })
        
        # Update verification result
        token_data["social_verification_result"] = new_social_result
        if passed:
            token_data["social_info"] = social_info
        
        # Save updated registry
        token_registry[token_address] = token_data
    
    # Save token registry
    with open(TOKEN_REGISTRY_FILE, "w") as f:
        json.dump(token_registry, f, indent=2)
    
    logger.info("Token registry updated")
    
    # Clean up
    await social_verifier.close()
    await security_verifier.close()

if __name__ == "__main__":
    asyncio.run(main())