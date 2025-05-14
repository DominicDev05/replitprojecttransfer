#!/usr/bin/env python3
"""
Start the UltimatePipeline

This script starts the UltimatePipeline in standalone mode, without the Flask app.
"""
import asyncio
import logging
import os
import signal
import sys
import time
from typing import Dict, Any, Optional

from ultimate_pipeline import UltimatePipeline

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('ultimate_pipeline.log')
    ]
)

logger = logging.getLogger(__name__)


class PipelineRunner:
    """Pipeline runner for standalone mode"""
    
    def __init__(self):
        """Initialize the pipeline runner"""
        self.pipeline: Optional[UltimatePipeline] = None
        
    def start(self):
        """Start the pipeline"""
        logger.info("Starting UltimatePipeline")
        self.pipeline = UltimatePipeline()
        
        # Instead of calling start(), we'll run the main tasks
        # Initialize tasks
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        # Initialize the pipeline
        loop.run_until_complete(self.pipeline.initialize())
        
        # Start pipeline tasks
        tasks = [
            loop.create_task(self.pipeline.run_token_discovery()),
            loop.create_task(self.pipeline.run_new_token_processing()),
            loop.create_task(self.pipeline.run_security_verification()),
            loop.create_task(self.pipeline.run_social_verification()),
            loop.create_task(self.pipeline.run_signal_generation()),
            loop.create_task(self.pipeline.run_price_updates()),
            loop.create_task(self.pipeline.run_signal_dispatch()),
            loop.create_task(self.pipeline.run_dynamic_keyword_generator())
        ]
        
        # Save the PID
        with open('pipeline.pid', 'w') as f:
            f.write(str(os.getpid()))
        
        try:
            # Keep the main thread alive and run the event loop
            loop.run_forever()
        except KeyboardInterrupt:
            logger.info("Keyboard interrupt received, stopping pipeline")
            # Cancel all tasks
            for task in tasks:
                task.cancel()
            # Run the event loop until all tasks are cancelled
            loop.run_until_complete(loop.shutdown_asyncgens())
            loop.close()
            self.stop()
    
    def stop(self):
        """Stop the pipeline"""
        if self.pipeline:
            logger.info("Stopping UltimatePipeline")
            asyncio.run(self.pipeline.stop())
            logger.info("UltimatePipeline stopped")
        
        # Remove the PID file
        try:
            os.remove('pipeline.pid')
        except FileNotFoundError:
            pass


def main():
    """Main entry point"""
    # Handle command line arguments
    if len(sys.argv) > 1:
        if sys.argv[1] == 'stop':
            # Stop the running pipeline
            try:
                with open('pipeline.pid', 'r') as f:
                    pid = int(f.read().strip())
                    
                logger.info(f"Stopping pipeline with PID {pid}")
                os.kill(pid, signal.SIGINT)
                logger.info("Stop signal sent")
                return
            except FileNotFoundError:
                logger.error("No running pipeline found (pipeline.pid not found)")
                return
            except ProcessLookupError:
                logger.error("Pipeline process not found, it may have already stopped")
                os.remove('pipeline.pid')
                return
            except Exception as e:
                logger.error(f"Error stopping pipeline: {e}")
                return
    
    # Start the pipeline
    runner = PipelineRunner()
    runner.start()


if __name__ == "__main__":
    main()