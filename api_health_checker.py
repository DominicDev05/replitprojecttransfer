"""
API Health Checker

This module continuously monitors the health of all critical APIs used in the pipeline,
providing real-time status information and alerting when issues are detected.
"""

import os
import json
import time
import asyncio
import logging
import argparse
from datetime import datetime
from typing import Dict, List, Optional, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("api_health.log")
    ]
)
logger = logging.getLogger(__name__)

# Import our enhanced clients
try:
    from enhanced_birdeye_fixed import EnhancedBirdEyeClient
    HAVE_ENHANCED_BIRDEYE = True
except ImportError:
    HAVE_ENHANCED_BIRDEYE = False
    logger.warning("Enhanced BirdEye client not available")

try:
    from enhanced_dexscreener_api import EnhancedDexScreenerClient
    HAVE_ENHANCED_DEXSCREENER = True
except ImportError:
    HAVE_ENHANCED_DEXSCREENER = False
    logger.warning("Enhanced DexScreener client not available")

try:
    from solscan_api import SolscanClient
    HAVE_SOLSCAN = True
except ImportError:
    HAVE_SOLSCAN = False
    logger.warning("Solscan client not available")

try:
    from helius_api import HeliusAPI
    HAVE_HELIUS = True
except ImportError:
    HAVE_HELIUS = False
    logger.warning("Helius API client not available")

# Constants
HEALTH_CHECK_INTERVAL = 60  # seconds between health checks
HEALTH_FILE = "api_health_status.json"

# API status enum
class ApiStatus:
    """Enumeration of API health statuses"""
    UNKNOWN = "unknown"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    DOWN = "down"

