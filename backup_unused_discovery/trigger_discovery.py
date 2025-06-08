#!/usr/bin/env python3
"""
Trigger Token Discovery

This script manually triggers a token discovery run in the pipeline.
"""

import os
import sys
import time
import json
import asyncio
import logging
import subprocess
from datetime import datetime
from typing import Dict, List, Optional, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("trigger_discovery.log")
    ]
)
logger = logging.getLogger(__name__)

async def discover_tokens(max_tokens=500):
    """
    Discover tokens using birdeye and dexscreener
    
    Parameters:
    - max_tokens: Maximum number of tokens to discover
    
    Returns:
    - List of discovered tokens
    """
    logger.info(f"Discovering tokens (max: {max_tokens})")
    
    all_tokens = []
    
    # Import necessary modules
    try:
        # Try Birdeye discovery first
        logger.info("Running BirdEye discovery...")
        from birdeye_discovery import discover_birdeye_tokens
        birdeye_tokens = await discover_birdeye_tokens(max_tokens=max_tokens)
        if birdeye_tokens:
            logger.info(f"Discovered {len(birdeye_tokens)} tokens from BirdEye")
            all_tokens.extend(birdeye_tokens)
    except Exception as e:
        logger.error(f"Error in BirdEye discovery: {e}")
    
    # Try DexScreener as fallback
    if len(all_tokens) < max_tokens:
        try:
            logger.info("Running DexScreener discovery...")
            from dexscreener_discovery import discover_dexscreener_tokens
            remaining = max_tokens - len(all_tokens)
            dexscreener_tokens = await discover_dexscreener_tokens(max_tokens=remaining)
            if dexscreener_tokens:
                logger.info(f"Discovered {len(dexscreener_tokens)} tokens from DexScreener")
                all_tokens.extend(dexscreener_tokens)
        except Exception as e:
            logger.error(f"Error in DexScreener discovery: {e}")
    
    # Get unique tokens based on address
    unique_tokens = {}
    for token in all_tokens:
        if token.get("address") and token.get("address") not in unique_tokens:
            unique_tokens[token.get("address")] = token
    
    logger.info(f"Total unique tokens discovered: {len(unique_tokens)}")
    return list(unique_tokens.values())

async def main():
    """Main function to trigger discovery"""
    try:
        # Discover tokens
        tokens = await discover_tokens()
        
        # Save discovery results
        if tokens:
            # Generate timestamped filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"discovered_tokens_{timestamp}.json"
            
            # Save discovered tokens
            with open(filename, "w") as f:
                json.dump(tokens, f, indent=2)
            
            # Also save to the standard file name for the pipeline
            with open("discovered_tokens.json", "w") as f:
                json.dump(tokens, f, indent=2)
                
            # Ensure data directory exists
            os.makedirs("data", exist_ok=True)
            
            # Save to data directory for dashboard
            with open("data/latest_discovered.json", "w") as f:
                json.dump(tokens, f, indent=2)
            
            logger.info(f"Saved {len(tokens)} discovered tokens to {filename}")
            
            # Run full pipeline processing
            logger.info("Triggering full pipeline processing...")
            subprocess.call(["python", "run_pipeline_processing.py"])
            
            logger.info("Discovery and processing complete")
        else:
            logger.warning("No tokens discovered")
            
    except Exception as e:
        logger.error(f"Error in discovery: {e}")
        logger.exception("Details:")
        return 1
    
    return 0

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)