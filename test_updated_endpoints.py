"""
Test Updated API Endpoints

This script tests the updated Jupiter and DexScreener API endpoints.
"""

import asyncio
import json
import logging
import aiohttp
import time
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_endpoints")

# Jupiter API endpoints to test
JUPITER_ENDPOINTS = [
    "https://station.jup.ag/api/tokens",
    "https://price.jup.ag/v4/tokens",
    "https://token.jup.ag/all",
    "https://cache.jup.ag/tokens",
    "https://quote-api.jup.ag/v6/tokens"
]

# DexScreener API endpoints to test
DEXSCREENER_ENDPOINTS = [
    "https://api.dexscreener.com/latest/dex/search?q=sol", 
    "https://api.dexscreener.com/latest/dex/pairs/solana/Hna8vRnZJNyxJjAYcdG1XP5mMUi4nWwjSCzPnDa6nciJ"  # Example Solana token
]

async def test_endpoint(session, url, api_name):
    """Test an API endpoint"""
    start_time = time.time()
    try:
        logger.info(f"Testing {api_name} endpoint: {url}")
        async with session.get(url, timeout=10) as response:
            elapsed_time = time.time() - start_time
            
            if response.status == 200:
                try:
                    # Try to parse as JSON to verify proper format
                    data = await response.json()
                    
                    # Summary of response
                    if isinstance(data, list):
                        logger.info(f"✓ Success! {len(data)} items received in {elapsed_time:.2f}s")
                        if len(data) > 0:
                            sample = json.dumps(data[0], indent=2)[:200] + "..." if len(json.dumps(data[0])) > 200 else json.dumps(data[0])
                            logger.info(f"Sample item: {sample}")
                    elif isinstance(data, dict):
                        if "pairs" in data:
                            logger.info(f"✓ Success! {len(data['pairs'])} pairs received in {elapsed_time:.2f}s")
                        else:
                            keys = list(data.keys())
                            logger.info(f"✓ Success! Response contains keys: {keys[:5]} (in {elapsed_time:.2f}s)")
                    else:
                        logger.info(f"✓ Success! Response received in {elapsed_time:.2f}s")
                    
                    return True, data, elapsed_time
                
                except json.JSONDecodeError:
                    text = await response.text()
                    logger.error(f"✗ Error parsing JSON response from {url}: {text[:100]}...")
                    return False, None, elapsed_time
            else:
                text = await response.text()
                logger.error(f"✗ Error {response.status} from {url}: {text[:100]}...")
                return False, None, elapsed_time
    except Exception as e:
        elapsed_time = time.time() - start_time
        logger.error(f"✗ Exception testing {url}: {str(e)}")
        return False, None, elapsed_time


async def main():
    """Test all endpoints"""
    logger.info(f"Starting API endpoint tests at {datetime.now()}")
    
    # Track successful endpoints
    successful_jupiter = []
    successful_dexscreener = []
    
    # Create session for all requests
    async with aiohttp.ClientSession() as session:
        # Test Jupiter endpoints
        logger.info("==== Testing Jupiter API Endpoints ====")
        for endpoint in JUPITER_ENDPOINTS:
            success, data, elapsed = await test_endpoint(session, endpoint, "Jupiter")
            if success:
                successful_jupiter.append((endpoint, elapsed))
            
            # Add delay between requests
            await asyncio.sleep(1)
            
        # Test DexScreener endpoints
        logger.info("\n==== Testing DexScreener API Endpoints ====")
        for endpoint in DEXSCREENER_ENDPOINTS:
            success, data, elapsed = await test_endpoint(session, endpoint, "DexScreener")
            if success:
                successful_dexscreener.append((endpoint, elapsed))
            
            # Add delay between requests
            await asyncio.sleep(2)
    
    # Report results
    logger.info("\n==== Test Results Summary ====")
    
    # Jupiter results
    logger.info(f"Jupiter API: {len(successful_jupiter)}/{len(JUPITER_ENDPOINTS)} endpoints successful")
    if successful_jupiter:
        # Sort by speed (fastest first)
        successful_jupiter.sort(key=lambda x: x[1])
        logger.info("Recommended Jupiter endpoints (fastest first):")
        for endpoint, elapsed in successful_jupiter:
            logger.info(f"- {endpoint} ({elapsed:.2f}s)")
    
    # DexScreener results
    logger.info(f"DexScreener API: {len(successful_dexscreener)}/{len(DEXSCREENER_ENDPOINTS)} endpoints successful")
    if successful_dexscreener:
        for endpoint, elapsed in successful_dexscreener:
            logger.info(f"- {endpoint} ({elapsed:.2f}s)")
            
    logger.info(f"Tests completed at {datetime.now()}")
    

if __name__ == "__main__":
    asyncio.run(main())