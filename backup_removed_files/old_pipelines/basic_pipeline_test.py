#!/usr/bin/env python3
"""
Basic Pipeline Test

This script runs a simplified version of the token discovery pipeline.
"""

import os
import sys
import asyncio
import logging
import json
import time
from typing import Dict, List, Any
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Import our API modules
from birdeye_api import EnhancedBirdEyeClient

async def discover_tokens(client, limit=3):
    """Discover tokens using BirdEye API"""
    logger.info(f"Discovering tokens (limit: {limit})...")
    
    tokens = await client.discover_tokens(limit=limit, max_age_hours=48)
    
    logger.info(f"✅ Discovered {len(tokens)} tokens")
    return tokens

async def get_token_details(client, token_address):
    """Get token details using BirdEye API"""
    logger.info(f"Getting details for token {token_address}...")
    
    price = await client.get_token_price(token_address)
    logger.info(f"✅ Got price: ${price}")
    
    details = await client.get_token_details(token_address)
    
    if details:
        logger.info(f"✅ Got token details: {details.get('name', 'Unknown')} ({details.get('symbol', 'Unknown')})")
    else:
        logger.info("❌ Failed to get token details, using fallback")
        details = {
            "address": token_address,
            "name": f"Token {token_address[:8]}",
            "symbol": token_address[:4],
            "price": price or 0.0
        }
    
    return details

async def run_basic_pipeline():
    """Run a basic pipeline test"""
    logger.info("Running basic pipeline test...")
    
    # Create BirdEye client
    client = EnhancedBirdEyeClient()
    
    # Discover tokens
    tokens = await discover_tokens(client)
    
    if not tokens or len(tokens) == 0:
        logger.error("❌ No tokens discovered")
        return False
    
    # Analyze first token
    token = tokens[0]
    token_address = token.get("address", "")
    token_name = token.get("name", "")
    token_symbol = token.get("symbol", "")
    
    logger.info(f"\nAnalyzing token: {token_name} ({token_symbol})")
    
    # Get token details
    details = await get_token_details(client, token_address)
    
    logger.info(f"\nToken Analysis:")
    logger.info(f"  - Name: {details.get('name', 'Unknown')}")
    logger.info(f"  - Symbol: {details.get('symbol', 'Unknown')}")
    logger.info(f"  - Price: ${details.get('price', 0)}")
    
    return True

async def main():
    """Main function"""
    try:
        success = await run_basic_pipeline()
        logger.info(f"\nBasic pipeline test {'succeeded' if success else 'failed'}")
        return success
    except Exception as e:
        logger.error(f"❌ Error in basic pipeline test: {e}")
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)