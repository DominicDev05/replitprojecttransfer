#!/usr/bin/env python3
"""
Test Enhanced Resilient Discovery System

This script tests the enhanced resilient discovery system with the fixed BirdEye integration.
"""

import os
import json
import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Any

# Import our modules
try:
    from enhanced_resilient_discovery import EnhancedResilientDiscovery
except ImportError:
    print("Enhanced resilient discovery not found - using mock")
    # Mock for testing
    class EnhancedResilientDiscovery:
        async def discover_tokens(self, *args, **kwargs):
            return []
        def get_metrics(self):
            return {}

try:
    from fixed_birdeye_discovery import FixedBirdEyeDiscovery
except ImportError:
    print("Fixed BirdEye discovery not found - using mock")
    # Mock for testing
    class FixedBirdEyeDiscovery:
        async def get_token_price(self, *args, **kwargs):
            return None
        async def enrich_token_data(self, tokens):
            return tokens

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def test_discovery_system():
    """Test the enhanced resilient discovery system"""
    logger.info("-------------------------------------------")
    logger.info("Testing Enhanced Resilient Discovery System")
    logger.info("-------------------------------------------")
    
    # Initialize the discovery system
    discovery = EnhancedResilientDiscovery(cache_file="test_discovery_cache.json")
    
    # Test token discovery - limited to 5 tokens for quick testing
    logger.info("\n1. Testing token discovery...")
    tokens = await discovery.discover_tokens(max_tokens=5)
    
    if tokens:
        logger.info(f"✅ Successfully discovered {len(tokens)} tokens")
        
        # Save tokens to a file for inspection
        with open("test_discovered_tokens.json", "w") as f:
            json.dump(tokens, f, indent=2)
        logger.info("Discovered tokens saved to test_discovered_tokens.json")
        
        # Display token details
        logger.info("\nToken details:")
        for i, token in enumerate(tokens):
            logger.info(f"Token {i+1}: {token.get('symbol', 'Unknown')} ({token.get('address', 'Unknown')})")
            logger.info(f"  Price: ${token.get('price', 'Unknown')}")
            logger.info(f"  Market Cap: ${token.get('market_cap', 'Unknown')}")
            logger.info(f"  Age: {token.get('age_hours', 'Unknown')} hours")
            logger.info(f"  Source: {token.get('source', 'Unknown')}")
            logger.info("")
    else:
        logger.warning("⚠️ No tokens discovered")
    
    # Test BirdEye price enrichment
    logger.info("\n2. Testing BirdEye price enrichment...")
    birdeye = FixedBirdEyeDiscovery()
    
    # Use BONK token for testing
    test_tokens = [
        {"address": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263", "symbol": "BONK", "name": "Bonk"}
    ]
    
    enriched_tokens = await birdeye.enrich_token_data(test_tokens)
    
    if enriched_tokens and len(enriched_tokens) > 0 and 'price' in enriched_tokens[0]:
        logger.info(f"✅ BirdEye price enrichment successful")
        logger.info(f"  BONK price: ${enriched_tokens[0].get('price', 'Unknown')}")
    else:
        logger.warning("⚠️ BirdEye price enrichment failed")
    
    # Get metrics
    logger.info("\n3. Discovery system metrics:")
    metrics = discovery.get_metrics()
    
    # Format metrics for display
    for key, value in metrics.items():
        if isinstance(value, dict):
            logger.info(f"{key}:")
            for subkey, subvalue in value.items():
                logger.info(f"  {subkey}: {subvalue}")
        else:
            logger.info(f"{key}: {value}")
    
    logger.info("\n4. Testing token discovery system integration...")
    logger.info("Overall status: " + ("✅ System working correctly" if tokens else "⚠️ System needs attention"))
    
    return tokens is not None and len(tokens) > 0

async def main():
    """Main function"""
    try:
        success = await test_discovery_system()
        if success:
            logger.info("\n✅ Enhanced resilient discovery system test passed!")
        else:
            logger.error("\n❌ Enhanced resilient discovery system test failed")
    except Exception as e:
        logger.error(f"\n❌ Error testing discovery system: {e}")
        raise

if __name__ == "__main__":
    asyncio.run(main())