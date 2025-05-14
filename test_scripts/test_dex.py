#!/usr/bin/env python3
import asyncio
import requests

async def test_dexscreener():
    print("Testing DexScreener API...")
    
    # Test token fetch
    r = requests.get('https://api.dexscreener.com/latest/dex/tokens/So11111111111111111111111111111111111111112', 
                    headers={'User-Agent': 'Mozilla/5.0'})
    print(f"Token test: Status {r.status_code}")
    
    # Test search
    r = requests.get('https://api.dexscreener.com/latest/dex/search?q=meme', 
                    headers={'User-Agent': 'Mozilla/5.0'})
    print(f"Search test: Status {r.status_code}")
    pairs = r.json().get("pairs", [])
    print(f"Found {len(pairs)} pairs matching 'meme'")
    
    # Print first 3 tokens
    if pairs:
        print("\nTop 3 meme tokens:")
        for i, pair in enumerate(pairs[:3]):
            base_token = pair.get("baseToken", {})
            name = base_token.get("name", "N/A")
            symbol = base_token.get("symbol", "N/A")
            price = pair.get("priceUsd", "N/A")
            print(f"{i+1}. {symbol} ({name}) - ${price}")

if __name__ == "__main__":
    asyncio.run(test_dexscreener())
