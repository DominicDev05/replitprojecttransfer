#!/usr/bin/env python3
"""
Test specific token discovery by keyword

This script tests the system's ability to discover specific tokens
using provided keywords. It runs targeted searches to see if the tokens
can be found and outputs the results.
"""

import asyncio
import logging
import os
import sys
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("token_test")

# Add current directory to path to allow imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import token discovery services
from adaptive_dexscreener_client import AdaptiveDexScreenerClient
from adaptive_jupiter_client import AdaptiveJupiterClient


async def test_token_discovery(keywords: List[str], expected_addresses: List[str]) -> None:
    """
    Test token discovery using specified keywords and check if the expected tokens are found.
    
    Args:
        keywords: List of keywords to search for
        expected_addresses: List of token addresses expected to be found
    """
    logger.info(f"🔍 Starting token discovery test for {len(keywords)} keywords")
    logger.info(f"Keywords: {', '.join(keywords)}")
    logger.info(f"Expected token addresses: {expected_addresses}")
    
    # Initialize clients
    dex_client = AdaptiveDexScreenerClient()
    jupiter_client = AdaptiveJupiterClient()
    
    found_tokens: Dict[str, Dict[str, Any]] = {}
    address_to_keyword: Dict[str, str] = {}
    
    # Track which expected tokens were found
    found_expected_tokens: Dict[str, bool] = {addr: False for addr in expected_addresses}
    
    # Test each keyword
    for keyword in keywords:
        logger.info(f"\n----- Testing keyword: {keyword} -----")
        
        # Search using DexScreener
        try:
            logger.info(f"Searching DexScreener for keyword: {keyword}")
            dex_results = await dex_client.search_tokens(f"{keyword} solana")
            
            if dex_results:
                logger.info(f"Found {len(dex_results)} tokens from DexScreener for keyword '{keyword}'")
                
                # Check for expected addresses
                for token in dex_results:
                    token_address = token.get("address", "").lower()
                    logger.info(f"DexScreener token: {token.get('symbol')} ({token_address})")
                    
                    # Check if this is one of our expected tokens
                    for expected_addr in expected_addresses:
                        if expected_addr.lower() == token_address:
                            logger.info(f"✅ MATCH FOUND! Expected token with address {expected_addr} found via DexScreener")
                            found_expected_tokens[expected_addr] = True
                            address_to_keyword[expected_addr] = keyword
                    
                    if token_address not in found_tokens:
                        found_tokens[token_address] = token
                        found_tokens[token_address]["source"] = "dexscreener"
                        found_tokens[token_address]["keyword"] = keyword
            else:
                logger.info(f"No tokens found from DexScreener for keyword '{keyword}'")
        except Exception as e:
            logger.error(f"Error searching DexScreener for '{keyword}': {e}")
        
        # Search using Jupiter
        try:
            logger.info(f"Searching Jupiter for keyword: {keyword}")
            jupiter_results = await jupiter_client.search_tokens(keyword)
            
            if jupiter_results:
                logger.info(f"Found {len(jupiter_results)} tokens from Jupiter for keyword '{keyword}'")
                
                # Check for expected addresses
                for token in jupiter_results:
                    token_address = token.get("address", "").lower()
                    logger.info(f"Jupiter token: {token.get('symbol')} ({token_address})")
                    
                    # Check if this is one of our expected tokens
                    for expected_addr in expected_addresses:
                        if expected_addr.lower() == token_address:
                            logger.info(f"✅ MATCH FOUND! Expected token with address {expected_addr} found via Jupiter")
                            found_expected_tokens[expected_addr] = True
                            address_to_keyword[expected_addr] = keyword
                    
                    if token_address not in found_tokens:
                        found_tokens[token_address] = token
                        found_tokens[token_address]["source"] = "jupiter"
                        found_tokens[token_address]["keyword"] = keyword
            else:
                logger.info(f"No tokens found from Jupiter for keyword '{keyword}'")
        except Exception as e:
            logger.error(f"Error searching Jupiter for '{keyword}': {e}")
        
        # Try direct search with each expected address
        for expected_addr in expected_addresses:
            if not found_expected_tokens[expected_addr]:
                try:
                    logger.info(f"Trying direct address search for {expected_addr}")
                    
                    # Try DexScreener
                    dex_result = await dex_client._make_request(
                        "token_details", 
                        f"https://api.dexscreener.com/latest/dex/tokens/solana/{expected_addr}"
                    )
                    
                    if dex_result and dex_result.get("pairs"):
                        for pair in dex_result.get("pairs", []):
                            token_address = pair.get("baseToken", {}).get("address", "").lower()
                            if token_address == expected_addr.lower():
                                logger.info(f"✅ DIRECT MATCH! Expected token with address {expected_addr} found via DexScreener direct search")
                                found_expected_tokens[expected_addr] = True
                                address_to_keyword[expected_addr] = f"direct_search_{keyword}"
                except Exception as e:
                    logger.error(f"Error in direct DexScreener search for {expected_addr}: {e}")
    
    # Results summary
    logger.info("\n\n----- TEST RESULTS SUMMARY -----")
    logger.info(f"Total tokens found: {len(found_tokens)}")
    
    found_count = sum(1 for addr, found in found_expected_tokens.items() if found)
    logger.info(f"Expected tokens found: {found_count} out of {len(expected_addresses)}")
    
    for addr, found in found_expected_tokens.items():
        status = "✅ FOUND" if found else "❌ NOT FOUND"
        keyword = address_to_keyword.get(addr, "N/A")
        logger.info(f"{status}: {addr} (Keyword: {keyword})")
    
    # Close clients
    await dex_client.close()
    await jupiter_client.close()


async def main():
    """Main entry point for the test script"""
    # Test data from user
    keywords = ["Manifest", "Creampie", "Vaderai", "Internet", "Yapper"]
    
    expected_addresses = [
        "8HCnEAGKTtY28Qi94t18bKUyqGNW7eM6bxfBPAiLkJh5",
        "6FQ8TZuwB3PTJjmoJ2huUue17xAW71NsSx4szGSKEwEz",
        "FjzAjRJMxKwXAHf4AwMouMxyGrNT1v9omiiPqzLrAj8F",
        "4xzTbEb23PafrWisnS6QQBWJvdj4cwRcLsm1ktYrzBAd",
        "ARwzSvwhpns5S2vAzTV41kra4qvRizbH3aS6ZWBf5usA"
    ]
    
    await test_token_discovery(keywords, expected_addresses)


if __name__ == "__main__":
    asyncio.run(main())