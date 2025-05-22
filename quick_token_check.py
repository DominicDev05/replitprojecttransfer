import asyncio
import aiohttp
import os
import json
from datetime import datetime, timedelta

async def check_latest_tokens():
    """Simple test to quickly show latest tokens"""
    api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
    
    if not api_key:
        print("API key not found in environment")
        return
    
    # Use proper header format from documentation
    headers = {
        "x-api-key": api_key,
        "Content-Type": "application/json"
    }
    
    print("\n===== CHECKING LATEST TOKENS WITH FIXED API AUTH =====")
    
    url = "https://data.solanatracker.io/tokens/latest"
    print(f"Connecting to: {url}")
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers) as response:
            if response.status == 200:
                data = await response.json()
                print(f"Success! Found {len(data)} latest tokens")
                
                # Show a few newest tokens
                # Calculate current time
                now = datetime.now()
                
                # Find the 5 newest tokens
                newest_tokens = []
                for token in data:
                    if "createdAt" in token:
                        created_at = token["createdAt"] / 1000  # Convert from milliseconds
                        token_time = datetime.fromtimestamp(created_at)
                        token_age_hours = (now - token_time).total_seconds() / 3600
                        
                        if token_age_hours <= 48:  # Find tokens less than 48 hours old
                            newest_tokens.append({
                                "name": token.get("name", "Unknown"),
                                "symbol": token.get("symbol", "Unknown"),
                                "address": token.get("address", "Unknown"),
                                "age_hours": token_age_hours,
                                "liquidity": token.get("liquidity", 0),
                                "market_cap": token.get("marketCap", 0)
                            })
                
                # Sort by age (newest first)
                newest_tokens.sort(key=lambda x: x["age_hours"])
                
                if newest_tokens:
                    print(f"\nFound {len(newest_tokens)} tokens less than 48 hours old!")
                    
                    for i, token in enumerate(newest_tokens[:5]):
                        print(f"\n----- Token {i+1}: {token['name']} ({token['symbol']}) -----")
                        print(f"Address: {token['address']}")
                        print(f"Age: {token['age_hours']:.1f} hours")
                        print(f"Liquidity: ${token['liquidity']:,.2f}")
                        print(f"Market Cap: ${token['market_cap']:,.2f}")
                else:
                    print("\nNo tokens found less than 48 hours old")
            else:
                print(f"Error: {response.status} - {await response.text()}")

if __name__ == "__main__":
    asyncio.run(check_latest_tokens())
