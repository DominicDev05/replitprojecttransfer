#!/usr/bin/env python3
"""
Test script to directly check DexScreener API functionality
"""

import os
import sys
import time
import json
import asyncio
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import our enhanced clients
from enhanced_dexscreener_api import EnhancedDexScreenerClient

async def test_search():
    """Test basic search functionality"""
    client = EnhancedDexScreenerClient()
    
    # Test searching for tokens
    logger.info("Testing search for 'meme' tokens...")
    meme_tokens = await client.search_tokens("meme")
    logger.info(f"Found {len(meme_tokens)} meme tokens")
    
    # Print first 2 tokens
    if meme_tokens and len(meme_tokens) > 0:
        logger.info("Sample tokens:")
        for i, token in enumerate(meme_tokens[:2]):
            logger.info(f"Token {i+1}: {token.get('name')} ({token.get('symbol')}) - {token.get('address')}")
    
    # Test searching for other common tokens
    for query in ["pepe", "token", "inu"]:
        logger.info(f"Testing search for '{query}' tokens...")
        tokens = await client.search_tokens(query)
        logger.info(f"Found {len(tokens)} {query} tokens")

async def test_discovery():
    """Test token discovery"""
    client = EnhancedDexScreenerClient()
    
    # Test token discovery
    logger.info("Testing token discovery...")
    tokens = await client.discover_new_tokens(max_tokens=5)
    logger.info(f"Discovered {len(tokens)} tokens")
    
    # Print discovered tokens
    if tokens and len(tokens) > 0:
        logger.info("Discovered tokens:")
        for i, token in enumerate(tokens):
            logger.info(f"Token {i+1}: {token.get('name')} ({token.get('symbol')}) - {token.get('address')}")
            if "created_at" in token:
                logger.info(f"  Created at: {token.get('created_at')}")
    
    # Save to file for inspection
    with open("dexscreener_test.json", "w") as f:
        json.dump(tokens, f, indent=2)
    logger.info("Saved discovered tokens to dexscreener_test.json")

async def test_api_directly():
    """Test the DexScreener API directly using requests"""
    import aiohttp
    
    async with aiohttp.ClientSession() as session:
        # Set headers similar to a browser
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Accept-Encoding": "gzip, deflate, br",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://dexscreener.com/",
            "Origin": "https://dexscreener.com"
        }
        
        # Try direct search API
        url = "https://api.dexscreener.com/latest/dex/search"
        params = {"q": "meme"}
        
        logger.info(f"Testing direct DexScreener API call to {url}...")
        async with session.get(url, params=params, headers=headers) as response:
            logger.info(f"Response status: {response.status}")
            
            if response.status == 200:
                data = await response.json()
                
                # Log pair count
                if "pairs" in data and isinstance(data["pairs"], list):
                    logger.info(f"Found {len(data['pairs'])} pairs in response")
                    
                    # Count solana pairs specifically
                    solana_pairs = [p for p in data["pairs"] if p.get("chainId") == "solana"]
                    logger.info(f"Found {len(solana_pairs)} Solana pairs")
                    
                    # Log first 3 Solana pairs
                    if solana_pairs:
                        logger.info("Sample Solana pairs:")
                        for i, pair in enumerate(solana_pairs[:3]):
                            base_token = pair.get("baseToken", {})
                            logger.info(f"Pair {i+1}: {base_token.get('name')} ({base_token.get('symbol')})")
                            logger.info(f"  Created at: {pair.get('pairCreatedAt')}")
                else:
                    logger.warning("No pairs found in response")
            else:
                try:
                    error_text = await response.text()
                    logger.error(f"API error: {error_text[:500]}")
                except:
                    logger.error("Could not read error response")

async def main():
    """Run all tests"""
    logger.info("Starting DexScreener API tests...")
    
    # Test direct API call first
    await test_api_directly()
    
    # Test search functionality
    await test_search()
    
    # Test discovery
    await test_discovery()
    
    logger.info("DexScreener API tests completed")

if __name__ == "__main__":
    asyncio.run(main())