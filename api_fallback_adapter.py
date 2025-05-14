"""
API Fallback Adapter

This module provides a simple adapter for the API Fallback Manager
to handle errors and provide proper fallback mechanisms.
"""

import logging
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("api_fallback_adapter")

class ApiFallbackAdapter:
    """
    Provides a simplified interface to the API Fallback Manager
    with proper error handling, data validation, and fallbacks.
    
    Features:
    - Cross-validation of data across multiple API sources
    - Enhanced error handling with automatic retries
    - Data validation to ensure consistency and accuracy
    - Smart fallback behavior based on API health and response quality
    """
    
    def __init__(self):
        """Initialize the API Fallback Adapter"""
        self.fallback_manager = None
        
    async def initialize(self):
        """Initialize the adapter and its components"""
        try:
            # Import dynamically to avoid circular imports
            from api_fallback_manager import fallback_manager
            await fallback_manager.ensure_session()
            self.fallback_manager = fallback_manager
            logger.info("API Fallback Adapter initialized successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize API Fallback Adapter: {str(e)}")
            return False
    
    async def find_new_tokens_with_criteria(self, discovery_criteria: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Find new tokens with specific criteria using the API Fallback Manager.
        
        Args:
            discovery_criteria: Dictionary containing token discovery criteria
            
        Returns:
            List of discovered tokens meeting the criteria
        """
        if not self.fallback_manager:
            if not await self.initialize():
                logger.warning("Could not initialize API Fallback Manager, returning empty list")
                return []
        
        try:
            # Log the criteria being applied
            logger.info(f"Finding tokens with criteria via API Fallback Adapter: {discovery_criteria}")
            
            # Extract criteria with default values
            max_age_hours = discovery_criteria.get("max_age_hours", 48)
            min_market_cap = discovery_criteria.get("min_market_cap", 0)
            max_market_cap = discovery_criteria.get("max_market_cap", float('inf'))
            min_liquidity = discovery_criteria.get("min_liquidity", 0)
            max_liquidity = discovery_criteria.get("max_liquidity", float('inf'))
            min_volume_5m = discovery_criteria.get("min_volume_5m", 5000)
            keywords = discovery_criteria.get("keywords", [])
            
            # Make the call with properly passed parameters
            tokens = await self.fallback_manager.find_new_tokens(
                max_age_hours=max_age_hours,
                min_market_cap=min_market_cap,
                max_market_cap=max_market_cap,
                min_liquidity=min_liquidity,
                max_liquidity=max_liquidity,
                min_volume_5m=min_volume_5m,
                keywords=keywords
            )
            
            if tokens:
                logger.info(f"Fallback adapter found {len(tokens)} tokens meeting criteria")
            else:
                logger.info("Fallback adapter found no tokens meeting criteria")
                
            return tokens
        except Exception as e:
            logger.error(f"Error finding tokens with criteria: {str(e)}")
            return []
    
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get token price using the API Fallback Manager with proper error handling.
        
        Args:
            token_address: Token address
            
        Returns:
            Token price or None if unavailable
        """
        if not self.fallback_manager:
            if not await self.initialize():
                logger.warning("Could not initialize API Fallback Manager, returning None for price")
                return None
        
        try:
            logger.info(f"Getting price for token {token_address} via API Fallback Adapter")
            price = await self.fallback_manager.get_token_price(token_address)
            
            if price is not None:
                logger.info(f"API Fallback Adapter found price {price} for token {token_address}")
            else:
                logger.warning(f"API Fallback Adapter couldn't find price for token {token_address}")
                
            return price
        except Exception as e:
            logger.error(f"Error getting token price via API Fallback Adapter: {str(e)}")
            return None

# Create a singleton instance
fallback_adapter = ApiFallbackAdapter()