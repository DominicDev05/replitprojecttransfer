"""
BirdEye Discovery Test Script

This script tests the token discovery functionality using the BirdEye API.
"""

import asyncio
import json
import logging
from datetime import datetime
from birdeye_api import get_recent_tokens, get_newest_tokens, get_token_details, get_token_price_data

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("birdeye_test")

async def test_token_discovery():
    """Test token discovery using BirdEye API"""
    logger.info("Testing token discovery with BirdEye API...")
    
    # Get recent tokens
    logger.info("\n1. Getting recent tokens...")
    recent_tokens = await get_recent_tokens(limit=10)
    
    if not recent_tokens:
        logger.error("❌ Failed to get recent tokens")
    else:
        logger.info(f"✅ Found {len(recent_tokens)} recent tokens")
        for i, token in enumerate(recent_tokens[:3]):  # Show top 3 tokens
            logger.info(f"Token {i+1}: {token.get('name')} ({token.get('symbol')}) - ${token.get('price')}")
    
    # Get newest tokens
    logger.info("\n2. Getting newest tokens (last 48 hours)...")
    newest_tokens = await get_newest_tokens(max_age_hours=48, limit=10)
    
    if not newest_tokens:
        logger.error("❌ Failed to get newest tokens")
    else:
        logger.info(f"✅ Found {len(newest_tokens)} newest tokens")
        for i, token in enumerate(newest_tokens[:3]):  # Show top 3 tokens
            last_trade_time = token.get('last_trade_time', 0)
            if last_trade_time:
                last_trade = datetime.fromtimestamp(last_trade_time).strftime('%Y-%m-%d %H:%M:%S')
            else:
                last_trade = "Unknown"
                
            logger.info(f"Token {i+1}: {token.get('name')} ({token.get('symbol')}) - Last trade: {last_trade}")
    
    # If we found any tokens, test getting details for the first one
    if recent_tokens:
        sample_token = recent_tokens[0]
        token_address = sample_token.get('address')
        
        logger.info(f"\n3. Getting detailed info for {sample_token.get('symbol')} ({token_address})...")
        token_details = await get_token_details(token_address)
        
        if token_details:
            logger.info(f"✅ Successfully retrieved token details")
            logger.info(f"Price: ${token_details.get('price')}")
            logger.info(f"Market Cap: ${token_details.get('mc')}")
            logger.info(f"Volume (24h): ${token_details.get('v24hUSD')}")
        else:
            logger.error("❌ Failed to get token details")
            
        # Test price data
        logger.info(f"\n4. Getting price data for {sample_token.get('symbol')}...")
        price_data = await get_token_price_data(token_address)
        
        if price_data:
            logger.info(f"✅ Successfully retrieved price data")
            logger.info(f"Price: ${price_data.get('price')}")
            logger.info(f"Market Cap: ${price_data.get('marketCap')}")
            logger.info(f"24h Change: {price_data.get('priceChange24h')}%")
        else:
            logger.error("❌ Failed to get price data")

async def main():
    """Main function"""
    await test_token_discovery()

if __name__ == "__main__":
    asyncio.run(main())