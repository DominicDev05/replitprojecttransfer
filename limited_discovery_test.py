#!/usr/bin/env python3
"""
Limited discovery test that only uses a few search queries
to avoid timeout during testing.
"""

import asyncio
import logging
from filter_based_discovery import FilterBasedDiscovery

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("limited_test")

async def main():
    """Run a limited discovery test"""
    discovery = FilterBasedDiscovery()
    
    try:
        # Force discovery
        logger.info("Starting discovery with limited queries...")
        await discovery.discover_tokens(force=True)
        
        # Show all discovered tokens
        tokens = discovery.discovered_tokens
        logger.info(f"Discovery found {len(tokens)} tokens total")
        
        # Print details of top 10 tokens by market cap
        sorted_tokens = sorted(tokens.values(), key=lambda t: t.get('market_cap', 0), reverse=True)
        
        logger.info("Top tokens by market cap:")
        for i, token in enumerate(sorted_tokens[:10]):
            logger.info(f"{i+1}. {token['symbol']} ({token['name']})")
            logger.info(f"   Market Cap: ${token['market_cap']:,.0f}")
            logger.info(f"   5min Volume: ${token['volume_5m']:,.0f}")
            logger.info(f"   Age: {(asyncio.get_event_loop().time() - token['created_at']) / 3600:.1f} hours")
            logger.info(f"   Address: {token['address']}")
            logger.info("")
        
        # Get a token for processing
        token = await discovery.get_next_token()
        
        if token:
            logger.info(f"Selected token for next processing step: {token['symbol']} ({token['name']})")
        else:
            logger.info("No token selected for processing")
        
    finally:
        await discovery.close()

if __name__ == "__main__":
    loop = asyncio.get_event_loop()
    loop.run_until_complete(main())