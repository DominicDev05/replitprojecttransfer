#!/usr/bin/env python3
"""
Resilient Pipeline Executor

This module provides a robust execution framework for the token discovery pipeline
with advanced error handling to prevent crashes and ensure continuous operation.
"""

import os
import sys
import time
import signal
import logging
import asyncio
import traceback
from typing import Dict, Any, List, Optional, Callable, Awaitable
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/resilient_pipeline.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

class PipelineExecutor:
    """
    Resilient pipeline executor that ensures continuous operation
    even in the face of errors and exceptions.
    """
    
    def __init__(self, 
                 pipeline_func: Callable[[], Awaitable[Any]], 
                 name: str, 
                 check_interval: int = 300,  # 5 minutes
                 error_threshold: int = 3,   # Max consecutive errors
                 retry_delay: int = 60):     # 1 minute
        """
        Initialize the pipeline executor
        
        Args:
            pipeline_func: Async function that runs the pipeline
            name: Name of the pipeline
            check_interval: Interval between pipeline runs (seconds)
            error_threshold: Maximum consecutive errors before resetting
            retry_delay: Delay between retries after error (seconds)
        """
        self.pipeline_func = pipeline_func
        self.name = name
        self.check_interval = check_interval
        self.error_threshold = error_threshold
        self.retry_delay = retry_delay
        
        self.running = False
        self.errors = 0
        self.last_success = 0
        self.last_error = None
        self.last_run = 0
        self.stats = {
            "runs": 0,
            "successes": 0,
            "errors": 0,
            "last_success": None,
            "last_error": None,
            "start_time": time.time()
        }
        
        # Signal handlers
        self.setup_signal_handlers()
        
    def setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown"""
        # Use different signals based on platform
        stop_signals = [signal.SIGINT, signal.SIGTERM]
        for sig in stop_signals:
            signal.signal(sig, self.handle_stop_signal)
    
    def handle_stop_signal(self, signum, frame):
        """Handle stop signals"""
        logger.info(f"Received signal {signum}, stopping pipeline gracefully...")
        self.running = False
    
    def log_critical_error(self, error: Exception, context: str = ""):
        """
        Log critical error details and save error state
        
        Args:
            error: Exception that occurred
            context: Additional context about where the error occurred
        """
        error_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Update error stats
        self.errors += 1
        self.stats["errors"] += 1
        self.last_error = {
            "timestamp": time.time(),
            "message": str(error),
            "context": context,
            "traceback": traceback.format_exc()
        }
        self.stats["last_error"] = self.last_error
        
        # Log detailed error
        logger.error(f"CRITICAL ERROR in {self.name} pipeline at {error_time}")
        logger.error(f"Context: {context}")
        logger.error(f"Error: {str(error)}")
        logger.error(f"Traceback: \n{traceback.format_exc()}")
        
        # Save error state to file for monitoring
        try:
            with open(f"logs/{self.name}_last_error.log", "w") as f:
                f.write(f"ERROR TIME: {error_time}\n")
                f.write(f"CONTEXT: {context}\n")
                f.write(f"ERROR: {str(error)}\n")
                f.write(f"TRACEBACK: \n{traceback.format_exc()}\n")
        except IOError as e:
            logger.error(f"Failed to save error state: {str(e)}")
    
    async def run_pipeline_iteration(self) -> bool:
        """
        Run one iteration of the pipeline with error handling
        
        Returns:
            Whether the pipeline ran successfully
        """
        logger.info(f"Starting {self.name} pipeline iteration")
        
        self.last_run = time.time()
        self.stats["runs"] += 1
        
        try:
            # Execute the pipeline function
            await self.pipeline_func()
            
            # Update success stats
            self.last_success = time.time()
            self.stats["successes"] += 1
            self.stats["last_success"] = self.last_success
            self.errors = 0  # Reset consecutive errors
            
            logger.info(f"Completed {self.name} pipeline iteration successfully")
            return True
            
        except Exception as e:
            # Log the error
            self.log_critical_error(e, f"Pipeline iteration {self.stats['runs']}")
            
            # Check if we've hit the error threshold
            if self.errors >= self.error_threshold:
                logger.warning(f"Error threshold reached ({self.errors}/{self.error_threshold}), resetting pipeline state")
                self.errors = 0  # Reset error count after threshold
            
            return False
    
    async def run_forever(self):
        """Run the pipeline continuously until stopped"""
        logger.info(f"Starting {self.name} pipeline executor")
        self.running = True
        
        while self.running:
            success = await self.run_pipeline_iteration()
            
            # Calculate next run time
            if success:
                # Normal interval after success
                next_run = time.time() + self.check_interval
            else:
                # Shorter interval after error
                next_run = time.time() + self.retry_delay
            
            # Sleep until next run if we're still running
            if self.running:
                sleep_time = max(0, next_run - time.time())
                if sleep_time > 0:
                    logger.info(f"Sleeping for {sleep_time:.1f}s until next pipeline run")
                    await asyncio.sleep(sleep_time)
        
        logger.info(f"Stopped {self.name} pipeline executor")
    
    def get_status(self) -> Dict[str, Any]:
        """
        Get current status of the pipeline
        
        Returns:
            Status information
        """
        now = time.time()
        uptime = now - self.stats["start_time"]
        
        return {
            "name": self.name,
            "running": self.running,
            "uptime": uptime,
            "last_run": self.last_run,
            "last_success": self.last_success,
            "consecutive_errors": self.errors,
            "total_runs": self.stats["runs"],
            "total_successes": self.stats["successes"],
            "total_errors": self.stats["errors"],
            "success_rate": self.stats["successes"] / max(1, self.stats["runs"]) * 100,
            "last_error": self.last_error
        }

async def example_pipeline():
    """Example pipeline function for testing"""
    logger.info("Running example pipeline")
    # Add your pipeline logic here
    await asyncio.sleep(2)  # Simulate work
    
    # Uncomment to test error handling
    # if random.random() < 0.3:
    #     raise Exception("Random pipeline error for testing")
    
    logger.info("Example pipeline completed")

async def main():
    """Main function"""
    # Create a pipeline executor
    executor = PipelineExecutor(
        pipeline_func=example_pipeline,
        name="example_pipeline",
        check_interval=30,  # Run every 30 seconds
        error_threshold=3,
        retry_delay=10
    )
    
    # Run the pipeline in the background
    asyncio.create_task(executor.run_forever())
    
    # Keep the main task running
    while True:
        status = executor.get_status()
        logger.info(f"Pipeline status: {status}")
        await asyncio.sleep(15)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received, exiting...")