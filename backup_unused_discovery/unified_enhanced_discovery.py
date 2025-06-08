"""
Unified Enhanced Token Discovery

This module combines the enhanced API implementations to provide more resilient token discovery,
especially in the face of API errors and rate limits.
"""

import asyncio
import json
import logging
import os
import random
import time
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import our enhanced implementations
try:
    from enhanced_dexscreener_trending import EnhancedTrendingFetcher
    HAVE_ENHANCED_TRENDING = True
except ImportError:
    HAVE_ENHANCED_TRENDING = False
    logger.warning("Enhanced DexScreener trending fetcher not available")

# Import the original unified token discovery
from unified_token_discovery import UnifiedTokenDiscovery as OriginalUnifiedTokenDiscovery

class EnhancedUnifiedTokenDiscovery(OriginalUnifiedTokenDiscovery):
    """Enhanced version of UnifiedTokenDiscovery with better error handling"""
    
    def __init__(self, birdeye_api_key=None):
        """
        Initialize the enhanced unified token discovery
        
        Parameters:
        - birdeye_api_key: BirdEye API key (optional)
        """
        super().__init__(birdeye_api_key)
        
        # Replace the trending fetcher with the enhanced version if available
        if HAVE_ENHANCED_TRENDING:
            self.trending_fetcher = EnhancedTrendingFetcher(chain="solana")
            self.has_trending_fetcher = True
            logger.info("Using enhanced DexScreener trending fetcher")
    
    async def discover_tokens(self, max_age_hours=48, max_tokens=20):
        """
        Discover new tokens with enhanced error handling
        
        Parameters:
        - max_age_hours: Maximum age of tokens in hours
        - max_tokens: Maximum number of tokens to return
        
        Returns:
        - List of discovered tokens
        """
        logger.info(f"Discovering tokens using enhanced unified approach (max count: {max_tokens})")
        
        # Use the parent class's method, but add extra error handling
        try:
            tokens = await super().discover_tokens(max_age_hours, max_tokens)
            logger.info(f"Successfully discovered {len(tokens)} tokens")
            return tokens
        except Exception as e:
            logger.error(f"Error in parent discovery method: {e}")
            logger.exception("Exception details:")
            
            # Fall back to direct search method if normal methods fail
            if HAVE_ENHANCED_TRENDING:
                logger.info("Trying alternative search method...")
                return await self._discover_from_search(max_tokens)
            else:
                logger.error("No fallback methods available")
                return []
    
    async def _discover_from_search(self, max_tokens=20):
        """
        Discover tokens using the search functionality as a last resort
        
        Parameters:
        - max_tokens: Maximum number of tokens to return
        
        Returns:
        - List of discovered tokens
        """
        if not HAVE_ENHANCED_TRENDING:
            logger.error("Enhanced trending fetcher not available")
            return []
        
        logger.info("Using search as fallback discovery method")
        search_terms = ["meme", "solana", "sol", "doge", "pepe", "bonk", "memecoin", "ai"]
        all_pairs = []
        
        # Try each search term
        for term in search_terms:
            try:
                pairs = await self.trending_fetcher._search_for_pairs(term)
                if pairs:
                    logger.info(f"Found {len(pairs)} pairs using search term '{term}'")
                    all_pairs.extend(pairs)
                    
                    # If we have enough pairs already, no need to continue searching
                    if len(all_pairs) >= max_tokens * 2:
                        break
                await asyncio.sleep(1)  # Small delay between searches
            except Exception as e:
                logger.error(f"Error searching for term '{term}': {e}")
        
        # Convert the pairs to our standard token format
        logger.info(f"Converting {len(all_pairs)} pairs to token format")
        tokens = []
        seen_addresses = set()
        
        for pair in all_pairs:
            base_token = pair.get("baseToken", {})
            token_address = base_token.get("address")
            
            if not token_address or token_address in seen_addresses:
                continue
                
            seen_addresses.add(token_address)
            
            # Create token entry in standard format
            token_entry = {
                "address": token_address,
                "name": base_token.get("name", ""),
                "symbol": base_token.get("symbol", ""),
                "price": float(pair.get("priceUsd", 0) or 0),
                "price_change_24h": float(pair.get("priceChange", {}).get("h24", 0) or 0),
                "volume_24h": float(pair.get("volume", {}).get("h24", 0) or 0),
                "liquidity": float(pair.get("liquidity", {}).get("usd", 0) or 0),
                "timestamp": int(time.time()),
                "source": "dexscreener-search",
                "has_price_data": True,
                "created_at": time.time() - (24 * 3600)  # Default to 24 hours ago
            }
            
            # Calculate approximate market cap based on available data
            if "fdv" in pair and pair["fdv"]:
                token_entry["market_cap"] = float(pair["fdv"] or 0)
            else:
                # If no FDV is available, make a rough estimate
                token_entry["market_cap"] = token_entry["liquidity"] * 2
            
            tokens.append(token_entry)
            
            # Limit to requested token count
            if len(tokens) >= max_tokens:
                break
        
        logger.info(f"Found {len(tokens)} tokens via search fallback")
        return tokens


async def test_discovery():
    """Test the enhanced unified token discovery"""
    logger.info("Testing enhanced unified token discovery...")
    
    # Create the discovery client
    discovery = EnhancedUnifiedTokenDiscovery()
    
    try:
        # Discover tokens
        tokens = await discovery.discover_tokens(max_tokens=10)
        
        if tokens:
            logger.info(f"Successfully discovered {len(tokens)} tokens")
            
            # Display the first few tokens
            for i, token in enumerate(tokens[:5]):
                logger.info(f"{i+1}. {token.get('symbol')} - {token.get('name')}")
                logger.info(f"   Address: {token.get('address')}")
                logger.info(f"   Price: ${token.get('price')}")
                logger.info(f"   Market Cap: ${token.get('market_cap')}")
                logger.info(f"   Source: {token.get('source')}")
                logger.info("")
            
            # Save results to a file
            try:
                with open("enhanced_discovery_results.json", "w") as f:
                    json.dump(tokens, f, indent=2)
                logger.info("Saved results to enhanced_discovery_results.json")
            except Exception as e:
                logger.error(f"Error saving results: {e}")
            
            return True
        else:
            logger.error("No tokens discovered")
            return False
    
    except Exception as e:
        logger.error(f"Error testing enhanced discovery: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    asyncio.run(test_discovery())