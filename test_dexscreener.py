"""
Quick test for DexScreener API with browser-like headers
"""

import asyncio
import logging
import json

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import our modules
from dexscreener_api import DexScreenerClient
from dexscreener_trending import TrendingFetcher

async def test_dexscreener_api():
    """Test DexScreener API with browser-like headers"""
    logger.info("=== Testing DexScreener API ===")
    
    # Initialize client
    client = DexScreenerClient()
    
    # Test with a known token (Wrapped SOL)
    token_address = "So11111111111111111111111111111111111111112"
    
    # Test token lookup
    logger.info(f"Looking up token by address: {token_address}")
    token_info = await client.get_token_by_address(token_address)
    
    if token_info:
        logger.info(f"Successfully got token info: {token_info.get('symbol')}")
        logger.info(f"Token price: ${token_info.get('price', 0)}")
        logger.info(f"Token info: {json.dumps(token_info, indent=2)}")
        return True
    else:
        logger.error("Failed to get token info from DexScreener API")
        return False

async def test_dexscreener_trending():
    """Test DexScreener trending with improved headers"""
    logger.info("=== Testing DexScreener Trending API ===")
    
    # Initialize trending fetcher
    fetcher = TrendingFetcher(chain="solana")
    
    # Get trending pairs
    logger.info("Getting trending pairs...")
    pairs = await fetcher.get_trending_pairs()
    
    if pairs and len(pairs) > 0:
        logger.info(f"Successfully got {len(pairs)} trending pairs")
        # Show first pair details
        if len(pairs) > 0:
            pair = pairs[0]
            base_token = pair.get("baseToken", {})
            quote_token = pair.get("quoteToken", {})
            logger.info(f"Top pair: {base_token.get('symbol')}/{quote_token.get('symbol')}")
            logger.info(f"Price: ${pair.get('priceUsd')}")
            logger.info(f"Volume 24h: ${pair.get('volume', {}).get('h24')}")
        return True
    else:
        logger.error("Failed to get trending pairs")
        return False

async def main():
    """Run both tests"""
    logger.info("Starting DexScreener tests...")
    
    # Test regular API
    api_result = await test_dexscreener_api()
    logger.info(f"DexScreener API test {'succeeded' if api_result else 'failed'}")
    
    # Test trending API
    trending_result = await test_dexscreener_trending()
    logger.info(f"DexScreener Trending API test {'succeeded' if trending_result else 'failed'}")
    
    return api_result and trending_result

if __name__ == "__main__":
    asyncio.run(main())