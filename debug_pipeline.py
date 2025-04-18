#!/usr/bin/env python3
"""
Debugging Pipeline

This script helps diagnose issues with the token discovery pipeline.
"""

import sys
import os
import logging
import asyncio
import traceback

# Configure verbose logging
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("debug_pipeline")

# Import pipeline components (with proper error handling)
try:
    logger.info("Importing enhanced_dexscreener_discovery")
    from enhanced_dexscreener_discovery import discover_tokens
    logger.info("Successfully imported enhanced_dexscreener_discovery")
except Exception as e:
    logger.error(f"Error importing enhanced_dexscreener_discovery: {e}")
    logger.error(traceback.format_exc())
    discover_tokens = None

try:
    logger.info("Importing token_filter")
    from token_filter import filter_tokens
    logger.info("Successfully imported token_filter")
except Exception as e:
    logger.error(f"Error importing token_filter: {e}")
    logger.error(traceback.format_exc())
    filter_tokens = None

try:
    logger.info("Importing security_verification")
    from security_verification import verify_batch_tokens
    logger.info("Successfully imported security_verification")
except Exception as e:
    logger.error(f"Error importing security_verification: {e}")
    logger.error(traceback.format_exc())
    verify_batch_tokens = None

try:
    logger.info("Importing social_verification")
    from social_verification import verify_batch_social_signals
    logger.info("Successfully imported social_verification")
except Exception as e:
    logger.error(f"Error importing social_verification: {e}")
    logger.error(traceback.format_exc())
    verify_batch_social_signals = None

async def test_discovery():
    """Test token discovery"""
    try:
        logger.info("Testing token discovery")
        if discover_tokens:
            tokens = await discover_tokens(max_tokens=5, max_age_hours=48)
            logger.info(f"Discovery test successful - found {len(tokens)} tokens")
            return tokens
        else:
            logger.error("Cannot run discovery test - module not available")
            return None
    except Exception as e:
        logger.error(f"Error in discovery test: {e}")
        logger.error(traceback.format_exc())
        return None

def test_filtering(tokens):
    """Test token filtering"""
    try:
        logger.info("Testing token filtering")
        if not tokens:
            logger.error("Cannot run filtering test - no tokens available")
            return None
            
        if filter_tokens:
            filtered = filter_tokens(tokens)
            logger.info(f"Filtering test successful - {len(filtered)}/{len(tokens)} tokens passed")
            return filtered
        else:
            logger.error("Cannot run filtering test - module not available")
            return None
    except Exception as e:
        logger.error(f"Error in filtering test: {e}")
        logger.error(traceback.format_exc())
        return None

async def test_security_verification(tokens):
    """Test security verification"""
    try:
        logger.info("Testing security verification")
        if not tokens:
            logger.error("Cannot run security verification test - no tokens available")
            return None
            
        if verify_batch_tokens:
            addresses = [token["address"] for token in tokens]
            results = await verify_batch_tokens(addresses)
            passed = sum(1 for r in results.values() if r.get("passed", False))
            logger.info(f"Security verification test successful - {passed}/{len(tokens)} tokens passed")
            
            # Return the tokens that passed
            verified_tokens = []
            for token in tokens:
                if token["address"] in results and results[token["address"]].get("passed", False):
                    token["security_verified"] = True
                    verified_tokens.append(token)
            return verified_tokens
        else:
            logger.error("Cannot run security verification test - module not available")
            return None
    except Exception as e:
        logger.error(f"Error in security verification test: {e}")
        logger.error(traceback.format_exc())
        return None

async def test_social_verification(tokens):
    """Test social verification"""
    try:
        logger.info("Testing social verification")
        if not tokens:
            logger.error("Cannot run social verification test - no tokens available")
            return None
            
        if verify_batch_social_signals:
            results = await verify_batch_social_signals(tokens)
            passed = sum(1 for r in results.values() if r.get("passed", False))
            logger.info(f"Social verification test successful - {passed}/{len(tokens)} tokens passed")
            
            # Return the tokens that passed
            verified_tokens = []
            for token in tokens:
                if token["address"] in results and results[token["address"]].get("passed", False):
                    token["social_verified"] = True
                    token["social_score"] = results[token["address"]].get("score", 0)
                    verified_tokens.append(token)
            return verified_tokens
        else:
            logger.error("Cannot run social verification test - module not available")
            return None
    except Exception as e:
        logger.error(f"Error in social verification test: {e}")
        logger.error(traceback.format_exc())
        return None

async def run_tests():
    """Run all pipeline tests"""
    logger.info("Starting pipeline tests")
    
    # Create required directories
    os.makedirs("data", exist_ok=True)
    os.makedirs("logs", exist_ok=True)
    
    # Stage 1: Discovery
    tokens = await test_discovery()
    if tokens:
        logger.info(f"Stage 1 (Discovery) complete with {len(tokens)} tokens")
    else:
        logger.error("Stage 1 (Discovery) failed")
        return
    
    # Stage 2: Filtering
    filtered_tokens = test_filtering(tokens)
    if filtered_tokens:
        logger.info(f"Stage 2 (Filtering) complete with {len(filtered_tokens)} tokens")
    else:
        logger.error("Stage 2 (Filtering) failed")
        return
    
    # Stage 3: Security Verification
    verified_tokens = await test_security_verification(filtered_tokens)
    if verified_tokens is not None:
        logger.info(f"Stage 3 (Security Verification) complete with {len(verified_tokens)} tokens")
    else:
        logger.error("Stage 3 (Security Verification) failed")
        return
    
    # Stage 4: Social Verification
    if verified_tokens:
        social_verified_tokens = await test_social_verification(verified_tokens)
        if social_verified_tokens is not None:
            logger.info(f"Stage 4 (Social Verification) complete with {len(social_verified_tokens)} tokens")
        else:
            logger.error("Stage 4 (Social Verification) failed")
    else:
        logger.info("Stage 4 (Social Verification) skipped - no tokens passed security verification")
    
    logger.info("All pipeline tests completed")

if __name__ == "__main__":
    try:
        logger.info("Starting debug script")
        asyncio.run(run_tests())
        logger.info("Debug script completed successfully")
    except Exception as e:
        logger.error(f"Unhandled exception in debug script: {e}")
        logger.error(traceback.format_exc())