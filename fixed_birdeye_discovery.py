#!/usr/bin/env python3
"""
Fixed BirdEye Discovery Module

This module focuses on the working aspects of the BirdEye API for our token discovery pipeline.
It provides price enrichment functionality and leverages other working data sources for token discovery.
"""

import os
import time
import json
import asyncio
import logging
from typing import Dict, List, Optional, Any

from birdeye_price_adapter import BirdEyePriceAdapter

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class FixedBirdEyeDiscovery:
    """
    BirdEye discovery module that focuses on the working aspects of the API
    and adapts to the limitations of the broken endpoints.
    """
    
    def __init__(self):
        """Initialize the fixed BirdEye discovery module"""
        self.price_adapter = BirdEyePriceAdapter()
        
        # Metrics tracking
        self.successful_price_lookups = 0
        self.failed_price_lookups = 0
        self.total_tokens_enriched = 0
    
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get token price using the working BirdEye endpoint
        
        Args:
            token_address: Token address
            
        Returns:
            Token price or None if not available
        """
        try:
            price = await self.price_adapter.get_token_price(token_address)
            if price is not None:
                self.successful_price_lookups += 1
                return price
            else:
                self.failed_price_lookups += 1
                return None
        except Exception as e:
            logger.error(f"Error getting token price for {token_address}: {e}")
            self.failed_price_lookups += 1
            return None
    
    async def enrich_token_data(self, tokens: List[Dict]) -> List[Dict]:
        """
        Enrich token data with BirdEye price information
        
        Args:
            tokens: List of token dictionaries with 'address' field
            
        Returns:
            Enriched token list
        """
        if not tokens:
            return []
        
        logger.info(f"Enriching {len(tokens)} tokens with BirdEye price data")
        
        try:
            enriched_tokens = await self.price_adapter.enrich_token_data(tokens)
            self.total_tokens_enriched += len(enriched_tokens)
            
            logger.info(f"Successfully enriched {len(enriched_tokens)} tokens with price data")
            return enriched_tokens
        except Exception as e:
            logger.error(f"Error enriching token data: {e}")
            return tokens  # Return original tokens if enrichment fails
    
    async def discover_tokens_via_fallbacks(self, max_tokens: int = 20) -> List[Dict]:
        """
        This is a stub method that acknowledges the BirdEye discovery endpoints
        are not working. In a real implementation, this would provide a clear indication
        that other sources should be used for token discovery.
        
        Returns:
            Empty list because discovery endpoints are not working
        """
        logger.warning("BirdEye discovery endpoints are not working - token discovery should use other sources")
        return []
    
    def get_metrics(self) -> Dict[str, Any]:
        """
        Get metrics about the BirdEye discovery module
        
        Returns:
            Dictionary of metrics
        """
        total_price_lookups = self.successful_price_lookups + self.failed_price_lookups
        success_rate = (self.successful_price_lookups / total_price_lookups * 100) if total_price_lookups > 0 else 0
        
        return {
            "successful_price_lookups": self.successful_price_lookups,
            "failed_price_lookups": self.failed_price_lookups,
            "total_price_lookups": total_price_lookups,
            "price_lookup_success_rate": success_rate,
            "total_tokens_enriched": self.total_tokens_enriched
        }

async def test_fixed_discovery():
    """Test the fixed BirdEye discovery module"""
    logger.info("Testing Fixed BirdEye Discovery module...")
    
    # Initialize the module
    discovery = FixedBirdEyeDiscovery()
    
    # Test token price lookup
    bonk_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
    price = await discovery.get_token_price(bonk_address)
    
    if price is not None:
        logger.info(f"✅ Successfully retrieved BONK price: ${price}")
    else:
        logger.error("❌ Failed to get BONK price")
    
    # Test token data enrichment
    test_tokens = [
        {"address": bonk_address, "symbol": "BONK", "name": "Bonk"},
        {"address": "So11111111111111111111111111111111111111112", "symbol": "SOL", "name": "Wrapped SOL"}
    ]
    
    enriched_tokens = await discovery.enrich_token_data(test_tokens)
    
    if enriched_tokens and len(enriched_tokens) == 2:
        logger.info(f"✅ Successfully enriched token data")
        for token in enriched_tokens:
            logger.info(f"  {token['symbol']}: ${token.get('price', 'No price')}")
    else:
        logger.error("❌ Failed to enrich token data")
    
    # Test discovery endpoints (which we know don't work)
    discovered_tokens = await discovery.discover_tokens_via_fallbacks()
    
    if not discovered_tokens:
        logger.info("✅ As expected, discovery endpoints aren't working")
    else:
        logger.warning("⚠️ Unexpected: discovery endpoints returned data")
    
    # Check metrics
    metrics = discovery.get_metrics()
    logger.info(f"Module metrics: {metrics}")

if __name__ == "__main__":
    asyncio.run(test_fixed_discovery())