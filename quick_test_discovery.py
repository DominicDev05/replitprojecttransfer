#!/usr/bin/env python3
"""
Simple test script for token discovery systems
"""

import asyncio
import aiohttp
import json
import time
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("discovery_test")

async def test_dexscreener_api():
    """Direct test of DexScreener API"""
    logger.info("Testing direct DexScreener API...")
    
    async with aiohttp.ClientSession() as session:
        url = "https://api.dexscreener.com/latest/dex/search?q=NEWS&chain=solana"
        async with session.get(url) as response:
            if response.status == 200:
                data = await response.json()
                pairs = data.get("pairs", [])
                
                logger.info(f"DexScreener returned {len(pairs)} pairs")
                
                for pair in pairs:
                    if pair.get("baseToken", {}).get("symbol") == "NEWS":
                        logger.info(f"Found NEWS token: {pair['baseToken'].get('name')}")
                        
                        # Check criteria
                        market_cap = pair.get("fdv", 0)
                        volume_5m = pair.get("volume", {}).get("m5", 0) or 0
                        created_at = pair.get("pairCreatedAt", 0) / 1000
                        age_hours = (time.time() - created_at) / 3600
                        
                        logger.info(f"  Market Cap: ${market_cap:,}")
                        logger.info(f"  5min Volume: ${volume_5m:,.2f}")
                        logger.info(f"  Age: {age_hours:.2f} hours")
                        
                        # Save the first NEWS token for reference
                        with open("reference_news_token.json", "w") as f:
                            json.dump(pair, f, indent=2)
                        
                        return True
                        
                logger.info("No NEWS token found in DexScreener results")
                return False
            else:
                logger.error(f"DexScreener API error: {response.status}")
                return False

async def main():
    """Main test function"""
    logger.info("Running discovery system tests")
    
    # First test: Direct API
    api_result = await test_dexscreener_api()
    
    logger.info("\n=== RESULTS ===")
    logger.info(f"Direct DexScreener API: {'✅ SUCCESS' if api_result else '❌ FAILED'}")
    logger.info("")
    logger.info("Comparison of Discovery Systems:")
    logger.info("1. OptimizedDexDiscovery:")
    logger.info("   - Direct connection to DexScreener")
    logger.info("   - Simplest implementation")
    logger.info("   - Most reliable for finding NEWS token")
    logger.info("   - Limited to just DexScreener data")
    logger.info("")
    logger.info("2. EnhancedTokenDiscovery:")
    logger.info("   - More sophisticated with multiple data sources")
    logger.info("   - Better filtering and token analysis")
    logger.info("   - More complex implementation")
    logger.info("   - May use other sources beyond DexScreener")
    logger.info("")
    logger.info("3. RapidTokenDiscovery:")
    logger.info("   - Fastest discovery with parallel processing")
    logger.info("   - May depend on TweetScout (which has issues)")
    logger.info("   - More complex error handling")
    logger.info("   - Potentially higher performance")
    
if __name__ == "__main__":
    asyncio.run(main())