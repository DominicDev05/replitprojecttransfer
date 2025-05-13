#!/usr/bin/env python3
"""
Universal API Integration

This module provides a unified interface to all the API clients with integrated
health monitoring and automatic fallback mechanisms. It intelligently selects
the best API to use for each operation and handles errors gracefully.
"""

import os
import json
import time
import logging
import asyncio
import datetime
from typing import Dict, List, Any, Optional, Union, Tuple

# Import API clients - try/except for each client to handle missing imports
try:
    from adaptive_solscan_client import AdaptiveSolScanClient
    SOLSCAN_AVAILABLE = True
except ImportError:
    SOLSCAN_AVAILABLE = False
    
try:
    from adaptive_birdeye_client import AdaptiveBirdEyeClient
    BIRDEYE_AVAILABLE = True
except ImportError:
    BIRDEYE_AVAILABLE = False
    
try:
    from adaptive_dexscreener_client import AdaptiveDexScreenerClient
    DEXSCREENER_AVAILABLE = True
except ImportError:
    DEXSCREENER_AVAILABLE = False
    
try:
    from adaptive_jupiter_client import AdaptiveJupiterClient
    JUPITER_AVAILABLE = True
except ImportError:
    JUPITER_AVAILABLE = False
    
try:
    from adaptive_helius_client import AdaptiveHeliusClient
    HELIUS_AVAILABLE = True
except ImportError:
    HELIUS_AVAILABLE = False
    
try:
    from adaptive_goplus_client import AdaptiveGoPlusClient
    GOPLUS_AVAILABLE = True
except ImportError:
    GOPLUS_AVAILABLE = False

try:
    from api_health_monitor import APIHealthMonitor
    HEALTH_MONITOR_AVAILABLE = True
except ImportError:
    HEALTH_MONITOR_AVAILABLE = False

try:
    from api_endpoint_discovery import api_discovery
    API_DISCOVERY_AVAILABLE = True
