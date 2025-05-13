#!/usr/bin/env python3
"""
Run Integrated Pipeline

This script serves as a convenient entry point to run the integrated pipeline,
which combines our improved token discovery system with continuous monitoring.
"""

import os
import sys
import logging
import asyncio
import argparse
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("integrated_pipeline_runner.log")
    ]
)
logger = logging.getLogger("integrated_runner")

# Check for integrated_pipeline module
try:
    from integrated_pipeline import run_pipeline
    HAVE_INTEGRATED_PIPELINE = True
except ImportError:
    HAVE_INTEGRATED_PIPELINE = False
    logger.error("Integrated pipeline module not available")
    logger.error("Please implement integrated_pipeline.py first")
    sys.exit(1)

# Constants
DEFAULT_INTERVAL = 900  # 15 minutes


async def main():
    """Main function"""
    logger.info("=== Starting Integrated Pipeline Runner ===")
    logger.info(f"Current time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    parser = argparse.ArgumentParser(description="Run Integrated Pipeline")
    parser.add_argument("--once", action="store_true", help="Run a single discovery and exit")
    parser.add_argument("--interval", type=int, default=DEFAULT_INTERVAL, 
                      help=f"Interval between discovery runs in seconds (default: {DEFAULT_INTERVAL})")
    args = parser.parse_args()
    
    if args.once:
        logger.info("Running one-time discovery")
    else:
        logger.info(f"Running continuous discovery with {args.interval} second interval")
        
    if HAVE_INTEGRATED_PIPELINE:
        await run_pipeline(interval=args.interval, one_time=args.once)
    else:
        logger.error("Cannot run pipeline, integrated_pipeline module not available")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Pipeline runner stopped by user")
    except Exception as e:
        logger.error(f"Pipeline runner error: {e}", exc_info=True)