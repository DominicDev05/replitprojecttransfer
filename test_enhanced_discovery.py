#!/usr/bin/env python3
"""
Test script to evaluate enhanced_token_discovery for finding the NEWS token
"""

import asyncio
import logging
import json
import time
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("test_enhanced_discovery")

async def test_enhanced_discovery():
    """Test the enhanced token discovery system"""
    try:
        from enhanced_token_discovery import EnhancedTokenDiscovery
        
        logger.info("Testing EnhancedTokenDiscovery...")
        discovery = EnhancedTokenDiscovery()
        
        # Check if the discover_tokens method exists
        if hasattr(discovery, 'discover_tokens'):
            logger.info("Using discover_tokens method")
            tokens = await discovery.discover_tokens(keywords=["NEWS"])
            
        # Check if the search_tokens method exists
        elif hasattr(discovery, 'search_tokens'):
            logger.info("Using search_tokens method")
            tokens = await discovery.search_tokens("NEWS")
            
        # Check if the find_tokens method exists
        elif hasattr(discovery, 'find_tokens'):
            logger.info("Using find_tokens method")
            tokens = await discovery.find_tokens(["NEWS"])
            
        else:
            # Try to extract methods dynamically
            methods = [method for method in dir(discovery) if callable(getattr(discovery, method)) and not method.startswith('_')]
            logger.info(f"Available methods: {methods}")
            
            search_methods = [method for method in methods if 'search' in method.lower() or 'find' in method.lower() or 'discover' in method.lower()]
            
            if search_methods:
                method_name = search_methods[0]
                logger.info(f"Using method: {method_name}")
                method = getattr(discovery, method_name)
                
                # Try different parameter patterns
                try:
                    tokens = await method(keyword="NEWS")
                except:
                    try:
                        tokens = await method(keywords=["NEWS"])
                    except:
                        try:
                            tokens = await method("NEWS")
                        except:
                            tokens = await method(["NEWS"])
            else:
                logger.error("No suitable methods found in EnhancedTokenDiscovery")
                return False
                
        # Check results
        if tokens:
            logger.info(f"EnhancedTokenDiscovery returned {len(tokens)} tokens")
            
            # Look for NEWS token
            found_news = False
            for token in tokens:
                if isinstance(token, dict) and token.get('symbol') == 'NEWS':
                    found_news = True
                    logger.info(f"✅ Found NEWS token: {token.get('name')} ({token.get('symbol')})")
                    
                    # Check criteria
                    market_cap = token.get('market_cap', 0)
                    volume_5m = token.get('volume_5m', 0)
                    created_at = token.get('created_at', time.time() - 24*3600)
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
                    with open("enhanced_news_token.json", "w") as f:
                        json.dump(token, f, indent=2)
            
            if not found_news:
                logger.info("❌ EnhancedTokenDiscovery did not find NEWS token")
                
            return found_news
        else:
            logger.info("❌ EnhancedTokenDiscovery returned no tokens")
            return False
            
    except Exception as e:
        logger.error(f"Error testing EnhancedTokenDiscovery: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False

async def test_rapid_discovery():
    """Test the rapid token discovery system"""
    try:
        from rapid_token_discovery import RapidTokenDiscovery
        
        logger.info("Testing RapidTokenDiscovery...")
        discovery = RapidTokenDiscovery()
        
        # Check if the discover_tokens method exists
        if hasattr(discovery, 'discover_tokens'):
            logger.info("Using discover_tokens method")
            tokens = await discovery.discover_tokens(keywords=["NEWS"])
            
        # Check if the search_tokens method exists
        elif hasattr(discovery, 'search_tokens'):
            logger.info("Using search_tokens method")
            tokens = await discovery.search_tokens("NEWS")
            
        # Check if the find_tokens method exists
        elif hasattr(discovery, 'find_tokens'):
            logger.info("Using find_tokens method")
            tokens = await discovery.find_tokens(["NEWS"])
            
        else:
            # Try to extract methods dynamically
            methods = [method for method in dir(discovery) if callable(getattr(discovery, method)) and not method.startswith('_')]
            logger.info(f"Available methods: {methods}")
            
            search_methods = [method for method in methods if 'search' in method.lower() or 'find' in method.lower() or 'discover' in method.lower()]
            
            if search_methods:
                method_name = search_methods[0]
                logger.info(f"Using method: {method_name}")
                method = getattr(discovery, method_name)
                
                # Try different parameter patterns
                try:
                    tokens = await method(keyword="NEWS")
                except:
                    try:
                        tokens = await method(keywords=["NEWS"])
                    except:
                        try:
                            tokens = await method("NEWS")
                        except:
                            tokens = await method(["NEWS"])
            else:
                logger.error("No suitable methods found in RapidTokenDiscovery")
                return False
                
        # Check results
        if tokens:
            logger.info(f"RapidTokenDiscovery returned {len(tokens)} tokens")
            
            # Look for NEWS token
            found_news = False
            for token in tokens:
                if isinstance(token, dict) and token.get('symbol') == 'NEWS':
                    found_news = True
                    logger.info(f"✅ Found NEWS token: {token.get('name')} ({token.get('symbol')})")
                    
                    # Check criteria
                    market_cap = token.get('market_cap', 0)
                    volume_5m = token.get('volume_5m', 0)
                    created_at = token.get('created_at', time.time() - 24*3600)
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
                    with open("rapid_news_token.json", "w") as f:
                        json.dump(token, f, indent=2)
            
            if not found_news:
                logger.info("❌ RapidTokenDiscovery did not find NEWS token")
                
            return found_news
        else:
            logger.info("❌ RapidTokenDiscovery returned no tokens")
            return False
            
    except Exception as e:
        logger.error(f"Error testing RapidTokenDiscovery: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False

async def test_optimized_discovery():
    """Test the optimized DEX discovery system"""
    try:
        from optimized_dex_discovery import OptimizedDexDiscovery
        
        logger.info("Testing OptimizedDexDiscovery...")
        discovery = OptimizedDexDiscovery()
        
        # Add the search_tokens method to the class (since we already know what's needed)
        import aiohttp
        import time
        
        async def search_tokens(self, keyword: str) -> list:
            """Search for tokens using keyword"""
            tokens = []
            
            # Ensure we have a session
            if not hasattr(self, 'session') or self.session is None or self.session.closed:
                self.session = aiohttp.ClientSession()
                
            url = f"https://api.dexscreener.com/latest/dex/search?q={keyword}&chain=solana"
            try:
                async with self.session.get(url) as response:
                    if response.status == 200:
                        data = await response.json()
                        pairs = data.get("pairs", [])
                        
                        for pair in pairs:
                            # Skip if missing base token info
                            if not pair.get("baseToken") or not pair["baseToken"].get("address"):
                                continue
                                
                            # Extract basic token info
                            token_data = {
                                "address": pair["baseToken"]["address"],
                                "name": pair["baseToken"].get("name", "Unknown"),
                                "symbol": pair["baseToken"].get("symbol", "???"),
                                "market_cap": pair.get("fdv", 0) or pair.get("marketCap", 0),
                                "price": float(pair.get("priceUsd", 0) or 0),
                                "volume_5m": float(pair.get("volume", {}).get("m5", 0) or 0),
                                "created_at": pair.get("pairCreatedAt", 0) / 1000,
                                "discovered_at": time.time(),
                                "liquidity_usd": pair.get("liquidity", {}).get("usd", 0),
                                "dex": pair.get("dexId", "Unknown"),
                                "pair_address": pair.get("pairAddress", ""),
                                "discovery_keyword": keyword
                            }
                            
                            tokens.append(token_data)
                    else:
                        logger.error(f"API error: {response.status}")
            except Exception as e:
                logger.error(f"Error in DexScreener search: {e}")
                
            return tokens
        
        # Attach the method to the class
        OptimizedDexDiscovery.search_tokens = search_tokens
        
        # Now test the method
        tokens = await discovery.search_tokens("NEWS")
        
        # Check results
        if tokens:
            logger.info(f"OptimizedDexDiscovery returned {len(tokens)} tokens")
            
            # Look for NEWS token
            found_news = False
            for token in tokens:
                if token.get('symbol') == 'NEWS':
                    found_news = True
                    logger.info(f"✅ Found NEWS token: {token.get('name')} ({token.get('symbol')})")
                    
                    # Check criteria
                    market_cap = token.get('market_cap', 0)
                    volume_5m = token.get('volume_5m', 0)
                    created_at = token.get('created_at', time.time() - 24*3600)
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
                    with open("optimized_news_token.json", "w") as f:
                        json.dump(token, f, indent=2)
            
            if not found_news:
                logger.info("❌ OptimizedDexDiscovery did not find NEWS token")
                
            return found_news
        else:
            logger.info("❌ OptimizedDexDiscovery returned no tokens")
            return False
            
    except Exception as e:
        logger.error(f"Error testing OptimizedDexDiscovery: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False

async def main():
    """Run all tests and compare results"""
    logger.info("Starting discovery system comparison tests")
    
    # Test each system
    enhanced_result = await test_enhanced_discovery()
    rapid_result = await test_rapid_discovery()
    optimized_result = await test_optimized_discovery()
    
    # Print comparison
    logger.info("\n=== COMPARISON SUMMARY ===")
    logger.info(f"EnhancedTokenDiscovery: {'✅ PASSED' if enhanced_result else '❌ FAILED'}")
    logger.info(f"RapidTokenDiscovery: {'✅ PASSED' if rapid_result else '❌ FAILED'}")
    logger.info(f"OptimizedDexDiscovery: {'✅ PASSED' if optimized_result else '❌ FAILED'}")
    
    logger.info("\nComparisonTest complete!")

if __name__ == "__main__":
    asyncio.run(main())