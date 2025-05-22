import asyncio
import logging
import os
from datetime import datetime, timedelta

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("token-tester")

async def test_single_token_request():
    """Test a simpler, faster request to see if we can get tokens"""
    import aiohttp
    
    api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
    
    if not api_key:
        logger.error("SOLANA_TRACKER_API_KEY not found in environment")
        return
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    # Calculate timestamp for tokens in the last 48 hours
    created_after = int((datetime.now() - timedelta(hours=48)).timestamp() * 1000)
    
    # Query for new tokens in last 48 hours
    params = {
        "createdAfter": created_after,
        "limit": 10
    }
    
    url = "https://data.solanatracker.io/tokens/search"
    logger.info(f"Making request to: {url}")
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url, params=params, headers=headers) as response:
            if response.status == 200:
                data = await response.json()
                
                if "items" in data and len(data["items"]) > 0:
                    logger.info(f"Found {len(data['items'])} tokens")
                    
                    # Show first few tokens
                    for i, token in enumerate(data["items"][:5]):
                        created_at_ms = token.get("createdAt", 0)
                        created_date = datetime.fromtimestamp(created_at_ms / 1000) if created_at_ms else "Unknown"
                        
                        logger.info(f"\nToken {i+1}: {token.get('name', 'Unknown')} ({token.get('symbol', 'Unknown')})")
                        logger.info(f"  Address: {token.get('address', 'Unknown')}")
                        logger.info(f"  Created: {created_date}")
                        logger.info(f"  Liquidity: ${token.get('liquidity', 0):,.2f}")
                        logger.info(f"  Market Cap: ${token.get('marketCap', 0):,.2f}")
                else:
                    logger.info("No tokens found")
            else:
                logger.error(f"Error: {response.status} - {await response.text()}")

if __name__ == "__main__":
    asyncio.run(test_single_token_request())
