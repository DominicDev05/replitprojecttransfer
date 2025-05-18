#!/usr/bin/env python3
"""
Direct test script for specific tokens - OMNI, JailbreakMe, Dollar, Monkas
"""

import asyncio
import json
import sys
import time
from datetime import datetime
import logging
import aiohttp
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("token_finder_test")

# Constants
DEXSCREENER_API_URL = "https://api.dexscreener.com/latest/dex"

# Token addresses to test
TOKEN_ADDRESSES = {
    "OMNI": "7kbkigctqetxyskywnxqg7ipy72i1xm1qusze4fwn5bj",
    "JailbreakMe": "9g9h7v13dbxnwgz7kkpebagqzdsqymcunzvehcdtn3wd",
    "Dollar": "7go9sev8tfbvybrefpnjg4dfdqtkyha6mju4jec57wck", 
    "Monkas": "3fXqh7VDYgK5MCfjRRQkTz2rinm8JgeLtYe2EGjcC7M3"
}

# Criteria for tokens
MIN_MARKET_CAP = 40000
MAX_MARKET_CAP = 15000000
MIN_VOLUME_5M = 5000

async def check_token_by_address(token_name: str, token_address: str):
    """Check a specific token by its address"""
    print(f"\n========== CHECKING {token_name.upper()} TOKEN ==========")
    print(f"Token address: {token_address}")
    
    url = f"{DEXSCREENER_API_URL}/tokens/solana/{token_address}"
    print(f"Request URL: {url}")
    
    try:
        async with aiohttp.ClientSession() as session:
            timeout = aiohttp.ClientTimeout(total=10)
            async with session.get(url, timeout=timeout) as response:
                if response.status == 200:
                    result = await response.json()
                    
                    # Check if we have pairs in the result
                    if "pairs" not in result or not result["pairs"]:
                        print(f"No pairs found for {token_name}")
                        return
                    
                    pairs = result["pairs"]
                    print(f"Found {len(pairs)} pairs for token address")
                    
                    # Find the pair with the highest liquidity
                    best_pair = max(pairs, key=lambda x: float(x.get("liquidity", {}).get("usd", 0) or 0))
                    
                    # Extract token details
                    base_token = best_pair.get("baseToken", {})
                    token_address = base_token.get("address")
                    token_symbol = base_token.get("symbol")
                    token_name = base_token.get("name")
                    
                    # Get price, volume, and market cap data
                    price_usd = best_pair.get("priceUsd")
                    market_cap = best_pair.get("fdv") or best_pair.get("marketCap", 0)
                    liquidity = best_pair.get("liquidity", {}).get("usd", 0)
                    
                    # Try to get 5-minute volume
                    volume_data = best_pair.get("volume", {})
                    volume_5m = 0
                    
                    if isinstance(volume_data, dict):
                        if "m5" in volume_data:
                            volume_5m = float(volume_data.get("m5", 0))
                        elif "h5" in volume_data:
                            volume_5m = float(volume_data.get("h5", 0))
                    
                    # Print token details
                    print("\nToken Details:")
                    print(f"  Symbol: {token_symbol}")
                    print(f"  Name: {token_name}")
                    print(f"  Address: {token_address}")
                    print(f"  DEX: {best_pair.get('dexId')}")
                    print(f"  Price: ${price_usd}")
                    print(f"  Liquidity: ${liquidity}")
                    print(f"  Market Cap: ${market_cap}")
                    print(f"  Volume 5m: ${volume_5m}")
                    print(f"  Created At: {datetime.fromtimestamp(best_pair.get('pairCreatedAt', 0)/1000).strftime('%Y-%m-%d %H:%M:%S')}")
                    
                    # Check if it meets our criteria
                    print("\nToken Discovery Criteria Check:")
                    market_cap_float = float(market_cap) if market_cap else 0
                    print(f"  Market Cap: ${market_cap_float:.2f} (need ${MIN_MARKET_CAP}-${MAX_MARKET_CAP})")
                    print(f"  Volume 5m: ${volume_5m:.2f} (need >=${MIN_VOLUME_5M})")
                    
                    # Verify if token meets criteria
                    meets_market_cap = MIN_MARKET_CAP <= market_cap_float <= MAX_MARKET_CAP
                    meets_volume = volume_5m >= MIN_VOLUME_5M
                    
                    if meets_market_cap and meets_volume:
                        print("\n✅ TOKEN MEETS ALL DISCOVERY CRITERIA!")
                    else:
                        print("\n❌ Token does not meet all discovery criteria:")
                        if not meets_market_cap:
                            if market_cap_float < MIN_MARKET_CAP:
                                print(f"  - Market cap ${market_cap_float:.2f} below minimum threshold ${MIN_MARKET_CAP}")
                            elif market_cap_float > MAX_MARKET_CAP:
                                print(f"  - Market cap ${market_cap_float:.2f} above maximum threshold ${MAX_MARKET_CAP}")
                        if not meets_volume:
                            print(f"  - 5-minute volume ${volume_5m:.2f} below minimum threshold ${MIN_VOLUME_5M}")
                    
                    return best_pair
                else:
                    print(f"Error {response.status}: {await response.text()}")
                    
                    # If 404, try searching by keyword instead
                    if response.status == 404:
                        print(f"Token not found by address. Trying keyword search instead...")
                        await search_by_term(token_name)
                    
                    return None
    except Exception as e:
        print(f"Request error: {e}")
        return None

