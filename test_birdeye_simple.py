#!/usr/bin/env python3
"""
Simple BirdEye API Test

This script tests the BirdEye API with the working endpoints from enhanced_birdeye_fixed.py
"""

import os
import asyncio
import aiohttp
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Get API key from environment
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "")
if not BIRDEYE_API_KEY:
    logger.error("BIRDEYE_API_KEY environment variable not set")
    raise ValueError("BIRDEYE_API_KEY environment variable is required")

# BirdEye API endpoints from enhanced_birdeye_fixed.py
BASE_URL = "https://public-api.birdeye.so"
NEWEST_TOKENS_ENDPOINT = "/v2/tokens/solana/new"  # Alternative endpoint
FALLBACK_TOKENS_ENDPOINT = "/public/multi_chain/tokens"  # Fallback endpoint
TOKEN_INFO_ENDPOINT = "/defi/price"

async def test_token_list():
    """Test the token list endpoint"""
    logger.info(f"Testing token list endpoint: {BASE_URL}{NEWEST_TOKENS_ENDPOINT}")
    
    headers = {
        "X-API-KEY": BIRDEYE_API_KEY,
        "accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Origin": "https://birdeye.so",
        "Referer": "https://birdeye.so/"
    }
    
    params = {
        "chain": "solana",
        "limit": 10
    }
    
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(
                f"{BASE_URL}{NEWEST_TOKENS_ENDPOINT}",
                headers=headers,
                params=params,
                timeout=20
            ) as response:
                status = response.status
                logger.info(f"Response status: {status}")
                
                if status == 200:
                    data = await response.json()
                    if isinstance(data, dict) and 'data' in data:
                        tokens = data['data']
                        if isinstance(tokens, list):
                            logger.info(f"✅ Successfully retrieved {len(tokens)} tokens")
                            # Show the first few tokens
                            for i, token in enumerate(tokens[:3]):
                                logger.info(f"Token {i+1}: {token.get('symbol', 'Unknown')} - {token.get('address', 'Unknown')}")
                            return True
                        else:
                            logger.error(f"Unexpected tokens format: {type(tokens)}")
                    else:
                        logger.error(f"Unexpected response format: {data.keys() if isinstance(data, dict) else type(data)}")
                else:
                    error_text = await response.text()
                    logger.error(f"Error response: {error_text[:200]}")
                    
                return False
                
        except Exception as e:
            logger.error(f"Error: {str(e)}")
            return False

async def test_token_price(token_address="DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"):  # BONK
    """Test the token price endpoint"""
    logger.info(f"Testing token price endpoint: {BASE_URL}{TOKEN_INFO_ENDPOINT}")
    
    headers = {
        "X-API-KEY": BIRDEYE_API_KEY,
        "accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Origin": "https://birdeye.so",
        "Referer": "https://birdeye.so/"
    }
    
    params = {
        "address": token_address,
        "chain": "solana"
    }
    
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(
                f"{BASE_URL}{TOKEN_INFO_ENDPOINT}",
                headers=headers,
                params=params,
                timeout=20
            ) as response:
                status = response.status
                logger.info(f"Response status: {status}")
                
                if status == 200:
                    data = await response.json()
                    logger.info(f"Response data: {data}")
                    
                    if isinstance(data, dict) and 'data' in data:
                        token_info = data['data']
                        if isinstance(token_info, dict):
                            price = token_info.get('value')
                            logger.info(f"✅ Successfully retrieved price for {token_address}: ${price}")
                            return True
                        else:
                            logger.error(f"Unexpected token info format: {type(token_info)}")
                    else:
                        logger.error(f"Unexpected response format: {data.keys() if isinstance(data, dict) else type(data)}")
                else:
                    error_text = await response.text()
                    logger.error(f"Error response: {error_text[:200]}")
                    
                return False
                
        except Exception as e:
            logger.error(f"Error: {str(e)}")
            return False

async def main():
    """Main function"""
    logger.info("Starting BirdEye API tests")
    
    # Test token list
    token_list_success = await test_token_list()
    if token_list_success:
        logger.info("✅ Token list test succeeded!")
    else:
        logger.error("❌ Token list test failed")
    
    # Add a delay between tests
    await asyncio.sleep(3)
    
    # Test token price
    token_price_success = await test_token_price()
    if token_price_success:
        logger.info("✅ Token price test succeeded!")
    else:
        logger.error("❌ Token price test failed")
    
    if token_list_success and token_price_success:
        logger.info("🎉 All tests passed!")
    else:
        logger.error("⚠️ Some tests failed")
    
if __name__ == "__main__":
    asyncio.run(main())