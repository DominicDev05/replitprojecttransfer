#!/usr/bin/env python3
"""
BirdEye Price Adapter

This module adapts the enhanced BirdEye client to provide token price information
to our pipeline. It focuses on the working endpoints while gracefully handling the
deprecated ones.
"""

import os
import time
import asyncio
import logging
from typing import Dict, List, Optional

from enhanced_birdeye_fixed import EnhancedBirdEyeClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class BirdEyePriceAdapter:
    """
    Adapter for the BirdEye API that focuses on price information
    and works around broken endpoints.
    """
    def __init__(self):
        """Initialize the adapter"""
        self.client = EnhancedBirdEyeClient()
        self.cache = {}
        self.cache_expiry = {}
        self.cache_ttl = 300  # 5 minutes
    
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get the price of a token
        
        Args:
            token_address: Token address
            
        Returns:
            Price as float or None if not found
        """
        # Check cache first
        now = time.time()
        if token_address in self.cache and now < self.cache_expiry.get(token_address, 0):
            return self.cache[token_address]
        
        # Get token info from BirdEye
        token_info = await self.client.get_token_price(token_address)
        
        if token_info and isinstance(token_info, dict):
            # Extract price from token info
            price = token_info.get('price', 0)
            
            # Cache the result
            self.cache[token_address] = price
            self.cache_expiry[token_address] = now + self.cache_ttl
            
            return price
        
        return None
    
    async def get_token_info(self, token_address: str) -> Optional[Dict]:
        """
        Get detailed information about a token
        
        Args:
            token_address: Token address
            
        Returns:
            Dictionary of token information or None if not found
        """
        # Try direct price endpoint - we know this one works
        token_info = await self.client.get_token_price(token_address)
        
        if token_info and isinstance(token_info, dict):
            return token_info
        
        return None
    
    async def enrich_token_data(self, tokens: List[Dict]) -> List[Dict]:
        """
        Enrich token data with price information
        
        Args:
            tokens: List of token dictionaries with 'address' field
            
        Returns:
            Enriched token list
        """
        enriched_tokens = []
        
        for token in tokens:
            try:
                address = token.get('address')
                if not address:
                    continue
                
                # Add price information if not already present
                if not token.get('price'):
                    price = await self.get_token_price(address)
                    if price is not None:
                        token['price'] = price
                        token['price_source'] = 'birdeye'
                
                enriched_tokens.append(token)
            except Exception as e:
                logger.error(f"Error enriching token data for {token.get('address')}: {e}")
                enriched_tokens.append(token)  # Keep the original token even if enrichment fails
        
        return enriched_tokens

async def test_adapter():
    """Test the BirdEye price adapter"""
    logger.info("Testing BirdEye price adapter...")
    
    # Initialize adapter
    adapter = BirdEyePriceAdapter()
    
    # Test with BONK token
    bonk_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
    
    # Test price lookup
    price = await adapter.get_token_price(bonk_address)
    if price is not None:
        logger.info(f"✅ Successfully retrieved BONK price: ${price}")
    else:
        logger.error("❌ Failed to get BONK price")
    
    # Test token info lookup
    token_info = await adapter.get_token_info(bonk_address)
    if token_info:
        logger.info(f"✅ Successfully retrieved BONK info: {token_info}")
    else:
        logger.error("❌ Failed to get BONK info")
    
    # Test data enrichment
    test_tokens = [
        {"address": bonk_address, "symbol": "BONK", "name": "Bonk"},
        {"address": "So11111111111111111111111111111111111111112", "symbol": "SOL", "name": "Wrapped SOL"}
    ]
    
    enriched_tokens = await adapter.enrich_token_data(test_tokens)
    if enriched_tokens and len(enriched_tokens) == 2:
        logger.info(f"✅ Successfully enriched token data: {enriched_tokens}")
    else:
        logger.error("❌ Failed to enrich token data")

if __name__ == "__main__":
    asyncio.run(test_adapter())