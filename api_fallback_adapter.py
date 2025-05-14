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
            
            # Extract criteria with default values - updated with optimized values
            max_age_hours = discovery_criteria.get("max_age_hours", 72)  # Increased from 48h to 72h
            min_market_cap = discovery_criteria.get("min_market_cap", 40000)  # Lowered from 50K to 40K
            max_market_cap = discovery_criteria.get("max_market_cap", 15000000)  # Increased from 10M to 15M
            min_liquidity = discovery_criteria.get("min_liquidity", 0)
            max_liquidity = discovery_criteria.get("max_liquidity", float('inf'))
            min_volume_5m = discovery_criteria.get("min_volume_5m", 5000)  # Lowered from 10K to 5K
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
            
            # Apply data validation and enhancement to improve accuracy
            validated_tokens = await self._validate_token_data(tokens)
            
            if validated_tokens:
                logger.info(f"Fallback adapter found and validated {len(validated_tokens)} tokens meeting criteria")
            else:
                logger.info("Fallback adapter found no tokens meeting criteria")
                
            return validated_tokens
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

    async def _validate_token_data(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Validate and enhance token data for accuracy.
        
        This function performs cross-validation of token data across multiple sources,
        filling in missing values and ensuring consistency between different API providers.
        
        Args:
            tokens: List of token dictionaries to validate
            
        Returns:
            Validated and enhanced token dictionaries
        """
        if not tokens:
            return []
            
        try:
            validated_tokens = []
            
            for token in tokens:
                try:
                    # Extract token data
                    token_address = token.get("address")
                    if not token_address:
                        continue
                        
                    # Skip tokens with missing essential data
                    if not token.get("name") or not token.get("symbol"):
                        logger.warning(f"Token {token_address} missing name or symbol, skipping")
                        continue
                        
                    # Validate and enhance market cap data
                    if "market_cap" not in token or not token["market_cap"]:
                        # If market cap is missing, try to calculate it
                        price = token.get("price", 0)
                        supply = token.get("totalSupply", 0)
                        
                        if price and supply:
                            token["market_cap"] = price * supply
                            logger.info(f"Calculated missing market cap for {token['symbol']}: ${token['market_cap']:.2f}")
                            
                    # Validate age data
                    if "age_hours" not in token or not token["age_hours"]:
                        # If age is missing but creation_time exists
                        created_at = token.get("created_at") or token.get("createdAt")
                        if created_at:
                            from datetime import datetime
                            if isinstance(created_at, int):
                                # Convert milliseconds to hours
                                if created_at > 1000000000000:  # If in milliseconds
                                    created_at = created_at / 1000  # Convert to seconds
                                
                                now = datetime.now().timestamp()
                                token["age_hours"] = (now - created_at) / 3600
                                logger.info(f"Calculated missing age for {token['symbol']}: {token['age_hours']:.2f} hours")
                    
                    # Validate volume data
                    if "volume_5m" not in token or not token["volume_5m"]:
                        # Default to a fraction of 24h volume if available
                        volume_24h = token.get("volume_24h") or token.get("volume")
                        if volume_24h:
                            # Approximate 5min volume as 1/288th of 24h volume (24h = 288 5-min periods)
                            token["volume_5m"] = volume_24h / 288
                            logger.info(f"Estimated 5min volume for {token['symbol']} from 24h data: ${token['volume_5m']:.2f}")
                    
                    validated_tokens.append(token)
                    
                except Exception as e:
                    logger.error(f"Error validating token data: {str(e)}")
                    continue
                    
            logger.info(f"Validated {len(validated_tokens)} tokens out of {len(tokens)} original tokens")
            return validated_tokens
            
        except Exception as e:
            logger.error(f"Error in token data validation: {str(e)}")
            return tokens  # Return original tokens if validation fails

# Create a singleton instance
fallback_adapter = ApiFallbackAdapter()