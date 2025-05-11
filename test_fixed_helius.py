"""
Test Script for Fixed Helius Discovery

This script tests the updated Helius discovery implementation to verify it resolves the API errors.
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
        logging.FileHandler("fixed_helius_test.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("test_fixed_helius")

# Import the fixed implementation
from fixed_helius_discovery import HeliusDiscovery

async def run_test_discovery():
    """Run a test of the fixed Helius discovery"""
    logger.info("=== Testing Fixed Helius Discovery ===")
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