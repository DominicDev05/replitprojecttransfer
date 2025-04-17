"""
Test DexScreener API

This script tests connectivity to the DexScreener API for Solana token data.
DexScreener is a DEX aggregator that provides token and pair data across multiple chains.
"""

import json
import asyncio
import aiohttp
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('test_dexscreener')

# DexScreener API URL
DEXSCREENER_BASE_URL = 'https://api.dexscreener.com/latest/dex'

async def test_recent_pairs():
    """Test getting recent Solana pairs from DexScreener"""
    logger.info("\n===== Testing DexScreener Recent Pairs API =====")
    endpoint = '/pairs/solana'
    url = f"{DEXSCREENER_BASE_URL}{endpoint}"
    
    try:
        logger.info(f"Testing DexScreener recent pairs API: {url}")
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                logger.info(f"Response status: {response.status}")
                
                if response.status == 200:
                    data = await response.json()
                    
                    if 'pairs' in data:
                        pairs = data['pairs']
                        logger.info(f"SUCCESS! Got {len(pairs)} pairs")
                        
                        if pairs:
                            # Show details of first pair
                            first_pair = pairs[0]
                            logger.info("\nFirst pair details:")
                            logger.info(f"  Pair address: {first_pair.get('pairAddress')}")
                            logger.info(f"  DEX: {first_pair.get('dexId')}")
                            logger.info(f"  Base token: {first_pair.get('baseToken', {}).get('name')} ({first_pair.get('baseToken', {}).get('symbol')})")
                            logger.info(f"  Quote token: {first_pair.get('quoteToken', {}).get('name')} ({first_pair.get('quoteToken', {}).get('symbol')})")
                            logger.info(f"  Price USD: ${first_pair.get('priceUsd')}")
                            logger.info(f"  24h volume: ${first_pair.get('volume', {}).get('h24')}")
                            
                            # Write the results to a file for inspection
                            with open('dexscreener_pairs.json', 'w') as f:
                                json.dump(pairs[:20], f, indent=2)
                            logger.info("\nSaved 20 pairs to dexscreener_pairs.json")
                        
                        logger.info("\n✅ DexScreener Recent Pairs API test PASSED")
                        return True
                    else:
                        logger.error("Invalid response format - 'pairs' field missing")
                else:
                    logger.error(f"API request failed with status {response.status}")
        
        logger.error("\n❌ DexScreener Recent Pairs API test FAILED")
        return False
    except Exception as e:
        logger.error(f"Error testing DexScreener pairs API: {e}")
        logger.error("\n❌ DexScreener Recent Pairs API test FAILED")
        return False

async def test_search_api():
    """Test the DexScreener search API"""
    logger.info("\n===== Testing DexScreener Search API =====")
    endpoint = '/search'
    url = f"{DEXSCREENER_BASE_URL}{endpoint}"
    query = "meme"  # Search for meme tokens
    
    try:
        logger.info(f"Testing DexScreener search API with query '{query}': {url}?q={query}")
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params={'q': query}) as response:
                logger.info(f"Response status: {response.status}")
                
                if response.status == 200:
                    data = await response.json()
                    
                    if 'pairs' in data:
                        pairs = data['pairs']
                        solana_pairs = [p for p in pairs if p.get('chainId') == 'solana']
                        logger.info(f"SUCCESS! Got {len(pairs)} pairs total, {len(solana_pairs)} on Solana")
                        
                        if solana_pairs:
                            # Write the results to a file for inspection
                            with open('dexscreener_search.json', 'w') as f:
                                json.dump(solana_pairs[:20], f, indent=2)
                            logger.info("\nSaved Solana results to dexscreener_search.json")
                        
                        logger.info("\n✅ DexScreener Search API test PASSED")
                        return True
                    else:
                        logger.error("Invalid response format - 'pairs' field missing")
                else:
                    logger.error(f"API request failed with status {response.status}")
        
        logger.error("\n❌ DexScreener Search API test FAILED")
        return False
    except Exception as e:
        logger.error(f"Error testing DexScreener search API: {e}")
        logger.error("\n❌ DexScreener Search API test FAILED")
        return False

async def test_token_pairs():
    """Test getting pairs for a specific token"""
    logger.info("\n===== Testing DexScreener Token Pairs API =====")
    
    # Test with BONK token address
    token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
    endpoint = f'/pairs/solana/{token_address}'
    url = f"{DEXSCREENER_BASE_URL}{endpoint}"
    
    try:
        logger.info(f"Testing DexScreener token pairs API: {url}")
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                logger.info(f"Response status: {response.status}")
                
                if response.status == 200:
                    data = await response.json()
                    
                    if 'pairs' in data:
                        pairs = data['pairs']
                        logger.info(f"SUCCESS! Got {len(pairs)} pairs for token {token_address}")
                        
                        if pairs:
                            # Write the results to a file for inspection
                            with open('dexscreener_token_pairs.json', 'w') as f:
                                json.dump(pairs, f, indent=2)
                            logger.info("\nSaved pairs to dexscreener_token_pairs.json")
                        
                        logger.info("\n✅ DexScreener Token Pairs API test PASSED")
                        return True
                    else:
                        logger.error("Invalid response format - 'pairs' field missing")
                else:
                    logger.error(f"API request failed with status {response.status}")
        
        logger.error("\n❌ DexScreener Token Pairs API test FAILED")
        return False
    except Exception as e:
        logger.error(f"Error testing DexScreener token pairs API: {e}")
        logger.error("\n❌ DexScreener Token Pairs API test FAILED")
        return False

async def main():
    """Run all DexScreener API tests"""
    logger.info("Testing DexScreener API connectivity...")
    
    tests = [
        test_recent_pairs(),
        test_search_api(),
        test_token_pairs()
    ]
    
    results = await asyncio.gather(*tests)
    passed = sum(1 for r in results if r)
    
    logger.info("\n===== Test Summary =====")
    logger.info(f"Passed: {passed}/{len(tests)} tests")
    
    if passed == len(tests):
        logger.info("✅ All DexScreener API tests PASSED")
    else:
        logger.warning(f"⚠️ {len(tests) - passed} DexScreener API tests FAILED")

if __name__ == "__main__":
    asyncio.run(main())