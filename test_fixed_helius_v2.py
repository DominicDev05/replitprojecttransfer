"""
Test Script for Fixed Helius Discovery V2

This script tests the updated Helius discovery implementation to verify it resolves the API errors.
The V2 implementation includes:
- Using the non-deprecated getLatestBlockhash instead of getRecentBlockhash
- Adding rate limiting to avoid 429 errors
- Using smaller result sets to avoid "too many accounts" errors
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
        logging.FileHandler("fixed_helius_test_v2.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("test_fixed_helius_v2")

# Import the fixed implementation
from fixed_helius_discovery_v2 import HeliusDiscovery

async def run_test_discovery():
    """Run a test of the fixed Helius discovery V2"""
    logger.info("=== Testing Fixed Helius Discovery V2 ===")
    logger.info(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    discovery = HeliusDiscovery()
    
    try:
        # Test token discovery
        logger.info("Testing token discovery...")
        tokens = await discovery.discover_tokens()
        
        if tokens:
            logger.info(f"✅ SUCCESS: Discovered {len(tokens)} tokens")
            
            # Show sample tokens
            sorted_tokens = sorted(tokens, key=lambda x: x.get("age_hours", float('inf')))
            for i, token in enumerate(sorted_tokens[:5]):
                logger.info(f"{i+1}. {token.get('symbol')} - {token.get('name')} - Age: {token.get('age_hours', 'Unknown'):.1f}h")
            
            return True
        else:
            logger.warning("⚠️ No tokens discovered, but no errors raised")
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