"""
Start Perfect Hybrid Pipeline

This script starts the perfect hybrid token pipeline that combines all the enhanced components:
- Enhanced API reliability with circuit breaker
- Advanced caching with LRU eviction
- Comprehensive API health monitoring
- Improved memecoin probability detection
- Optimized parallel processing with backpressure
"""

import os
import asyncio
import logging
import signal
import sys
import time
from datetime import datetime

from perfect_hybrid_pipeline import get_pipeline

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('pipeline_launcher.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('pipeline_launcher')

# Global vars
pipeline_task = None
stop_signal_received = False

def handle_signal(sig, frame):
    """Handle termination signals"""
    global stop_signal_received
    
    if stop_signal_received:
        logger.warning("Forced exit (received second termination signal)")
        sys.exit(1)
    
    stop_signal_received = True
    logger.info(f"Received signal {sig}, shutting down gracefully...")
    
    if pipeline_task:
        logger.info("Cancelling pipeline task...")
        pipeline_task.cancel()

async def main():
    """Main function to start the pipeline"""
    global pipeline_task
    
    # Register signal handlers
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    
    logger.info("Starting Perfect Hybrid Token Pipeline...")
    
    # Record start time
    start_time = datetime.now().isoformat()
    try:
        os.makedirs('data', exist_ok=True)
        with open('data/app_start_time.txt', 'w') as f:
            f.write(start_time)
    except Exception as e:
        logger.error(f"Error recording start time: {e}")
    
    # Get pipeline instance
    pipeline = get_pipeline()
    
    try:
        # Start the pipeline as a task
        pipeline_task = asyncio.create_task(pipeline.run())
        
        # Log initial stats
        logger.info("Pipeline started successfully")
        logger.info(f"Initial stats: {pipeline.get_stats()}")
        
        # Wait for the pipeline task to complete
        await pipeline_task
    
    except asyncio.CancelledError:
        logger.info("Pipeline task was cancelled")
    
    except Exception as e:
        logger.error(f"Pipeline error: {e}")
    
    finally:
        # Clean up resources
        if pipeline:
            await pipeline.close()
        
        logger.info("Pipeline shutdown complete")

if __name__ == "__main__":
    asyncio.run(main())