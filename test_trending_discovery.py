#!/usr/bin/env python3
"""
Test Trending Token Discovery

This script tests the trending token discovery functionality by getting trending tokens
from various sources and displaying the results.
"""

import asyncio
import logging
from trending_token_discovery import TrendingTokenDiscovery

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_trending")

async def main():
    """Main test function"""
    logger.info("Testing trending token discovery...")
    
    # Initialize trending token discovery
    discovery = TrendingTokenDiscovery()
    
    try:
        # Get trending tokens using cache if available
        # This avoids long timeouts during testing
        tokens = await discovery.get_trending_tokens(force_refresh=False)
        
        # Display results
        print(f"\nFound {len(tokens)} trending tokens")
        
        # Display top tokens by source
        sources = {}
        for token in tokens:
            source = token.get("source", "unknown")
            if source not in sources:
                sources[source] = []
            sources[source].append(token)
            
        # Print tokens by source
        for source, tokens_list in sources.items():
            print(f"\n== {source.upper()} ({len(tokens_list)} tokens) ==")
            for i, token in enumerate(tokens_list[:5]):
                print(f"{i+1}. {token.get('name', 'Unknown')} ({token.get('symbol', 'UNK')}) - {token.get('address', '')[:10]}...")
                
        # Display extracted keywords
        keywords = discovery.get_trending_keywords()
        print(f"\nExtracted {len(keywords)} keywords:")
        print(", ".join(list(keywords)[:20]))
        
    finally:
        # Close the session
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())