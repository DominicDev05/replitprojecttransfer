"""
Simple test for the enhanced DexScreener implementation
"""

import asyncio
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

from enhanced_dexscreener_trending import EnhancedTrendingFetcher

async def main():
    """Test the enhanced DexScreener implementation"""
    logger.info("Testing enhanced DexScreener implementation...")
    
    # Initialize the fetcher
    fetcher = EnhancedTrendingFetcher(chain="solana")
    
    # Test getting pairs from a specific DEX
    try:
        logger.info("Getting pairs from raydium...")
        pairs = await fetcher.get_dex_pairs("raydium", per_page=5)
        logger.info(f"Got {len(pairs) if pairs else 0} pairs from raydium")
        
        if pairs:
            for i, pair in enumerate(pairs[:2]):
                base_token = pair.get("baseToken", {})
                quote_token = pair.get("quoteToken", {})
                logger.info(f"{i+1}. {base_token.get('symbol', 'Unknown')}/{quote_token.get('symbol', 'Unknown')}")
    except Exception as e:
        logger.error(f"Error getting pairs from raydium: {e}")
    
    # Ensure we close the session
    await fetcher.close()

if __name__ == "__main__":
    asyncio.run(main())