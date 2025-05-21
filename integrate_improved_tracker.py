#!/usr/bin/env python3
"""
Integration script for the improved Solana Tracker discovery.

This script adds the improved Solana Tracker discovery
to the main token discovery pipeline.
"""

import os
import time
import json
import asyncio
import logging
from typing import Dict, Any, List, Optional

# Import other components
from improved_solana_tracker import ImprovedSolanaTrackerDiscovery

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename='tracker_integration.log'
)
logger = logging.getLogger("tracker_integration")

async def run_discovery_cycle():
    """Run a discovery cycle with the improved Solana Tracker"""
    tracker = ImprovedSolanaTrackerDiscovery()
    
    try:
        # Custom criteria for production use
        criteria = {
            "max_age_hours": 72,
            "min_market_cap": 30000,
            "max_market_cap": 15000000,
            "min_volume_5m": 1000,
            "min_liquidity": 5000
        }
        
        # Discover tokens
        logger.info("Starting discovery cycle")
        tokens = await tracker.discover_tokens(criteria)
        logger.info(f"Discovered {len(tokens)} tokens matching criteria")
        
        # Process each token
        for token in tokens:
            try:
                symbol = token.get('symbol', 'Unknown')
                address = token.get('address', '')
                market_cap = token.get('market_cap', 0)
                age_hours = token.get('age_hours', 0)
                
                logger.info(f"Processing token: {symbol} ({address})")
                logger.info(f"Market Cap: ${market_cap:,.2f}, Age: {age_hours:.1f} hours")
                
                # Add to the main discovery pipeline here
                # (This would connect to your existing pipeline code)
                
                # Mark as processed when done
                tracker.mark_token_processed(address)
                
            except Exception as e:
                logger.error(f"Error processing token {token.get('symbol', 'Unknown')}: {e}")
        
        logger.info("Discovery cycle completed")
        
    except Exception as e:
        logger.error(f"Error during discovery cycle: {e}")
    finally:
        await tracker.close()

async def main():
    """Main integration function"""
    logger.info("Starting Solana Tracker integration")
    await run_discovery_cycle()
    logger.info("Integration complete")

if __name__ == "__main__":
    asyncio.run(main())