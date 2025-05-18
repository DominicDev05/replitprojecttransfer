#!/usr/bin/env python3
"""
Search for the TIME token using the pipeline.
"""

import asyncio
import logging
import sys
from adaptive_dexscreener_client import AdaptiveDexScreenerClient

# Configure logging to output to console
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("time_token_search.log")
    ]
)
logger = logging.getLogger("time_token_search")

# Print directly to make sure we see output
print("Starting TIME token search...")

async def search_time_token():
    """Search for the TIME token on DEXes"""
    print("Searching for TIME token...")
    logger.info("Searching for TIME token...")
    
    # Create DexScreener client
    dexscreener_client = AdaptiveDexScreenerClient()
    
    # Try direct search first
    print("Searching for TIME by term: TIME solana")
    logger.info("Searching for TIME by term: TIME solana")
    search_results = await dexscreener_client.search_tokens("TIME solana")
    
    if not search_results:
        print("No results found for 'TIME solana', trying 'TIME'...")
        logger.warning("No results found for 'TIME solana', trying 'TIME'...")
        search_results = await dexscreener_client.search_tokens("TIME")
        
    if not search_results:
        print("No results found for TIME token")
        logger.warning("No results found for TIME token")
        await dexscreener_client.close()
        return
    
    print(f"Found {len(search_results)} pairs for TIME token search")
    logger.info(f"Found {len(search_results)} pairs for TIME token search")
    
    # Show all results first for debugging
    print("\nAll pairs found:")
    for i, pair in enumerate(search_results[:5], 1):
        base_token = pair.get("baseToken", {})
        symbol = base_token.get("symbol", "")
        name = base_token.get("name", "")
        print(f"{i}. {symbol} ({name})")
    
    if len(search_results) > 5:
        print(f"...and {len(search_results) - 5} more pairs")
    
    # Filter for actual TIME tokens (not just containing "time" in the name)
    time_pairs = []
    for pair in search_results:
        base_token = pair.get("baseToken", {})
        symbol = base_token.get("symbol", "").upper()
        name = base_token.get("name", "").upper()
        
        if symbol == "TIME" or "TIME" in symbol or "TIME" in name:
            # Could be a TIME token
            try:
                market_cap = float(base_token.get("marketCap", 0))
                volume_5m = float(pair.get("volume", {}).get("h5", 0) or 0)
                liquidity = float(pair.get("liquidity", {}).get("usd", 0) or 0)
                
                time_pairs.append({
                    "symbol": base_token.get("symbol"),
                    "name": base_token.get("name"),
                    "address": base_token.get("address"),
                    "market_cap": market_cap,
                    "volume_5m": volume_5m,
                    "liquidity": liquidity,
                    "dex": pair.get("dexId"),
                    "pair_address": pair.get("pairAddress")
                })
            except (ValueError, TypeError) as e:
                print(f"Error processing pair: {e}")
                logger.error(f"Error processing pair: {e}")
    
    if not time_pairs:
        print("No specific TIME tokens found after filtering")
        logger.warning("No specific TIME tokens found after filtering")
        await dexscreener_client.close()
        return
    
    # Log all found TIME tokens
    print(f"\nFound {len(time_pairs)} potential TIME tokens:")
    logger.info(f"Found {len(time_pairs)} specific TIME tokens:")
    
    for i, pair in enumerate(time_pairs, 1):
        print(f"TIME token {i}:")
        print(f"  Symbol: {pair['symbol']}")
        print(f"  Name: {pair['name']}")
        print(f"  Address: {pair['address']}")
        print(f"  Market Cap: ${pair['market_cap']:.2f}")
        print(f"  Volume 5m: ${pair['volume_5m']:.2f}")
        print(f"  Liquidity: ${pair['liquidity']:.2f}")
        print(f"  DEX: {pair['dex']}")
        print(f"  Pair Address: {pair['pair_address']}")
        print("")
        
        logger.info(f"TIME token {i}:")
        logger.info(f"  Symbol: {pair['symbol']}")
        logger.info(f"  Name: {pair['name']}")
        logger.info(f"  Address: {pair['address']}")
        logger.info(f"  Market Cap: ${pair['market_cap']:.2f}")
        logger.info(f"  Volume 5m: ${pair['volume_5m']:.2f}")
        logger.info(f"  Liquidity: ${pair['liquidity']:.2f}")
        logger.info(f"  DEX: {pair['dex']}")
        logger.info(f"  Pair Address: {pair['pair_address']}")
        logger.info("")
    
    # Check if any meet our criteria
    criteria_met = False
    print("\nChecking if any TIME tokens meet criteria (market cap 40K-15M, volume 5m >= 5K):")
    for pair in time_pairs:
        print(f"Checking {pair['symbol']}:")
        print(f"  Market cap: ${pair['market_cap']:.2f} (needs to be between $40,000-$15,000,000)")
        print(f"  Volume 5m: ${pair['volume_5m']:.2f} (needs to be >= $5,000)")
        
        if (40000 <= pair["market_cap"] <= 15000000 and
            pair["volume_5m"] >= 5000):
            criteria_met = True
            print(f"✅ {pair['symbol']} token MEETS our criteria!")
            logger.info(f"✅ {pair['symbol']} token meets our criteria!")
            logger.info(f"   Market cap: ${pair['market_cap']:.2f}")
            logger.info(f"   Volume 5m: ${pair['volume_5m']:.2f}")
        else:
            print(f"❌ {pair['symbol']} token does NOT meet our criteria.")
    
    if not criteria_met:
        print("\n❌ No TIME tokens met our discovery criteria (market cap 40K-15M, volume 5m >= 5K)")
        logger.info("❌ No TIME tokens met our discovery criteria (market cap 40K-15M, volume 5m >= 5K)")
    
    # Also try with lowered criteria for comparison
    print("\nFor comparison, checking with lower criteria (any market cap, any volume):")
    for pair in time_pairs:
        if pair["market_cap"] > 0 or pair["volume_5m"] > 0:
            print(f"✓ {pair['symbol']} has some activity: Market cap: ${pair['market_cap']:.2f}, Volume 5m: ${pair['volume_5m']:.2f}")
    
    # Close the client
    await dexscreener_client.close()

if __name__ == "__main__":
    print("Running TIME token search directly...")
    try:
        # Use try/except to catch and display any errors
        loop = asyncio.get_event_loop()
        loop.run_until_complete(search_time_token())
        print("TIME token search completed.")
    except Exception as e:
        print(f"Error during TIME token search: {e}")
        import traceback
        traceback.print_exc()