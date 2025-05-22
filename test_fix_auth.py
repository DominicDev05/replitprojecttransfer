import asyncio
import logging
import os
from datetime import datetime, timedelta

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("token-tester")

async def test_solana_tracker_auth():
    """Test Solana Tracker API auth with proper headers"""
    import aiohttp
    
    api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
    
    if not api_key:
        logger.error("SOLANA_TRACKER_API_KEY not found in environment")
        return
        
    # Print first few characters to check format
    logger.info(f"API key format: {api_key[:5]}...{api_key[-5:]}")
    
    # Different header format to try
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
    
    url = "https://data.solanatracker.io/tokens/latest"
    logger.info(f"Making request to: {url}")
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers) as response:
            logger.info(f"Response status: {response.status}")
            if response.status == 200:
                data = await response.json()
                logger.info(f"Request successful, got {len(data)} tokens")
            else:
                error_text = await response.text()
                logger.error(f"Error: {response.status} - {error_text}")

if __name__ == "__main__":
    asyncio.run(test_solana_tracker_auth())
