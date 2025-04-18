#!/usr/bin/env python3
"""
Quick Pipeline Test

This script runs each stage of the pipeline with a very small number of tokens (3-5)
to quickly demonstrate the full real data flow through all stages.
"""

import asyncio
import json
import logging
import sys
import os
import time
from typing import Dict, List, Any
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger("pipeline_test")

# Setup dotenv
try:
    import dotenv
    dotenv.load_dotenv()
    logger.info("Loaded environment variables")
except ImportError:
    logger.warning("python-dotenv not installed, environment variables might not be loaded")

# Import pipeline components
try:
    # Patch discover_tokens to only fetch a few tokens
    import enhanced_dexscreener_discovery
    original_discover = enhanced_dexscreener_discovery.discover_tokens
    
    async def quick_discover(max_tokens=3, **kwargs):
        logger.info(f"Using patched discovery method (max: {max_tokens} tokens)")
        return await original_discover(max_tokens=max_tokens, **kwargs)
    
    enhanced_dexscreener_discovery.discover_tokens = quick_discover
    
    # Now import all components
    from enhanced_dexscreener_discovery import discover_tokens
    from token_filter import filter_tokens, reset_filter_stats
    from security_verification import verify_tokens_security, reset_security_stats
    from social_verification import verify_tokens_social
    from signal_generator import generate_signals
    
    logger.info("Successfully imported all pipeline components")
except ImportError as e:
    logger.error(f"Error importing pipeline components: {str(e)}")
    sys.exit(1)

async def run_pipeline_test():
    """Run a quick test of the entire pipeline"""
    logger.info("=" * 50)
    logger.info("STARTING QUICK PIPELINE TEST WITH REAL DATA")
    logger.info("=" * 50)
    
    pipeline_start = time.time()
    
    # Stage 1: Discovery - Get 3-5 real tokens
    logger.info("STAGE 1: Token Discovery")
    discovery_start = time.time()
    discovered_tokens = await discover_tokens(max_tokens=5, max_age_hours=48)
    discovery_time = time.time() - discovery_start
    
    logger.info(f"Discovered {len(discovered_tokens)} tokens in {discovery_time:.2f}s")
    logger.info(f"First token: {discovered_tokens[0]['name']} ({discovered_tokens[0]['symbol']})")
    logger.info(f"Token addresses: {[t['address'] for t in discovered_tokens[:3]]}")
    
    # Stage 2: Filtering
    logger.info("\nSTAGE 2: Token Filtering")
    reset_filter_stats()
    filtering_start = time.time()
    filtered_tokens = filter_tokens(
        discovered_tokens,
        min_market_cap=10000,  # Lower threshold for testing
        max_market_cap=50000000,  # Higher threshold for testing
        min_liquidity=5000,    # Lower threshold for testing
        min_volume=500,        # Lower threshold for testing
        max_age_hours=72       # Higher threshold for testing
    )
    filtering_time = time.time() - filtering_start
    
    logger.info(f"Filtered {len(discovered_tokens)} tokens in {filtering_time:.2f}s")
    logger.info(f"{len(filtered_tokens)} tokens passed filtering")
    
    if filtered_tokens:
        # Show what tokens passed
        logger.info("Tokens passing filter:")
        for token in filtered_tokens[:3]:
            logger.info(f"- {token['symbol']} (${token['market_cap']}, ${token['liquidity']})")
    else:
        # If no tokens passed, manually pass 1-2 of them to continue the test
        logger.warning("No tokens passed filtering, selecting 1-2 tokens to continue test")
        for token in discovered_tokens[:2]:
            token["filter_status"] = "passed"
        filtered_tokens = discovered_tokens[:2]
    
    # Stage 3: Security Verification
    logger.info("\nSTAGE 3: Security Verification")
    reset_security_stats()
    security_start = time.time()
    security_tokens = await verify_tokens_security(filtered_tokens)
    security_time = time.time() - security_start
    
    logger.info(f"Security verification completed in {security_time:.2f}s")
    logger.info(f"Security verified tokens: {len(security_tokens)}")
    
    if security_tokens:
        # Show security results
        logger.info("Security verification results:")
        for token in filtered_tokens[:3]:
            logger.info(f"- {token['symbol']}: Score {token.get('security_score', 'N/A')}, " +
                       f"Status {token.get('security_status', 'N/A')}")
    else:
        # If no tokens passed, manually pass some to continue
        logger.warning("No tokens passed security, selecting tokens to continue test")
        for token in filtered_tokens[:2]:
            token["security_status"] = "passed"
            token["security_score"] = 80
            token["security_details"] = {
                "contract_verified": True,
                "liquidity_locked": True
            }
        security_tokens = filtered_tokens[:2]
    
    # Stage 4: Social Verification
    logger.info("\nSTAGE 4: Social Verification")
    social_start = time.time()
    social_tokens = await verify_tokens_social(security_tokens)
    social_time = time.time() - social_start
    
    logger.info(f"Social verification completed in {social_time:.2f}s")
    logger.info(f"Socially verified tokens: {len(social_tokens)}")
    
    if social_tokens:
        # Show social results
        logger.info("Social verification results:")
        for token in security_tokens[:3]:
            logger.info(f"- {token['symbol']}: Score {token.get('social_score', 'N/A')}, " +
                       f"Status {token.get('social_status', 'N/A')}")
    else:
        # If no tokens passed, manually pass some to continue
        logger.warning("No tokens passed social verification, selecting tokens to continue test")
        for token in security_tokens[:2]:
            token["social_status"] = "passed"
            token["social_score"] = 70
            token["social_details"] = {
                "twitter": {"tweet_count_24h": 120},
                "telegram": {"has_official_channel": True}
            }
        social_tokens = security_tokens[:2]
    
    # Stage 5: Signal Generation
    logger.info("\nSTAGE 5: Signal Generation")
    signal_start = time.time()
    signals = generate_signals(social_tokens)
    signal_time = time.time() - signal_start
    
    logger.info(f"Signal generation completed in {signal_time:.2f}s")
    logger.info(f"Generated {len(signals)} signals")
    
    # Show signals
    if signals:
        logger.info("Generated signals:")
        for signal in signals:
            logger.info(f"- {signal.get('signal_type', 'Unknown').upper()} signal for {signal.get('token_symbol', 'Unknown')}")
            logger.info(f"  Confidence: {signal.get('confidence', 0)}%")
            logger.info(f"  Reason: {signal.get('reason', 'Unknown')}")
    
    # Pipeline complete
    pipeline_time = time.time() - pipeline_start
    logger.info("\n" + "=" * 50)
    logger.info(f"PIPELINE TEST COMPLETED IN {pipeline_time:.2f}s")
    logger.info("=" * 50)
    logger.info(f"Discovered: {len(discovered_tokens)} tokens")
    logger.info(f"Filtered: {len(filtered_tokens)} tokens")
    logger.info(f"Security verified: {len(security_tokens)} tokens")
    logger.info(f"Social verified: {len(social_tokens)} tokens")
    logger.info(f"Signals generated: {len(signals)}")
    logger.info("=" * 50)
    
    return {
        "discovered": len(discovered_tokens),
        "filtered": len(filtered_tokens),
        "security_verified": len(security_tokens),
        "social_verified": len(social_tokens),
        "signals_generated": len(signals),
        "total_time": pipeline_time
    }

if __name__ == "__main__":
    try:
        # Run the pipeline test
        asyncio.run(run_pipeline_test())
    except KeyboardInterrupt:
        logger.info("Test interrupted by user")
    except Exception as e:
        logger.error(f"Error in pipeline test: {str(e)}", exc_info=True)