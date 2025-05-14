#!/usr/bin/env python3
"""
API Health Monitoring System Fix

This script fixes the API health monitoring system to ensure it properly
detects and recovers from DexScreener API failures.
"""

import os
import sys
import asyncio
import logging
import time
import json
import argparse
from typing import Dict, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_health_fix.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("api_health_fix")

async def fix_api_health_system():
    """
    Fix the API health monitoring system to better handle DexScreener failures.
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        # Import the health monitoring system
        from api_health_monitor import health_monitor, stop_health_monitor
        
        # First, stop any existing monitor
        logger.info("Stopping existing health monitor if running...")
        await stop_health_monitor()
        
        # Wait a moment
        await asyncio.sleep(2)
        
        # Update DexScreener endpoint URLs if needed
        logger.info("Updating DexScreener health check endpoint...")
        if hasattr(health_monitor, 'health_check_endpoints'):
            # Update the health check endpoint for DexScreener
            health_monitor.health_check_endpoints["dexscreener"] = "/pairs/solana"
            
        # Update base URLs if needed
        logger.info("Updating DexScreener base URLs...")
        if hasattr(health_monitor, 'base_urls'):
            # Ensure we have the correct DexScreener base URL
            health_monitor.base_urls["dexscreener"] = "https://api.dexscreener.com/latest/dex"
            
        # Start health monitoring
        logger.info("Starting updated health monitor...")
        await health_monitor.start()
        
        # Wait a moment for initial health checks
        await asyncio.sleep(5)
        
        # Check and log API status
        status = health_monitor.get_status()
        for api_name, api_status in status.items():
            status_str = api_status.get("status", "unknown")
            last_check = api_status.get("last_successful_check", "never")
            
            logger.info(f"API {api_name}: {status_str}, last check: {last_check}")
            
            # Log issues
            if status_str != "healthy" or api_status.get("circuit_open", False):
                logger.warning(f"Issues detected with {api_name} API: {api_status.get('last_error', 'unknown error')}")
        
        # Force DexScreener to work using our specialized tool
        logger.info("Running DexScreener fixer in parallel...")
        
        from dex_force_work import DexScreenerFixer
        fixer = DexScreenerFixer()
        
        # Run a fix attempt
        success = await fixer.fix_dexscreener()
        
        if success:
            logger.info("Successfully fixed DexScreener API")
            
            # Update health monitor status for DexScreener
            if "dexscreener" in health_monitor.api_status:
                health_monitor.record_api_success("dexscreener")
                logger.info("Updated health monitor status for DexScreener")
        else:
            logger.warning("Could not fix DexScreener API")
        
        # Clean up
        await fixer.close()
        
        return True
        
    except Exception as e:
        logger.error(f"Error fixing API health system: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False

async def run_continuous_health_check(interval: int = 900):
    """
    Run continuous health checks to ensure APIs remain operational.
    
    Args:
        interval: Check interval in seconds (default: 15 minutes)
    """
    try:
        logger.info(f"Starting continuous health check (interval: {interval}s)")
        
        # Import health monitor components
        from api_health_monitor import health_monitor
        from dex_force_work import DexScreenerFixer
        
        fixer = DexScreenerFixer()
        
        while True:
            try:
                # Check API health status
                status = health_monitor.get_status()
                
                # Check DexScreener specifically
                dex_status = status.get("dexscreener", {})
                dex_healthy = dex_status.get("status") == "healthy" and not dex_status.get("circuit_open", False)
                
                if not dex_healthy:
                    logger.warning(f"DexScreener API is not healthy: {dex_status.get('last_error', 'unknown error')}")
                    
                    # Try to fix it
                    logger.info("Attempting to fix DexScreener API...")
                    success = await fixer.fix_dexscreener()
                    
                    if success:
                        logger.info("Successfully fixed DexScreener API")
                        health_monitor.record_api_success("dexscreener")
                    else:
                        logger.warning("Could not fix DexScreener API")
                else:
                    logger.info("DexScreener API is healthy")
                
                # Log status of all APIs
                api_status_summary = {name: data.get("status", "unknown") for name, data in status.items()}
                logger.info(f"API Status Summary: {json.dumps(api_status_summary)}")
                
            except Exception as e:
                logger.error(f"Error in health check loop: {e}")
            
            # Wait until next check
            logger.info(f"Next health check in {interval}s")
            await asyncio.sleep(interval)
            
    except asyncio.CancelledError:
        logger.info("Continuous health check cancelled")
    except Exception as e:
        logger.error(f"Error in continuous health check: {e}")
    finally:
        await fixer.close()

async def main():
    """Main function"""
    parser = argparse.ArgumentParser(description="Fix and maintain API health monitoring")
    parser.add_argument("--fix", action="store_true", help="Run a one-time fix")
    parser.add_argument("--continuous", action="store_true", help="Run continuous health checks")
    parser.add_argument("--interval", type=int, default=900, help="Check interval in seconds")
    args = parser.parse_args()
    
    if args.fix:
        # Run a one-time fix
        logger.info("Running one-time API health system fix")
        success = await fix_api_health_system()
        
        if success:
            logger.info("API health system fix completed successfully")
        else:
            logger.error("API health system fix failed")
            
    elif args.continuous:
        # Run continuous health checks
        logger.info(f"Starting continuous health checks (interval: {args.interval}s)")
        
        # First fix the system
        await fix_api_health_system()
        
        # Then run continuous checks
        await run_continuous_health_check(interval=args.interval)
    else:
        # Default: run a one-time fix
        logger.info("Running one-time API health system fix (default)")
        success = await fix_api_health_system()
        
        if success:
            logger.info("API health system fix completed successfully")
        else:
            logger.error("API health system fix failed")

if __name__ == "__main__":
    asyncio.run(main())