class ApiHealthChecker:
    """
    API Health Monitor for maintaining continuous operation
    
    This class monitors the health of all critical APIs used in the pipeline
    and provides real-time status information.
    """
    
    def __init__(self):
        """Initialize the API health checker"""
        self.api_status = {
            "birdeye": ApiStatus.UNKNOWN,
            "dexscreener": ApiStatus.UNKNOWN,
            "solscan": ApiStatus.UNKNOWN,
            "helius": ApiStatus.UNKNOWN
        }
        
        # Timestamps of last successful operations
        self.last_success = {
            "birdeye": 0,
            "dexscreener": 0,
            "solscan": 0,
            "helius": 0
        }
        
        # Error counts for degradation detection
        self.error_counts = {
            "birdeye": 0,
            "dexscreener": 0,
            "solscan": 0,
            "helius": 0
        }
        
        # Thresholds for degradation detection
        self.degraded_threshold = 3  # errors before marking as degraded
        self.down_threshold = 5      # errors before marking as down
        
        # Initialize clients
        self.birdeye_client = EnhancedBirdEyeClient() if HAVE_ENHANCED_BIRDEYE else None
        self.dexscreener_client = EnhancedDexScreenerClient() if HAVE_ENHANCED_DEXSCREENER else None
        
        # Solscan requires an API key
        solscan_api_key = os.environ.get("SOLSCAN_API_KEY")
        self.solscan_client = SolscanClient(api_key=solscan_api_key) if HAVE_SOLSCAN and solscan_api_key else None
        
        # Helius requires an API key
        helius_api_key = os.environ.get("HELIUS_API_KEY")
        self.helius_client = HeliusAPI() if HAVE_HELIUS and helius_api_key else None
        
        # Load previous status if available
        self._load_status()
    
    def _load_status(self):
        """Load status from file if available"""
        try:
            if os.path.exists(HEALTH_FILE):
                with open(HEALTH_FILE, "r") as f:
                    status_data = json.load(f)
                    
                    # Check for valid data
                    if isinstance(status_data, dict) and "api_status" in status_data:
                        self.api_status = status_data["api_status"]
                        self.last_success = status_data.get("last_success", self.last_success)
                        logger.info("Loaded API health status from file")
        except Exception as e:
            logger.error(f"Error loading API health status: {e}")
    
    def _save_status(self):
        """Save current status to file"""
        try:
            status_data = {
                "api_status": self.api_status,
                "last_success": self.last_success,
                "last_updated": int(time.time())
            }
            
            with open(HEALTH_FILE, "w") as f:
                json.dump(status_data, f, indent=2)
                
            logger.debug("Saved API health status to file")
        except Exception as e:
            logger.error(f"Error saving API health status: {e}")
    
    def update_status(self, api: str, success: bool):
        """
        Update the status of an API based on success/failure
        
        Parameters:
        - api: API identifier
        - success: Whether the operation was successful
        """
        if api not in self.api_status:
            logger.warning(f"Unknown API: {api}")
            return
            
        if success:
            # Reset error count
            self.error_counts[api] = 0
            
            # Update last success timestamp
            self.last_success[api] = int(time.time())
            
            # Update status
            if self.api_status[api] != ApiStatus.HEALTHY:
                logger.info(f"API {api} is now HEALTHY")
                self.api_status[api] = ApiStatus.HEALTHY
        else:
            # Increment error count
            self.error_counts[api] += 1
            
            # Update status based on error count
            if self.error_counts[api] >= self.down_threshold:
                if self.api_status[api] != ApiStatus.DOWN:
                    logger.warning(f"API {api} is now DOWN after {self.error_counts[api]} consecutive errors")
                    self.api_status[api] = ApiStatus.DOWN
            elif self.error_counts[api] >= self.degraded_threshold:
                if self.api_status[api] != ApiStatus.DEGRADED:
                    logger.warning(f"API {api} is now DEGRADED after {self.error_counts[api]} consecutive errors")
                    self.api_status[api] = ApiStatus.DEGRADED
        
        # Save updated status
        self._save_status()
    
    def get_status(self, api: str) -> str:
        """
        Get the current status of an API
        
        Parameters:
        - api: API identifier
        
        Returns:
        - Current API status
        """
        return self.api_status.get(api, ApiStatus.UNKNOWN)
    
    def get_all_status(self) -> Dict[str, str]:
        """
        Get the status of all APIs
        
        Returns:
        - Dictionary of API statuses
        """
        return self.api_status.copy()
    
    def get_preferred_api_order(self) -> List[str]:
        """
        Get the preferred order of APIs to use based on current health
        
        Returns:
        - List of API identifiers in preferred order
        """
        # Sort APIs by status: healthy, degraded, unknown, down
        status_priority = {
            ApiStatus.HEALTHY: 0,
            ApiStatus.DEGRADED: 1,
            ApiStatus.UNKNOWN: 2,
            ApiStatus.DOWN: 3
        }
        
        # Create a special priority map for security verification to prioritize Helius over Solscan
        api_type_priority = {
            "helius": 0,       # Prioritize Helius as our primary security API
            "solscan": 10,     # De-prioritize Solscan (only use as fallback)
            "birdeye": 1,      # Standard priority for other APIs
            "dexscreener": 1,
            "jupiter": 1
        }
        
        apis = list(self.api_status.keys())
        # Sort first by status, then by API type priority
        apis.sort(key=lambda api: (
            status_priority.get(self.api_status[api], 4),
            api_type_priority.get(api, 5)
        ))
        
        return apis
    
    async def check_birdeye_health(self) -> bool:
        """
        Check the health of the BirdEye API
        
        Returns:
        - True if healthy, False otherwise
        """
        logger.info("Checking BirdEye API health...")
        
        if not self.birdeye_client:
            logger.warning("BirdEye client not initialized")
            self.update_status("birdeye", False)
            return False
        
        try:
            # Use a known token for testing (SOL)
            sol_address = "So11111111111111111111111111111111111111112"
            token_info = await self.birdeye_client.get_token_price(sol_address)
            
            if token_info and "price" in token_info:
                logger.info(f"BirdEye API is healthy (SOL price: ${token_info.get('price', 0)})")
                self.update_status("birdeye", True)
                return True
            else:
                logger.warning("BirdEye API returned incomplete data")
                self.update_status("birdeye", False)
                return False
        except Exception as e:
            logger.error(f"Error checking BirdEye API health: {e}")
            self.update_status("birdeye", False)
            return False
    
    async def check_dexscreener_health(self) -> bool:
        """
        Check the health of the DexScreener API
        
        Returns:
        - True if healthy, False otherwise
        """
        logger.info("Checking DexScreener API health...")
        
        if not self.dexscreener_client:
            logger.warning("DexScreener client not initialized")
            self.update_status("dexscreener", False)
            return False
        
        try:
            # Search for a common token
            tokens = await self.dexscreener_client.search_tokens("solana")
            
            if tokens and len(tokens) > 0:
                logger.info(f"DexScreener API is healthy (found {len(tokens)} tokens)")
                self.update_status("dexscreener", True)
                return True
            else:
                logger.warning("DexScreener API returned no tokens")
                self.update_status("dexscreener", False)
                return False
        except Exception as e:
            logger.error(f"Error checking DexScreener API health: {e}")
            self.update_status("dexscreener", False)
            return False
    
    async def check_solscan_health(self) -> bool:
        """
        Check the health of the Solscan API
        
        Returns:
        - True if healthy, False otherwise
        """
        logger.info("Checking Solscan API health...")
        
        if not self.solscan_client:
            logger.warning("Solscan client not initialized")
            self.update_status("solscan", False)
            return False
        
        try:
            # Use a known token for testing (SOL)
            sol_address = "So11111111111111111111111111111111111111112"
            token_info = await self.solscan_client.verify_token(sol_address)
            
            if token_info and not token_info.get("error"):
                logger.info(f"Solscan API is healthy (verified SOL token)")
                self.update_status("solscan", True)
                return True
            else:
                logger.warning("Solscan API returned error or incomplete data")
                self.update_status("solscan", False)
                return False
        except Exception as e:
            logger.error(f"Error checking Solscan API health: {e}")
            self.update_status("solscan", False)
            return False
    
    async def check_helius_health(self) -> bool:
        """
        Check the health of the Helius API
        
        Returns:
        - True if healthy, False otherwise
        """
        logger.info("Checking Helius API health...")
        
        if not self.helius_client:
            logger.warning("Helius client not initialized")
            self.update_status("helius", False)
            return False
        
        try:
            # Use a known token for testing (Wrapped SOL)
            sol_address = "So11111111111111111111111111111111111111112"
            token_info = await self.helius_client.get_token_info(sol_address)
            
            if token_info and token_info.get("address") == sol_address:
                logger.info(f"Helius API is healthy (retrieved SOL token info)")
                self.update_status("helius", True)
                return True
            else:
                logger.warning("Helius API returned incomplete data")
                self.update_status("helius", False)
                return False
        except Exception as e:
            logger.error(f"Error checking Helius API health: {e}")
            self.update_status("helius", False)
            return False
    
    async def check_all_apis(self):
        """Check the health of all APIs"""
        logger.info("=== Starting API health check ===")
        
        # Run health checks, but skip Solscan if Helius is available
        # to avoid getting stuck on Solscan timeouts
        if self.helius_client:
            logger.info("Helius client available, prioritizing Helius over Solscan")
            await asyncio.gather(
                self.check_birdeye_health(),
                self.check_dexscreener_health(),
                self.check_helius_health()
            )
            # Mark Solscan as degraded since we're using Helius instead
            self.update_status("solscan", False)
        else:
            # Fall back to checking all APIs including Solscan
            await asyncio.gather(
                self.check_birdeye_health(),
                self.check_dexscreener_health(),
                self.check_solscan_health(),
                self.check_helius_health()
            )
        
        # Log overall status
        logger.info("=== API Health Status ===")
        for api, status in self.api_status.items():
            logger.info(f"{api}: {status}")
    
    async def monitor_loop(self, interval=HEALTH_CHECK_INTERVAL):
        """
        Continuously monitor API health
        
        Parameters:
        - interval: Time between health checks in seconds
        """
        logger.info(f"Starting API health monitoring (interval: {interval}s)")
        
        while True:
            try:
                await self.check_all_apis()
            except Exception as e:
                logger.error(f"Error in health check: {e}")
            
            # Wait for next check
            logger.info(f"Next health check in {interval} seconds")
            await asyncio.sleep(interval)


async def run_health_check(one_time=False):
    """
    Run health check
    
    Parameters:
    - one_time: Whether to run once or continuously
    """
    checker = ApiHealthChecker()
    
    if one_time:
        logger.info("Running one-time health check")
        await checker.check_all_apis()
    else:
        logger.info("Starting continuous health monitoring")
        await checker.monitor_loop()


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="API Health Checker")
    parser.add_argument("--once", action="store_true", help="Run a single health check and exit")
    parser.add_argument("--interval", type=int, default=HEALTH_CHECK_INTERVAL, 
                      help=f"Interval between health checks in seconds (default: {HEALTH_CHECK_INTERVAL})")
    args = parser.parse_args()
    
    asyncio.run(run_health_check(one_time=args.once))


if __name__ == "__main__":
    main()