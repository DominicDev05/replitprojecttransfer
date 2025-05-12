#!/usr/bin/env python3
"""
Enhanced API Integration

This module integrates the enhanced API clients for BirdEye and Solscan
into the token discovery and security verification system.
"""

import os
import json
import time
import logging
import asyncio
from typing import Dict, Any, List, Optional, Union

from enhanced_birdeye_api import BirdEyeAPI
from enhanced_solscan_api import SolscanAPI

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Cache file paths
BIRDEYE_CACHE_FILE = "data/birdeye_cache.json"
SOLSCAN_CACHE_FILE = "data/solscan_cache.json"

# Ensure cache directories exist
os.makedirs("data", exist_ok=True)


class EnhancedAPIIntegration:
    """Integrates enhanced API clients into the token discovery system"""
    
    def __init__(self):
        """Initialize the API integration"""
        self.birdeye_api = BirdEyeAPI()
        self.solscan_api = SolscanAPI()
        self.birdeye_cache = self._load_cache(BIRDEYE_CACHE_FILE)
        self.solscan_cache = self._load_cache(SOLSCAN_CACHE_FILE)
        
    def _load_cache(self, cache_file: str) -> Dict[str, Any]:
        """Load cache from file"""
        if os.path.exists(cache_file):
            try:
                with open(cache_file, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                logger.error(f"Error loading cache from {cache_file}: {str(e)}")
        return {"last_updated": 0, "tokens": {}}
    
    def _save_cache(self, cache: Dict[str, Any], cache_file: str):
        """Save cache to file"""
        try:
            with open(cache_file, 'w') as f:
                json.dump(cache, f, indent=2)
        except IOError as e:
            logger.error(f"Error saving cache to {cache_file}: {str(e)}")
    
    async def close(self):
        """Close API clients"""
        await self.birdeye_api.close()
        await self.solscan_api.close()
    
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get token price using BirdEye API with caching
        
        Args:
            token_address: Token address
            
        Returns:
            Token price in USD or None if not available
        """
        # Check cache first
        cache_key = f"price_{token_address}"
        cached_data = self.birdeye_cache["tokens"].get(cache_key)
        
        # Use cache if available and less than 5 minutes old
        if cached_data and (time.time() - cached_data.get("timestamp", 0) < 300):
            return cached_data.get("price")
        
        # Fetch from API
        price_data = await self.birdeye_api.get_token_price(token_address)
        
        if price_data:
            price = price_data.get("value")
            
            # Update cache
            self.birdeye_cache["tokens"][cache_key] = {
                "timestamp": time.time(),
                "price": price
            }
            self.birdeye_cache["last_updated"] = time.time()
            self._save_cache(self.birdeye_cache, BIRDEYE_CACHE_FILE)
            
            return price
        
        return None
    
    async def get_trending_tokens(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get trending tokens using BirdEye API
        
        Args:
            limit: Maximum number of tokens to retrieve
            
        Returns:
            List of trending token data
        """
        # Cache key for trending tokens
        cache_key = f"trending_{limit}"
        cached_data = self.birdeye_cache.get(cache_key)
        
        # Use cache if available and less than 10 minutes old
        if cached_data and (time.time() - cached_data.get("timestamp", 0) < 600):
            return cached_data.get("tokens", [])
        
        # Fetch from API
        trending = await self.birdeye_api.get_trending_tokens(limit=limit)
        
        if trending:
            # Update cache
            self.birdeye_cache[cache_key] = {
                "timestamp": time.time(),
                "tokens": trending
            }
            self.birdeye_cache["last_updated"] = time.time()
            self._save_cache(self.birdeye_cache, BIRDEYE_CACHE_FILE)
            
            return trending
        
        # Return empty list if API call failed
        return []
    
    async def verify_token_security(self, token_address: str) -> Dict[str, Any]:
        """
        Verify token security using Solscan API
        
        Args:
            token_address: Token address
            
        Returns:
            Security verification results
        """
        # Check cache first
        cache_key = f"security_{token_address}"
        cached_data = self.solscan_cache["tokens"].get(cache_key)
        
        # Use cache if available and less than 1 hour old
        if cached_data and (time.time() - cached_data.get("timestamp", 0) < 3600):
            return cached_data.get("security_data")
        
        # Fetch from API
        security_data = await self.solscan_api.verify_token_security(token_address)
        
        if security_data:
            # Update cache
            self.solscan_cache["tokens"][cache_key] = {
                "timestamp": time.time(),
                "security_data": security_data
            }
            self.solscan_cache["last_updated"] = time.time()
            self._save_cache(self.solscan_cache, SOLSCAN_CACHE_FILE)
            
            return security_data
        
        # Return error response if API call failed
        return {
            "address": token_address,
            "is_verified": False,
            "status": "error",
            "risk_level": 5,
            "risk_factors": ["API Error: Could not verify token security"],
            "error": "Failed to verify token security"
        }
    
    async def get_token_metadata(self, token_address: str) -> Dict[str, Any]:
        """
        Get combined token metadata from multiple sources
        
        Args:
            token_address: Token address
            
        Returns:
            Combined token metadata
        """
        result = {
            "address": token_address,
            "name": "Unknown",
            "symbol": "Unknown",
            "price_usd": 0,
            "market_cap": 0,
            "holders": 0,
            "creation_date": None,
            "source": "combined"
        }
        
        try:
            # Get token info from Solscan
            solscan_info = await self.solscan_api.get_token_info(token_address)
            if solscan_info:
                result["name"] = solscan_info.get("name", result["name"])
                result["symbol"] = solscan_info.get("symbol", result["symbol"])
                result["decimals"] = solscan_info.get("decimals", 0)
                result["supply"] = solscan_info.get("supply", 0)
            
            # Get token price from BirdEye
            price = await self.get_token_price(token_address)
            if price:
                result["price_usd"] = price
                
                # Calculate market cap if supply is available
                if "supply" in result and result["supply"]:
                    try:
                        supply = float(result["supply"]) / (10 ** int(result.get("decimals", 0)))
                        result["market_cap"] = supply * price
                    except (ValueError, TypeError):
                        pass
            
            # Get token holders from Solscan
            holders_data = await self.solscan_api.get_token_holders(token_address, limit=1)
            if holders_data and "total" in holders_data:
                result["holders"] = holders_data["total"]
            
            # Get token creation date from Solscan
            creation_data = await self.solscan_api.get_token_creation_date(token_address)
            if creation_data and "date" in creation_data:
                result["creation_date"] = creation_data["date"]
            
            return result
        except Exception as e:
            logger.error(f"Error getting token metadata for {token_address}: {str(e)}")
            return result

async def test_api_integration():
    """Test the API integration"""
    logger.info("Testing Enhanced API Integration")
    
    integration = EnhancedAPIIntegration()
    
    try:
        # Test with BONK token
        token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        
        # Test token price
        logger.info(f"Getting token price for {token_address}...")
        price = await integration.get_token_price(token_address)
        if price is not None:
            logger.info(f"✓ Token price: ${price}")
        else:
            logger.error("✗ Failed to get token price")
        
        # Test trending tokens
        logger.info("Getting trending tokens...")
        trending = await integration.get_trending_tokens(limit=5)
        if trending:
            logger.info(f"✓ Found {len(trending)} trending tokens")
            for i, token in enumerate(trending[:3]):
                logger.info(f"  Trending {i+1}: {token.get('symbol')} - {token.get('address')}")
        else:
            logger.error("✗ Failed to get trending tokens")
        
        # Test security verification
        logger.info(f"Verifying security for {token_address}...")
        security = await integration.verify_token_security(token_address)
        if security:
            logger.info(f"✓ Security verification result: {security.get('status')}")
            logger.info(f"  Risk level: {security.get('risk_level')}")
            
            # Show risk and secure factors
            risk_factors = security.get("risk_factors", [])
            secure_factors = security.get("secure_factors", [])
            
            if risk_factors:
                logger.info("  Risk factors:")
                for factor in risk_factors:
                    logger.info(f"    - {factor}")
            
            if secure_factors:
                logger.info("  Secure factors:")
                for factor in secure_factors:
                    logger.info(f"    - {factor}")
        else:
            logger.error("✗ Failed to verify security")
        
        # Test token metadata
        logger.info(f"Getting token metadata for {token_address}...")
        metadata = await integration.get_token_metadata(token_address)
        if metadata:
            logger.info(f"✓ Token metadata:")
            logger.info(f"  Name: {metadata.get('name')}")
            logger.info(f"  Symbol: {metadata.get('symbol')}")
            logger.info(f"  Price: ${metadata.get('price_usd')}")
            logger.info(f"  Market Cap: ${metadata.get('market_cap')}")
            logger.info(f"  Holders: {metadata.get('holders')}")
            logger.info(f"  Creation Date: {metadata.get('creation_date')}")
        else:
            logger.error("✗ Failed to get token metadata")
        
        # Close API clients
        await integration.close()
        
        return True
    except Exception as e:
        logger.error(f"Error testing API integration: {str(e)}")
        await integration.close()
        return False

if __name__ == "__main__":
    asyncio.run(test_api_integration())