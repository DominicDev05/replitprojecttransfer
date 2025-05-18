#!/usr/bin/env python3
"""
Debug script for JailbreakMe token to understand volume data format.
"""

import asyncio
import json
import sys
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
logger = logging.getLogger("debug_jailbreak")

# Constants
DEXSCREENER_API_URL = "https://api.dexscreener.com/latest/dex"
JAILBREAK_TOKEN_ADDRESS = "9g9h7v13dbxnwgz7kkpebagqzdsqymcunzvehcdtn3wd"

async def debug_volume_data():
    """Debug volume data for JailbreakMe token"""
    print(f"\n========== DEBUGGING JAILBREAKME TOKEN VOLUME DATA ==========")
    
    # Try direct token search
    url = f"{DEXSCREENER_API_URL}/search?q=JailbreakMe%20solana"
    print(f"Search URL: {url}")
    
    try:
        async with aiohttp.ClientSession() as session:
            timeout = aiohttp.ClientTimeout(total=10)
            async with session.get(url, timeout=timeout) as response:
                if response.status == 200:
                    result = await response.json()
                    
                    if "pairs" not in result or not result["pairs"]:
                        print("No pairs found")
                        return
                    
                    pairs = result["pairs"]
                    print(f"Found {len(pairs)} pairs")
                    
                    # Filter for Solana chain
                    solana_pairs = [p for p in pairs if p.get("chainId") == "solana"]
                    print(f"Found {len(solana_pairs)} Solana pairs")
                    
                    # Look for JailbreakMe tokens
                    matching_pairs = []
                    for pair in solana_pairs:
                        base_token = pair.get("baseToken", {})
                        token_name = base_token.get("name", "").lower()
                        token_symbol = base_token.get("symbol", "").lower()
                        
                        if "jailbreak" in token_name or "jailbreak" in token_symbol or "jail" == token_symbol.lower():
                            matching_pairs.append(pair)
                    
                    print(f"Found {len(matching_pairs)} pairs matching JailbreakMe")
                    
                    if matching_pairs:
                        # Find the pair with the highest liquidity
                        best_pair = max(matching_pairs, key=lambda x: float(x.get("liquidity", {}).get("usd", 0) or 0))
                        
                        # Print entire token data for debugging
                        print("\nComplete token data:")
                        print(json.dumps(best_pair, indent=2))
                        
                        # Extract and print volume data specifically
                        print("\nVolume Data Structure:")
                        volume_data = best_pair.get("volume", {})
                        print(json.dumps(volume_data, indent=2))
                        
                        # Try various volume extraction methods
                        print("\nVarious Volume Extraction Attempts:")
                        
                        # Method 1: Direct m5
                        if isinstance(volume_data, dict) and "m5" in volume_data:
                            print(f"Direct m5: {volume_data.get('m5')}")
                        
                        # Method 2: h1 divided by 12
                        if isinstance(volume_data, dict) and "h1" in volume_data:
                            h1_volume = float(volume_data.get("h1", 0))
                            estimated_m5 = h1_volume / 12
                            print(f"h1/12 estimate: {estimated_m5}")
                        
                        # Method 3: h24 divided by 288
                        if isinstance(volume_data, dict) and "h24" in volume_data:
                            h24_volume = float(volume_data.get("h24", 0))
                            estimated_m5 = h24_volume / 288
                            print(f"h24/288 estimate: {estimated_m5}")
                        
                        # Method 4: Look at usd field if present
                        if isinstance(volume_data, dict) and "usd" in volume_data:
                            usd_volume = float(volume_data.get("usd", 0))
                            estimated_m5 = usd_volume / 288  # Assuming usd is 24h
                            print(f"usd/288 estimate: {estimated_m5}")
                        
                        # Method 5: Percentage data
                        print("\nPercentage Data:")
                        priceChange = best_pair.get("priceChange", {})
                        if isinstance(priceChange, dict) and "m5" in priceChange:
                            print(f"m5 price change: {priceChange.get('m5')}%")
                            
                        # Look at txns data
                        txns = best_pair.get("txns", {})
                        if isinstance(txns, dict) and "m5" in txns:
                            print(f"m5 transactions: {txns.get('m5')}")
                        
                        # Overall Volume
                        overall_volume = float(best_pair.get("volume", {}).get("h24", 0))
                        print(f"\nOverall 24h Volume: ${overall_volume}")
                        
                        # Calculate 5m volume from that (assuming even distribution)
                        estimated_m5_volume = overall_volume / 288
                        print(f"Estimated 5m volume (h24/288): ${estimated_m5_volume}")
                        
                        # Does the token meet our criteria?
                        market_cap = float(best_pair.get("fdv") or best_pair.get("marketCap", 0))
                        print(f"\nMarket Cap: ${market_cap}")
                        
                        min_volume_threshold = 1000
                        meets_volume = estimated_m5_volume >= min_volume_threshold
                        meets_market_cap = 40000 <= market_cap <= 15000000
                        
                        print(f"Meets volume criteria (>=${min_volume_threshold}): {meets_volume}")
                        print(f"Meets market cap criteria ($40K-$15M): {meets_market_cap}")
                        
                        if meets_volume and meets_market_cap:
                            print("\n✅ TOKEN SHOULD MEET ALL DISCOVERY CRITERIA!")
                        else:
                            print("\n❌ Token does not meet all discovery criteria")
                
                else:
                    print(f"Error {response.status}: {await response.text()}")
    except Exception as e:
        print(f"Request error: {e}")

asyncio.run(debug_volume_data())