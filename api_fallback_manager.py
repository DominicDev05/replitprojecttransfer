#!/usr/bin/env python3
"""
API Fallback Manager

This module provides fallback mechanisms for API services that may be experiencing
issues. It allows the system to obtain critical data even when primary APIs are
unavailable.
"""

import os
import json
import time
import logging
import asyncio
from typing import Dict, List, Any, Optional, Tuple, Callable

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_fallback.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_fallback")

class APIFallbackManager:
    """
    Manages API fallbacks when primary services are unavailable.
    """
    
    def __init__(self):
        """Initialize the API fallback manager"""
        # Last known status of each API
        self.api_status = {}
        
        # Load status from file if available
        self._load_status()
        
        # Create a registry of fallback methods
        self.fallback_registry = {}
        
        # Register fallback methods
        self._register_fallbacks()
    
    def _load_status(self) -> None:
        """Load API status from file"""
        try:
            status_file = os.path.join("data", "api_health_status.json")
            
            if os.path.exists(status_file):
                with open(status_file, "r") as f:
                    self.api_status = json.load(f)
                logger.info(f"Loaded API status: {len(self.api_status)} services")
            else:
                self.api_status = {}
        except Exception as e:
            logger.error(f"Error loading API status: {e}")
            self.api_status = {}
    
    def _save_status(self) -> None:
        """Save API status to file"""
        try:
            status_file = os.path.join("data", "api_health_status.json")
            
            # Ensure data directory exists
            os.makedirs("data", exist_ok=True)
            
            with open(status_file, "w") as f:
                json.dump(self.api_status, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving API status: {e}")
    
    def update_api_status(self, service: str, status: str) -> None:
        """
        Update status of an API service.
        
        Args:
            service: Service name
            status: Status (healthy, degraded, critical)
        """
        self.api_status[service] = {
            "status": status,
            "updated_at": time.time()
        }
        self._save_status()
    
    def is_api_healthy(self, service: str) -> bool:
        """
        Check if an API service is healthy.
        
        Args:
            service: Service name
            
        Returns:
            True if service is healthy
        """
        if service not in self.api_status:
            return False
        
        return self.api_status[service].get("status") == "healthy"
    
    def _register_fallbacks(self) -> None:
        """Register fallback methods for different API services"""
        # SolScan fallbacks
        self.fallback_registry["solscan"] = {
            "get_token_metadata": self._solscan_token_metadata_fallback,
            "get_token_holders": self._solscan_token_holders_fallback,
            "is_token_verified": self._solscan_token_verified_fallback
        }
        
        # Helius fallbacks (if needed in the future)
        self.fallback_registry["helius"] = {
            # Add Helius fallbacks here
        }
    
    async def _get_birdeye_client(self):
        """Get an instance of the BirdEye client"""
        # Import here to avoid circular imports
        from adaptive_birdeye_client import AdaptiveBirdEyeClient
        
        client = AdaptiveBirdEyeClient()
        await client.ensure_session()
        return client
    
    async def _get_jupiter_client(self):
        """Get an instance of the Jupiter client"""
        # Import here to avoid circular imports
        from adaptive_jupiter_client import AdaptiveJupiterClient
        
        client = AdaptiveJupiterClient()
        await client.ensure_session()
        return client
    
    async def _get_dexscreener_client(self):
        """Get an instance of the DexScreener client"""
        # Import here to avoid circular imports
        from adaptive_dexscreener_client import AdaptiveDexScreenerClient
        
        client = AdaptiveDexScreenerClient()
        await client.ensure_session()
        return client
    
    async def _solscan_token_metadata_fallback(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Fallback method for SolScan token metadata.
        
        Args:
            token_address: Token address
            
        Returns:
            Token metadata or None on failure
        """
        logger.info(f"Using fallback for SolScan token metadata: {token_address}")
        
        try:
            # Default token metadata
            token_meta = {
                "success": True,
                "data": {
                    "address": token_address,
                    "name": "Unknown",
                    "symbol": "Unknown",
                    "decimals": 9,
                    "logoURI": "",
                    "holder": 0,
                    "supply": 0,
                },
                "tag": {
                    "verification": "unverified"  # Default to unverified
                }
            }
            
            # Try to get price data from BirdEye
            birdeye_client = await self._get_birdeye_client()
            price_data = await birdeye_client.get_token_price(token_address)
            
            if price_data:
                token_meta["data"]["price"] = price_data
            
            # Try to find token in Jupiter token list
            try:
                jupiter_client = await self._get_jupiter_client()
                tokens = await jupiter_client.search_tokens(token_address) or []
                
                for token in tokens:
                    if token_address.lower() in str(token).lower():
                        # Found matching token in Jupiter
                        token_meta["data"]["name"] = token.get("name", token_meta["data"]["name"])
                        token_meta["data"]["symbol"] = token.get("symbol", token_meta["data"]["symbol"])
                        token_meta["data"]["decimals"] = token.get("decimals", token_meta["data"]["decimals"])
                        token_meta["data"]["logoURI"] = token.get("logoURI", token_meta["data"]["logoURI"])
                        # If found in Jupiter, it's somewhat vetted
                        token_meta["tag"]["verification"] = "community"
                        break
            except Exception as e:
                logger.warning(f"Error getting Jupiter token data: {e}")
            
            # Try to get token info from DexScreener
            try:
                dexscreener_client = await self._get_dexscreener_client()
                pairs = await dexscreener_client.search_tokens(token_address) or []
                
                if pairs and len(pairs) > 0:
                    # Found token in DexScreener
                    pair = pairs[0]
                    token_data = pair.get("baseToken", {})
                    
                    if token_data:
                        token_meta["data"]["name"] = token_data.get("name", token_meta["data"]["name"])
                        token_meta["data"]["symbol"] = token_data.get("symbol", token_meta["data"]["symbol"])
                        token_meta["data"]["price"] = token_data.get("price", token_meta["data"].get("price", 0))
                        
                        # If has price on DexScreener, it's likely legitimate
                        if token_meta["tag"]["verification"] == "unverified" and token_data.get("price"):
                            token_meta["tag"]["verification"] = "community"
            except Exception as e:
                logger.warning(f"Error getting DexScreener token data: {e}")
            
            # If we have at least some data, return it
            if token_meta["data"]["name"] != "Unknown" or token_meta["data"].get("price"):
                return token_meta
            
            # If all fails, return None
            logger.warning(f"All fallbacks failed for token metadata: {token_address}")
            return None
            
        except Exception as e:
            logger.error(f"Error in SolScan token metadata fallback: {e}")
            return None
    
    async def _solscan_token_holders_fallback(self, token_address: str, limit: int = 10) -> Optional[Dict[str, Any]]:
        """
        Fallback method for SolScan token holders.
        
        Args:
            token_address: Token address
            limit: Number of holders to return
            
        Returns:
            Token holders info or None on failure
        """
        logger.info(f"Using fallback for SolScan token holders: {token_address}")
        
        try:
            # This data is hard to get from other APIs
            # Return a minimal response
            return {
                "success": True,
                "data": [],
                "total": 0
            }
        except Exception as e:
            logger.error(f"Error in SolScan token holders fallback: {e}")
            return None
    
    async def _solscan_token_verified_fallback(self, token_address: str) -> bool:
        """
        Fallback method for checking if a token is verified.
        
        Args:
            token_address: Token address
            
        Returns:
            True if token is verified
        """
        logger.info(f"Using fallback for SolScan token verified check: {token_address}")
        
        try:
            # Try to check if token is in Jupiter list
            jupiter_client = await self._get_jupiter_client()
            jupiter_tokens = await jupiter_client.search_tokens(token_address)
            
            if jupiter_tokens and len(jupiter_tokens) > 0:
                for token in jupiter_tokens:
                    # Check if any result contains our token address
                    if token_address.lower() in str(token).lower():
                        # If in Jupiter list, consider it somewhat vetted
                        return True
            
            # Check if token has any activity on DexScreener
            dexscreener_client = await self._get_dexscreener_client()
            token_pairs = await dexscreener_client.search_tokens(token_address)
            
            if token_pairs and len(token_pairs) > 0:
                # Has some trading activity
                return True
            
            # If nothing found, default to unverified
            return False
            
        except Exception as e:
            logger.error(f"Error in SolScan token verified fallback: {e}")
            return False
    
    async def get_fallback(self, service: str, method: str, *args, **kwargs):
        """
        Get fallback result for a method.
        
        Args:
            service: Service name
            method: Method name
            *args: Method arguments
            **kwargs: Method keyword arguments
            
        Returns:
            Fallback result or None if no fallback available
        """
        # Check if fallback is available for this service and method
        if service not in self.fallback_registry or method not in self.fallback_registry[service]:
            logger.warning(f"No fallback available for {service}.{method}")
            return None
        
        # Get fallback method
        fallback_method = self.fallback_registry[service][method]
        
        # Call fallback method
        try:
            result = await fallback_method(*args, **kwargs)
            return result
        except Exception as e:
            logger.error(f"Error in fallback {service}.{method}: {e}")
            return None

# Singleton instance
_instance = None

def get_fallback_manager():
    """Get singleton instance of fallback manager"""
    global _instance
    if _instance is None:
        _instance = APIFallbackManager()
    return _instance

# Create a singleton instance that can be imported directly
fallback_manager = get_fallback_manager()

async def test_fallbacks():
    """Test fallback mechanisms"""
    manager = get_fallback_manager()
    
    # Test SolScan token metadata fallback
    token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"  # BONK
    
    print(f"Testing fallback for SolScan token metadata: {token_address}")
    metadata = await manager.get_fallback("solscan", "get_token_metadata", token_address)
    
    if metadata:
        print(f"Fallback successful!")
        print(f"Token name: {metadata['data']['name']}")
        print(f"Token symbol: {metadata['data']['symbol']}")
        print(f"Verification: {metadata['tag']['verification']}")
    else:
        print("Fallback failed")
    
    # Test SolScan token verified fallback
    print(f"\nTesting fallback for SolScan token verified check: {token_address}")
    is_verified = await manager.get_fallback("solscan", "is_token_verified", token_address)
    
    print(f"Is verified: {is_verified}")

if __name__ == "__main__":
    asyncio.run(test_fallbacks())