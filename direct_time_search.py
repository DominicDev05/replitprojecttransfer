#!/usr/bin/env python3
"""
Direct search for the TIME token on pumpswap, focusing on proper volume data extraction.
This script specifically targets the TIME token and tests our improved volume data handling.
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
logger = logging.getLogger("time_token_finder")

# Constants
DEXSCREENER_API_URL = "https://api.dexscreener.com/latest/dex"

async def main():
    print("========================================================")
    print("DIRECT TIME TOKEN FINDER - TESTING FORMAT COMPATIBILITY")
    print("========================================================")
    
    # Search for TIME token in two ways
    await search_by_term()
    await search_by_pair_address()
    
    print("\nSearch complete!")

async def search_by_term():
    """Search for TIME token using search term"""
    print("\n1. Searching for TIME by term 'time solana'...")
    url = f"{DEXSCREENER_API_URL}/search?q=time%20solana"
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            if response.status != 200:
                print(f"❌ Error: API returned status {response.status}")
                return
                
            data = await response.json()
            if "pairs" not in data or not data["pairs"]:
                print("❌ No pairs found in response")
                return
                
            pairs = data["pairs"]
            print(f"Found {len(pairs)} pairs in search results.")
            
            # Filter for TIME tokens
            time_pairs = []
            for pair in pairs:
                base_token = pair.get("baseToken", {})
                symbol = base_token.get("symbol", "").upper()
                if "TIME" in symbol:
                    time_pairs.append(pair)
            
            print(f"Found {len(time_pairs)} TIME tokens")
            
            # Check if any are on pumpswap
            for pair in time_pairs:
                base_token = pair.get("baseToken", {})
                dex_id = pair.get("dexId", "").lower()
                
                if dex_id == "pumpswap":
                    print("\n✅ Found TIME token on pumpswap!")
                    await analyze_pair(pair)

async def search_by_pair_address():
    """Direct search for the known TIME token pair"""
    print("\n2. Searching directly by known pair address...")
    pair_address = "C7ebXr6HcNYYaK3efoaTt3ZnXXgm5V3CcBpp4HTR6DTu"
    url = f"{DEXSCREENER_API_URL}/pairs/solana/{pair_address}"
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            if response.status != 200:
                print(f"❌ Error: API returned status {response.status}")
                return
                
            data = await response.json()
            if "pairs" not in data or not data["pairs"]:
                print("❌ No pairs found in response")
                return
                
            print("✅ Found direct pair!")
            await analyze_pair(data["pairs"][0])

async def analyze_pair(pair: Dict[str, Any]):
    """Analyze a pair's data format and compatibility with our filters"""
    base_token = pair.get("baseToken", {})
    symbol = base_token.get("symbol", "")
    name = base_token.get("name", "")
    address = base_token.get("address", "")
    dex = pair.get("dexId", "")
    
    print(f"Symbol: {symbol}")
    print(f"Name: {name}")
    print(f"Address: {address}")
    print(f"DEX: {dex}")
    
    # Check for market cap data
    print("\nMarket Cap Data:")
    if "marketCap" in pair:
        print(f"  Found 'marketCap' field: ${pair['marketCap']:.2f}")
    elif "fdv" in pair:
        print(f"  Found 'fdv' field: ${pair['fdv']:.2f}")
    else:
        print("  ❌ No direct market cap data found")
    
    # Check for volume data and its format
    print("\nVolume Data Format Analysis:")
    volume_data = pair.get("volume", {})
    print(f"  Volume data type: {type(volume_data).__name__}")
    print(f"  Volume data keys: {list(volume_data.keys()) if isinstance(volume_data, dict) else 'N/A'}")
    
    # Check for 5-minute volume specifically
    print("\nDetection of 5-minute volume:")
    volume_5m = None
    if isinstance(volume_data, dict) and "m5" in volume_data:
        volume_5m = float(volume_data.get("m5", 0))
        print(f"  ✓ Found 'm5' field: ${volume_5m:.2f}")
    elif isinstance(volume_data, dict) and "h5" in volume_data:
        volume_5m = float(volume_data.get("h5", 0))
        print(f"  ✓ Found 'h5' field: ${volume_5m:.2f}")
    else:
        print("  ❌ No 5-minute volume field found")
    
    # Check if it meets our discovery criteria
    print("\nToken Discovery Criteria Check:")
    market_cap = float(pair.get("marketCap", 0) or pair.get("fdv", 0) or 0)
    print(f"  Market Cap: ${market_cap:.2f}")
    print(f"  Volume 5m: ${volume_5m:.2f}")
    print(f"  Creation Time: {datetime.fromtimestamp(pair.get('pairCreatedAt', 0)/1000).strftime('%Y-%m-%d %H:%M:%S')}")
    
    if 40000 <= market_cap <= 15000000 and volume_5m >= 5000:
        print("\n✅ TOKEN MEETS ALL DISCOVERY CRITERIA!")
    else:
        print("\n❌ Token does not meet discovery criteria:")
        if not (40000 <= market_cap <= 15000000):
            print(f"  - Market cap ${market_cap:.2f} outside range $40K-$15M")
        if not (volume_5m >= 5000):
            print(f"  - 5-minute volume ${volume_5m:.2f} below $5K threshold")

if __name__ == "__main__":
    asyncio.run(main())