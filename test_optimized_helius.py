"""
Test Script for Optimized Helius Discovery

This script tests the optimized Helius token discovery implementation.
"""

import asyncio
import logging
import json
import traceback
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("optimized_helius_test.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("test_optimized_helius")

# Import the optimized implementation
from optimized_helius_discovery import OptimizedHeliusDiscovery

async def run_test_discovery():
    """Run a test of the optimized Helius discovery"""
    logger.info("=== Testing Optimized Helius Discovery ===")
    logger.info(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    discovery = OptimizedHeliusDiscovery()
    
    try:
        # Start timer
        start_time = datetime.now()
        logger.info("Testing token discovery...")
        
        # Run the discovery
        tokens = await discovery.discover_tokens()
        
        # Calculate elapsed time
        elapsed = (datetime.now() - start_time).total_seconds()
        
        if tokens:
            logger.info(f"✅ SUCCESS: Discovered {len(tokens)} tokens in {elapsed:.2f} seconds")
            
            # Show sample tokens
            sorted_tokens = sorted(tokens, key=lambda x: x.get("age_hours", float('inf')))
            for i, token in enumerate(sorted_tokens[:5]):
                memecoin_prob = token.get("memecoin_probability", 0.0) * 100
                logger.info(f"{i+1}. {token.get('symbol')} - {token.get('name')} - "
                           f"Age: {token.get('age_hours', 'Unknown'):.1f}h - "
                           f"Memecoin Prob: {memecoin_prob:.1f}%")
            
            # Print discovery stats
            logger.info(f"Discovery stats: {json.dumps(discovery.discovery_stats)}")
            
            return True
        else:
            logger.warning("⚠️ No tokens discovered, but no errors raised")
            logger.info(f"Discovery stats: {json.dumps(discovery.discovery_stats)}")
            return True
    except Exception as e:
        logger.error(f"❌ ERROR: {str(e)}")
        logger.error(traceback.format_exc())
        return False
    finally:
        # Always close the discovery client
        await discovery.close()

async def main():
    """Main function"""
    try:
        success = await run_test_discovery()
        if success:
            logger.info("✅ Test completed successfully")
        else:
            logger.error("❌ Test failed")
    except Exception as e:
        logger.error(f"Unhandled exception: {e}")
        logger.error(traceback.format_exc())

if __name__ == "__main__":
    asyncio.run(main())