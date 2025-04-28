"""
Test the enhanced discovery pipeline with robust API error handling

This script tests the enhanced API implementations that handle API errors more gracefully,
particularly for the DexScreener and BirdEye APIs.
"""

import asyncio
import json
import logging
import os
import time
from datetime import datetime
from typing import Dict, List, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import our enhanced implementations
from enhanced_dexscreener_trending import EnhancedTrendingFetcher
import unified_token_discovery

async def test_trending_fetcher():
    """Test the enhanced trending fetcher"""
    logger.info("Testing enhanced trending fetcher...")
    
    fetcher = EnhancedTrendingFetcher(chain="solana")
    
    try:
        # Get trending pairs
        logger.info("Getting all trending pairs...")
        pairs = await fetcher.get_all_trending_dex_pairs()
        
        if pairs:
            logger.info(f"Success! Found {len(pairs)} trending pairs")
            
            # Display the first 3 pairs
            for i, pair in enumerate(pairs[:3]):
                base_token = pair.get("baseToken", {})
                logger.info(f"{i+1}. {base_token.get('symbol')} - {base_token.get('name')}")
            
            return True
        else:
            logger.error("No trending pairs found")
            return False
    
    except Exception as e:
        logger.error(f"Error testing trending fetcher: {e}")
        return False
    
    finally:
        await fetcher.close()

async def test_unified_discovery():
    """Test the unified token discovery with enhanced implementations"""
    logger.info("Testing unified token discovery...")
    
    # Create the discovery client
    discovery = unified_token_discovery.UnifiedTokenDiscovery()
    
    try:
        # Discover tokens
        logger.info("Discovering tokens...")
        tokens = await discovery.discover_tokens(max_tokens=10)
        
        if tokens:
            logger.info(f"Success! Found {len(tokens)} tokens")
            
            # Display the first 3 tokens
            for i, token in enumerate(tokens[:3]):
                logger.info(f"{i+1}. {token.get('symbol')} - {token.get('name')}")
                logger.info(f"   Address: {token.get('address')}")
                logger.info(f"   Price: ${token.get('price')}")
                logger.info(f"   Market Cap: ${token.get('market_cap')}")
                logger.info(f"   Volume: ${token.get('volume_24h')}")
                logger.info(f"   Source: {token.get('source')}")
                logger.info("")
            
            # Save results to a test file
            with open("test_discovery_results.json", "w") as f:
                json.dump(tokens, f, indent=2)
                
            logger.info("Results saved to test_discovery_results.json")
            return True
        else:
            logger.error("No tokens found")
            return False
    
    except Exception as e:
        logger.error(f"Error testing unified discovery: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    """Run the tests"""
    logger.info("Starting enhanced pipeline tests...")
    
    # Test the trending fetcher
    trending_result = await test_trending_fetcher()
    
    # Add a pause between tests
    await asyncio.sleep(2)
    
    # Test unified discovery
    discovery_result = await test_unified_discovery()
    
    # Summarize results
    logger.info("\n=== TEST RESULTS ===")
    logger.info(f"Enhanced Trending Fetcher: {'✅ PASS' if trending_result else '❌ FAIL'}")
    logger.info(f"Unified Token Discovery: {'✅ PASS' if discovery_result else '❌ FAIL'}")
    
    return trending_result and discovery_result

if __name__ == "__main__":
    success = asyncio.run(main())
    exit(0 if success else 1)