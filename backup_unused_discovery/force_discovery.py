#!/usr/bin/env python3
"""
Force Token Discovery

This script forces a token discovery cycle with the empty discovery history we just created.
It will demonstrate our pipeline is working properly by showing us real tokens in the output.
"""

import asyncio
import logging
import os
import json
import time
from typing import Dict, List, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Make sure we have our optimized modules
try:
    from optimized_token_discovery import OptimizedTokenDiscovery
except ImportError:
    logger.error("Failed to import OptimizedTokenDiscovery. This module is required.")
    raise

# Constants
DATA_DIR = "data"
TOKENS_FILE = os.path.join(DATA_DIR, "discovered_tokens.json")
os.makedirs(DATA_DIR, exist_ok=True)

async def force_discovery() -> List[Dict[str, Any]]:
    """Force a token discovery cycle with our reset discovery history"""
    logger.info("Starting forced token discovery cycle...")
    
    try:
        # Use our optimized discovery module
        discovery = OptimizedTokenDiscovery()
        async with discovery:
            # Force refresh=True ensures we process all tokens without skipping
            discovered_tokens = await discovery.discover_new_tokens(force_refresh=True)
            
        # Count and print status
        new_count = len(discovered_tokens) if discovered_tokens else 0
        logger.info(f"Discovered {new_count} new tokens")
        
        # Save discovered tokens to file
        if discovered_tokens:
            with open(TOKENS_FILE, 'w') as f:
                json.dump(discovered_tokens, f, indent=2)
            logger.info(f"Saved {new_count} discovered tokens to {TOKENS_FILE}")
            
            # Print sample of discovered tokens
            logger.info("Sample of discovered tokens:")
            for i, token in enumerate(discovered_tokens[:5]):
                logger.info(f"[{i+1}] {token.get('name')} ({token.get('symbol')})")
                logger.info(f"    Address: {token.get('address')}")
                logger.info(f"    Price: ${token.get('price')}")
                logger.info(f"    Market Cap: ${token.get('fdv', 'N/A')}")
        
        return discovered_tokens
        
    except Exception as e:
        logger.error(f"Error in forced discovery: {e}")
        import traceback
        traceback.print_exc()
        return []

async def main():
    """Run the forced discovery"""
    logger.info("=== Starting Forced Discovery Process ===")
    start_time = time.time()
    
    # Run the discovery
    tokens = await force_discovery()
    
    # Report timing
    duration = time.time() - start_time
    logger.info(f"Forced discovery completed in {duration:.2f} seconds")
    logger.info(f"Found {len(tokens)} tokens")
    
    # Show detailed info on top tokens
    if tokens:
        logger.info("\nTop discovered tokens:")
        for i, token in enumerate(sorted(tokens, key=lambda x: float(x.get('fdv', 0) or 0), reverse=True)[:10]):
            logger.info(f"{i+1}. {token.get('symbol')} - {token.get('name')}")
            logger.info(f"   Price: ${token.get('price')}")
            logger.info(f"   Market Cap: ${token.get('fdv', 'N/A')}")
            logger.info(f"   Volume 24h: ${token.get('volume_24h', 'N/A')}")
            logger.info(f"   Liquidity: ${token.get('liquidity', 'N/A')}")
            logger.info("")

if __name__ == "__main__":
    asyncio.run(main())