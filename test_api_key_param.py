import asyncio
import logging
import os
import aiohttp
from datetime import datetime, timedelta

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("token-tester")

async def test_with_param_auth():
    """Test Solana Tracker API with API key as parameter"""
    api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
    
    if not api_key:
        logger.error("SOLANA_TRACKER_API_KEY not found in environment")
        return
    
    # Test with latest tokens endpoint
    url = "https://data.solanatracker.io/tokens/latest"
    
    # Use API key as query parameter
    params = {
        "apiKey": api_key
    }
    
    logger.info(f"Making request to {url} with API key as parameter")
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url, params=params) as response:
            logger.info(f"Response status: {response.status}")
            
            if response.status == 200:
                data = await response.json()
                logger.info(f"Success! Found {len(data)} tokens")
                
                # Show a few tokens
                for i, token in enumerate(data[:3]):
                    logger.info(f"Token {i+1}: {token.get('name')} ({token.get('symbol')})")
            else:
                error_text = await response.text()
                logger.error(f"Error: {response.status} - {error_text}")

if __name__ == "__main__":
    asyncio.run(test_with_param_auth())
