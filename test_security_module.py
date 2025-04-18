#!/usr/bin/env python3
"""
Test the security verification module with real token data from DexScreener.
"""

import asyncio
import requests
import json
import logging
import os
import sys
import dotenv

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("security_test")

# Load environment variables
dotenv.load_dotenv()

# Check if we have a token address to test with
if len(sys.argv) > 1:
    TOKEN_ADDRESS = sys.argv[1]
else:
    # Default to a known Solana memecoin
    TOKEN_ADDRESS = "7dGEYMPsAVxJY3qQJaCHwLPkCCx9SSE52H4k1wF617uE"  # BRRR token

# Import security verification module
try:
    from security_verification import check_contract_verification, check_liquidity_lock, check_token_distribution
    logger.info("Successfully imported security verification module")
except ImportError as e:
    logger.error(f"Error importing security verification module: {str(e)}")
    sys.exit(1)

async def test_security_checks():
    """Test security verification functions with a real token"""
    logger.info(f"Testing security verification for token: {TOKEN_ADDRESS}")
    
    # 1. Test contract verification
    logger.info("Testing contract verification...")
    contract_result = await check_contract_verification(TOKEN_ADDRESS)
    
    logger.info(f"Contract verification result:")
    logger.info(f"  Verified: {contract_result.get('verified', False)}")
    logger.info(f"  Source: {contract_result.get('source', 'unknown')}")
    
    # 2. Test liquidity lock check
    logger.info("\nTesting liquidity lock check...")
    lock_result = await check_liquidity_lock(TOKEN_ADDRESS)
    
    logger.info(f"Liquidity lock result:")
    logger.info(f"  Locked: {lock_result.get('locked', False)}")
    logger.info(f"  Lock percentage: {lock_result.get('lock_percentage', 0)}%")
    logger.info(f"  Lock days: {lock_result.get('lock_time_days', 0)}")
    logger.info(f"  Platform: {lock_result.get('lock_platform', 'unknown')}")
    logger.info(f"  Source: {lock_result.get('source', 'unknown')}")
    
    # 3. Test token distribution
    logger.info("\nTesting token distribution check...")
    distribution_result = await check_token_distribution(TOKEN_ADDRESS)
    
    logger.info(f"Token distribution result:")
    logger.info(f"  Top holder: {distribution_result.get('top_holder_percentage', 0)}%")
    logger.info(f"  Top 10 holders: {distribution_result.get('top_10_holders_percentage', 0)}%")
    logger.info(f"  Total holders: {distribution_result.get('total_holders', 0)}")
    logger.info(f"  High concentration: {distribution_result.get('high_concentration', True)}")
    logger.info(f"  Source: {distribution_result.get('source', 'unknown')}")
    
    # 4. Get token metadata
    logger.info("\nGetting token metadata from DexScreener...")
    try:
        pair_url = f"https://api.dexscreener.com/latest/dex/tokens/{TOKEN_ADDRESS}"
        response = requests.get(pair_url, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            pairs = data.get("pairs", [])
            
            if pairs and len(pairs) > 0:
                pair = pairs[0]
                logger.info(f"Token metadata:")
                logger.info(f"  Symbol: {pair.get('baseToken', {}).get('symbol', 'unknown')}")
                logger.info(f"  Name: {pair.get('baseToken', {}).get('name', 'unknown')}")
                logger.info(f"  Price: ${pair.get('priceUsd', 'unknown')}")
                logger.info(f"  Liquidity: ${pair.get('liquidity', {}).get('usd', 0)}")
                logger.info(f"  24h Volume: ${pair.get('volume', {}).get('h24', 0)}")
                
                # Try to get tax info if available
                if "tax" in pair:
                    tax = pair.get("tax", {})
                    logger.info(f"  Buy tax: {float(tax.get('buyTax', 0)) * 100}%")
                    logger.info(f"  Sell tax: {float(tax.get('sellTax', 0)) * 100}%")
                
                # Try to get timestamp
                if "pairCreatedAt" in pair:
                    import datetime
                    timestamp = int(pair.get("pairCreatedAt", 0)) / 1000
                    date_str = datetime.datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')
                    logger.info(f"  Created: {date_str}")
            else:
                logger.warning("No pair data found")
        else:
            logger.warning(f"Error getting token metadata: {response.status_code}")
    except Exception as e:
        logger.error(f"Exception getting token metadata: {str(e)}")
    
    logger.info("\nSecurity verification test completed")

if __name__ == "__main__":
    asyncio.run(test_security_checks())