import asyncio
import aiohttp
import os
import json
from datetime import datetime, timedelta

async def test_api_format():
    """Test the Solana Tracker API response format"""
    api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
    
    if not api_key:
        print("API key not found in environment")
        return
    
    # Use proper header format
    headers = {
        "x-api-key": api_key,
        "Content-Type": "application/json"
    }
    
    print("\n===== TESTING SOLANA TRACKER API FORMAT =====")
    
    # Calculate timestamp for tokens in the last 48 hours
    now = datetime.now()
    created_after = int((now - timedelta(hours=48)).timestamp() * 1000)
    
    # Test getting the structure of search endpoint
    url = "https://data.solanatracker.io/tokens/search"
    params = {
        "createdAfter": created_after,
        "limit": 10
    }
    
    print("Testing search endpoint structure...")
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers, params=params) as response:
            print(f"Status code: {response.status}")
            if response.status == 200:
                data = await response.json()
                print("Response keys:", list(data.keys()) if isinstance(data, dict) else "Not a dictionary")
                
                if isinstance(data, dict) and "items" in data:
                    items = data["items"]
                    print(f"Found {len(items)} items")
                    
                    if items:
                        # Print the keys of the first item
                        print("\nAvailable fields for filtering:")
                        for key in items[0].keys():
                            print(f"- {key}: {type(items[0][key]).__name__}")
            else:
                print(f"Error: {await response.text()}")

if __name__ == "__main__":
    asyncio.run(test_api_format())
