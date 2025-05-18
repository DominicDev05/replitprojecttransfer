#!/usr/bin/env python3
"""
Direct search for the TIME token to troubleshoot the discovery issue.
"""

import asyncio
import json
import sys
import time
from datetime import datetime, timedelta
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("time_token_finder")

async def make_request(url):
    """Make a simple API request to DexScreener"""
    import aiohttp
    
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(url, timeout=10) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    print(f"Error {response.status}: {await response.text()}")
                    return None
        except Exception as e:
            print(f"Request error: {e}")
            return None

async def search_dexscreener(query):
    """Search DexScreener for tokens"""
    url = f"https://api.dexscreener.com/latest/dex/search?q={query}%20solana"
    result = await make_request(url)
    
    if not result or "pairs" not in result:
        print(f"No results found for '{query}'")
        return []
    
    return result.get("pairs", [])

def process_pair(pair):
    """Process a trading pair and extract information"""
    try:
        # Get base token information (the actual token we're interested in)
        base_token = pair.get("baseToken", {})
        symbol = base_token.get("symbol", "")
        name = base_token.get("name", "")
        address = base_token.get("address", "")
        
        # Get market data
        dex = pair.get("dexId", "unknown")
        price_usd = float(pair.get("priceUsd", 0))
        market_cap = float(pair.get("marketCap", 0))
        liquidity = float(pair.get("liquidity", {}).get("usd", 0))
        
        # Get volume data
        volume_data = pair.get("volume", {})
        volume_5m = float(volume_data.get("m5", 0))
        volume_1h = float(volume_data.get("h1", 0))
        volume_24h = float(volume_data.get("h24", 0))
        
        # Check creation date if available
        created_timestamp = pair.get("pairCreatedAt", 0)
        created_date = "Unknown"
        age_hours = 0
        
        if created_timestamp:
            created_date = datetime.fromtimestamp(created_timestamp / 1000).strftime('%Y-%m-%d %H:%M:%S')
            age_hours = (time.time() - (created_timestamp / 1000)) / 3600
        
        # Check if it meets our criteria
        meets_criteria = False
        if 40000 <= market_cap <= 15000000 and volume_5m >= 5000:
            meets_criteria = True
        
        return {
            "symbol": symbol,
            "name": name,
            "address": address,
            "dex": dex,
            "price_usd": price_usd,
            "market_cap": market_cap,
            "liquidity": liquidity,
            "volume_5m": volume_5m,
            "volume_1h": volume_1h,
            "volume_24h": volume_24h,
            "created_date": created_date,
            "age_hours": age_hours,
            "meets_criteria": meets_criteria
        }
        
    except Exception as e:
        print(f"Error processing pair: {e}")
        return None

async def find_time_token():
    """Try to find the TIME token"""
    print("Searching for TIME token directly...")
    
    # Search for TIME token
    pairs = await search_dexscreener("TIME")
    
    if not pairs:
        print("No tokens found")
        return
    
    # First print raw data for the first few tokens for debugging
    print(f"\nFound {len(pairs)} total pairs. Showing first few raw data entries:")
    for i, pair in enumerate(pairs[:2]):
        print(f"\n--- Raw Pair {i+1} ---")
        print(json.dumps(pair, indent=2))
    
    # Process tokens
    time_tokens = []
    for pair in pairs:
        base_token = pair.get("baseToken", {})
        symbol = base_token.get("symbol", "").upper()
        name = base_token.get("name", "").upper()
        
        # Specifically look for "TIME" in the symbol
        if "TIME" in symbol:
            # Process the pair
            token_info = process_pair(pair)
            if token_info:
                time_tokens.append(token_info)
    
    if not time_tokens:
        print("No TIME tokens found after filtering")
        return
    
    # Display TIME tokens
    print(f"\nFound {len(time_tokens)} specific TIME tokens:")
    
    for i, token in enumerate(time_tokens, 1):
        print(f"\n--- TIME Token {i} ---")
        print(f"Symbol: {token['symbol']}")
        print(f"Name: {token['name']}")
        print(f"Address: {token['address']}")
        print(f"DEX: {token['dex']}")
        print(f"Created: {token['created_date']} (age: {token['age_hours']:.1f} hours)")
        print(f"Price: ${token['price_usd']:.6f}")
        print(f"Market Cap: ${token['market_cap']:.2f}")
        print(f"Volume (5m): ${token['volume_5m']:.2f}")
        print(f"Volume (1h): ${token['volume_1h']:.2f}")
        print(f"Volume (24h): ${token['volume_24h']:.2f}")
        print(f"Liquidity: ${token['liquidity']:.2f}")
        
        if token['meets_criteria']:
            print(f"✅ MEETS CRITERIA (market_cap: 40K-15M, volume_5m >= 5K)")
        else:
            print(f"❌ Does NOT meet criteria")

    # Check for the specific pair we're looking for
    print("\nLooking for TIME token on pumpswap...")
    time_pumpswap = None
    
    for token in time_tokens:
        if token["dex"].lower() in ["pumpswap", "pumpfun"]:
            time_pumpswap = token
            break
    
    if time_pumpswap:
        print(f"\nFound TIME token on {time_pumpswap['dex']}!")
        print(f"Address: {time_pumpswap['address']}")
        print(f"Market Cap: ${time_pumpswap['market_cap']:.2f}")
        print(f"Volume (5m): ${time_pumpswap['volume_5m']:.2f}")
        
        if time_pumpswap['meets_criteria']:
            print("✅ This token MEETS our discovery criteria")
            
            # Debug hint for why it might be missed in the main system
            if time_pumpswap["dex"].lower() != "pumpfun":
                print(f"⚠️ Note: This token is on '{time_pumpswap['dex']}', but the bot might be looking for 'pumpfun'")
        else:
            print("❌ This token does NOT meet our discovery criteria")
            print(f"  Market cap: ${time_pumpswap['market_cap']:.2f} (needs to be between $40,000-$15,000,000)")
            print(f"  Volume 5m: ${time_pumpswap['volume_5m']:.2f} (needs to be >= $5,000)")
    else:
        print("❓ Could not find TIME token on pumpswap")

    # Also look for direct pair by address
    print("\nLooking for direct pair using address...")
    pair_address = "C7ebXr6HcNYYaK3efoaTt3ZnXXgm5V3CcBpp4HTR6DTu"
    direct_url = f"https://api.dexscreener.com/latest/dex/pairs/solana/{pair_address}"
    direct_result = await make_request(direct_url)
    
    if direct_result and "pairs" in direct_result and len(direct_result["pairs"]) > 0:
        direct_pair = direct_result["pairs"][0]
        direct_info = process_pair(direct_pair)
        
        if direct_info:
            print(f"\nDirect lookup of pair {pair_address}:")
            print(f"Symbol: {direct_info['symbol']}")
            print(f"DEX: {direct_info['dex']}")
            print(f"Market Cap: ${direct_info['market_cap']:.2f}")
            print(f"Volume (5m): ${direct_info['volume_5m']:.2f}")
            
            if direct_info['meets_criteria']:
                print("✅ This token MEETS our discovery criteria when looked up directly")
            else:
                print("❌ This token does NOT meet our discovery criteria when looked up directly")
                print(f"  Market cap: ${direct_info['market_cap']:.2f} (needs to be between $40,000-$15,000,000)")
                print(f"  Volume 5m: ${direct_info['volume_5m']:.2f} (needs to be >= $5,000)")
    else:
        print(f"Could not find direct pair with address {pair_address}")

if __name__ == "__main__":
    asyncio.run(find_time_token())