#!/usr/bin/env python3
"""
Optimized Pipeline Runner

This script starts the optimized token discovery pipeline
with proper resource management and signal handling.
"""

import os
import sys
import signal
import asyncio
import logging
import argparse
from typing import Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("pipeline.log")
    ]
)
logger = logging.getLogger(__name__)

# Import optimized pipeline
try:
    from optimized_pipeline import OptimizedPipeline
except ImportError as e:
    logger.error(f"Failed to import OptimizedPipeline: {e}")
    sys.exit(1)

# Global pipeline instance for signal handlers
pipeline_instance: Optional[OptimizedPipeline] = None

def signal_handler(sig, frame):
    """Handle signals gracefully"""
    global pipeline_instance
    
    logger.info(f"Received signal {sig}, shutting down...")
    
    if pipeline_instance:
        pipeline_instance.stop()
    else:
        logger.warning("No pipeline instance to stop")
        sys.exit(0)

async def run_pipeline(args):
    """Run the pipeline based on command-line arguments"""
    global pipeline_instance
    
    # Create pipeline
    pipeline_instance = OptimizedPipeline()
    
    try:
        # Save PID for external monitoring
        with open("pipeline.pid", "w") as f:
            f.write(str(os.getpid()))
        
        logger.info(f"Pipeline started with PID {os.getpid()}")
        
        if args.once:
            # Run once
            logger.info("Running pipeline once")
            results = await pipeline_instance.run_pipeline_once()
            logger.info(f"Pipeline run completed: {results}")
        else:
            # Run continuously
            logger.info("Running pipeline continuously")
            await pipeline_instance.run_continuous()
    
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as e:
        logger.error(f"Error running pipeline: {e}")
    finally:
        # Clean up
        if os.path.exists("pipeline.pid"):
            os.remove("pipeline.pid")
        
        await pipeline_instance.close()
        logger.info("Pipeline shutdown complete")

def main():
    """Main function"""
    # Parse arguments
    parser = argparse.ArgumentParser(description="Run the optimized token discovery pipeline")
    parser.add_argument("--once", action="store_true", help="Run pipeline once instead of continuously")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")
    args = parser.parse_args()
    
    # Set log level
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.debug("Debug logging enabled")
    
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Create necessary directories
    os.makedirs("data", exist_ok=True)
    os.makedirs("logs", exist_ok=True)
    os.makedirs("token_cache", exist_ok=True)
    
    # Run pipeline
    asyncio.run(run_pipeline(args))

if __name__ == "__main__":
    main()