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
# Token list endpoints to try
NEWEST_TOKENS_ENDPOINT = "/v2/tokens/solana/new"  # Alternative endpoint
FALLBACK_TOKENS_ENDPOINT = "/public/multi_chain/tokens"  # Fallback endpoint
TRENDING_ENDPOINT = "/defi/get_trending_pairs"  # Trending pairs endpoint
# Token price endpoint (confirmed working)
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
    
    # Try the primary endpoint first
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(
                f"{BASE_URL}{NEWEST_TOKENS_ENDPOINT}",
                headers=headers,
                params=params,
                timeout=aiohttp.ClientTimeout(total=20)
            ) as response:
                status = response.status
                logger.info(f"Response status: {status}")
                
                if status == 200:
                    data = await response.json()
                    if isinstance(data, dict) and 'data' in data:
                        tokens = data['data']
                        if isinstance(tokens, list):
                            logger.info(f"✅ Successfully retrieved {len(tokens)} tokens from primary endpoint")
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
                    logger.info("Primary endpoint failed, trying fallback endpoint...")
                    
                    # Try fallback endpoint
                    return await test_token_list_fallback(session, headers)
                
        except Exception as e:
            logger.error(f"Error: {str(e)}")
            logger.info("Primary endpoint failed with exception, trying fallback endpoint...")
            # Try fallback endpoint
            return await test_token_list_fallback(session, headers)
    
    return False

async def test_token_list_fallback(session, headers):
    """Test the fallback token list endpoint"""
    logger.info(f"Testing fallback token list endpoint: {BASE_URL}{FALLBACK_TOKENS_ENDPOINT}")
    
    params = {
        "chain": "solana",
        "limit": 10,
        "sort": "new"  # Sort by newest first
    }
    
    try:
        async with session.get(
            f"{BASE_URL}{FALLBACK_TOKENS_ENDPOINT}",
            headers=headers,
            params=params,
            timeout=aiohttp.ClientTimeout(total=20)
        ) as response:
            status = response.status
            logger.info(f"Fallback response status: {status}")
            
            if status == 200:
                data = await response.json()
                if isinstance(data, dict) and 'data' in data:
                    tokens = data['data']
                    if isinstance(tokens, list):
                        logger.info(f"✅ Successfully retrieved {len(tokens)} tokens from fallback endpoint")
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
                logger.error(f"Fallback error response: {error_text[:200]}")
                logger.info("Fallback endpoint failed, trying trending pairs endpoint...")
                return await test_trending_pairs(session, headers)
            
    except Exception as e:
        logger.error(f"Fallback endpoint error: {str(e)}")
        logger.info("Fallback endpoint failed with exception, trying trending pairs endpoint...")
        return await test_trending_pairs(session, headers)
    
    return False

async def test_trending_pairs(session, headers):
    """Test the trending pairs endpoint"""
    logger.info(f"Testing trending pairs endpoint: {BASE_URL}{TRENDING_ENDPOINT}")
    
    params = {
        "chain": "solana"
    }
    
    try:
        async with session.get(
            f"{BASE_URL}{TRENDING_ENDPOINT}",
            headers=headers,
            params=params,
            timeout=aiohttp.ClientTimeout(total=20)
        ) as response:
            status = response.status
            logger.info(f"Trending pairs response status: {status}")
            
            if status == 200:
                data = await response.json()
                logger.info(f"Response data structure: {list(data.keys()) if isinstance(data, dict) else type(data)}")
                
                if isinstance(data, dict) and 'data' in data:
                    pairs = data['data']
                    if isinstance(pairs, list):
                        logger.info(f"✅ Successfully retrieved {len(pairs)} trending pairs")
                        # Show the first few pairs
                        for i, pair in enumerate(pairs[:3]):
                            if isinstance(pair, dict):
                                logger.info(f"Pair {i+1}: {pair.get('symbol', 'Unknown')} - {pair.get('address', 'Unknown')}")
                            else:
                                logger.info(f"Pair {i+1}: {pair}")
                        return True
                    else:
                        logger.error(f"Unexpected pairs format: {type(pairs)}")
                else:
                    logger.error(f"Unexpected response format: {data.keys() if isinstance(data, dict) else type(data)}")
            else:
                error_text = await response.text()
                logger.error(f"Trending pairs error response: {error_text[:200]}")
            
            return False
            
    except Exception as e:
        logger.error(f"Trending pairs endpoint error: {str(e)}")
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
                timeout=aiohttp.ClientTimeout(total=20)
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