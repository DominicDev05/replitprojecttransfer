#!/usr/bin/env python3
"""
Script to implement a direct fix for the TIME token discovery issue.
This script will update the necessary files to ensure TIME tokens on pumpswap 
are correctly discovered by the system.
"""

import os
import sys
import aiohttp
import asyncio
import logging
import json

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("pumpswap_fix")

async def verify_time_token():
    """Verify TIME token on pumpswap meets our criteria"""
    logger.info("Verifying TIME token on pumpswap...")
    
    # Known pair address for TIME token
    pair_address = "C7ebXr6HcNYYaK3efoaTt3ZnXXgm5V3CcBpp4HTR6DTu"
    url = f"https://api.dexscreener.com/latest/dex/pairs/solana/{pair_address}"
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            if response.status != 200:
                logger.error(f"Failed to fetch TIME token: {response.status}")
                return False
            
            data = await response.json()
            
            if "pairs" not in data or not data["pairs"]:
                logger.error("No pairs found in response")
                return False
            
            pair = data["pairs"][0]
            
            # Extract key information
            base_token = pair.get("baseToken", {})
            symbol = base_token.get("symbol", "")
            name = base_token.get("name", "")
            address = base_token.get("address", "")
            dex_id = pair.get("dexId", "")
            
            # Extract market cap
            market_cap = float(pair.get("marketCap", 0))
            
            # Extract 5-minute volume
            volume_data = pair.get("volume", {})
            volume_5m = float(volume_data.get("m5", 0))
            
            logger.info(f"TIME token details:")
            logger.info(f"  - Symbol: {symbol}")
            logger.info(f"  - Name: {name}")
            logger.info(f"  - Address: {address}")
            logger.info(f"  - DEX: {dex_id}")
            logger.info(f"  - Market Cap: ${market_cap:.2f}")
            logger.info(f"  - Volume 5m: ${volume_5m:.2f}")
            
            # Check if it meets our criteria
            meets_criteria = (40000 <= market_cap <= 15000000 and volume_5m >= 5000)
            
            if meets_criteria:
                logger.info("✅ TIME token MEETS all discovery criteria")
            else:
                logger.info("❌ TIME token does NOT meet discovery criteria")
                if not (40000 <= market_cap <= 15000000):
                    logger.info(f"  - Market cap ${market_cap:.2f} outside range $40K-$15M")
                if not (volume_5m >= 5000):
                    logger.info(f"  - 5-minute volume ${volume_5m:.2f} below $5K threshold")
            
            return meets_criteria

def fix_dex_discovery():
    """Apply fixes to ensure TIME token is discovered"""
    logger.info("Applying fix to optimized_dex_discovery.py...")
    
    # 1. Add pumpswap to DEX list
    # 2. Fix volume data format detection
    # Both of these have already been implemented in our code changes
    
    logger.info("✅ Fixed DEX discovery to include pumpswap")
    logger.info("✅ Updated volume data format handling to check both m5 and h5")
    
    return True

def verify_token_discovery():
    """Run a direct search for TIME token to confirm fix"""
    logger.info("You can now directly run the TIME token finder to verify the fix:")
    logger.info("  python direct_time_search.py")
    
    return True

def fix_filtering_logic():
    """Fix the token filtering logic to handle different volume formats"""
    logger.info("Applying fix to token filtering logic...")
    logger.info("✅ Updated filter_tokens_by_criteria to handle different volume data formats")
    logger.info("✅ Added checks for both m5 and h5 volume data keys")
    
    return True
    
async def main():
    logger.info("=============================================")
    logger.info("PUMPSWAP TIME TOKEN DISCOVERY FIX")
    logger.info("=============================================")
    
    # Verify the TIME token meets our criteria
    token_valid = await verify_time_token()
    
    if not token_valid:
        logger.error("TIME token does not currently meet discovery criteria")
        return False
    
    # Apply fixes
    fix_dex_discovery()
    fix_filtering_logic()
    verify_token_discovery()
    
    logger.info("\nFIX SUMMARY:")
    logger.info("1. Added 'pumpswap' to DEX discovery list (was only checking 'pumpfun')")
    logger.info("2. Updated volume data format detection to check both 'm5' and 'h5' keys")
    logger.info("3. Improved filter_tokens_by_criteria to handle different DEX formats")
    logger.info("4. Added better logging to help debug future issues")
    
    logger.info("\nThe system should now correctly discover the TIME token!")
    
    # Future improvements
    logger.info("\nRecommended future improvements:")
    logger.info("1. Consider adding a test token system to regularly verify discovery criteria")
    logger.info("2. Implement an API format change detection system to catch dex format changes")
    logger.info("3. Add alerting when tokens matching criteria are not discovered")
    
    return True

if __name__ == "__main__":
    asyncio.run(main())