#!/usr/bin/env python3
"""
Test script to check which discovery systems can find the NEWS token
"""

import os
import sys
import json
import time
import asyncio
import logging
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("test_discovery")

# Import discovery systems (we'll try/except each one separately)
optimized_dex_discovery = None
enhanced_token_discovery = None
rapid_token_discovery = None

try:
    from optimized_dex_discovery import OptimizedDexDiscovery
    optimized_dex_discovery = OptimizedDexDiscovery()
    logger.info("Successfully imported OptimizedDexDiscovery")
except Exception as e:
    logger.error(f"Error importing OptimizedDexDiscovery: {e}")

try:
    from enhanced_token_discovery import EnhancedTokenDiscovery
    enhanced_token_discovery = EnhancedTokenDiscovery()
    logger.info("Successfully imported EnhancedTokenDiscovery")
except Exception as e:
    logger.error(f"Error importing EnhancedTokenDiscovery: {e}")

try:
    from rapid_token_discovery import RapidTokenDiscovery
    rapid_token_discovery = RapidTokenDiscovery()
    logger.info("Successfully imported RapidTokenDiscovery")
except Exception as e:
    logger.error(f"Error importing RapidTokenDiscovery: {e}")

async def test_discovery_system(name: str, discovery_system: Any):
    """
    Test a discovery system to see if it can find the NEWS token
    
    Args:
        name: Name of the discovery system
        discovery_system: The discovery system instance
    """
    if discovery_system is None:
        logger.error(f"Cannot test {name} - system not loaded")
        return False
    
    logger.info(f"Testing {name}...")
    
    try:
        # Check for various method patterns
        if hasattr(discovery_system, 'search_tokens'):
            tokens = await discovery_system.search_tokens("NEWS")
            logger.info(f"{name} search_tokens returned {len(tokens) if tokens else 0} tokens")
            found_news = check_for_news_token(tokens)
            
        elif hasattr(discovery_system, 'discover_tokens'):
            # Some systems might need special parameters
            tokens = await discovery_system.discover_tokens(keywords=["NEWS"])
            logger.info(f"{name} discover_tokens returned {len(tokens) if tokens else 0} tokens")
            found_news = check_for_news_token(tokens)
            
        elif hasattr(discovery_system, 'search_dex_pairs'):
            pairs = await discovery_system.search_dex_pairs("NEWS")
            logger.info(f"{name} search_dex_pairs returned {len(pairs) if pairs else 0} pairs")
            found_news = check_for_news_token(pairs)
            
        else:
            logger.error(f"No compatible method found in {name}")
            return False
            
        if found_news:
            logger.info(f"✅ {name} found NEWS token!")
        else:
            logger.info(f"❌ {name} did not find NEWS token")
            
        return found_news
        
    except Exception as e:
        logger.error(f"Error testing {name}: {e}")
        return False
    finally:
        # Try to close the session if there's a close method
        if hasattr(discovery_system, 'close'):
            try:
                await discovery_system.close()
            except:
                pass

def check_for_news_token(tokens):
    """
    Check if the NEWS token is in the list of tokens
    """
    if not tokens:
        return False
        
    # Handle different data structures
    if isinstance(tokens, dict):
        tokens = list(tokens.values())
        
    for token in tokens:
        # Check if it's the NEWS token by various criteria
        
        # Check address
        if isinstance(token, dict) and 'address' in token:
            if token['address'] == '45zyjKJ7Aqu8iofWEm5GuSAkY7eJ3sLMAbPeY96Apump':
                return True
                
        # Check symbol
        if isinstance(token, dict) and 'symbol' in token:
            if token['symbol'] == 'NEWS':
                return True
                
        # Check name
        if isinstance(token, dict) and 'name' in token:
            if token['name'] == 'Hyperstition':
                return True
                
        # Check pair address for DEX pairs
        if isinstance(token, dict) and 'pairAddress' in token:
            if token['pairAddress'] == '5c9XJVe12sg3vet6yVnC3gvrdn9PT36i2iwRnbFEXAy6':
                return True
                
        # Check baseToken for DEX pairs
        if isinstance(token, dict) and 'baseToken' in token and isinstance(token['baseToken'], dict):
            baseToken = token['baseToken']
            if 'address' in baseToken and baseToken['address'] == '45zyjKJ7Aqu8iofWEm5GuSAkY7eJ3sLMAbPeY96Apump':
                return True
            if 'symbol' in baseToken and baseToken['symbol'] == 'NEWS':
                return True
                
    return False

async def manual_dexscreener_test():
    """Direct test of DexScreener API"""
    logger.info("Running manual DexScreener test for NEWS token...")
    import aiohttp
    
    async with aiohttp.ClientSession() as session:
        # First try direct pair lookup
        url = "https://api.dexscreener.com/latest/dex/pairs/solana/5c9xjve12sg3vet6yvnc3gvrdn9pt36i2iwrnbfexay6"
        async with session.get(url) as response:
            if response.status == 200:
                data = await response.json()
                if 'pairs' in data and data['pairs']:
                    pair = data['pairs'][0]
                    logger.info(f"✅ Direct lookup found: {pair['baseToken']['name']} ({pair['baseToken']['symbol']})")
                    logger.info(f"  Market Cap: ${pair.get('fdv', 'N/A')}")
                    logger.info(f"  5min Volume: ${pair.get('volume', {}).get('m5', 'N/A')}")
                    
        # Try searching by the NEWS keyword
        url = "https://api.dexscreener.com/latest/dex/search?q=NEWS&chain=solana"
        async with session.get(url) as response:
            if response.status == 200:
                data = await response.json()
                found = False
                if 'pairs' in data:
                    for pair in data['pairs']:
                        if pair['baseToken'].get('symbol') == 'NEWS':
                            found = True
                            logger.info(f"✅ Keyword search found: {pair['baseToken']['name']} ({pair['baseToken']['symbol']})")
                            logger.info(f"  Market Cap: ${pair.get('fdv', 'N/A')}")
                            logger.info(f"  5min Volume: ${pair.get('volume', {}).get('m5', 'N/A')}")
                if not found:
                    logger.info("❌ Keyword search did not find NEWS token")

