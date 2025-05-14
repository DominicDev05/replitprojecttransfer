#!/usr/bin/env python3
"""
Run Optimized Pipeline

This script orchestrates the integrated memecoin discovery pipeline,
runs it on a schedule, and handles graceful shutdown.
"""

import os
import sys
import json
import time
import signal
import logging
import asyncio
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/pipeline.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure directories exist
os.makedirs("logs", exist_ok=True)

# Global flag for graceful shutdown
shutdown_requested = False

def handle_signal(sig, frame):
    """Handle termination signals"""
    global shutdown_requested
    logger.info(f"Received signal {sig}, initiating graceful shutdown")
    shutdown_requested = True

async def run_once():
    """Run the pipeline once"""
    logger.info("Starting optimized discovery pipeline (single run)")
    
    try:
        # Import the discoverer dynamically to avoid any module-level issues
        from integrated_memecoin_discoverer import MemecoinDiscoverer
        
        # Create discoverer
        discoverer = MemecoinDiscoverer()
        
        # Run discovery pipeline
        await discoverer.run_discovery()
        
        logger.info("Pipeline run completed successfully")
    except Exception as e:
        logger.error(f"Error running pipeline: {str(e)}")

async def run_continuous(interval_seconds=3600):
    """
    Run the pipeline continuously with the specified interval
    
    Args:
        interval_seconds: Interval between pipeline runs in seconds (default: 1 hour)
    """
    global shutdown_requested
    
    logger.info(f"Starting continuous pipeline with {interval_seconds} second interval")
    
    # Register signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    
    run_count = 0
    
    while not shutdown_requested:
        run_count += 1
        logger.info(f"Starting pipeline run #{run_count}")
        
        try:
            # Run pipeline
            await run_once()
            
            logger.info(f"Pipeline run #{run_count} completed, waiting {interval_seconds} seconds for next run")
            
            # Wait for next run or until shutdown requested
            check_interval = 5  # Check for shutdown every 5 seconds
            for _ in range(0, interval_seconds, check_interval):
                if shutdown_requested:
                    break
                await asyncio.sleep(min(check_interval, interval_seconds))
        except Exception as e:
            logger.error(f"Error in pipeline run #{run_count}: {str(e)}")
            
            # Wait a shorter time after an error
            error_wait = min(interval_seconds, 300)  # 5 minutes or interval, whichever is shorter
            logger.info(f"Waiting {error_wait} seconds before retry after error")
            
            check_interval = 5  # Same check interval as above
            for _ in range(0, error_wait, check_interval):
                if shutdown_requested:
                    break
                await asyncio.sleep(min(check_interval, error_wait))
    
    logger.info("Graceful shutdown completed")

async def main():
    """Main function"""
    # Parse command line arguments
    import argparse
    parser = argparse.ArgumentParser(description='Run the optimized token discovery pipeline')
    parser.add_argument('--continuous', action='store_true', help='Run continuously')
    parser.add_argument('--interval', type=int, default=3600, help='Interval between runs in seconds (default: 3600)')
    args = parser.parse_args()
    
    if args.continuous:
        await run_continuous(interval_seconds=args.interval)
    else:
        await run_once()

if __name__ == "__main__":
    asyncio.run(main())