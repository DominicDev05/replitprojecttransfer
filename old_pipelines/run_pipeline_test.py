#!/usr/bin/env python3
"""
Run Pipeline Test

This script runs a limited test of the token discovery pipeline with real data.
"""

import os
import sys
import asyncio
import logging
import json
import time
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

try:
    # Import our modules
    from complete_pipeline import DiscoveryPipeline
except ImportError as e:
    logger.error(f"Error importing pipeline: {e}")
    sys.exit(1)

async def run_limited_test():
    """
    Run a limited test of the pipeline with a small token set
    """
    logger.info("Starting limited pipeline test...")
    
    # Create pipeline with test configuration
    config = {
        "max_tokens": 3,  # Limit to 3 tokens for faster testing
        "max_age_hours": None,  # Don't limit by age for testing
        "buy_confidence_threshold": 60,  # Lower threshold for testing
        "min_market_cap": 0,  # Disable market cap filter for testing
        "max_market_cap": float('inf'),  # Disable market cap filter for testing
        "min_liquidity": 0,  # Disable liquidity filter for testing
        "max_liquidity": float('inf'),  # Disable liquidity filter for testing
        "min_social_score": 0,  # Disable social score filter for testing
        "min_volume_24h": 0  # Disable volume filter for testing
    }
    
    pipeline = DiscoveryPipeline(config)
    
    # Run discovery only
    logger.info("Running token discovery...")
    tokens = await pipeline.run_discovery()
    
    if not tokens:
        logger.warning("No tokens discovered, test failed")
        return False
    
    logger.info(f"✅ Discovered {len(tokens)} tokens")
    for i, token in enumerate(tokens):
        logger.info(f"  {i+1}. {token.get('name', 'Unknown')} ({token.get('symbol', 'Unknown')})")
    
    # Try to get details for the first token
    if tokens:
        first_token = tokens[0]
        address = first_token.get("address", "")
        symbol = first_token.get("symbol", "")
        
        logger.info(f"\nGetting details for {symbol}...")
        details = await pipeline.client.get_token_details(address)
        
        if details:
            logger.info(f"✅ Got token details:")
            logger.info(f"  Name: {details.get('name', 'Unknown')}")
            logger.info(f"  Symbol: {details.get('symbol', 'Unknown')}")
            logger.info(f"  Price: ${details.get('price', 'Unknown')}")
        else:
            logger.warning("❌ Failed to get token details")
        
        # Try to analyze the token
        logger.info(f"\nAnalyzing {symbol}...")
        analysis = await pipeline.client.analyze_token(address, symbol)
        
        if analysis:
            logger.info(f"✅ Successfully analyzed {symbol}:")
            logger.info(f"  - Security Risk Level: {analysis['security']['risk_level']}/5")
            logger.info(f"  - Social Score: {analysis['social']['social_score']}")
            logger.info(f"  - Confidence: {analysis['confidence_score']}%")
            logger.info(f"  - Should Buy: {analysis['should_buy']}")
        else:
            logger.warning("❌ Failed to analyze token")
    
    # Save results to file
    results = {
        "tokens": tokens,
        "timestamp": int(time.time())
    }
    
    results_path = "pipeline_test_results.json"
    with open(results_path, "w") as f:
        json.dump(results, f, indent=2)
    
    logger.info(f"\nResults saved to {results_path}")
    
    return True

async def main():
    """Main function"""
    logger.info("Starting limited pipeline test...")
    success = await run_limited_test()
    logger.info(f"Test {'succeeded' if success else 'failed'}")

if __name__ == "__main__":
    asyncio.run(main())