async def direct_dex_api_test():
    """Direct test using the pair address"""
    import aiohttp
    
    logger.info("Testing direct DexScreener API call...")
    try:
        async with aiohttp.ClientSession() as session:
            url = "https://api.dexscreener.com/latest/dex/pairs/solana/5c9xjve12sg3vet6yvnc3gvrdn9pt36i2iwrnbfexay6"
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    if 'pairs' in data and len(data['pairs']) > 0:
                        pair = data['pairs'][0]
                        token_data = {
                            "address": pair.get('baseToken', {}).get('address', ''),
                            "name": pair.get('baseToken', {}).get('name', ''),
                            "symbol": pair.get('baseToken', {}).get('symbol', ''),
                            "market_cap": pair.get('fdv', 0),
                            "price": float(pair.get('priceUsd', 0) or 0),
                            "volume_5m": pair.get('volume', {}).get('m5', 0) or 0,
                            "discovered_at": time.time(),
                            "created_at": pair.get('pairCreatedAt', 0) / 1000,
                            "discovery_keyword": "NEWS",
                            "liquidity_usd": pair.get('liquidity', {}).get('usd', 0) or 0,
                            "dex": pair.get('dexId', "Unknown")
                        }
                        logger.info(f"Direct API call found: {token_data}")
                        
                        # Check if it meets our filter criteria
                        # Market cap: 50K-10M, 5min volume: $2000, age: <72h
                        current_time = time.time()
                        token_age_hours = (current_time - token_data.get("created_at", current_time)) / 3600
                        
                        passes_market_cap = 50000 <= token_data["market_cap"] <= 10000000
                        passes_volume = token_data["volume_5m"] >= 2000
                        passes_age = token_age_hours < 72
                        
                        logger.info(f"Market cap: ${token_data['market_cap']} - Pass: {passes_market_cap}")
                        logger.info(f"5min volume: ${token_data['volume_5m']} - Pass: {passes_volume}")
                        logger.info(f"Age: {token_age_hours:.2f} hours - Pass: {passes_age}")
                        
                        meets_criteria = passes_market_cap and passes_volume and passes_age
                        if meets_criteria:
                            logger.info("✅ Token MEETS ALL criteria!")
                        else:
                            logger.info("❌ Token does not meet all criteria")
                else:
                    logger.error(f"API error: {response.status}")
    except Exception as e:
        logger.error(f"Error in direct API test: {e}")

async def test_search_with_keyword():
    """Test search using only the NEWS keyword"""
    import aiohttp
    
    logger.info("Testing search with NEWS keyword...")
    try:
        async with aiohttp.ClientSession() as session:
            url = "https://api.dexscreener.com/latest/dex/search?q=NEWS&chain=solana"
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    if 'pairs' in data:
                        found = False
                        for pair in data['pairs']:
                            if pair['baseToken'].get('symbol') == 'NEWS':
                                found = True
                                logger.info(f"Found token with symbol NEWS: {pair['baseToken'].get('name', 'Unknown')}")
                                
                                # Check criteria
                                market_cap = pair.get('fdv', 0)
                                volume_5m = pair.get('volume', {}).get('m5', 0) or 0
                                created_at = pair.get('pairCreatedAt', 0) / 1000
                                current_time = time.time()
                                token_age_hours = (current_time - created_at) / 3600
                                
                                passes_market_cap = 50000 <= market_cap <= 10000000
                                passes_volume = volume_5m >= 2000
                                passes_age = token_age_hours < 72
                                
                                logger.info(f"Market cap: ${market_cap} - Pass: {passes_market_cap}")
                                logger.info(f"5min volume: ${volume_5m} - Pass: {passes_volume}")
                                logger.info(f"Age: {token_age_hours:.2f} hours - Pass: {passes_age}")
                                
                                meets_criteria = passes_market_cap and passes_volume and passes_age
                                if meets_criteria:
                                    logger.info("✅ Token MEETS ALL criteria when searched by keyword!")
                                else:
                                    logger.info("❌ Token does not meet all criteria when searched by keyword")
                                
                        if not found:
                            logger.info("❌ No token with symbol NEWS found")
                else:
                    logger.error(f"API error: {response.status}")
    except Exception as e:
        logger.error(f"Error in keyword search test: {e}")

async def main():
    """Main function that runs all tests"""
    logger.info("Starting discovery system tests")
    
    # First run direct tests to confirm the token can be found via API
    await manual_dexscreener_test()
    await direct_dex_api_test()
    await test_search_with_keyword()
    
    # Test each discovery system
    results = {}
    
    if optimized_dex_discovery:
        results['OptimizedDexDiscovery'] = await test_discovery_system('OptimizedDexDiscovery', optimized_dex_discovery)
    
    if enhanced_token_discovery:
        results['EnhancedTokenDiscovery'] = await test_discovery_system('EnhancedTokenDiscovery', enhanced_token_discovery)
    
    if rapid_token_discovery:
        results['RapidTokenDiscovery'] = await test_discovery_system('RapidTokenDiscovery', rapid_token_discovery)
    
    # Print summary
    logger.info("\n=== SUMMARY ===")
    for name, result in results.items():
        logger.info(f"{name}: {'✅ PASSED' if result else '❌ FAILED'}")
    
    logger.info("Testing complete!")

if __name__ == "__main__":
    asyncio.run(main())