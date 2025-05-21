#!/usr/bin/env python3
"""
Test script for the filter-based discovery system
"""

import asyncio
import logging
from filter_based_discovery import FilterBasedDiscovery

# Configure logging to console
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("discovery_test.log")
    ]
)
logger = logging.getLogger("test_discovery")

# Print directly to console as well
print("Starting discovery test script...")

async def test_discovery():
    """Test the filter-based discovery system with a short run"""
    logger.info("Starting discovery test")
    discovery = FilterBasedDiscovery()
    
    try:
        # Run discovery once with force=True
        logger.info("Running discovery...")
        tokens = await discovery.discover_tokens(force=True)
        
        # Log results
        logger.info(f"Discovery complete. Found {len(tokens)} tokens")
        
        # Get a few tokens and print details
        for i in range(min(3, len(tokens))):
            token = tokens[i]
            logger.info(f"Token {i+1}:")
            logger.info(f"  Symbol: {token.get('symbol', 'Unknown')}")
            logger.info(f"  Name: {token.get('name', 'Unknown')}")
            logger.info(f"  Address: {token.get('address', 'Unknown')}")
            logger.info(f"  Market Cap: ${token.get('market_cap', 0):,.2f}")
            logger.info(f"  Volume 5m: ${token.get('volume_5m', 0):,.2f}")
            logger.info(f"  Created: {token.get('created_at', 0)}")
            logger.info(f"  Source: {token.get('discovery_source', 'Unknown')}")
    
    except Exception as e:
        logger.error(f"Error in discovery test: {e}")
    finally:
        # Close the discovery system
        await discovery.close()
        logger.info("Test complete")

if __name__ == "__main__":
    asyncio.run(test_discovery())