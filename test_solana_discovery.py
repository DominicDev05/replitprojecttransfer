#!/usr/bin/env python3
"""
Test Solana Token Discovery

This script demonstrates the full Solana token discovery pipeline with our improved API integration.
"""

import os
import sys
import asyncio
import logging
import json
import time
from typing import Dict, List, Optional

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Import our BirdEye client
from birdeye_api import EnhancedBirdEyeClient

async def discover_and_analyze_tokens():
    """Discover and analyze tokens"""
    logger.info("Starting token discovery and analysis...")
    
    client = EnhancedBirdEyeClient()
    
    # Step 1: Discover tokens
    logger.info("Step 1: Discovering recently listed tokens...")
    tokens = await client.discover_tokens(limit=10, max_age_hours=48)
    
    if not tokens:
        logger.error("❌ No tokens discovered")
        return False
    
    logger.info(f"✅ Discovered {len(tokens)} tokens")
    
    # Step 2: Analyze each token
    logger.info("\nStep 2: Analyzing tokens...")
    
    analysis_results = []
    
    for i, token in enumerate(tokens):
        token_address = token.get("address", "")
        if not token_address:
            continue
            
        logger.info(f"Analyzing token {i+1}/{len(tokens)}: {token.get('name', 'Unknown')} ({token.get('symbol', 'Unknown')})")
        
        # Get detailed info
        token_details = await client.get_token_details(token_address)
        
        if not token_details:
            logger.warning(f"❌ Failed to get details for {token_address}")
            continue
            
        # Check token safety
        safety = await client.check_token_safety(token_address)
        
        if not safety:
            logger.warning(f"❌ Failed to check safety for {token_address}")
            continue
            
        # Combine all info
        analysis = {
            "address": token_address,
            "name": token_details.get("name", "Unknown"),
            "symbol": token_details.get("symbol", "Unknown"),
            "price": token_details.get("price", 0),
            "liquidity": token_details.get("liquidity", 0),
            "volume_24h": token_details.get("volume_24h", 0),
            "holders": token_details.get("holders", 0),
            "market_cap": token_details.get("market_cap", 0),
            "is_safe": safety.get("is_safe", False),
            "risk_level": safety.get("risk_level", 5),
            "risk_factors": safety.get("risk_factors", []),
            "timestamp": int(time.time())
        }
        
        analysis_results.append(analysis)
        
        # Add delay to avoid rate limits
        await asyncio.sleep(1)
    
    # Step 3: Filter viable tokens
    logger.info("\nStep 3: Filtering viable tokens...")
    viable_tokens = []
    
    for token in analysis_results:
        # Apply filtering criteria
        # 1. Price > 0
        # 2. Market cap > 50K USD
        # 3. Risk level <= 3
        if token["price"] > 0 and token["market_cap"] >= 50000 and token["risk_level"] <= 3:
            viable_tokens.append(token)
    
    logger.info(f"Found {len(viable_tokens)}/{len(analysis_results)} viable tokens")
    
    # Display viable tokens
    for i, token in enumerate(viable_tokens):
        logger.info(f"Viable Token {i+1}: {token['name']} ({token['symbol']})")
        logger.info(f"  - Price: ${token['price']}")
        logger.info(f"  - Market Cap: ${token['market_cap']}")
        logger.info(f"  - Liquidity: ${token['liquidity']}")
        logger.info(f"  - Risk Level: {token['risk_level']}")
        logger.info(f"  - Address: {token['address']}")
        logger.info("")
    
    return len(viable_tokens) > 0

async def main():
    """Main function"""
    logger.info("Starting Solana Token Discovery Pipeline...")
    
    try:
        success = await discover_and_analyze_tokens()
        
        if success:
            logger.info("✅ Pipeline executed successfully!")
            return True
        else:
            logger.error("❌ Pipeline failed.")
            return False
            
    except Exception as e:
        logger.error(f"❌ Error in pipeline: {e}")
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)