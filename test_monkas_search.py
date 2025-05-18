#!/usr/bin/env python3
"""
Direct search test for monkas token to troubleshoot discovery issues.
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
logger = logging.getLogger("monkas_token_finder")

# Constants
DEXSCREENER_API_URL = "https://api.dexscreener.com/latest/dex"

async def search_by_term(term="monkas"):
    """Search for tokens by term"""
    print(f"\n========== SEARCHING FOR {term.upper()} TOKEN ==========")
    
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
                        print(f"No pairs found for {term}")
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
                    
                    print(f"Found {len(matching_pairs)} pairs matching {term}")
                    
                    if matching_pairs:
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
                        print(f"  Liquidity: ${best_pair.get('liquidity', {}).get('usd', 0)}")
                        print(f"  Market Cap: ${market_cap}")
                        print(f"  Volume 5m: ${volume_5m}")
                        print(f"  Created At: {datetime.fromtimestamp(best_pair.get('pairCreatedAt', 0)/1000).strftime('%Y-%m-%d %H:%M:%S')}")
                        
                        # Check if it meets our criteria
                        print("\nToken Discovery Criteria Check:")
                        market_cap_float = float(market_cap) if market_cap else 0
                        print(f"  Market Cap: ${market_cap_float:.2f}")
                        print(f"  Volume 5m: ${volume_5m:.2f}")
                        
                        if 40000 <= market_cap_float <= 15000000 and volume_5m >= 5000:
                            print("\n✅ TOKEN MEETS ALL DISCOVERY CRITERIA!")
                        else:
                            print("\n❌ Token does not meet discovery criteria:")
                            if not (40000 <= market_cap_float <= 15000000):
                                print(f"  - Market cap ${market_cap_float:.2f} outside range $40K-$15M")
                            if not (volume_5m >= 5000):
                                print(f"  - 5-minute volume ${volume_5m:.2f} below $5K threshold")
                        
                        # Now try with lowered criteria (remove 5m volume check)
                        if 40000 <= market_cap_float <= 15000000:
                            print("\n✅ TOKEN MEETS MARKET CAP CRITERIA ONLY!")
                        else:
                            print("\n❌ Token does not meet market cap criteria")
                            
                        return best_pair
                    else:
                        print(f"No matching pairs found for {term}")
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
    print("DIRECT MONKAS TOKEN SEARCH - TESTING DISCOVERY")
    print("========================================================")
    
    # Search for monkas token
    monkas_pair = await search_by_term("monkas")
    
    # If not found, try some other common memecoins to verify the search is working
    if not monkas_pair:
        print("\nTrying some other common memecoins to verify search is working...")
        await search_by_term("pepe")
        await search_by_term("doge")
    
    print("\nSearch complete!")

if __name__ == "__main__":
    asyncio.run(main())