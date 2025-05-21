"""
Test script for the BirdEye token discovery module.

This script tests the token discovery functionality with real DEX data.
"""

import os
import json
import asyncio
import logging
from datetime import datetime
from birdeye_discovery import TokenDiscovery, BirdEyeAPIClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('test_discovery')

async def test_get_recently_added_pairs():
    """Test fetching recently added pairs from BirdEye API"""
    logger.info("Testing get_recently_added_pairs...")
    
    api_key = os.environ.get('BIRDEYE_API_KEY', '5c7065736ea347cc930b7e5918384782')
    client = BirdEyeAPIClient(api_key)
    
    try:
        pairs = await client.get_recently_added_pairs(limit=10)
        logger.info(f"Successfully retrieved {len(pairs)} recently added pairs")
        
        if pairs:
            # Print some details about the first pair
            first_pair = pairs[0]
            logger.info(f"First pair: {first_pair.get('pairAddress')}")
            logger.info(f"  Token0: {first_pair.get('token0Symbol')} ({first_pair.get('token0Address')})")
            logger.info(f"  Token1: {first_pair.get('token1Symbol')} ({first_pair.get('token1Address')})")
            logger.info(f"  Liquidity: ${first_pair.get('liquidity'):,.2f}")
            logger.info(f"  Timestamp: {datetime.fromtimestamp(first_pair.get('timestamp', 0) / 1000)}")
        else:
            logger.warning("No pairs returned from API")
    except Exception as e:
        logger.error(f"Error in test_get_recently_added_pairs: {e}")
        raise
    finally:
        await client.close()

async def test_get_token_info():
    """Test fetching token information from BirdEye API"""
    logger.info("Testing get_token_info...")
    
    # Example token addresses (SOL and USDC)
    token_addresses = [
        "So11111111111111111111111111111111111111112",  # SOL
        "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"  # USDC
    ]
    
    api_key = os.environ.get('BIRDEYE_API_KEY', '5c7065736ea347cc930b7e5918384782')
    client = BirdEyeAPIClient(api_key)
    
    try:
        for token_address in token_addresses:
            token_info = await client.get_token_info(token_address)
            
            if token_info:
                logger.info(f"Token info for {token_address}:")
                logger.info(f"  Name: {token_info.get('name')}")
                logger.info(f"  Symbol: {token_info.get('symbol')}")
                logger.info(f"  Decimals: {token_info.get('decimals')}")
                logger.info(f"  Supply: {token_info.get('supply'):,.0f}")
                logger.info(f"  Created: {datetime.fromtimestamp(token_info.get('createdTime', 0) / 1000)}")
            else:
                logger.warning(f"No info returned for token {token_address}")
    except Exception as e:
        logger.error(f"Error in test_get_token_info: {e}")
        raise
    finally:
        await client.close()

async def test_token_discovery():
    """Test the complete token discovery process"""
    logger.info("Testing token discovery process...")
    
    discovery = TokenDiscovery()
    
    try:
        # Discover tokens
        tokens = await discovery.discover_tokens()
        
        logger.info(f"Token discovery complete. Found {len(tokens)} tokens")
        
        if tokens:
            # Write tokens to file
            with open('test_discovered_tokens.json', 'w') as f:
                json.dump(tokens, f, indent=2)
            
            # Print some details about the discovered tokens
            for i, token in enumerate(tokens[:5]):  # Print details for up to 5 tokens
                logger.info(f"Token {i+1}: {token['symbol']} ({token['name']})")
                logger.info(f"  Address: {token['address']}")
                logger.info(f"  Market Cap: ${token['market_cap']:,.2f}")
                logger.info(f"  Liquidity: ${token['liquidity_usd']:,.2f}")
                logger.info(f"  Price: ${token['price_usd']:.10f}")
                logger.info(f"  Volume 24h: ${token['volume_24h']:,.2f}")
                logger.info(f"  Holders: {token['holders_count']:,}")
                logger.info(f"  Top Holder: {token['top_holder_percentage']:.2f}%")
            
            if len(tokens) > 5:
                logger.info(f"... and {len(tokens) - 5} more tokens. See test_discovered_tokens.json for full details")
        else:
            logger.warning("No tokens were discovered")
    except Exception as e:
        logger.error(f"Error in test_token_discovery: {e}")
        raise
    finally:
        await discovery.close()

