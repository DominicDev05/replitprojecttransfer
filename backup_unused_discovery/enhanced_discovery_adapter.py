"""
Enhanced Discovery Adapter

This module adapts the enhanced token discovery system to interface with the main pipeline.
"""

import logging
import asyncio
from typing import List, Dict, Any

from enhanced_token_discovery import EnhancedTokenDiscovery

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("discovery_adapter.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("discovery_adapter")

class EnhancedDiscoveryAdapter:
    """
    Adapter for the enhanced token discovery system that provides a standard interface
    for the main pipeline to use.
    """
    def __init__(self):
        """Initialize the adapter"""
        self.discovery = EnhancedTokenDiscovery()
        
    async def discover_tokens(self, max_tokens: int = 30) -> List[Dict[str, Any]]:
        """
        Discover new tokens using the enhanced discovery system
        
        Args:
            max_tokens: Maximum number of tokens to discover
            
        Returns:
            List of discovered tokens
        """
        logger.info(f"Starting enhanced token discovery with max_tokens={max_tokens}")
        
        try:
            # Use the enhanced discovery system to find new tokens
            tokens = await self.discovery.discover_tokens(max_tokens=max_tokens)
            
            # Ensure each token has required fields for the pipeline
            enhanced_tokens = []
            for token in tokens:
                # Ensure token has all required fields
                if self._validate_token(token):
                    enhanced_tokens.append(token)
                    
            logger.info(f"Enhanced discovery returned {len(enhanced_tokens)} valid tokens")
            return enhanced_tokens
        except Exception as e:
            logger.error(f"Error in discovery adapter: {e}")
            return []
    
    def _validate_token(self, token: Dict[str, Any]) -> bool:
        """
        Validate that a token has all required fields for the pipeline
        
        Args:
            token: Token data
            
        Returns:
            True if token is valid, False otherwise
        """
        # Required fields for the pipeline
        required_fields = [
            "mint",
            "symbol",
            "name",
            "price_usd",
            "volume_24h"
        ]
        
        # Check all required fields are present
        for field in required_fields:
            if field not in token or token[field] is None:
                logger.warning(f"Token missing required field: {field}")
                return False
        
        # Validate data types
        try:
            if not isinstance(token["mint"], str) or not token["mint"]:
                return False
                
            if not isinstance(token["symbol"], str) or not token["symbol"]:
                return False
                
            if not isinstance(token["name"], str) or not token["name"]:
                return False
                
            # Price and volume should be numeric
            price = float(token["price_usd"])
            volume = float(token["volume_24h"])
            
            # Update with float values
            token["price_usd"] = price
            token["volume_24h"] = volume
            
            return True
        except (ValueError, TypeError) as e:
            logger.warning(f"Token has invalid field type: {e}")
            return False
            
    async def close(self):
        """Clean up resources"""
        await self.discovery.close()

async def main():
    """Test the enhanced discovery adapter"""
    adapter = EnhancedDiscoveryAdapter()
    
    try:
        tokens = await adapter.discover_tokens(max_tokens=5)
        print(f"Discovered {len(tokens)} tokens")
        for token in tokens:
            print(f"Token: {token['name']} ({token['symbol']}) at {token['mint']}")
            print(f"  Price: ${token['price_usd']}, 24h Volume: ${token['volume_24h']}")
    finally:
        await adapter.close()

if __name__ == "__main__":
    asyncio.run(main())