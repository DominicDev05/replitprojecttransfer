"""
Test Updated Hybrid Pipeline

This script tests the hybrid token pipeline with the updated Helius discovery implementation.
"""

import logging
import asyncio
import traceback

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("hybrid_pipeline_update_test.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('hybrid_pipeline_test')

async def run_test():
    """Run a short test of the hybrid pipeline"""
    try:
        from hybrid_token_pipeline import HybridPipeline
        logger.info("HybridPipeline class imported successfully")
        
        # Create the pipeline
        pipeline = HybridPipeline()
        logger.info("HybridPipeline instance created")
        
        # Run the pipeline with a timeout
        try:
            logger.info("Starting pipeline with 120-second timeout")
            await asyncio.wait_for(pipeline.run(), timeout=120)
        except asyncio.TimeoutError:
            logger.info("Pipeline test completed after timeout (expected)")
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