except ImportError:
    API_DISCOVERY_AVAILABLE = False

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
    Universal API integration that unifies all API clients and provides
    intelligent routing and fallback mechanisms.
    """
    
    def __init__(self):
        """Initialize the universal API integration"""
        # API clients
        self.solscan_client = None
        self.birdeye_client = None
        self.dexscreener_client = None
        self.jupiter_client = None
        self.helius_client = None
        self.goplus_client = None
        
        # Health monitor
        self.health_monitor = None
        
        # Statistics
        self.stats = {
            "requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "healings": 0,
            "fallbacks_used": 0
        }
        
        # Operation preferences - which APIs to try in which order for each operation
        self.operation_preferences = {
            "token_info": ["solscan", "helius", "birdeye", "jupiter"],
            "token_price": ["birdeye", "jupiter", "dexscreener", "solscan"],
            "token_holders": ["solscan", "birdeye", "helius"],
            "new_tokens": ["birdeye", "dexscreener", "jupiter", "solscan"],
            "token_security": ["goplus"]
        }
        
        logger.info("Initializing Universal API Integration")
    
    async def initialize(self) -> bool:
        """
        Initialize all API clients and health monitoring
        
        Returns:
            True if initialization was successful, False otherwise
        """
        logger.info("Initializing Universal API Integration")
        
        try:
            # Initialize API clients if available
            if SOLSCAN_AVAILABLE:
                self.solscan_client = AdaptiveSolScanClient()
                await self.solscan_client.ensure_session()
                
            if BIRDEYE_AVAILABLE:
                self.birdeye_client = AdaptiveBirdEyeClient()
                await self.birdeye_client.ensure_session()
                
            if DEXSCREENER_AVAILABLE:
                self.dexscreener_client = AdaptiveDexScreenerClient()
                await self.dexscreener_client.ensure_session()
                
            if JUPITER_AVAILABLE:
                self.jupiter_client = AdaptiveJupiterClient()
                await self.jupiter_client.ensure_session()
                
            if HELIUS_AVAILABLE:
                self.helius_client = AdaptiveHeliusClient()
                await self.helius_client.ensure_session()
                
            if GOPLUS_AVAILABLE:
                self.goplus_client = AdaptiveGoPlusClient()
                await self.goplus_client.ensure_session()
            
            # Initialize health monitor if available
            if HEALTH_MONITOR_AVAILABLE:
                self.health_monitor = APIHealthMonitor()
                await self.health_monitor.start()
                
            # Initialize API discovery if available
            if API_DISCOVERY_AVAILABLE:
                await api_discovery.start()
                
            logger.info("✅ Universal API Integration initialized")
            return True
            
        except Exception as e:
            logger.error(f"Error initializing Universal API Integration: {e}")
            return False
    
    async def shutdown(self) -> None:
        """Shutdown all API clients and health monitoring"""
        logger.info("Shutting down Universal API Integration")
        
        # Close API clients
        if self.solscan_client:
            await self.solscan_client.close()
            
        if self.birdeye_client:
            await self.birdeye_client.close()
            
        if self.dexscreener_client:
            await self.dexscreener_client.close()
            
        if self.jupiter_client:
            await self.jupiter_client.close()
            
        if self.helius_client:
            await self.helius_client.close()
            
        if self.goplus_client:
            await self.goplus_client.close()
            
        # Stop health monitor
        if self.health_monitor:
            await self.health_monitor.stop()
            
        logger.info("Universal API Integration shutdown complete")
    
    def get_api_health_status(self) -> Dict[str, Dict[str, Any]]:
        """
        Get the current health status of all APIs
        
        Returns:
            Dictionary with API health status information
        """
        health_status = {}
        
        # If we have a health monitor, use it
        if self.health_monitor:
            return self.health_monitor.get_status()
            
        # Otherwise, create a basic status report
        api_clients = {
            "solscan": self.solscan_client,
            "birdeye": self.birdeye_client,
            "dexscreener": self.dexscreener_client,
            "jupiter": self.jupiter_client,
            "helius": self.helius_client,
            "goplus": self.goplus_client
        }
        
        for api_name, client in api_clients.items():
            if client:
                status = "unknown"
                # For now, assume all APIs are unknown without health monitor
                health_status[api_name] = {
                    "status": status,
                    "last_successful_check": None,
                    "current_base_url": getattr(client, "base_url", None),
                    "response_time": None,
                    "error_count": 0,
                    "success_count": 0,
                    "consecutive_failures": 0,
                    "circuit_open": False,
                    "last_error": None
                }
        
        return health_status
    
    def get_statistics(self) -> Dict[str, int]:
        """
        Get operation statistics
        
        Returns:
            Dictionary with statistics
        """
        return self.stats
    
    def _is_api_healthy(self, api_name: str) -> bool:
        """
        Check if an API is healthy
        
        Args:
            api_name: Name of the API to check
            
        Returns:
            True if the API is healthy, False otherwise
        """
        if self.health_monitor:
            status = self.health_monitor.get_api_status(api_name)
            return status["status"] == "healthy"
            
        # Without health monitor, assume APIs are healthy
        return True
    
    def _get_client_for_api(self, api_name: str) -> Any:
        """
        Get the client for a specific API
        
        Args:
            api_name: Name of the API
            
        Returns:
            API client or None if not available
        """
        clients = {
            "solscan": self.solscan_client,
            "birdeye": self.birdeye_client,
            "dexscreener": self.dexscreener_client,
            "jupiter": self.jupiter_client,
            "helius": self.helius_client,
            "goplus": self.goplus_client
        }
        
        return clients.get(api_name)
    
    async def _execute_with_fallback(self, operation: str, method_name: str, *args, **kwargs) -> Optional[Any]:
        """
        Execute an API operation with automatic fallback
        
        Args:
            operation: Operation type (token_info, token_price, etc.)
            method_name: Method name to call on the client
            *args: Positional arguments for the method
            **kwargs: Keyword arguments for the method
            
        Returns:
            Operation result or None on failure
        """
        self.stats["requests"] += 1
        
        # Get operation preferences
        preferences = self.operation_preferences.get(operation, [])
        if not preferences:
            logger.error(f"No API preferences defined for operation {operation}")
            self.stats["failed_requests"] += 1
            return None
        
        # Try each API in order of preference
        for api_name in preferences:
            # Check if API is healthy
            if not self._is_api_healthy(api_name):
                logger.warning(f"API {api_name} is unhealthy, trying next alternative")
                continue
                
            # Get client for API
            client = self._get_client_for_api(api_name)
            if not client:
                logger.warning(f"API {api_name} client not available, trying next alternative")
                continue
                
            # Check if client has the requested method
            method = getattr(client, method_name, None)
            if not method:
                logger.warning(f"API {api_name} does not support method {method_name}, trying next alternative")
                continue
                
            # Execute method
            try:
                result = await method(*args, **kwargs)
                
                # If successful, update stats and return result
                if result is not None:
                    self.stats["successful_requests"] += 1
                    return result
                    
                # If result is None, try next alternative
                logger.warning(f"API {api_name} returned None for {operation}, trying next alternative")
                
            except Exception as e:
                logger.error(f"Error executing {operation} with API {api_name}: {e}")
                
                # If we have a health monitor, record the error
                if self.health_monitor:
                    self.health_monitor.record_api_error(api_name, str(e))
                    
                # Try next alternative
        
        # If we get here, all APIs failed
        logger.warning(f"No healthy APIs available for {operation}, using first preference regardless of health")
        self.stats["fallbacks_used"] += 1
        
        # Try first preference again regardless of health
        api_name = preferences[0]
        client = self._get_client_for_api(api_name)
        
        if not client:
            logger.error(f"API {api_name} client not available, cannot execute {operation}")
            self.stats["failed_requests"] += 1
            return None
            
        # Check if client has the requested method
        method = getattr(client, method_name, None)
        if not method:
            logger.error(f"API {api_name} does not support method {method_name}, cannot execute {operation}")
            self.stats["failed_requests"] += 1
            return None
            
        # Execute method
        try:
            result = await method(*args, **kwargs)
            
            # If successful, update stats and return result
            if result is not None:
                self.stats["successful_requests"] += 1
                return result
                
            # If result is None, operation failed
            logger.error(f"API {api_name} returned None for {operation}")
            self.stats["failed_requests"] += 1
            return None
            
        except Exception as e:
            logger.error(f"Error executing {operation} with API {api_name}: {e}")
            self.stats["failed_requests"] += 1
            return None
    
    async def get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token information using the best available API
        
        Args:
            token_address: Token address
            
        Returns:
            Token information or None on failure
        """
        return await self._execute_with_fallback("token_info", "get_token_info", token_address)
    
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get token price using the best available API
        
        Args:
            token_address: Token address
            
        Returns:
            Token price or None on failure
        """
        return await self._execute_with_fallback("token_price", "get_token_price", token_address)
    
    async def get_token_holders(self, token_address: str, limit: int = 20) -> Optional[List[Dict[str, Any]]]:
        """
        Get token holders using the best available API
        
        Args:
            token_address: Token address
            limit: Maximum number of holders to return
            
        Returns:
            List of token holders or None on failure
        """
        return await self._execute_with_fallback("token_holders", "get_token_holders", token_address, limit=limit)
    
    async def verify_token_security(self, token_address: str, 
                              min_score: float = 50.0) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Verify token security using the best available API
        Primary: GoPlus
        Fallbacks: Custom security checks
        
        Args:
            token_address: Token address
            min_score: Minimum security score required (0-100)
            
        Returns:
            Tuple of (is_safe, details)
        """
        # Try GoPlus first
        if self.goplus_client and self._is_api_healthy("goplus"):
            try:
                is_safe, details = await self.goplus_client.verify_token_safety(token_address, min_score)
                if details is not None:  # Successful response
                    self.stats["successful_requests"] += 1
                    return is_safe, details
            except Exception as e:
                logger.error(f"Error verifying token security with GoPlus: {e}")
                if self.health_monitor:
                    self.health_monitor.record_api_error("goplus", str(e))
        
        # If GoPlus failed or not available, use fallback security verification
        logger.warning("GoPlus verification failed, using alternative security checks")
        self.stats["fallbacks_used"] += 1
        
        # Get token info for alternative security check
        token_info = await self.get_token_info(token_address)
        if not token_info:
            logger.error(f"Cannot verify token security: no token info available for {token_address}")
            self.stats["failed_requests"] += 1
            return False, {"score": 0, "is_safe": False, "issues": ["No token information available"]}
            
        # Get token holders
        holders = await self.get_token_holders(token_address, limit=5)
        
        # Enhanced custom security verification logic
        # This provides comprehensive security checks even without GoPlus
        issues = []
        warnings = []
        score = 100.0  # Start with perfect score
        
        # 1. Check token metadata
        if not token_info.get("name"):
            issues.append("Missing token name")
            score -= 15
            
        if not token_info.get("symbol"):
            issues.append("Missing token symbol")
            score -= 10
            
        if not token_info.get("decimals"):
            issues.append("Missing token decimals")
            score -= 10
        
        # 2. Check creation time (new tokens are riskier)
        creation_time = token_info.get("creation_time") or token_info.get("timestamp")
        if creation_time:
            token_age_hours = (time.time() - creation_time) / 3600
            if token_age_hours < 6:
                issues.append("Token created less than 6 hours ago")
                score -= 15
            elif token_age_hours < 24:
                warnings.append("Token created less than 24 hours ago")
                score -= 5
        else:
            warnings.append("Unknown token age")
            score -= 5
        
        # 3. Check holder distribution
        if holders:
            # Check if top holder has too much supply
            top_holder_pct = holders[0].get("percentage", 0) if holders else 0
            if top_holder_pct > 80:
                issues.append(f"Single holder owns {top_holder_pct}% of supply")
                score -= 30
            elif top_holder_pct > 50:
                issues.append(f"Single holder owns {top_holder_pct}% of supply")
                score -= 15
            elif top_holder_pct > 30:
                warnings.append(f"Single holder owns {top_holder_pct}% of supply")
                score -= 5
                
            # Too few holders is a risk
            if len(holders) < 3:
                issues.append(f"Only {len(holders)} holders detected")
                score -= 15
            elif len(holders) < 10:
                warnings.append(f"Limited holder distribution ({len(holders)} holders)")
                score -= 5
                
            # Check holder distribution - if top 5 holders own >90%
            top5_total = sum(h.get("percentage", 0) for h in holders[:5]) if len(holders) >= 5 else 100
            if top5_total > 90:
                issues.append(f"Top 5 holders own {top5_total:.1f}% of supply")
                score -= 10
            elif top5_total > 70:
                warnings.append(f"Top 5 holders own {top5_total:.1f}% of supply")
                score -= 5
        else:
            issues.append("Could not retrieve holder information")
            score -= 20
            
        # 4. Additional checks
        if token_info.get("total_supply") == 0:
            issues.append("Zero total supply")
            score -= 15
            
        if token_info.get("mint_authority") and token_info.get("mint_authority") != "disabled":
            warnings.append("Mint authority not disabled")
            score -= 10
            
        # Ensure score is between 0 and 100
        score = max(0, min(100, score))
        
        # Determine if token is safe based on score
        is_safe = score >= min_score
        
        # Create details
        details = {
            "score": score,
            "is_safe": is_safe,
            "issues": issues,
            "method": "alternative",
            "raw_data": {
                "token_info": token_info,
                "holders": holders
            }
        }
        
        self.stats["successful_requests"] += 1
        return is_safe, details
        
    async def find_new_tokens(self, max_age_hours: int = 48, keywords: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Find new tokens using the best available APIs
        
        Args:
            max_age_hours: Maximum age of tokens in hours
            keywords: Optional list of keywords to filter tokens
            
        Returns:
            List of new tokens
        """
        all_tokens = []
        
        # Try each API in order of preference
        for api_name in self.operation_preferences.get("new_tokens", []):
            # Check if API is healthy
            if not self._is_api_healthy(api_name):
                logger.warning(f"API {api_name} is unhealthy, trying next alternative for new tokens")
                continue
                
            # Get client for API
            client = self._get_client_for_api(api_name)
            if not client:
                logger.warning(f"API {api_name} client not available, trying next alternative for new tokens")
                continue
                
            # Check if client has the requested method
            method = getattr(client, "find_new_tokens", None)
            if not method:
                logger.warning(f"API {api_name} does not support find_new_tokens, trying next alternative")
                continue
                
            # Execute method
            try:
                tokens = await method(max_age_hours=max_age_hours, keywords=keywords)
                
                # If successful, add tokens to the list
                if tokens:
                    logger.info(f"Found {len(tokens)} new tokens from API {api_name}")
                    all_tokens.extend(tokens)
                    
            except Exception as e:
                logger.error(f"Error finding new tokens with API {api_name}: {e}")
                
                # If we have a health monitor, record the error
                if self.health_monitor:
                    self.health_monitor.record_api_error(api_name, str(e))
        
        # Remove duplicates
        seen_addresses = set()
        unique_tokens = []
        
        for token in all_tokens:
            address = token.get("address")
            if address and address not in seen_addresses:
                seen_addresses.add(address)
                unique_tokens.append(token)
        
        return unique_tokens

# Create global instance
api_integration = UniversalAPIIntegration()

async def initialize_api_integration():
    """Initialize the universal API integration"""
    await api_integration.initialize()
    
async def shutdown_api_integration():
    """Shutdown the universal API integration"""
    await api_integration.shutdown()

if __name__ == "__main__":
    """Run as a standalone module for testing"""
    async def main():
        # Initialize
        await initialize_api_integration()
        
        try:
            # Test token info
            token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"  # BONK
            logger.info(f"Getting info for token {token_address}")
            token_info = await api_integration.get_token_info(token_address)
            
            if token_info:
                logger.info(f"Successfully got token info: {json.dumps(token_info, indent=2)}")
            else:
                logger.error(f"Failed to get token info for {token_address}")
                
            # Test token price
            logger.info(f"Getting price for token {token_address}")
            price = await api_integration.get_token_price(token_address)
            
            if price is not None:
                logger.info(f"Successfully got token price: {price}")
            else:
                logger.error(f"Failed to get token price for {token_address}")
                
            # Get statistics
            logger.info(f"API Integration Statistics: {api_integration.get_statistics()}")
            
        finally:
            # Shutdown
            await shutdown_api_integration()
    
    # Run the test
    asyncio.run(main())