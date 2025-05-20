#!/usr/bin/env python3
"""
Test script to find the NEWS token using the OptimizedDexDiscovery system
"""

import asyncio
import logging
import json
import time
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("test_discovery")

async def run_test():
    """Run the test to find the NEWS token"""
    import aiohttp
    
    logger.info("Running direct test for NEWS token...")
    
    try:
        # Direct API call to DexScreener
        async with aiohttp.ClientSession() as session:
            url = "https://api.dexscreener.com/latest/dex/search?q=NEWS&chain=solana"
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    found_news = False
                    
                    if 'pairs' in data:
                        logger.info(f"Found {len(data['pairs'])} pairs in total")
                        
                        for pair in data['pairs']:
                            token_symbol = pair.get('baseToken', {}).get('symbol', '')
                            token_name = pair.get('baseToken', {}).get('name', '')
                            token_address = pair.get('baseToken', {}).get('address', '')
                            
                            if token_symbol == 'NEWS':
                                found_news = True
                                logger.info(f"✅ Found NEWS token: {token_name} ({token_symbol})")
                                logger.info(f"  Address: {token_address}")
                                logger.info(f"  Pair: {pair.get('pairAddress', '')}")
                                
                                # Check criteria
                                market_cap = pair.get('fdv', 0) or 0
                                volume_5m = float(pair.get('volume', {}).get('m5', 0) or 0)
                                created_at = pair.get('pairCreatedAt', 0) / 1000
                                age_hours = (time.time() - created_at) / 3600
                                
                                logger.info(f"  Market Cap: ${market_cap:,}")
                                logger.info(f"  5min Volume: ${volume_5m:,.2f}")
                                logger.info(f"  Age: {age_hours:.2f} hours")
                                
                                # Check if meets criteria
                                meets_market_cap = 50000 <= market_cap <= 10000000
                                meets_volume = volume_5m >= 2000
                                meets_age = age_hours < 72
                                
                                criteria_results = []
                                criteria_results.append(f"Market Cap (${market_cap:,}): {'✓' if meets_market_cap else '✗'}")
                                criteria_results.append(f"5min Volume (${volume_5m:,.2f}): {'✓' if meets_volume else '✗'}")
                                criteria_results.append(f"Age ({age_hours:.2f} hours): {'✓' if meets_age else '✗'}")
                                
                                logger.info("  Criteria check:")
                                for result in criteria_results:
                                    logger.info(f"    {result}")
                                
                                if meets_market_cap and meets_volume and meets_age:
                                    logger.info("  ✅ Token MEETS ALL CRITERIA!")
                                else:
                                    logger.info("  ❌ Token DOES NOT meet all criteria")
                                    
                                # Save token details for debugging
                                with open("news_token_details.json", "w") as f:
                                    json.dump(pair, f, indent=2)
                                    
                                # Print additional info
                                logger.info(f"  DEX: {pair.get('dexId', 'Unknown')}")
                                logger.info(f"  Price: ${float(pair.get('priceUsd', 0) or 0):,.8f}")
                                logger.info(f"  Liquidity: ${pair.get('liquidity', {}).get('usd', 0):,}")
                                logger.info(f"  24h Transactions: {sum(pair.get('txns', {}).get('h24', {}).values()) if isinstance(pair.get('txns', {}).get('h24', {}), dict) else 'N/A'}")
                                logger.info(f"  Created: {datetime.fromtimestamp(created_at).strftime('%Y-%m-%d %H:%M:%S')}")
                        
                        if not found_news:
                            logger.info("❌ Could not find any token with symbol 'NEWS'")
                else:
                    logger.error(f"API error: {response.status}")
    except Exception as e:
        logger.error(f"Error in direct API test: {e}")
        
    # Return whether the test was successful
    return found_news

if __name__ == "__main__":
    asyncio.run(run_test())