"""
Integrate Enhanced Token Discovery

This module integrates the enhanced token discovery system with the existing
token discovery pipeline.
"""

import os
import asyncio
import logging
from typing import Dict, List, Any, Optional, Set

from enhanced_token_discovery import enhanced_discovery
from optimized_dex_discovery import OptimizedDexDiscovery

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("integrate_enhanced.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("integrate_enhanced")

# Create data directory
os.makedirs("data/integration", exist_ok=True)

class DiscoveryIntegration:
    """
    Integrates the enhanced token discovery with the existing pipeline.
    """
    
    def __init__(self):
        """Initialize the discovery integration"""
        # Access the global discovery and dex components
        self.enhanced_discovery = enhanced_discovery
        self.dex_discovery = OptimizedDexDiscovery()
        
        # Filter settings
        self.modified_filter_settings = {
            "market_cap": {
                "min": 40000,   # $40K minimum market cap (unchanged)
                "max": 15000000  # $15M maximum market cap (unchanged)
            },
            "volume": {
                "min_5min": 1000,  # $1K minimum 5-minute volume (reduced)
            },
            "age": {
                "max_hours": 72  # Maximum 72 hours age (unchanged)
            }
        }
        
        # Update discovery filter criteria
        self.enhanced_discovery.filter_criteria = self.modified_filter_settings
        
        logger.info("Discovery integration initialized")
    
    async def patch_dex_discovery(self):
        """
        Add keyword-based token search to DexScreener discovery.
        """
        try:
            # Add a find_tokens_by_keyword method to the DexScreener discovery
            if not hasattr(self.dex_discovery, "find_tokens_by_keyword"):
                async def find_tokens_by_keyword(self, keyword: str) -> List[Dict[str, Any]]:
                    """
                    Find tokens using a specific keyword search.
                    
                    Args:
                        keyword: Keyword to search for
                        
                    Returns:
                        List of matching tokens
                    """
                    logger.info(f"Searching for tokens with keyword: '{keyword}'")
                    
                    # Use the search endpoint with the keyword
                    await self.ensure_session()
                    approach = "search"
                    url = f"{self.base_url}/search"
                    params = {"q": keyword}
                    
                    try:
                        tokens = []
                        
                        async with self.session.get(url, params=params) as response:
                            if response.status == 200:
                                data = await response.json()
                                
                                if "pairs" in data:
                                    for pair in data["pairs"]:
                                        # Process token from pair
                                        token_address = pair.get("baseToken", {}).get("address")
                                        if token_address:
                                            # Extract token data using existing method
                                            token_data = self._process_pair_data(pair)
                                            if token_data:
                                                tokens.append(token_data)
                                                
                                logger.info(f"Found {len(tokens)} tokens with keyword '{keyword}'")
                            else:
                                logger.warning(f"DexScreener API returned non-200 status: {response.status} for keyword '{keyword}'")
                                
                        return tokens
                        
                    except Exception as e:
                        logger.error(f"Error finding tokens with keyword '{keyword}': {e}")
                        return []
                
                # Bind the method to the instance
                import types
                self.dex_discovery.find_tokens_by_keyword = types.MethodType(find_tokens_by_keyword, self.dex_discovery)
                
                logger.info("Added find_tokens_by_keyword method to DexScreener discovery")
                
                # Add method to process pair data
                if not hasattr(self.dex_discovery, "_process_pair_data"):
                    def _process_pair_data(self, pair: Dict[str, Any]) -> Optional[Dict[str, Any]]:
                        """
                        Process a pair data object into a token data object.
                        
                        Args:
                            pair: Pair data from DexScreener
                            
                        Returns:
                            Token data or None on error
                        """
                        try:
                            # Extract base token
                            base_token = pair.get("baseToken", {})
                            if not base_token:
                                return None
                                
                            # Extract token address
                            token_address = base_token.get("address")
                            if not token_address:
                                return None
                                
                            # Extract pair created time
                            pair_created_at = pair.get("pairCreatedAt", 0)
                            
                            # Extract volumes
                            volume_24h = 0
                            if isinstance(pair.get("volume", {}), dict):
                                volume_24h = pair.get("volume", {}).get("h24", 0)
                            
                            # Calculate 5-minute volume (estimate from 24-hour)
                            volume_5m = 0
                            if volume_24h > 0:
                                # Convert 24h volume to 5min (24h = 288 5-min periods)
                                volume_5m = float(volume_24h) / 288
                                
                                # Apply a 5-10x multiplier for higher-confidence volume in active periods
                                if float(volume_24h) > 50000:
                                    # Use higher multiplier for tokens with substantial volume
                                    volume_5m *= 10
                                elif float(volume_24h) > 10000:
                                    # Use medium multiplier for tokens with moderate volume
                                    volume_5m *= 7
                                else:
                                    # Use lower multiplier for tokens with low volume
                                    volume_5m *= 5
                            
                            # Extract market cap
                            market_cap = 0
                            try:
                                # Try to use FDV if available
                                if pair.get("fdv"):
                                    market_cap = float(pair.get("fdv", 0))
                                
                                # If zero, try to calculate from price and supply
                                if market_cap == 0 and pair.get("priceUsd") and base_token.get("totalSupply"):
                                    price_usd = float(pair.get("priceUsd", 0))
                                    total_supply = float(base_token.get("totalSupply", 0))
                                    market_cap = price_usd * total_supply
                                
                                # If still zero but we have liquidity, make an estimate
                                if market_cap == 0 and pair.get("priceUsd"):
                                    liquidity = 0
                                    if isinstance(pair.get("liquidity", {}), dict):
                                        liquidity = pair.get("liquidity", {}).get("usd", 0)
                                    
                                    if liquidity > 5000:  # Good liquidity suggests legitimate project
                                        # Make conservative estimate based on liquidity
                                        market_cap = liquidity * 5  # Assume ~20% in liquidity
                            except Exception as e:
                                logger.error(f"Error calculating market cap: {e}")
                                
                            # Create token object
                            token = {
                                "address": token_address,
                                "name": base_token.get("name", ""),
                                "symbol": base_token.get("symbol", ""),
                                "price": float(pair.get("priceUsd", 0)),
                                "liquidity": float(pair.get("liquidity", {}).get("usd", 0) if isinstance(pair.get("liquidity"), dict) else 0),
                                "volume_24h": float(volume_24h),
                                "market_cap": float(market_cap),
                                "_parsed_volume_5m": float(volume_5m),
                                "age_hours": (pair_created_at) / (60 * 60 * 1000),
                                "source": "dexscreener",
                                "high_priority": False
                            }
                            
                            return token
                            
                        except Exception as e:
                            logger.error(f"Error processing pair data: {e}")
                            return None
                            
                    # Bind the method to the instance
                    self.dex_discovery._process_pair_data = types.MethodType(_process_pair_data, self.dex_discovery)
                    
                    logger.info("Added _process_pair_data method to DexScreener discovery")
            
            return True
            
        except Exception as e:
            logger.error(f"Error patching DexScreener discovery: {e}")
            return False
    
    async def discover_new_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover new tokens using the enhanced discovery system.
        
        Returns:
            List of newly discovered tokens
        """
        try:
            # First ensure the DexScreener discovery is patched
            patched = await self.patch_dex_discovery()
            
            if not patched:
                logger.error("Failed to patch DexScreener discovery, using fallback method")
                # Fallback to regular token discovery
                await self.dex_discovery.ensure_session()
                tokens = await self.dex_discovery.find_new_tokens(max_age_hours=72)
                return tokens
            
            # Use the enhanced discovery to find truly new tokens
            new_tokens = await self.enhanced_discovery.discover_truly_new_tokens(self.dex_discovery)
            
            # Generate new trending keywords based on discoveries
            keywords = self.enhanced_discovery.generate_trending_keywords()
            
            # Get discovery summary
            summary = self.enhanced_discovery.get_discovery_summary()
            
            logger.info(f"Enhanced discovery found {len(new_tokens)} truly new tokens")
            logger.info(f"Generated {len(keywords)} trending keywords")
            logger.info(f"Total tracked tokens: {summary['token_stats']['total_tracked']}")
            
            return new_tokens
            
        except Exception as e:
            logger.error(f"Error in enhanced token discovery: {e}")
            return []
    
    async def close(self):
        """Close resources"""
        try:
            await self.dex_discovery.close()
        except Exception as e:
            logger.error(f"Error closing resources: {e}")

# Global instance
discovery_integration = DiscoveryIntegration()

async def discover_new_tokens() -> List[Dict[str, Any]]:
    """
    Discover new tokens using the enhanced discovery system.
    
    Returns:
        List of newly discovered tokens
    """
    return await discovery_integration.discover_new_tokens()

async def test_integration():
    """Test the integration"""
    try:
        # Discover new tokens
        tokens = await discovery_integration.discover_new_tokens()
        
        print(f"Discovered {len(tokens)} new tokens")
        
        # Print the first few tokens
        for token in tokens[:5]:
            print(f"Token: {token.get('symbol')} ({token.get('name')})")
            print(f"  Address: {token.get('address')}")
            print(f"  Market Cap: ${token.get('market_cap')}")
            print(f"  5-min Volume: ${token.get('_parsed_volume_5m')}")
            print(f"  Age: {token.get('age_hours')} hours")
            print()
            
    except Exception as e:
        logger.error(f"Error in test integration: {e}")
    finally:
        # Close resources
        await discovery_integration.close()

if __name__ == "__main__":
    asyncio.run(test_integration())