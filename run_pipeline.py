#!/usr/bin/env python3
"""
Run Pipeline Script

This script runs the self-healing pipeline for token discovery,
with proper error handling and automatic restart.
"""

import os
import sys
import time
import asyncio
import logging
import traceback
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("run_pipeline.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("run_pipeline")

async def main():
    """Run the pipeline with proper error handling"""
    from self_healing_pipeline import SelfHealingPipeline
    
    logger.info("Starting token discovery pipeline")
    pipeline = SelfHealingPipeline()
    
    try:
        logger.info("Initializing pipeline")
        await pipeline.start()
        
        logger.info("Pipeline running, press Ctrl+C to stop")
        while True:
            # Keep the pipeline running
            await asyncio.sleep(10)
            
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt detected, stopping pipeline")
    except Exception as e:
        logger.error(f"Error in pipeline: {e}")
        logger.error(traceback.format_exc())
    finally:
        logger.info("Stopping pipeline")
        await pipeline.stop()
        logger.info("Pipeline stopped")

if __name__ == "__main__":
    # Record start time
    with open("pipeline_start_time.txt", "w") as f:
        f.write(datetime.now().isoformat())
        
    # Run the pipeline
    asyncio.run(main())