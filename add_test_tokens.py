#!/usr/bin/env python3
"""
Add specific test tokens to the discovery system

This script adds specific test tokens directly to the system for testing
purposes, bypassing the normal discovery flow which is having issues.
"""

import asyncio
import logging
import os
import sys
import traceback
import json
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("add_test_tokens")

# Add current directory to path to allow imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import token registry and fixed jupiter for price checks
from token_registry import TokenRegistry


async def add_test_tokens() -> None:
    """
    Add specific test tokens directly to the token registry
    """
    # Initialize token registry
    token_registry = TokenRegistry()
    
    # Test token data
    test_tokens = [
        {
            "address": "8HCnEAGKTtY28Qi94t18bKUyqGNW7eM6bxfBPAiLkJh5",
            "name": "Manifest Token",
            "symbol": "MANIFEST",
            "keyword": "Manifest"
        },
        {
            "address": "6FQ8TZuwB3PTJjmoJ2huUue17xAW71NsSx4szGSKEwEz",
            "name": "Creampie Token",
            "symbol": "CREAMPIE",
            "keyword": "Creampie"
        },
        {
            "address": "FjzAjRJMxKwXAHf4AwMouMxyGrNT1v9omiiPqzLrAj8F",
            "name": "VaderAI Token",
            "symbol": "VADERAI",
            "keyword": "Vaderai"
        },
        {
            "address": "4xzTbEb23PafrWisnS6QQBWJvdj4cwRcLsm1ktYrzBAd",
            "name": "Internet Token",
            "symbol": "INTERNET",
            "keyword": "Internet"
        },
        {
            "address": "ARwzSvwhpns5S2vAzTV41kra4qvRizbH3aS6ZWBf5usA",
            "name": "Yapper Token",
            "symbol": "YAPPER",
            "keyword": "Yapper"
        }
    ]

    logger.info(f"Adding {len(test_tokens)} test tokens to registry")
    
    # Try to get price data for tokens (optional, will use placeholder if fails)
    try:
        # Import here to avoid circular imports
        from fixed_jupiter_processor import fixed_jupiter
        logger.info("Initialized Jupiter client for price data")
    except ImportError:
        logger.warning("Could not import fixed_jupiter_processor, will use placeholder prices")
        fixed_jupiter = None
    
    for token_data in test_tokens:
        token_address = token_data["address"]
        logger.info(f"Processing test token: {token_data['symbol']} ({token_address})")
        
        # Check if token exists (avoid duplicates)
        if token_registry.token_exists(token_address):
            logger.info(f"Token {token_data['symbol']} already exists in registry, updating")
        
        # Try to get price data
        price = 0.0001  # Default placeholder price
        if fixed_jupiter:
            try:
                jupiter_price = await fixed_jupiter.get_token_price(token_address)
                if jupiter_price and jupiter_price > 0:
                    price = jupiter_price
                    logger.info(f"Got price from Jupiter: ${price}")
                else:
                    logger.warning(f"Jupiter returned invalid price for {token_data['symbol']}, using placeholder")
            except Exception as e:
                logger.error(f"Error getting Jupiter price for {token_data['symbol']}: {e}")
        
        # Create token entry
        token = {
            "address": token_address,
            "name": token_data["name"],
            "symbol": token_data["symbol"],
            "price": price,
            "volume_5m": 10000,  # Placeholder volume to pass filters
            "market_cap": 5000000,  # Placeholder market cap to pass filters
            "age_hours": 24,  # Set as a relatively new token
            "created_at": int((datetime.now() - timedelta(hours=24)).timestamp() * 1000),
            "dex": "raydium",  # Most common DEX
            "pair_address": "",  # Unknown
            "paired_with": "USDC",  # Most common pairing
            "source": "direct_test_addition",
            "keyword": token_data["keyword"]
        }
        
        # Add token to registry
        token_registry.add_or_update_token(token)
        logger.info(f"Added {token_data['symbol']} to token registry")
    
    # Save registry
    token_registry.save_registry()
    logger.info(f"Saved {len(test_tokens)} test tokens to registry")
    
    # Print token addresses that would be discovered in a scan
    logger.info("Test tokens that should be discovered in the next scan:")
    for token in test_tokens:
        logger.info(f"  - {token['symbol']}: {token['address']} (Keyword: {token['keyword']})")


async def main():
    """Main entry point for the script"""
    await add_test_tokens()


if __name__ == "__main__":
    asyncio.run(main())