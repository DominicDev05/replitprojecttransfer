#!/usr/bin/env python3
"""
Start Integrated Pipeline

This script starts the integrated token discovery pipeline and runs it on a schedule.
"""

import os
import sys
import time
import json
import logging
import asyncio
import signal
import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/integrated_pipeline_scheduler.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# Import our pipeline
from integrated_token_pipeline import IntegratedPipeline

# Global flag for stopping
stop_flag = False

def handle_signal(sig, frame):
    """Handle termination signals"""
    global stop_flag
    logger.info(f"Received signal {sig}, stopping pipeline...")
    stop_flag = True

async def run_once():
    """Run the pipeline once"""
    logger.info("Starting pipeline run")
    
    try:
        # Create pipeline
        pipeline = IntegratedPipeline()
        
        # Run discovery and filtering
        start_time = time.time()
        filtered_tokens = await pipeline.discover_and_filter_tokens()
        run_time = time.time() - start_time
        
        # Generate report
        report = pipeline.generate_report()
        
        # Log results
        logger.info(f"Pipeline run completed in {run_time:.1f} seconds")
        logger.info(f"Discovered {pipeline.stats['tokens']['discovered']} tokens")
        logger.info(f"Filtered tokens: {pipeline.stats['tokens']['filtered']['discovery']} discovery, "
                   f"{pipeline.stats['tokens']['filtered']['base']} base, "
                   f"{pipeline.stats['tokens']['filtered']['strict']} strict")
        logger.info(f"Verified tokens: {pipeline.stats['tokens']['verified']}")
        
        return True
    except Exception as e:
        logger.error(f"Error running pipeline: {str(e)}")
        return False

async def run_continuous(interval_seconds=3600):
    """
    Run the pipeline continuously with the specified interval
    
    Args:
        interval_seconds: Interval between pipeline runs in seconds (default: 1 hour)
    """
    global stop_flag
    
    logger.info(f"Starting continuous pipeline with {interval_seconds}s interval")
    
    # Register signal handlers
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    
    # Run until stopped
    while not stop_flag:
        # Get current time
        now = datetime.datetime.now()
        logger.info(f"Starting pipeline run at {now.strftime('%Y-%m-%d %H:%M:%S')}")
        
        # Run the pipeline
        success = await run_once()
        
        # Handle failure
        if not success:
            logger.warning("Pipeline run failed, will retry after interval")
        
        # Check if we should stop
        if stop_flag:
            break
        
        # Sleep until next run
        logger.info(f"Sleeping for {interval_seconds} seconds until next run")
        
        # Use a loop with small sleeps to check stop_flag frequently
        for _ in range(interval_seconds):
            if stop_flag:
                break
            await asyncio.sleep(1)
    
    logger.info("Pipeline stopped")

async def main():
    """Main function"""
    logger.info("Starting integrated pipeline scheduler")
    
    # Check command-line arguments
    if len(sys.argv) > 1 and sys.argv[1] == "--once":
        # Run once
        await run_once()
    else:
        # Run continuously
        # Default interval is 1 hour, but can be specified as command-line argument
        interval = 3600  # 1 hour in seconds
        if len(sys.argv) > 1:
            try:
                interval = int(sys.argv[1])
            except ValueError:
                logger.warning(f"Invalid interval '{sys.argv[1]}', using default of 3600 seconds")
        
        await run_continuous(interval)

if __name__ == "__main__":
    asyncio.run(main())