async def search_by_term(term: str):
    """Search for tokens by term"""
    print(f"\nSearching for token by term: {term}")
    
    url = f"{DEXSCREENER_API_URL}/search?q={term}%20solana"
    print(f"Search URL: {url}")
    
    try:
        async with aiohttp.ClientSession() as session:
            timeout = aiohttp.ClientTimeout(total=10)
            async with session.get(url, timeout=timeout) as response:
                if response.status == 200:
                    result = await response.json()
                    
                    # Check if we have pairs in the result
                    if "pairs" not in result or not result["pairs"]:
                        print(f"No pairs found for term '{term}'")
                        return None
                    
                    pairs = result["pairs"]
                    print(f"Found {len(pairs)} pairs for term '{term}'")
                    
                    # Filter for Solana chain
                    solana_pairs = [p for p in pairs if p.get("chainId") == "solana"]
                    print(f"Found {len(solana_pairs)} Solana pairs")
                    
                    # Look for exact match in token name or symbol
                    matching_pairs = []
                    for pair in solana_pairs:
                        base_token = pair.get("baseToken", {})
                        token_name = base_token.get("name", "").lower()
                        token_symbol = base_token.get("symbol", "").lower()
                        
                        if term.lower() in token_name or term.lower() in token_symbol:
                            matching_pairs.append(pair)
                    
                    if matching_pairs:
                        print(f"Found {len(matching_pairs)} pairs matching '{term}'")
                        
                        # Find the pair with the highest liquidity
                        best_pair = max(matching_pairs, key=lambda x: float(x.get("liquidity", {}).get("usd", 0) or 0))
                        
                        # Extract token details
                        base_token = best_pair.get("baseToken", {})
                        token_address = base_token.get("address")
                        token_symbol = base_token.get("symbol")
                        token_name = base_token.get("name")
                        
                        # Get price, volume, and market cap data
                        price_usd = best_pair.get("priceUsd")
                        market_cap = best_pair.get("fdv") or best_pair.get("marketCap", 0)
                        liquidity = best_pair.get("liquidity", {}).get("usd", 0)
                        
                        # Try to get 5-minute volume
                        volume_data = best_pair.get("volume", {})
                        volume_5m = 0
                        
                        if isinstance(volume_data, dict):
                            if "m5" in volume_data:
                                volume_5m = float(volume_data.get("m5", 0))
                            elif "h5" in volume_data:
                                volume_5m = float(volume_data.get("h5", 0))
                        
                        # Print token details
                        print("\nToken Details:")
                        print(f"  Symbol: {token_symbol}")
                        print(f"  Name: {token_name}")
                        print(f"  Address: {token_address}")
                        print(f"  DEX: {best_pair.get('dexId')}")
                        print(f"  Price: ${price_usd}")
                        print(f"  Liquidity: ${liquidity}")
                        print(f"  Market Cap: ${market_cap}")
                        print(f"  Volume 5m: ${volume_5m}")
                        print(f"  Created At: {datetime.fromtimestamp(best_pair.get('pairCreatedAt', 0)/1000).strftime('%Y-%m-%d %H:%M:%S')}")
                        
                        # Check if it meets our criteria
                        print("\nToken Discovery Criteria Check:")
                        market_cap_float = float(market_cap) if market_cap else 0
                        print(f"  Market Cap: ${market_cap_float:.2f} (need ${MIN_MARKET_CAP}-${MAX_MARKET_CAP})")
                        print(f"  Volume 5m: ${volume_5m:.2f} (need >=${MIN_VOLUME_5M})")
                        
                        # Verify if token meets criteria
                        meets_market_cap = MIN_MARKET_CAP <= market_cap_float <= MAX_MARKET_CAP
                        meets_volume = volume_5m >= MIN_VOLUME_5M
                        
                        if meets_market_cap and meets_volume:
                            print("\n✅ TOKEN MEETS ALL DISCOVERY CRITERIA!")
                        else:
                            print("\n❌ Token does not meet all discovery criteria:")
                            if not meets_market_cap:
                                if market_cap_float < MIN_MARKET_CAP:
                                    print(f"  - Market cap ${market_cap_float:.2f} below minimum threshold ${MIN_MARKET_CAP}")
                                elif market_cap_float > MAX_MARKET_CAP:
                                    print(f"  - Market cap ${market_cap_float:.2f} above maximum threshold ${MAX_MARKET_CAP}")
                            if not meets_volume:
                                print(f"  - 5-minute volume ${volume_5m:.2f} below minimum threshold ${MIN_VOLUME_5M}")
                        
                        return best_pair
                    else:
                        print(f"No matching pairs found for term '{term}'")
                        return None
                else:
                    print(f"Error {response.status}: {await response.text()}")
                    return None
    except Exception as e:
        print(f"Request error: {e}")
        return None

async def main():
    """Main entry point for the test script"""
    print("========================================================")
    print("DIRECT TOKEN TEST - CHECKING DISCOVERY CRITERIA")
    print("========================================================")
    
    # Check each token by address
    for token_name, token_address in TOKEN_ADDRESSES.items():
        await check_token_by_address(token_name, token_address)
    
    print("\nAll token checks complete!")

if __name__ == "__main__":
    asyncio.run(main())