import asyncio
import aiohttp
import os
from datetime import datetime

async def check_trending_tokens():
    """Check trending tokens to find recent ones"""
    api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
    
    if not api_key:
        print("API key not found in environment")
        return
    
    # Use proper header format
    headers = {
        "x-api-key": api_key,
        "Content-Type": "application/json"
    }
    
    print("\n===== CHECKING TRENDING TOKENS =====")
    
    url = "https://data.solanatracker.io/tokens/trending"
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers) as response:
            if response.status == 200:
                tokens = await response.json()
                print(f"Success! Found {len(tokens)} trending tokens")
                
                # Calculate current time
                now = datetime.now()
                
                # Find any tokens less than 1 week old
                recent_tokens = []
                for token in tokens:
                    if "createdAt" in token:
                        created_at = token["createdAt"] / 1000  # Convert from milliseconds
                        token_time = datetime.fromtimestamp(created_at)
                        token_age_hours = (now - token_time).total_seconds() / 3600
                        token_age_days = token_age_hours / 24
                        
                        if token_age_days <= 7:  # Filter to one week
                            recent_tokens.append({
                                "name": token.get("name", "Unknown"),
                                "symbol": token.get("symbol", "Unknown"),
                                "address": token.get("address", "Unknown"),
                                "age_hours": token_age_hours,
                                "age_days": token_age_days,
                                "liquidity": token.get("liquidity", 0),
                                "market_cap": token.get("marketCap", 0)
                            })
                
                # Sort by age (newest first)
                recent_tokens.sort(key=lambda x: x["age_hours"])
                
                if recent_tokens:
                    print(f"\nFound {len(recent_tokens)} trending tokens less than 7 days old!")
                    
                    for i, token in enumerate(recent_tokens[:5]):
                        print(f"\n----- Token {i+1}: {token['name']} ({token['symbol']}) -----")
                        print(f"Address: {token['address']}")
                        print(f"Age: {token['age_days']:.1f} days ({token['age_hours']:.1f} hours)")
                        print(f"Liquidity: ${token['liquidity']:,.2f}")
                        print(f"Market Cap: ${token['market_cap']:,.2f}")
                else:
                    print("\nNo trending tokens found less than 7 days old")
            else:
                print(f"Error: {response.status} - {await response.text()}")

if __name__ == "__main__":
    asyncio.run(check_trending_tokens())
