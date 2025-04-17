"""
Test Jupiter API

This script tests connectivity to the Jupiter API for Solana token data.
Jupiter is a major Solana DEX aggregator, which can be a good alternative 
source for token discovery.
"""

import json
import asyncio
import aiohttp
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('test_jupiter_api')

# Jupiter API endpoints
JUPITER_BASE_URL = 'https://price.jup.ag'
JUPITER_V6_URL = 'https://quote-api.jup.ag/v6'

async def test_token_list():
    """Test the Jupiter token list API"""
    endpoint = '/v4/tokens'
    url = f"{JUPITER_BASE_URL}{endpoint}"
    
    logger.info(f"Testing Jupiter token list API: {url}")
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                status = response.status
                logger.info(f"Response status: {status}")
                
                if status == 200:
                    data = await response.json()
                    token_count = len(data.get('tokens', []))
                    logger.info(f"SUCCESS! Retrieved {token_count} tokens")
                    
                    # Print a few example tokens
                    for token in data.get('tokens', [])[:3]:
                        logger.info(f"Token: {token.get('symbol')} ({token.get('name')}) - {token.get('address')}")
                    
                    return True
                else:
                    text = await response.text()
                    logger.error(f"API error: {status} - {text[:500]}")
                    return False
    except Exception as e:
        logger.error(f"Error testing Jupiter token list: {e}")
        return False

async def test_price_api():
    """Test the Jupiter price API"""
    # SOL address
    sol_address = 'So11111111111111111111111111111111111111112'
    # USDC address
    usdc_address = 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v'
    
    endpoint = f'/price?id={sol_address}&vsToken={usdc_address}'
    url = f"{JUPITER_BASE_URL}{endpoint}"
    
    logger.info(f"Testing Jupiter price API: {url}")
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                status = response.status
                logger.info(f"Response status: {status}")
                
                if status == 200:
                    data = await response.json()
                    logger.info(f"SUCCESS! SOL price: {data}")
                    return True
                else:
                    text = await response.text()
                    logger.error(f"API error: {status} - {text[:500]}")
                    return False
    except Exception as e:
        logger.error(f"Error testing Jupiter price API: {e}")
        return False

async def test_swap_quote():
    """Test the Jupiter swap quote API"""
    # Example quote request for SOL to USDC
    sol_address = 'So11111111111111111111111111111111111111112'
    usdc_address = 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v'
    
    endpoint = '/quote'
    url = f"{JUPITER_V6_URL}{endpoint}"
    
    params = {
        "inputMint": sol_address,
        "outputMint": usdc_address,
        "amount": "100000000",  # 0.1 SOL (lamports)
        "slippageBps": 50,
    }
    
    logger.info(f"Testing Jupiter swap quote API: {url}")
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params) as response:
                status = response.status
                logger.info(f"Response status: {status}")
                
                if status == 200:
                    data = await response.json()
                    logger.info(f"SUCCESS! Swap quote received")
                    logger.info(f"Input amount: {data.get('inputAmount')}")
                    logger.info(f"Output amount: {data.get('outputAmount')}")
                    logger.info(f"Price impact: {data.get('priceImpactPct')}%")
                    return True
                else:
                    text = await response.text()
                    logger.error(f"API error: {status} - {text[:500]}")
                    return False
    except Exception as e:
        logger.error(f"Error testing Jupiter swap quote API: {e}")
        return False

async def test_market_data():
    """Test retrieving market data from Jupiter"""
    # Test a known market pair (SOL-USDC)
    endpoint = '/v4/market-depth'
    url = f"{JUPITER_BASE_URL}{endpoint}"
    
    params = {
        "ids": "So11111111111111111111111111111111111111112-EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
    }
    
    logger.info(f"Testing Jupiter market depth API: {url}")
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params) as response:
                status = response.status
                logger.info(f"Response status: {status}")
                
                if status == 200:
                    data = await response.json()
                    logger.info(f"SUCCESS! Market depth data received")
                    return True
                else:
                    text = await response.text()
                    logger.error(f"API error: {status} - {text[:500]}")
                    return False
    except Exception as e:
        logger.error(f"Error testing Jupiter market depth API: {e}")
        return False

async def main():
    """Run all Jupiter API tests"""
    tests = [
        ("Jupiter Token List API", test_token_list),
        ("Jupiter Price API", test_price_api),
        ("Jupiter Swap Quote API", test_swap_quote),
        ("Jupiter Market Data API", test_market_data)
    ]
    
    success_count = 0
    
    for test_name, test_func in tests:
        logger.info(f"\n===== Testing {test_name} =====")
        result = await test_func()
        if result:
            success_count += 1
            logger.info(f"✅ {test_name} test PASSED")
        else:
            logger.error(f"❌ {test_name} test FAILED")
    
    logger.info(f"\n===== Test Summary =====")
    logger.info(f"Passed: {success_count}/{len(tests)} tests")
    
    if success_count == len(tests):
        logger.info("🎉 All Jupiter API tests PASSED!")
    else:
        logger.warning(f"⚠️ {len(tests) - success_count} Jupiter API tests FAILED")

if __name__ == "__main__":
    asyncio.run(main())