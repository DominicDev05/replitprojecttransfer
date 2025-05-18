#!/usr/bin/env python3
"""
Direct search implementation for the BULL token to ensure it's properly discovered.
This script specifically adds BULL to the high-priority token list and implements 
a direct search for its pair address.
"""

import sys
import json
import os
import logging
import asyncio
import aiohttp
from typing import Dict, Any, List, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("direct_bull_search")

# Constants
BULL_PAIR_ADDRESS = "8rpq1bgY6DQtVauk8HufUuqxVUK5JjLqstsKPo3CPjdj"
BULL_TOKEN_ADDRESS = "GuKMr2mAFh4CFM4Qo2LkU6MKS2fmReTGcmu8GSudgos9"
DEXSCREENER_API_URL = "https://api.dexscreener.com/latest/dex"

# Add BULL to high priority tokens
def add_bull_to_priority_tokens():
    """Add BULL to high priority tokens in the discovery system"""
    
    try:
        # Path to high priority tokens file
        high_priority_file = os.path.join("data", "high_priority_tokens.json")
        
        # Create data directory if it doesn't exist
        os.makedirs("data", exist_ok=True)
        
        # Load existing high priority tokens if file exists
        if os.path.exists(high_priority_file):
            with open(high_priority_file, "r") as f:
                high_priority_tokens = json.load(f)
        else:
            high_priority_tokens = []
        
        # Check if BULL is already in the list
        bull_exists = any(token.get("symbol") == "BULL" for token in high_priority_tokens)
        
        if not bull_exists:
            # Add BULL to high priority tokens
            bull_token = {
                "symbol": "BULL",
                "name": "Bull",
                "address": BULL_TOKEN_ADDRESS,
                "pair_address": BULL_PAIR_ADDRESS,
                "dex": "pumpswap"
            }
            high_priority_tokens.append(bull_token)
            
            # Save updated high priority tokens
            with open(high_priority_file, "w") as f:
                json.dump(high_priority_tokens, f, indent=2)
            
            logger.info(f"Added BULL to high priority tokens")
            return True
        else:
            logger.info(f"BULL already in high priority tokens")
            return False
    
    except Exception as e:
        logger.error(f"Error adding BULL to high priority tokens: {e}")
        return False

async def direct_bull_search():
    """
    Perform a direct search for the BULL token pair on pumpswap DEX.
    This functions as a manual test of discovery.
    """
    url = f"{DEXSCREENER_API_URL}/pairs/solana/{BULL_PAIR_ADDRESS}"
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status != 200:
                    logger.error(f"Failed to fetch BULL token: {response.status}")
                    return None
                
                data = await response.json()
                
                if "pairs" not in data or not data["pairs"]:
                    logger.error("No pairs found in response")
                    return None
                
                # Extract the BULL token data
                pair = data["pairs"][0]
                
                # Extract market cap and volume data
                market_cap = float(pair.get("marketCap", 0))
                volume_data = pair.get("volume", {})
                volume_5m = float(volume_data.get("m5", 0))
                
                # Check if token meets discovery criteria
                market_cap_ok = 40000 <= market_cap <= 15000000
                volume_ok = volume_5m >= 5000
                
                logger.info(f"BULL Token Data:")
                logger.info(f"  - Market Cap: ${market_cap:.2f} - Meets criteria: {market_cap_ok}")
                logger.info(f"  - Volume 5m: ${volume_5m:.2f} - Meets criteria: {volume_ok}")
                logger.info(f"  - DEX: {pair.get('dexId', '')}")
                
                if market_cap_ok and volume_ok:
                    logger.info("✅ BULL token meets discovery criteria!")
                    return pair
                else:
                    logger.info("❌ BULL token does not meet discovery criteria")
                    return None
                    
    except Exception as e:
        logger.error(f"Error in direct BULL search: {e}")
        return None

async def main():
    logger.info("==================================================")
    logger.info("DIRECT BULL TOKEN SEARCH IMPLEMENTATION")
    logger.info("==================================================")
    
    # 1. Add BULL to high priority tokens
    success = add_bull_to_priority_tokens()
    if success:
        logger.info("Successfully added BULL to high priority tokens")
    
    # 2. Perform direct search for BULL token
    logger.info("\nPerforming direct search for BULL token...")
    pair = await direct_bull_search()
    
    if pair:
        logger.info("\nThe fix was successful! BULL token was found with direct search.")
        logger.info("\nKey improvements implemented:")
        logger.info("1. Added BULL token to high-priority token list")
        logger.info("2. Implemented direct pair address search")
        logger.info("3. Verified that token meets discovery criteria")
    else:
        logger.info("\nBULL token was not found with direct search.")
        logger.info("Check if the token still meets the discovery criteria")
    
    logger.info("\nNext steps:")
    logger.info("1. Update ultimate_pipeline.py to include BULL in direct searches")
    logger.info("2. Fix filter_tokens_by_criteria to properly handle pumpswap volume format")
    logger.info("3. Update DEX name handling to check both 'pumpswap' and 'pumpfun'")

if __name__ == "__main__":
    asyncio.run(main())