async def test_token_market_info():
    """Test fetching market information for tokens"""
    logger.info("Testing get_token_market_info...")
    
    # Example token addresses (SOL and USDC)
    token_addresses = [
        "So11111111111111111111111111111111111111112",  # SOL
        "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"  # USDC
    ]
    
    api_key = os.environ.get('BIRDEYE_API_KEY', '5c7065736ea347cc930b7e5918384782')
    client = BirdEyeAPIClient(api_key)
    
    try:
        for token_address in token_addresses:
            market_info = await client.get_token_market_info(token_address)
            
            if market_info:
                logger.info(f"Market info for {token_address}:")
                logger.info(f"  Market Cap: ${market_info.get('marketCap', 0):,.2f}")
                logger.info(f"  Liquidity: ${market_info.get('liquidity', 0):,.2f}")
                logger.info(f"  Volume 24h: ${market_info.get('volume', {}).get('h24', 0):,.2f}")
                logger.info(f"  Volume 7d: ${market_info.get('volume', {}).get('d7', 0):,.2f}")
            else:
                logger.warning(f"No market info returned for token {token_address}")
    except Exception as e:
        logger.error(f"Error in test_token_market_info: {e}")
        raise
    finally:
        await client.close()

async def test_token_price():
    """Test fetching price information for tokens"""
    logger.info("Testing get_token_price...")
    
    # Example token addresses (SOL and USDC)
    token_addresses = [
        "So11111111111111111111111111111111111111112",  # SOL
        "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"  # USDC
    ]
    
    api_key = os.environ.get('BIRDEYE_API_KEY', '5c7065736ea347cc930b7e5918384782')
    client = BirdEyeAPIClient(api_key)
    
    try:
        for token_address in token_addresses:
            price_info = await client.get_token_price(token_address)
            
            if price_info:
                logger.info(f"Price info for {token_address}:")
                logger.info(f"  Price: ${price_info.get('value', 0):,.10f}")
                logger.info(f"  Change 24h: {price_info.get('priceChange', {}).get('h24', 0):.2f}%")
                logger.info(f"  Change 7d: {price_info.get('priceChange', {}).get('d7', 0):.2f}%")
            else:
                logger.warning(f"No price info returned for token {token_address}")
    except Exception as e:
        logger.error(f"Error in test_token_price: {e}")
        raise
    finally:
        await client.close()

async def test_token_holders():
    """Test fetching holder information for tokens"""
    logger.info("Testing get_token_holders...")
    
    # Example token addresses (SOL and USDC)
    token_addresses = [
        "So11111111111111111111111111111111111111112",  # SOL
        "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"  # USDC
    ]
    
    api_key = os.environ.get('BIRDEYE_API_KEY', '5c7065736ea347cc930b7e5918384782')
    client = BirdEyeAPIClient(api_key)
    
    try:
        for token_address in token_addresses:
            holders = await client.get_token_holders(token_address, limit=5)
            
            if holders:
                logger.info(f"Top 5 holders for {token_address}:")
                total_supply = (await client.get_token_info(token_address)).get('supply', 0)
                
                for i, holder in enumerate(holders):
                    owner_address = holder.get('owner', {}).get('address', 'Unknown')
                    amount = holder.get('owner', {}).get('amount', 0)
                    percentage = (amount / total_supply * 100) if total_supply > 0 else 0
                    
                    logger.info(f"  Holder {i+1}: {owner_address[:10]}...{owner_address[-5:]}")
                    logger.info(f"    Amount: {amount:,.0f} ({percentage:.2f}%)")
            else:
                logger.warning(f"No holders returned for token {token_address}")
    except Exception as e:
        logger.error(f"Error in test_token_holders: {e}")
        raise
    finally:
        await client.close()

async def run_tests():
    """Run all tests"""
    try:
        logger.info("Starting BirdEye API and token discovery tests...")
        
        # Test API functions individually
        await test_get_recently_added_pairs()
        await test_get_token_info()
        await test_token_market_info()
        await test_token_price()
        await test_token_holders()
        
        # Test complete discovery process
        await test_token_discovery()
        
        logger.info("All tests completed successfully")
    except Exception as e:
        logger.error(f"Test suite failed: {e}")

if __name__ == "__main__":
    asyncio.run(run_tests())