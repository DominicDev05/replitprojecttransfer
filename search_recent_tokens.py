import asyncio
import aiohttp
import os
import json
from datetime import datetime, timedelta

async def search_recent_tokens():
    """Search for very recent tokens using the search endpoint"""
    api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
    
    if not api_key:
        print("API key not found in environment")
        return
    
    # Use proper header format from documentation
    headers = {
        "x-api-key": api_key,
        "Content-Type": "application/json"
    }
    
    print("\n===== SEARCHING FOR RECENT TOKENS =====")
    
    # Calculate timestamp for tokens in the last 48 hours
    now = datetime.now()
    created_after = int((now - timedelta(hours=96)).timestamp() * 1000)  # Extend to 96 hours to find more tokens
    
    url = "https://data.solanatracker.io/tokens/search"
    params = {
        "createdAfter": created_after,
        "limit": 25
    }
    
    print(f"Searching for tokens created after: {datetime.fromtimestamp(created_after/1000)}")
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers, params=params) as response:
            if response.status == 200:
                data = await response.json()
                
                items = data.get("items", [])
                print(f"Success! Found {len(items)} tokens created in the last 96 hours")
                
                if items:
                    # Process tokens
                    processed_tokens = []
                    for token in items:
                        if "createdAt" in token:
                            created_at = token["createdAt"] / 1000  # Convert from milliseconds
                            token_time = datetime.fromtimestamp(created_at)
                            token_age_hours = (now - token_time).total_seconds() / 3600
                            
                            processed_tokens.append({
                                "name": token.get("name", "Unknown"),
                                "symbol": token.get("symbol", "Unknown"),
                                "address": token.get("address", "Unknown"),
                                "age_hours": token_age_hours,
                                "liquidity": token.get("liquidity", 0),
                                "market_cap": token.get("marketCap", 0)
                            })
                    
                    # Sort by age (newest first)
                    processed_tokens.sort(key=lambda x: x["age_hours"])
                    
                    print(f"\nShowing {min(5, len(processed_tokens))} newest tokens:")
                    
                    for i, token in enumerate(processed_tokens[:5]):
                        print(f"\n----- Token {i+1}: {token['name']} ({token['symbol']}) -----")
                        print(f"Address: {token['address']}")
                        print(f"Age: {token['age_hours']:.1f} hours")
                        print(f"Liquidity: ${token['liquidity']:,.2f}")
                        print(f"Market Cap: ${token['market_cap']:,.2f}")
                else:
                    print("\nNo tokens found in the specified time range")
            else:
                print(f"Error: {response.status} - {await response.text()}")

if __name__ == "__main__":
    asyncio.run(search_recent_tokens())
