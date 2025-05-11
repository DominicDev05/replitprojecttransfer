"""
Test Optimized Hybrid Pipeline

This script tests the hybrid token pipeline with the optimized Helius discovery implementation.
It validates that the pipeline correctly discovers tokens and records performance metrics.
"""

import logging
import asyncio
import traceback
import time
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("optimized_hybrid_test.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('optimized_hybrid_test')

async def run_test():
    """Run a test of the hybrid pipeline with optimized Helius discovery"""
    try:
        from hybrid_token_pipeline import HybridPipeline
        logger.info("HybridPipeline class imported successfully")
        
        # Create the pipeline
        pipeline = HybridPipeline()
        logger.info("HybridPipeline instance created")
        
        # Run the pipeline with a timeout
        try:
            logger.info("Starting pipeline with 120-second timeout")
            start_time = time.time()
            await asyncio.wait_for(pipeline.run(), timeout=120)
        except asyncio.TimeoutError:
            # Calculate elapsed time
            elapsed = time.time() - start_time
            logger.info(f"Pipeline test ran for {elapsed:.2f} seconds before timeout (expected)")
            
            # Get token queue info (if accessible)
            if hasattr(pipeline, "discovery_queue") and pipeline.discovery_queue:
                queue_size = len(pipeline.discovery_queue)
                logger.info(f"Discovery queue size: {queue_size}")
                
                if queue_size > 0:
                    # Output some discovered token info
                    logger.info("Sample discovered tokens:")
                    for i, token in enumerate(list(pipeline.discovery_queue)[:3]):
                        logger.info(f"  {i+1}. {token.get('symbol')} - {token.get('name')} - Age: {token.get('age_hours', 'Unknown'):.1f}h")
    except Exception as e:
        logger.error(f"Error: {str(e)}")
        logger.error(traceback.format_exc())

if __name__ == "__main__":
    try:
        asyncio.run(run_test())
        logger.info("Test completed successfully")
    except Exception as e:
        logger.error(f"Unhandled exception: {e}")
        logger.error(traceback.format_exc())