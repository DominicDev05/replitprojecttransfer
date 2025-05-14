#!/usr/bin/env python3
import os
import sys
import json
import time
import asyncio
import requests
from datetime import datetime

async def test_discovery():
    print("Starting DexScreener-only discovery test...")
    print("Time:", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print()
    
    # Check if DexScreener is working
    print("Step 1: Testing DexScreener API...")
    r = requests.get('https://api.dexscreener.com/latest/dex/search?q=meme', 
                headers={'User-Agent': 'Mozilla/5.0'})
    if r.status_code == 200:
        pairs = r.json().get("pairs", [])
        print(f"Success! Found {len(pairs)} pairs matching 'meme'")
    else:
        print(f"Error: DexScreener API returned status {r.status_code}")
        return
    
    # Test token search with filtering
    print("\nStep 2: Finding memecoin candidates...")
    meme_tokens = []
    
    # Process pairs to extract tokens
    for pair in pairs:
        if pair.get("chainId") == "solana":
            base_token = pair.get("baseToken", {})
            
            token = {
                "address": base_token.get("address"),
                "name": base_token.get("name"),
                "symbol": base_token.get("symbol"),
                "price": pair.get("priceUsd"),
                "price_change_24h": pair.get("priceChange", {}).get("h24"),
                "liquidity": pair.get("liquidity", {}).get("usd"),
                "volume_24h": pair.get("volume", {}).get("h24"),
                "market_cap": pair.get("fdv"),
                "created_at": pair.get("pairCreatedAt"),
                "dex_id": pair.get("dexId"),
                "source": "dexscreener"
            }
            
            if token["address"]:
                meme_tokens.append(token)
    
    print(f"Found {len(meme_tokens)} Solana tokens from search results")
    
    # Apply memecoin filtering criteria
    filtered_tokens = []
    for token in meme_tokens:
        name = token.get("name", "").lower()
        symbol = token.get("symbol", "").lower()
        
        # Check for memecoin keywords
        keywords = ["pepe", "doge", "shib", "meme", "cat", "dog", "inu", "ai"]
        if not any(kw in name or kw in symbol for kw in keywords):
            continue
            
        # Check market cap
        market_cap = token.get("market_cap")
        if market_cap and float(market_cap) > 10000000:  # > $10M
            continue
            
        # Check liquidity
        liquidity = token.get("liquidity")
        if liquidity and float(liquidity) < 5000:  # < $5K
            continue
            
        filtered_tokens.append(token)
    
    print(f"Found {len(filtered_tokens)} tokens matching memecoin criteria")
    
    # Show top 5 results
    if filtered_tokens:
        print("\nTop 5 Memecoin Candidates:")
        for i, token in enumerate(filtered_tokens[:5]):
            print(f"{i+1}. {token.get('symbol')} ({token.get('name')})")
            price = token.get('price', 'N/A')
            market_cap = token.get('market_cap', 'N/A')
            liquidity = token.get('liquidity', 'N/A')
            print(f"   Price: ${price}, Market Cap: ${market_cap}, Liquidity: ${liquidity}")
            
    else:
        print("No tokens matched the memecoin criteria. Try adjusting filters.")
    
    # Save results
    os.makedirs("data", exist_ok=True)
    with open("data/memecoin_candidates.json", "w") as f:
        json.dump({"tokens": filtered_tokens}, f, indent=2)
        
    print("\nDiscovery test completed and results saved to data/memecoin_candidates.json")

if __name__ == "__main__":
    asyncio.run(test_discovery())
