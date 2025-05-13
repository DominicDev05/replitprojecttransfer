"""
start_hybrid_pipeline.py

Script to start the hybrid token pipeline in parallel with the existing pipeline for testing.
"""
import asyncio
import logging
import os
import signal
import sys
import time

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('hybrid_pipeline_starter.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('hybrid_pipeline_starter')

async def main():
    """Run the hybrid pipeline"""
    try:
        # Import the hybrid pipeline
        from hybrid_token_pipeline import HybridPipeline
        
        # Create and run the pipeline
        logger.info("Starting hybrid token pipeline")
        
        # Create PID file
        with open('hybrid_pipeline.pid', 'w') as f:
            f.write(str(os.getpid()))
        
        pipeline = HybridPipeline()
        
        # Set up signal handlers
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(shutdown(pipeline)))
        
        # Run the pipeline
        await pipeline.run()
        
    except ImportError:
        logger.error("Failed to import HybridPipeline. Make sure hybrid_token_pipeline.py exists.")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Error running hybrid pipeline: {e}", exc_info=True)
        sys.exit(1)
    finally:
        # Clean up PID file
        try:
            if os.path.exists('hybrid_pipeline.pid'):
                os.remove('hybrid_pipeline.pid')
        except Exception as e:
            logger.error(f"Error removing PID file: {e}")

async def shutdown(pipeline):
    """Shutdown the pipeline gracefully"""
    logger.info("Shutting down hybrid pipeline...")
    pipeline.stop()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Startup script interrupted")
    except Exception as e:
        logger.error(f"Unhandled exception in startup script: {e}", exc_info=True)