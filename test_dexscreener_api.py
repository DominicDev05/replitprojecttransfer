"""
Test DexScreener API Endpoints

This script directly tests DexScreener API endpoints with various parameters
to identify which endpoints and search terms work reliably.
"""

import asyncio
import aiohttp
import json
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("dexscreener_test")

# Base URL
DEXSCREENER_BASE = "https://api.dexscreener.com/latest/dex"

# Test endpoints
ENDPOINTS = [
    f"{DEXSCREENER_BASE}/search?q=",            # Search endpoint
    f"{DEXSCREENER_BASE}/pairs/solana/",        # Specific pair endpoint
    f"{DEXSCREENER_BASE}/tokens/solana/",       # Token endpoint
    f"{DEXSCREENER_BASE}/pairs/solana/recent",  # Recent pairs endpoint
]

# Test search terms
SEARCH_TERMS = [
    "sol",
    "bonk",
    "wen",
    "doge",
    "pepe",
    "wof",
    "wojak",
    "meme",
    "cat",
    "dog",
    "moon"
]

# Sample tokens to test by address
TOKEN_ADDRESSES = [
    "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU",  # BONK
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
    "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So",   # mSOL
    "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",  # BONK
]


async def test_endpoint(session, url, name=None):
    """
    Test a specific endpoint
    
    Args:
        session: aiohttp.ClientSession
        url: URL to test
        name: Name for the test (optional)
        
    Returns:
        tuple: (success, data)
    """
    try:
        logger.info(f"Testing endpoint: {url}")
        async with session.get(url, timeout=10) as response:
            if response.status == 200:
                data = await response.json()
                
                # Describe what we got
                if isinstance(data, dict):
                    if "pairs" in data and isinstance(data["pairs"], list):
                        logger.info(f"✓ Success! Found {len(data['pairs'])} pairs")
                        
                        # Show sample result
                        if len(data["pairs"]) > 0:
                            pair = data["pairs"][0]
                            base_token = pair.get("baseToken", {})
                            quote_token = pair.get("quoteToken", {})
                            price_usd = pair.get("priceUsd", "N/A")
                            
                            logger.info(f"  Sample: {base_token.get('symbol', 'N/A')}/{quote_token.get('symbol', 'N/A')} - ${price_usd}")
                            
                        return True, data
                    else:
                        keys = list(data.keys())
                        logger.info(f"✓ Success! Response has keys: {keys}")
                        return True, data
                elif isinstance(data, list):
                    logger.info(f"✓ Success! Got list with {len(data)} items")
                    return True, data
                else:
                    logger.info(f"✓ Success! Got response of type {type(data)}")
                    return True, data
            else:
                logger.error(f"✗ Error status {response.status} for {url}")
                try:
                    error_text = await response.text()
                    logger.error(f"  Error details: {error_text[:200]}")
                except:
                    pass
                return False, None
    except Exception as e:
        logger.error(f"✗ Exception testing {url}: {str(e)}")
        return False, None


async def test_search_terms(session):
    """Test all search terms"""
    logger.info("\n=== Testing Search Terms ===")
    results = {}
    
    for term in SEARCH_TERMS:
        url = f"{DEXSCREENER_BASE}/search?q={term}"
        success, data = await test_endpoint(session, url, f"Search '{term}'")
        
        results[term] = {
            "success": success,
            "count": len(data.get("pairs", [])) if success and isinstance(data, dict) and "pairs" in data else 0
        }
        
        # Prevent rate limiting
        await asyncio.sleep(2)
    
    # Report results
    logger.info("\nSearch Term Results:")
    for term, result in results.items():
        status = "✓" if result["success"] and result["count"] > 0 else "✗"
        logger.info(f"  {status} {term}: {'Success' if result['success'] else 'Failed'} ({result['count']} pairs)")
    
    # Recommend best terms
    working_terms = [term for term, result in results.items() if result["success"] and result["count"] > 0]
    if working_terms:
        logger.info(f"\nRecommended search terms: {', '.join(working_terms)}")
    else:
        logger.warning("No working search terms found")


async def test_token_addresses(session):
    """Test token addresses"""
    logger.info("\n=== Testing Token Addresses ===")
    results = {}
    
    for address in TOKEN_ADDRESSES:
        url = f"{DEXSCREENER_BASE}/tokens/solana/{address}"
        success, data = await test_endpoint(session, url, f"Token {address}")
        
        results[address] = {
            "success": success,
            "count": len(data.get("pairs", [])) if success and isinstance(data, dict) and "pairs" in data else 0
        }
        
        # Prevent rate limiting
        await asyncio.sleep(2)
    
    # Report results
    logger.info("\nToken Address Results:")
    for address, result in results.items():
        status = "✓" if result["success"] and result["count"] > 0 else "✗"
        logger.info(f"  {status} {address}: {'Success' if result['success'] else 'Failed'} ({result['count']} pairs)")


async def test_recent_pairs(session):
    """Test recent pairs endpoint"""
    logger.info("\n=== Testing Recent Pairs Endpoint ===")
    url = f"{DEXSCREENER_BASE}/pairs/solana/recent"
    success, data = await test_endpoint(session, url, "Recent pairs")
    
    if success and isinstance(data, dict) and "pairs" in data:
        logger.info(f"✓ Recent pairs endpoint working! {len(data['pairs'])} pairs found")
        
        # Show most recent pairs
        if len(data["pairs"]) > 0:
            logger.info("\nMost recent pairs:")
            for i, pair in enumerate(data["pairs"][:5]):
                base_token = pair.get("baseToken", {})
                quote_token = pair.get("quoteToken", {})
                price_usd = pair.get("priceUsd", "N/A")
                
                logger.info(f"  {i+1}. {base_token.get('symbol', 'N/A')}/{quote_token.get('symbol', 'N/A')} - ${price_usd}")
    else:
        logger.error("✗ Recent pairs endpoint not working")


async def main():
    """Run all tests"""
    logger.info(f"Starting DexScreener API tests at {datetime.now()}")
    
    # Create one session for all requests
    async with aiohttp.ClientSession() as session:
        await test_search_terms(session)
        await test_token_addresses(session)
        await test_recent_pairs(session)
    
    logger.info(f"\nTests completed at {datetime.now()}")


if __name__ == "__main__":
    asyncio.run(main())