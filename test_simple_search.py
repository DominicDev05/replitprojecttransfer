import asyncio
import aiohttp
import os
import json
from datetime import datetime, timedelta

async def test_simple_search():
    """Test a simple search with only basic parameters"""
    print("\n===== TESTING SIMPLIFIED SEARCH =====")
    
    api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
    if not api_key:
        print("API key not found in environment")
        return
    
    # Use proper header format from documentation
    headers = {
        "x-api-key": api_key,
        "Content-Type": "application/json"
    }
    
    # Calculate timestamp for tokens in the last 96 hours (4 days)
    now = datetime.now()
    created_after = int((now - timedelta(hours=96)).timestamp() * 1000)
    
    url = "https://data.solanatracker.io/tokens/latest"
    print(f"Making simple request to: {url}")
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers) as response:
            if response.status == 200:
                data = await response.json()
                print(f"Success! Got {len(data)} tokens")
                
                # Find tokens less than 4 days old
                recent_tokens = []
                for token in data:
                    if "createdAt" in token:
                        created_at = token["createdAt"] / 1000  # Convert from milliseconds
                        token_time = datetime.fromtimestamp(created_at)
                        token_age_hours = (now - token_time).total_seconds() / 3600
                        
                        if token_age_hours <= 96:  # 4 days
                            token_info = {
                                "name": token.get("name", "Unknown"),
                                "symbol": token.get("symbol", "Unknown"),
                                "address": token.get("address", "Unknown"),
                                "age_hours": token_age_hours,
                                "liquidity": token.get("liquidity", 0),
                                "market_cap": token.get("marketCap", 0)
                            }
                            
                            # Apply our filters manually
                            if (token_info["liquidity"] >= 5000 and 
                                token_info["market_cap"] >= 20000):
                                recent_tokens.append(token_info)
                
                print(f"\nFound {len(recent_tokens)} tokens matching our criteria (manually filtered)")
                
                if recent_tokens:
                    # Sort by age (newest first)
                    recent_tokens.sort(key=lambda x: x["age_hours"])
                    
                    # Show first 5
                    for i, token in enumerate(recent_tokens[:5]):
                        print(f"\nToken {i+1}: {token['name']} ({token['symbol']})")
                        print(f"  Address: {token['address']}")
                        print(f"  Age: {token['age_hours']:.1f} hours")
                        print(f"  Liquidity: ${token['liquidity']:,.2f}")
                        print(f"  Market Cap: ${token['market_cap']:,.2f}")
                else:
                    print("No tokens found matching our criteria")
            else:
                print(f"Error: {response.status} - {await response.text()}")

# Run the test
asyncio.run(test_simple_search())
