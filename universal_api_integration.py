#!/usr/bin/env python3
"""
Universal API Integration for Solana Token Discovery

This module provides a unified self-healing API integration layer that
automatically manages all API clients and ensures continuous operation
even during API outages.

Key features:
1. Universal API client management
2. Automatic health checks and healing 
3. Cross-API fallback support
4. Circuit breaker pattern implementation
5. Real-time monitoring and status reporting
"""

import os
import json
import time
import asyncio
import logging
from typing import Dict, List, Any, Optional, Tuple, Union, Set

# Import all adaptive API clients
from adaptive_solscan_client import AdaptiveSolScanClient
from adaptive_birdeye_client import AdaptiveBirdEyeClient
from adaptive_dexscreener_client import AdaptiveDexScreenerClient
from adaptive_jupiter_client import AdaptiveJupiterClient
from api_health_monitor import APIHealthMonitor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("universal_api.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("universal_api")

class UniversalAPIIntegration:
    """
    Universal API Integration provides a unified interface for all Solana API clients
    with automatic self-healing capabilities.
    """
    
    def __init__(self):
        """Initialize the universal API integration"""
        # Initialize all API clients
        self.solscan_client = AdaptiveSolScanClient()
        self.birdeye_client = AdaptiveBirdEyeClient()
        self.dexscreener_client = AdaptiveDexScreenerClient()
        self.jupiter_client = AdaptiveJupiterClient()
        
        # Initialize health monitor
        self.health_monitor = APIHealthMonitor()
        
        # Track API preferences for different operations
        self.api_preferences = {
            "token_info": ["solscan", "birdeye", "helius"],
            "token_price": ["birdeye", "jupiter", "solscan"],
            "token_holders": ["solscan", "birdeye"],
            "new_tokens": ["birdeye", "dexscreener", "solscan"]
        }
        
        # Client mapping
        self.client_mapping = {
            "solscan": self.solscan_client,
            "birdeye": self.birdeye_client,
            "dexscreener": self.dexscreener_client,
            "jupiter": self.jupiter_client
        }
        
        # Operation statistics
        self.stats = {
            "requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "healings": 0,
            "fallbacks_used": 0
        }
        
        # Initialize state
        self.initialized = False
        self.is_running = False
        
    async def initialize(self):
        """Initialize all API clients and health monitor"""
        logger.info("Initializing Universal API Integration")
        
        # Initialize all clients
        await self.solscan_client.ensure_session()
        await self.birdeye_client.ensure_session()
        await self.dexscreener_client.ensure_session()
        await self.jupiter_client.ensure_session()
        
        # Start health monitoring in background
        asyncio.create_task(self.health_monitor.start_monitoring())
        
        self.initialized = True
        self.is_running = True
        logger.info("✅ Universal API Integration initialized")
        
    async def shutdown(self):
        """Shutdown all API clients and health monitor"""
        logger.info("Shutting down Universal API Integration")
        
        self.is_running = False
        
        # Stop health monitoring
        await self.health_monitor.stop_monitoring()
        
        # Close all client sessions
        await self.solscan_client.close()
        await self.birdeye_client.close()
        await self.dexscreener_client.close()
        await self.jupiter_client.close()
        
        logger.info("✅ Universal API Integration shutdown complete")
        
    def _get_api_status(self, api_name: str) -> str:
        """
        Get the current status of an API
        
        Args:
            api_name: Name of the API
            
        Returns:
            Status string ("healthy", "unhealthy", or "unknown")
        """
        if not hasattr(self.health_monitor, "health_status"):
            return "unknown"
            
        health_status = self.health_monitor.health_status
        
        if api_name not in health_status:
            return "unknown"
            
        return health_status[api_name]["status"]
        
    def _is_api_healthy(self, api_name: str) -> bool:
        """
        Check if an API is healthy
        
        Args:
            api_name: Name of the API
            
        Returns:
            True if the API is healthy, False otherwise
        """
        return self._get_api_status(api_name) == "healthy"
        
    async def _get_client_for_operation(self, operation: str) -> Any:
        """
        Get the best available client for a given operation
        
        Args:
            operation: Operation type ("token_info", "token_price", etc.)
            
        Returns:
            The best available client or None if no clients are available
        """
        if operation not in self.api_preferences:
            logger.error(f"Unknown operation: {operation}")
            return None
            
        # Get the list of preferred APIs for this operation
        preferred_apis = self.api_preferences[operation]
        
        # Try each API in order of preference
        for api_name in preferred_apis:
            # Skip unhealthy APIs
            if not self._is_api_healthy(api_name):
                logger.warning(f"API {api_name} is unhealthy, trying next alternative")
                continue
                
            # Get the client
            if api_name in self.client_mapping:
                logger.info(f"Using {api_name} for {operation}")
                return self.client_mapping[api_name]
                
        # If we get here, no healthy APIs are available
        logger.warning(f"No healthy APIs available for {operation}, using first preference regardless of health")
        
        # Fall back to the first preference regardless of health
        first_preference = preferred_apis[0]
        return self.client_mapping.get(first_preference)
        
    async def get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token information using the best available API
        
        Args:
            token_address: Token address
            
        Returns:
            Token information or None on failure
        """
        self.stats["requests"] += 1
        
        # Get the best client for token info
        client = await self._get_client_for_operation("token_info")
        
        if not client:
            logger.error("No client available for token info")
            self.stats["failed_requests"] += 1
            return None
            
        # Try to get token info
        try:
            token_info = await client.get_token_info(token_address)
            
            if token_info:
                logger.info(f"✅ Got token info for {token_address}")
                self.stats["successful_requests"] += 1
                return token_info
                
            # If primary client fails, try alternatives
            logger.warning(f"Primary client failed to get token info for {token_address}, trying alternatives")
            
            for api_name in self.api_preferences["token_info"][1:]:
                if api_name in self.client_mapping:
                    alt_client = self.client_mapping[api_name]
                    logger.info(f"Trying alternative client {api_name} for token info")
                    
                    alt_token_info = await alt_client.get_token_info(token_address)
                    
                    if alt_token_info:
                        logger.info(f"✅ Got token info from alternative client {api_name}")
                        self.stats["fallbacks_used"] += 1
                        self.stats["successful_requests"] += 1
                        return alt_token_info
            
            # If we get here, all attempts failed
            logger.error(f"❌ All attempts to get token info for {token_address} failed")
            self.stats["failed_requests"] += 1
            return None
            
        except Exception as e:
            logger.error(f"Error getting token info: {e}")
            self.stats["failed_requests"] += 1
            return None
            
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get token price using the best available API
        
        Args:
            token_address: Token address
            
        Returns:
            Token price or None on failure
        """
        self.stats["requests"] += 1
        
        # Get the best client for token price
        client = await self._get_client_for_operation("token_price")
        
        if not client:
            logger.error("No client available for token price")
            self.stats["failed_requests"] += 1
            return None
            
        # Try to get token price
        try:
            price = await client.get_token_price(token_address)
            
            if price is not None:
                logger.info(f"✅ Got token price for {token_address}: {price}")
                self.stats["successful_requests"] += 1
                return price
                
            # If primary client fails, try alternatives
            logger.warning(f"Primary client failed to get token price for {token_address}, trying alternatives")
            
            for api_name in self.api_preferences["token_price"][1:]:
                if api_name in self.client_mapping:
                    alt_client = self.client_mapping[api_name]
                    logger.info(f"Trying alternative client {api_name} for token price")
                    
                    alt_price = await alt_client.get_token_price(token_address)
                    
                    if alt_price is not None:
                        logger.info(f"✅ Got token price from alternative client {api_name}: {alt_price}")
                        self.stats["fallbacks_used"] += 1
                        self.stats["successful_requests"] += 1
                        return alt_price
            
            # If we get here, all attempts failed
            logger.error(f"❌ All attempts to get token price for {token_address} failed")
            self.stats["failed_requests"] += 1
            return None
            
        except Exception as e:
            logger.error(f"Error getting token price: {e}")
            self.stats["failed_requests"] += 1
            return None
            
    async def get_token_holders(self, token_address: str, limit: int = 20) -> Optional[List[Dict[str, Any]]]:
        """
        Get token holders using the best available API
        
        Args:
            token_address: Token address
            limit: Maximum number of holders to return
            
        Returns:
            List of token holders or None on failure
        """
        self.stats["requests"] += 1
        
        # Get the best client for token holders
        client = await self._get_client_for_operation("token_holders")
        
        if not client:
            logger.error("No client available for token holders")
            self.stats["failed_requests"] += 1
            return None
            
        # Try to get token holders
        try:
            holders = await client.get_token_holders(token_address, limit=limit)
            
            if holders:
                logger.info(f"✅ Got {len(holders)} token holders for {token_address}")
                self.stats["successful_requests"] += 1
                return holders
                
            # If primary client fails, try alternatives
            logger.warning(f"Primary client failed to get token holders for {token_address}, trying alternatives")
            
            for api_name in self.api_preferences["token_holders"][1:]:
                if api_name in self.client_mapping:
                    alt_client = self.client_mapping[api_name]
                    logger.info(f"Trying alternative client {api_name} for token holders")
                    
                    alt_holders = await alt_client.get_token_holders(token_address, limit=limit)
                    
                    if alt_holders:
                        logger.info(f"✅ Got {len(alt_holders)} token holders from alternative client {api_name}")
                        self.stats["fallbacks_used"] += 1
                        self.stats["successful_requests"] += 1
                        return alt_holders
            
            # If we get here, all attempts failed
            logger.error(f"❌ All attempts to get token holders for {token_address} failed")
            self.stats["failed_requests"] += 1
            return None
            
        except Exception as e:
            logger.error(f"Error getting token holders: {e}")
            self.stats["failed_requests"] += 1
            return None

    async def find_new_tokens(self, max_age_hours: int = 48, keywords: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Find new tokens using the best available APIs
        
        Args:
            max_age_hours: Maximum age of tokens in hours
            keywords: Optional list of keywords to filter tokens
            
        Returns:
            List of new tokens
        """
        self.stats["requests"] += 1
        
        # Get the best client for new tokens
        client = await self._get_client_for_operation("new_tokens")
        
        if not client:
            logger.error("No client available for finding new tokens")
            self.stats["failed_requests"] += 1
            return []
            
        # Try to find new tokens
        try:
            tokens = await client.find_new_tokens(max_age_hours=max_age_hours, keywords=keywords)
            
            if tokens:
                logger.info(f"✅ Found {len(tokens)} new tokens")
                self.stats["successful_requests"] += 1
                return tokens
                
            # If primary client fails, try alternatives
            logger.warning(f"Primary client failed to find new tokens, trying alternatives")
            
            for api_name in self.api_preferences["new_tokens"][1:]:
                if api_name in self.client_mapping:
                    alt_client = self.client_mapping[api_name]
                    logger.info(f"Trying alternative client {api_name} for new tokens")
                    
                    alt_tokens = await alt_client.find_new_tokens(max_age_hours=max_age_hours, keywords=keywords)
                    
                    if alt_tokens:
                        logger.info(f"✅ Found {len(alt_tokens)} new tokens from alternative client {api_name}")
                        self.stats["fallbacks_used"] += 1
                        self.stats["successful_requests"] += 1
                        return alt_tokens
            
            # If we get here, all attempts failed
            logger.error("❌ All attempts to find new tokens failed")
            self.stats["failed_requests"] += 1
            return []
            
        except Exception as e:
            logger.error(f"Error finding new tokens: {e}")
            self.stats["failed_requests"] += 1
            return []
    
    def get_api_health_status(self) -> Dict[str, Any]:
        """
        Get the current health status of all APIs
        
        Returns:
            Dictionary with health status information
        """
        return self.health_monitor.get_health_status()
        
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get API usage statistics
        
        Returns:
            Dictionary with usage statistics
        """
        return self.stats
        
    async def _health_check_task(self):
        """Background task to periodically check and report API health"""
        while self.is_running:
            try:
                # Get current health status
                health_status = self.get_api_health_status()
                
                # Log overall health status
                healthy_count = sum(1 for api, status in health_status.items() 
                                   if status["status"] == "healthy")
                total_count = len(health_status)
                
                logger.info(f"API Health Status: {healthy_count}/{total_count} APIs healthy")
                
                # Log details for unhealthy APIs
                for api_name, status in health_status.items():
                    if status["status"] != "healthy":
                        logger.warning(f"⚠️ {api_name} API is {status['status']}")
                
                # Save statistics
                self._save_statistics()
                
                # Wait before next check
                await asyncio.sleep(300)  # 5 minutes
                
            except Exception as e:
                logger.error(f"Error in health check task: {e}")
                await asyncio.sleep(60)
    
    def _save_statistics(self):
        """Save statistics to a file"""
        try:
            # Combine stats and API health
            combined_stats = {
                "api_stats": self.stats,
                "api_health": self.health_monitor.get_health_status()
            }
            
            with open("api_statistics.json", "w") as f:
                json.dump(combined_stats, f)
                
            logger.info("Saved API statistics")
            
        except Exception as e:
            logger.error(f"Error saving statistics: {e}")
            
async def test_integration():
    """Test the universal API integration"""
    integration = UniversalAPIIntegration()
    await integration.initialize()
    
    try:
        # Test token info
        logger.info("Testing token info...")
        token_info = await integration.get_token_info("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263")  # BONK
        logger.info(f"Token info: {token_info}")
        
        # Test token price
        logger.info("Testing token price...")
        price = await integration.get_token_price("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263")  # BONK
        logger.info(f"Token price: {price}")
        
        # Test token holders
        logger.info("Testing token holders...")
        holders = await integration.get_token_holders("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263")  # BONK
        logger.info(f"Token holders: {len(holders) if holders else 0}")
        
        # Test finding new tokens
        logger.info("Testing find new tokens...")
        new_tokens = await integration.find_new_tokens(max_age_hours=24)
        logger.info(f"New tokens: {len(new_tokens)}")
        
        # Get statistics
        logger.info("API Statistics:")
        stats = integration.get_statistics()
        for key, value in stats.items():
            logger.info(f"  {key}: {value}")
            
        # Get health status
        logger.info("API Health Status:")
        health_status = integration.get_api_health_status()
        for api_name, status in health_status.items():
            logger.info(f"  {api_name}: {status['status']}")
            
    finally:
        await integration.shutdown()

if __name__ == "__main__":
    asyncio.run(test_integration())