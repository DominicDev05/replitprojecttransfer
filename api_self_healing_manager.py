#!/usr/bin/env python3
"""
API Self-Healing Manager

This module provides a centralized manager for the self-healing API system.
It starts and manages all components of the self-healing system and provides
an interface for the main application to access the unified API integration.

Key features:
1. Centralized management of all API integration components
2. Automatic startup of health monitoring and self-healing
3. Single entry point for API access
4. Consolidated logging and health status reporting
5. Graceful startup, shutdown, and error handling
"""

import os
import json
import time
import asyncio
import logging
import signal
import datetime
from typing import Dict, List, Any, Optional, Tuple, Union

from universal_api_integration import UniversalAPIIntegration

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_healing_manager.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_healing_manager")

class APISelfHealingManager:
    """
    Manages the self-healing API system and provides a unified interface
    for accessing all API functionality.
    """
    
    _instance = None
    
    def __new__(cls):
        """Create a singleton instance"""
        if cls._instance is None:
            cls._instance = super(APISelfHealingManager, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        """Initialize the API self-healing manager"""
        if self._initialized:
            return
            
        logger.info("Initializing API Self-Healing Manager")
        
        # Universal API integration
        self.api_integration = None
        
        # System state
        self.is_running = False
        self.startup_time = None
        self.state = "initializing"
        self.last_error = None
        self.ready = False
        
        # Background tasks
        self.background_tasks = []
        
        self._initialized = True
        
    async def start(self):
        """Start the API self-healing manager and all components"""
        if self.is_running:
            logger.warning("API Self-Healing Manager is already running")
            return
            
        logger.info("🚀 Starting API Self-Healing Manager")
        
        try:
            self.startup_time = datetime.datetime.now()
            self.state = "starting"
            self.is_running = True
            
            # Initialize the universal API integration
            self.api_integration = UniversalAPIIntegration()
            await self.api_integration.initialize()
            
            # Start background health check task
            health_check_task = asyncio.create_task(self._health_check_task())
            self.background_tasks.append(health_check_task)
            
            # Mark as ready
            self.state = "running"
            self.ready = True
            logger.info("✅ API Self-Healing Manager started successfully")
            
            return True
            
        except Exception as e:
            logger.error(f"Error starting API Self-Healing Manager: {e}")
            self.last_error = str(e)
            self.state = "error"
            self.is_running = False
            return False
            
    async def stop(self):
        """Stop the API self-healing manager and all components"""
        if not self.is_running:
            logger.warning("API Self-Healing Manager is not running")
            return
            
        logger.info("Stopping API Self-Healing Manager")
        
        try:
            self.state = "stopping"
            self.is_running = False
            self.ready = False
            
            # Cancel all background tasks
            for task in self.background_tasks:
                if not task.done():
                    task.cancel()
                    
            self.background_tasks = []
            
            # Shutdown the universal API integration
            if self.api_integration:
                await self.api_integration.shutdown()
                
            self.state = "stopped"
            logger.info("✅ API Self-Healing Manager stopped successfully")
            
        except Exception as e:
            logger.error(f"Error stopping API Self-Healing Manager: {e}")
            self.last_error = str(e)
            self.state = "error"
            
    async def _health_check_task(self):
        """Background task for monitoring the health of the API integration"""
        while self.is_running:
            try:
                # Skip if not ready
                if not self.ready:
                    await asyncio.sleep(5)
                    continue
                    
                # Check API health status
                if self.api_integration:
                    health_status = self.api_integration.get_api_health_status()
                    
                    # Count healthy APIs
                    total_apis = len(health_status)
                    healthy_apis = sum(1 for _, status in health_status.items() 
                                     if status["status"] == "healthy")
                    
                    logger.info(f"API Health Status: {healthy_apis}/{total_apis} APIs healthy")
                    
                    # Log details for unhealthy APIs
                    for api_name, status in health_status.items():
                        if status["status"] != "healthy":
                            logger.warning(f"⚠️ {api_name} API is {status['status']}")
                            
                # Wait before next check
                await asyncio.sleep(300)  # 5 minutes
                
            except asyncio.CancelledError:
                logger.info("Health check task cancelled")
                break
                
            except Exception as e:
                logger.error(f"Error in health check task: {e}")
                await asyncio.sleep(60)
                
    def get_status(self) -> Dict[str, Any]:
        """
        Get the current status of the API self-healing manager
        
        Returns:
            Dictionary with status information
        """
        status = {
            "state": self.state,
            "ready": self.ready,
            "running": self.is_running,
            "startup_time": self.startup_time.isoformat() if self.startup_time else None,
            "last_error": self.last_error,
            "uptime_seconds": None
        }
        
        # Calculate uptime
        if self.startup_time and self.is_running:
            uptime = datetime.datetime.now() - self.startup_time
            status["uptime_seconds"] = uptime.total_seconds()
            
        # Add API health status if available
        if self.api_integration and self.ready:
            status["api_health"] = self.api_integration.get_api_health_status()
            status["api_stats"] = self.api_integration.get_statistics()
            
        return status

    # API proxy methods - these proxy to the universal API integration
    
    async def get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token information using the best available API
        
        Args:
            token_address: Token address
            
        Returns:
            Token information or None on failure
        """
        if not self.ready or not self.api_integration:
            logger.error("API integration is not ready")
            return None
            
        return await self.api_integration.get_token_info(token_address)
        
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get token price using the best available API
        
        Args:
            token_address: Token address
            
        Returns:
            Token price or None on failure
        """
        if not self.ready or not self.api_integration:
            logger.error("API integration is not ready")
            return None
            
        return await self.api_integration.get_token_price(token_address)
        
    async def get_token_holders(self, token_address: str, limit: int = 20) -> Optional[List[Dict[str, Any]]]:
        """
        Get token holders using the best available API
        
        Args:
            token_address: Token address
            limit: Maximum number of holders to return
            
        Returns:
            List of token holders or None on failure
        """
        if not self.ready or not self.api_integration:
            logger.error("API integration is not ready")
            return None
            
        return await self.api_integration.get_token_holders(token_address, limit=limit)
        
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
        if not self.ready or not self.api_integration:
            logger.error("API integration is not ready")
            return False, {"score": 0, "is_safe": False, "issues": ["API integration not ready"]}
            
        return await self.api_integration.verify_token_security(token_address, min_score=min_score)
            
    async def find_new_tokens(self, max_age_hours: int = 48, keywords: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Find new tokens using the best available APIs
        
        Args:
            max_age_hours: Maximum age of tokens in hours
            keywords: Optional list of keywords to filter tokens
            
        Returns:
            List of new tokens
        """
        if not self.ready or not self.api_integration:
            logger.error("API integration is not ready")
            return []
            
        return await self.api_integration.find_new_tokens(max_age_hours=max_age_hours, keywords=keywords)

# Create the global instance
api_manager = APISelfHealingManager()

async def start_manager():
    """Start the API self-healing manager"""
    await api_manager.start()
    
async def stop_manager():
    """Stop the API self-healing manager"""
    await api_manager.stop()
    
def get_status() -> Dict[str, Any]:
    """Get the current status of the API self-healing manager"""
    return api_manager.get_status()
    
async def handle_signals():
    """Handle signals for graceful shutdown"""
    loop = asyncio.get_running_loop()
    
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(
            sig,
            lambda: asyncio.create_task(stop_manager())
        )
        
async def main():
    """Main entry point for running as a standalone module"""
    # Handle signals
    await handle_signals()
    
    # Start the manager
    await start_manager()
    
    try:
        # Run until interrupted
        while api_manager.is_running:
            await asyncio.sleep(1)
            
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received")
        
    finally:
        # Stop the manager
        await stop_manager()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received, exiting")