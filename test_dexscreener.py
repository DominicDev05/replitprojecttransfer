"""
Test DexScreener API

This script tests connectivity to the DexScreener API for Solana token data.
"""

import json
import asyncio
import aiohttp
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('test_dexscreener')

async def test_dexscreener():
    """Test the DexScreener API"""
    logger.info("Testing DexScreener API...")
    
    # DexScreener doesn't require an API key
    base_url = 'https://api.dexscreener.com'
    
    # Test endpoints
    endpoints = [
        '/latest/dex/pairs/solana',
        '/latest/dex/search?q=SOL',
        '/latest/dex/tokens/solana/So11111111111111111111111111111111111111112',
        '/latest/dex/pairs/solana/9wFFyRfZBsuAha4YcuxcXLKwMxJR43S7fPfQLusDBzvT'  # SOL-USDC pair
    ]
    
    for endpoint in endpoints:
        try:
            url = f"{base_url}{endpoint}"
            logger.info(f"Testing: {url}")
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as response:
                    status = response.status
                    logger.info(f"Response status: {status}")
                    
                    if status == 200:
                        data = await response.json()
                        logger.info(f"Success! Sample data: {json.dumps(data, indent=2)[:500]}...")
                    else:
                        text = await response.text()
                        logger.error(f"API error: {status} - {text[:500]}")
        
        except Exception as e:
            logger.error(f"Error testing endpoint {endpoint}: {e}")

async def main():
    """Main function"""
    await test_dexscreener()

if __name__ == "__main__":
    asyncio.run(main())