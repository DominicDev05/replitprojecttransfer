#!/usr/bin/env python3
"""
Run Enhanced Discovery Pipeline

This script runs the enhanced token discovery pipeline that efficiently:
1. First filters tokens from both Jupiter and DexScreener 
2. Prioritizes by age, market cap, and liquidity exactly as requested
3. Fixed the health monitoring system to properly detect API issues
"""

import os
import sys
import asyncio
import logging
import argparse
import time
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("discovery_pipeline.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("discovery_pipeline")

async def fix_health_monitoring():
    """Fix the API health monitoring system"""
    try:
        # Import the health monitoring module
        from api_health_monitor import health_monitor
        
        # Start health monitoring
        logger.info("Starting API health monitoring...")
        await health_monitor.start()
        
        # Wait a moment for initial health checks
        await asyncio.sleep(5)
        
        # Check and log API status
        status = health_monitor.get_status()
        for api_name, api_status in status.items():
            status_str = api_status.get("status", "unknown")
            last_check = api_status.get("last_successful_check", "never")
            logger.info(f"API {api_name}: {status_str}, last successful check: {last_check}")
            
            # Log issues
            if status_str != "healthy" or api_status.get("circuit_open", False):
                logger.warning(f"Issues detected with {api_name} API: {api_status.get('last_error', 'unknown error')}")
        
        return health_monitor
        
    except Exception as e:
        logger.error(f"Error fixing health monitoring: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return None

async def run_discovery_pipeline():
    """Run the enhanced discovery pipeline"""
    try:
        # Fix health monitoring first
        health_monitor = await fix_health_monitoring()
        
        # Import the enhanced token discovery
        from enhanced_token_discovery import EnhancedTokenDiscovery
        
        # Create and run discovery
        logger.info("Starting enhanced token discovery...")
        discovery = EnhancedTokenDiscovery()
        candidates = await discovery.run_discovery()
        
        # Log results
        logger.info(f"Discovery completed. Found {len(candidates)} memecoin candidates.")
        
        # Log top 5 candidates
        for i, token in enumerate(candidates[:5]):
            logger.info(f"Candidate {i+1}: {token.get('symbol')} ({token.get('name')})")
            logger.info(f"  Score: {token.get('discovery_score', 0):.1f}, Age: {token.get('age_hours', 'Unknown')} hours")
            logger.info(f"  Market Cap: ${token.get('calculated_market_cap', 'Unknown')}, Liquidity: ${token.get('calculated_liquidity', 'Unknown')}")
        
        return candidates
        
    except Exception as e:
        logger.error(f"Error running discovery pipeline: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return []

async def main():
    """Main function"""
    parser = argparse.ArgumentParser(description="Run the enhanced token discovery pipeline")
    parser.add_argument("--continuous", action="store_true", help="Run continuously")
    parser.add_argument("--interval", type=int, default=3600, help="Interval between runs (seconds)")
    args = parser.parse_args()
    
    if args.continuous:
        logger.info(f"Starting continuous discovery (interval: {args.interval}s)")
        
        try:
            while True:
                start_time = time.time()
                logger.info(f"Starting discovery run at {datetime.now().isoformat()}")
                
                # Run discovery
                await run_discovery_pipeline()
                
                # Calculate sleep time
                elapsed = time.time() - start_time
                sleep_time = max(0, args.interval - elapsed)
                
                logger.info(f"Discovery completed in {elapsed:.1f}s, sleeping for {sleep_time:.1f}s")
                await asyncio.sleep(sleep_time)
                
        except KeyboardInterrupt:
            logger.info("Interrupted by user")
        except Exception as e:
            logger.error(f"Error in continuous discovery: {e}")
            import traceback
            logger.error(traceback.format_exc())
        
    else:
        # Run once
        logger.info("Starting one-time discovery run")
        await run_discovery_pipeline()

if __name__ == "__main__":
    asyncio.run(main())