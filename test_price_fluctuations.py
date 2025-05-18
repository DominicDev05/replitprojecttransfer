#!/usr/bin/env python3
"""
Test script to verify token price and volume data across multiple requests
to see how much they fluctuate in real-time.
"""

import asyncio
import json
import sys
from datetime import datetime
import logging
import aiohttp
from typing import Dict, List, Any, Optional
import time

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("price_test")

# Constants
DEXSCREENER_API_URL = "https://api.dexscreener.com/latest/dex"
TEST_TOKENS = [
    {"name": "MONKAS", "search_term": "Monkas solana"},
    {"name": "OMNI", "search_term": "OMNI solana"},
    {"name": "JailbreakMe", "search_term": "JailbreakMe solana"}
]

async def check_token_volatility(token_name: str, search_term: str):
    """Test token volume and price fluctuations over multiple requests"""
    print(f"\n========== CHECKING {token_name} TOKEN VOLATILITY ==========")
    
    samples = []
    for i in range(3):  # Get 3 samples with 5 second delays
        print(f"\nSample {i+1}:")
        url = f"{DEXSCREENER_API_URL}/search?q={search_term}"
        print(f"Search URL: {url}")
        
        try:
            async with aiohttp.ClientSession() as session:
                timeout = aiohttp.ClientTimeout(total=10)
                async with session.get(url, timeout=timeout) as response:
                    if response.status == 200:
                        result = await response.json()
                        
                        if "pairs" not in result or not result["pairs"]:
                            print("No pairs found")
                            continue
                        
                        pairs = result["pairs"]
                        print(f"Found {len(pairs)} pairs")
                        
                        # Filter for Solana chain
                        solana_pairs = [p for p in pairs if p.get("chainId") == "solana"]
                        print(f"Found {len(solana_pairs)} Solana pairs")
                        
                        # Look for tokens matching the name
                        matching_pairs = []
                        for pair in solana_pairs:
                            base_token = pair.get("baseToken", {})
                            token_name_value = base_token.get("name", "").lower()
                            token_symbol = base_token.get("symbol", "").lower()
                            
                            search_words = token_name.lower().split()
                            if any(word in token_name_value for word in search_words) or token_symbol.lower() == token_name.lower():
                                matching_pairs.append(pair)
                        
                        print(f"Found {len(matching_pairs)} matching pairs")
                        
                        if matching_pairs:
                            # Find the pair with the highest liquidity
                            best_pair = max(matching_pairs, key=lambda x: float(x.get("liquidity", {}).get("usd", 0) or 0))
                            
                            # Extract token details
                            symbol = best_pair.get("baseToken", {}).get("symbol", "")
                            name = best_pair.get("baseToken", {}).get("name", "")
                            address = best_pair.get("baseToken", {}).get("address", "")
                            dex = best_pair.get("dexId", "")
                            price = float(best_pair.get("priceUsd", 0) or 0)
                            liquidity = float(best_pair.get("liquidity", {}).get("usd", 0) or 0)
                            market_cap = float(best_pair.get("fdv", 0) or best_pair.get("marketCap", 0) or 0)
                            
                            # Extract volume data - try different formats
                            volume_5m = 0
                            volume_data = best_pair.get("volume", {})
                            volume_format = "unknown"
                            
                            if isinstance(volume_data, dict):
                                # Method 1: Direct m5 (most common)
                                if "m5" in volume_data:
                                    volume_5m = float(volume_data.get("m5", 0) or 0)
                                    volume_format = "m5"
                                # Method 2: Some DEXes use h5 instead of m5
                                elif "h5" in volume_data:
                                    volume_5m = float(volume_data.get("h5", 0) or 0)
                                    volume_format = "h5"
                                # Method 3: If h1 exists, estimate from that
                                elif "h1" in volume_data:
                                    h1_volume = float(volume_data.get("h1", 0) or 0)
                                    volume_5m = h1_volume / 12
                                    volume_format = "h1/12"
                                # Method 4: If h24 exists, estimate from that
                                elif "h24" in volume_data:
                                    h24_volume = float(volume_data.get("h24", 0) or 0)
                                    volume_5m = h24_volume / 288
                                    volume_format = "h24/288"
                            
                            # Look at transactions data
                            txns_5m = best_pair.get("txns", {}).get("m5", {})
                            buys_5m = txns_5m.get("buys", 0) if isinstance(txns_5m, dict) else 0
                            sells_5m = txns_5m.get("sells", 0) if isinstance(txns_5m, dict) else 0
                            
                            # Print data
                            print(f"\nToken Details:")
                            print(f"  Symbol: {symbol}")
                            print(f"  Name: {name}")
                            print(f"  Address: {address}")
                            print(f"  DEX: {dex}")
                            print(f"  Price: ${price}")
                            print(f"  Liquidity: ${liquidity}")
                            print(f"  Market Cap: ${market_cap}")
                            print(f"  Volume 5m: ${volume_5m} (format: {volume_format})")
                            print(f"  5min Buys: {buys_5m}, Sells: {sells_5m}")
                            
                            # Raw volume data for debugging
                            print(f"\nRaw volume data: {json.dumps(volume_data)}")
                            print(f"Raw txns data: {json.dumps(best_pair.get('txns', {}))}")
                            
                            # Add data to samples
                            samples.append({
                                "timestamp": datetime.now().isoformat(),
                                "symbol": symbol,
                                "price": price,
                                "volume_5m": volume_5m,
                                "market_cap": market_cap,
                                "volume_format": volume_format,
                                "buys_5m": buys_5m,
                                "sells_5m": sells_5m
                            })
                    else:
                        print(f"Error {response.status}: {await response.text()}")
        except Exception as e:
            print(f"Request error: {e}")
        
        # Wait between samples
        if i < 2:  # Don't wait after the last sample
            print(f"Waiting 5 seconds for next sample...")
            await asyncio.sleep(5)
    
    # Compare samples
    if len(samples) > 1:
        print("\n========== VOLATILITY ANALYSIS ==========")
        for i in range(1, len(samples)):
            prev = samples[i-1]
            curr = samples[i]
            
            price_change = curr["price"] - prev["price"]
            price_change_pct = (price_change / prev["price"]) * 100 if prev["price"] else 0
            
            volume_change = curr["volume_5m"] - prev["volume_5m"]
            volume_change_pct = (volume_change / prev["volume_5m"]) * 100 if prev["volume_5m"] else 0
            
            print(f"\nChanges from sample {i} to {i+1}:")
            print(f"  Price: ${prev['price']} -> ${curr['price']} ({price_change_pct:.2f}%)")
            print(f"  5m Volume: ${prev['volume_5m']} -> ${curr['volume_5m']} ({volume_change_pct:.2f}%)")
            print(f"  Volume format: {prev['volume_format']} -> {curr['volume_format']}")
            print(f"  5m Buys: {prev['buys_5m']} -> {curr['buys_5m']}")
            print(f"  5m Sells: {prev['sells_5m']} -> {curr['sells_5m']}")

async def main():
    for token in TEST_TOKENS:
        await check_token_volatility(token["name"], token["search_term"])
        # Wait between tokens
        await asyncio.sleep(2)

if __name__ == "__main__":
    asyncio.run(main())