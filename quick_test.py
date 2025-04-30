#!/usr/bin/env python3
"""
Quick Test of Improved Token Discovery

This script runs a quick test of the improved token discovery system
with a short timeout and limited searches to verify functionality.
"""

import asyncio
import logging
import time
import json
from datetime import datetime

# Configure logging to console only
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("quick_test")

# Try to import our improved discovery system
try:
    from improved_token_discovery import ImprovedTokenDiscovery
    HAVE_IMPROVED_DISCOVERY = True
except ImportError:
    HAVE_IMPROVED_DISCOVERY = False
    logger.error("Improved token discovery not available")


async def run_quick_test():
    """Run a quick test of the improved discovery system"""
    logger.info("Starting quick test of improved token discovery")
    start_time = time.time()
    
    if not HAVE_IMPROVED_DISCOVERY:
        logger.error("Cannot run test, improved discovery not available")
        return False
    
    # Create discovery instance
    discovery = ImprovedTokenDiscovery()
    
    # Use limited search parameters for quick test
    max_tokens = 5  # Limit to just 5 tokens
    
    try:
        # Run discovery
        logger.info(f"Running discovery with max_tokens={max_tokens}")
        tokens = await discovery.discover_tokens(max_tokens=max_tokens)
        
        duration = time.time() - start_time
        logger.info(f"Discovery completed in {duration:.2f} seconds")
        
        if tokens and len(tokens) > 0:
            logger.info(f"Success! Found {len(tokens)} tokens")
            
            # Print token details
            for i, token in enumerate(tokens):
                logger.info(f"Token {i+1}: {token.get('name')} ({token.get('symbol')})")
                logger.info(f"  Address: {token.get('address')}")
                logger.info(f"  Price: ${float(token.get('price', 0)):.8f}")
                logger.info(f"  Market Cap: ${int(token.get('fdv', 0)):,}")
                logger.info(f"  Creation Time: {datetime.fromtimestamp(token.get('created_at', 0)/1000).strftime('%Y-%m-%d %H:%M:%S')}")
                logger.info(f"  Memecoin Score: {token.get('memecoin_score', 0)}/10")
            
            return True
        else:
            logger.warning("No tokens found in quick test")
            return False
    
    except Exception as e:
        logger.error(f"Error running quick test: {e}")
        return False


if __name__ == "__main__":
    # Set timeout of 30 seconds maximum
    try:
        start = time.time()
        success = asyncio.run(asyncio.wait_for(run_quick_test(), timeout=30))
        duration = time.time() - start
        
        if success:
            logger.info(f"Quick test completed successfully in {duration:.2f} seconds")
        else:
            logger.error(f"Quick test failed after {duration:.2f} seconds")
    
    except asyncio.TimeoutError:
        logger.error("Quick test timed out after 30 seconds")
    except Exception as e:
        logger.error(f"Unhandled error in quick test: {e}")