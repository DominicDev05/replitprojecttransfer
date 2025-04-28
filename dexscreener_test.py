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
    
    try:
        # Test the search endpoint with a popular term
        logger.info("Testing search for 'pepe'...")
        search_pairs = await fetcher._search_for_pairs("pepe")
        logger.info(f"Got {len(search_pairs) if search_pairs else 0} pairs from search")
        
        if search_pairs:
            for i, pair in enumerate(search_pairs[:3]):
                base_token = pair.get("baseToken", {})
                quote_token = pair.get("quoteToken", {})
                logger.info(f"{i+1}. {base_token.get('symbol', 'Unknown')}/{quote_token.get('symbol', 'Unknown')}")
        
        # Now test the get_all_trending_dex_pairs function
        logger.info("\nTesting get_all_trending_dex_pairs (which tries all methods)...")
        all_pairs = await fetcher.get_all_trending_dex_pairs()
        logger.info(f"Got {len(all_pairs) if all_pairs else 0} total pairs")
        
        if all_pairs:
            for i, pair in enumerate(all_pairs[:5]):
                base_token = pair.get("baseToken", {})
                quote_token = pair.get("quoteToken", {})
                logger.info(f"{i+1}. {base_token.get('symbol', 'Unknown')}/{quote_token.get('symbol', 'Unknown')}")
                logger.info(f"   DEX: {pair.get('dexId', 'N/A')}")
                logger.info(f"   Volume: ${pair.get('volume', {}).get('h24', 'N/A')}")
        
    except Exception as e:
        logger.error(f"Error during testing: {e}")
        import traceback
        traceback.print_exc()
    
    # Ensure we close the session
    await fetcher.close()

if __name__ == "__main__":
    asyncio.run(main())