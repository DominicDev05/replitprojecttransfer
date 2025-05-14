#!/usr/bin/env python3
import asyncio
import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('debug_token_data')

async def check_dexscreener_response():
    """Check raw DexScreener API response quality for a known token."""
    import aiohttp
    
    logger.info("Testing DexScreener API with known tokens...")
    
    # Try known tokens to see if the API returns full data
    test_tokens = ["bonk", "wif", "wen"]
    
    async with aiohttp.ClientSession() as session:
        for token in test_tokens:
            logger.info(f"Fetching DexScreener data for '{token}'...")
            url = f"https://api.dexscreener.io/latest/dex/search?q={token}"
            
            try:
                async with session.get(url, timeout=15) as response:
                    if response.status == 200:
                        data = await response.json()
                        pairs = data.get("pairs", [])
                        
                        if not pairs:
                            logger.warning(f"No pairs found for '{token}'")
                            continue
                            
                        # Take first 3 pairs for analysis
                        sample_pairs = pairs[:3]
                        for i, pair in enumerate(sample_pairs):
                            logger.info(f"Sample pair {i+1} for '{token}':")
                            
                            # Check for key data points
                            token_address = pair.get("baseToken", {}).get("address")
                            market_cap = pair.get("fdv")
                            liquidity = pair.get("liquidity", {}).get("usd")
                            volume_5m = pair.get("volume", {}).get("m5")
                            volume_h1 = pair.get("volume", {}).get("h1")
                            timestamp = pair.get("pairCreatedAt")
                            
                            if timestamp:
                                try:
                                    created_at = datetime.fromtimestamp(timestamp / 1000)
                                    age_hours = (datetime.now() - created_at).total_seconds() / 3600
                                    logger.info(f"  Token Age: {age_hours:.2f} hours ({created_at})")
                                except Exception as e:
                                    logger.error(f"  Error calculating age: {e}")
                            else:
                                logger.warning("  No creation timestamp found!")
                            
                            logger.info(f"  Token Address: {token_address}")
                            logger.info(f"  Market Cap: {market_cap}")
                            logger.info(f"  Liquidity: {liquidity}")
                            logger.info(f"  Volume (5m): {volume_5m}")
                            logger.info(f"  Volume (1h): {volume_h1}")
                            
                            # Check if all required fields are present for filtering
                            missing_fields = []
                            if not market_cap:
                                missing_fields.append("market_cap")
                            if not timestamp:
                                missing_fields.append("creation_timestamp")
                            if not volume_5m:
                                missing_fields.append("volume_5m")
                            
                            if missing_fields:
                                logger.warning(f"  Missing required fields: {', '.join(missing_fields)}")
                            else:
                                logger.info("  All required fields present for filtering!")
                            
                    else:
                        logger.error(f"DexScreener API returned status {response.status} for '{token}'")
            except Exception as e:
                logger.error(f"Error fetching DexScreener data for '{token}': {e}")

async def check_birdeye_response():
    """Check raw BirdEye API response quality for specific tokens."""
    import aiohttp
    from os import environ
    
    birdeye_api_key = environ.get("BIRDEYE_API_KEY")
    if not birdeye_api_key:
        logger.error("BIRDEYE_API_KEY not found in environment variables!")
        return
    
    logger.info("Testing BirdEye API with known tokens...")
    
    # Try known tokens to see if the API returns full data
    test_tokens = ["4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R", "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"]
    
    headers = {
        "X-API-KEY": birdeye_api_key,
        "Accept": "application/json",
    }
    
    async with aiohttp.ClientSession() as session:
        # Test token price endpoint
        for token_address in test_tokens:
            logger.info(f"Fetching BirdEye price data for '{token_address}'...")
            url = f"https://public-api.birdeye.so/public/price?address={token_address}"
            
            try:
                async with session.get(url, headers=headers, timeout=15) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data.get("success"):
                            price = data.get("data", {}).get("value")
                            logger.info(f"  Price: {price}")
                        else:
                            logger.warning(f"  API returned success=false: {data}")
                    else:
                        logger.error(f"  BirdEye API returned status {response.status}")
                        try:
                            error_text = await response.text()
                            logger.error(f"  Error response: {error_text}")
                        except:
                            pass
            except Exception as e:
                logger.error(f"Error fetching BirdEye price data: {e}")

async def check_fallback_adapter():
    """Check how the API fallback adapter is handling requests."""
    logger.info("Skipping API fallback adapter check (import issue)")

async def check_token_data_quality():
    """Check if tokens found through normal pipeline have complete data."""
    from optimized_dex_discovery import OptimizedDexDiscovery
    
    logger.info("Testing token data quality for DexScreener discovery...")
    
    # Initialize the optimized DEX discovery client
    dex_discovery = OptimizedDexDiscovery()
    
    try:
        # Try to find tokens with very relaxed criteria to see what data is available
        logger.info("Searching for tokens with relaxed criteria...")
        
        # Extremely relaxed criteria to catch anything
        tokens = await dex_discovery.find_new_tokens_with_criteria(
            max_age_hours=120,  # 5 days
            min_market_cap=1,   # $1
            max_market_cap=1000000000,  # $1B
            min_volume_5m=1,    # $1
        )
        
        logger.info(f"Found {len(tokens)} tokens with relaxed criteria")
        
        if tokens:
            logger.info("Sample token data:")
            for i, token in enumerate(tokens[:3]):
                logger.info(f"Token {i+1}:")
                logger.info(f"  Name: {token.get('name')}")
                logger.info(f"  Symbol: {token.get('symbol')}")
                logger.info(f"  Address: {token.get('address')}")
                logger.info(f"  Market Cap: {token.get('market_cap')}")
                logger.info(f"  Volume (5m): {token.get('volume_5m')}")
                logger.info(f"  Age (hours): {token.get('age_hours')}")
                
                # Check for missing fields
                required_fields = ['name', 'symbol', 'address', 'market_cap', 'volume_5m', 'age_hours']
                missing = [field for field in required_fields if field not in token or token[field] is None]
                
                if missing:
                    logger.warning(f"  Missing fields: {', '.join(missing)}")
                else:
                    logger.info("  All required fields present!")
        else:
            logger.warning("No tokens found even with relaxed criteria - possible API or data issue")
    except Exception as e:
        logger.error(f"Error testing token data quality: {e}")
    finally:
        await dex_discovery.close()

async def main():
    logger.info("Starting token data quality checks...")
    
    # First check raw API responses for data quality
    await check_dexscreener_response()
    await check_birdeye_response()
    
    # Then check if our system is properly processing data
    await check_fallback_adapter()
    await check_token_data_quality()
    
    logger.info("Token data quality checks complete")

if __name__ == "__main__":
    asyncio.run(main())