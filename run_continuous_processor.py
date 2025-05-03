#!/usr/bin/env python3
"""
Continuous Pipeline Processor

This script runs the discovery and pipeline processing at regular intervals
to ensure continuous operation 24/7. It uses trigger_discovery.py to find new tokens
and run_pipeline_processing.py to process them through the full verification pipeline.
"""

import os
import sys
import time
import logging
import datetime
import signal
import atexit
import subprocess
from typing import Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("continuous_processor.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# Constants
PID_FILE = "continuous_processor.pid"
DISCOVERY_INTERVAL = 60 * 30  # 30 minutes between discovery runs
PROCESS_INTERVAL = 60 * 15    # 15 minutes between processing runs

class ContinuousProcessor:
    """
    Continuous pipeline processor that regularly triggers both discovery
    and full pipeline processing to ensure 24/7 operation
    """
    def __init__(self):
        """Initialize the continuous processor"""
        self.last_discovery_time = 0
        self.last_process_time = 0
        self.discovery_runs = 0
        self.process_runs = 0
        
    def should_run_discovery(self) -> bool:
        """
        Determine if we should run discovery
        
        Returns:
        - True if discovery should run, False otherwise
        """
        now = time.time()
        elapsed = now - self.last_discovery_time
        return elapsed >= DISCOVERY_INTERVAL
    
    def should_run_processing(self) -> bool:
        """
        Determine if we should run processing
        
        Returns:
        - True if processing should run, False otherwise
        """
        now = time.time()
        elapsed = now - self.last_process_time
        return elapsed >= PROCESS_INTERVAL
    
    def trigger_discovery(self) -> bool:
        """
        Trigger token discovery using trigger_improved_discovery.py
        
        This uses our improved discovery system that properly tracks known tokens
        and ensures each run finds only new tokens.
        
        Returns:
        - True if successful, False otherwise
        """
        try:
            logger.info("Triggering improved token discovery...")
            result = subprocess.run(
                ["python", "trigger_improved_discovery.py"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=True
            )
            logger.info(f"Discovery completed: {result.stdout.strip()}")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"Error running discovery: {e}")
            logger.error(f"Stdout: {e.stdout}")
            logger.error(f"Stderr: {e.stderr}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error triggering discovery: {e}")
            return False
    
    def process_pipeline(self) -> bool:
        """
        Process tokens through the pipeline using run_pipeline_processing.py
        
        Returns:
        - True if successful, False otherwise
        """
        try:
            logger.info("Running pipeline processing...")
            result = subprocess.run(
                ["python", "run_pipeline_processing.py"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=True
            )
            logger.info(f"Processing completed: {result.stdout.strip()}")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"Error running pipeline processing: {e}")
            logger.error(f"Stdout: {e.stdout}")
            logger.error(f"Stderr: {e.stderr}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error in pipeline processing: {e}")
            return False
    
    def run(self):
        """Run the continuous processor"""
        logger.info("Starting continuous processor...")
        
        try:
            while True:
                # Run discovery if needed
                if self.should_run_discovery():
                    self.discovery_runs += 1
                    logger.info(f"Starting discovery run #{self.discovery_runs}")
                    success = self.trigger_discovery()
                    self.last_discovery_time = time.time()
                    logger.info(f"Discovery run completed (success: {success}). Next run in {DISCOVERY_INTERVAL} seconds")
                
                # Run processing if needed
                if self.should_run_processing():
                    self.process_runs += 1
                    logger.info(f"Starting processing run #{self.process_runs}")
                    success = self.process_pipeline()
                    self.last_process_time = time.time()
                    logger.info(f"Processing run completed (success: {success}). Next run in {PROCESS_INTERVAL} seconds")
                
                # Sleep a bit before checking again
                time.sleep(15)
                
        except KeyboardInterrupt:
            logger.info("Received keyboard interrupt, shutting down...")
        except Exception as e:
            logger.error(f"Unexpected error in continuous processor: {e}")
            logger.exception("Exception details:")

def save_pid():
    """Save the current process ID to a file"""
    try:
        with open(PID_FILE, 'w') as f:
            f.write(str(os.getpid()))
        logger.info(f"Saved PID {os.getpid()} to {PID_FILE}")
    except Exception as e:
        logger.error(f"Error saving PID: {e}")

def cleanup():
    """Clean up resources on exit"""
    if os.path.exists(PID_FILE):
        os.remove(PID_FILE)
        logger.info(f"Removed PID file {PID_FILE}")

def signal_handler(sig, frame):
    """Handle termination signals"""
    logger.info(f"Received signal {sig}, exiting...")
    cleanup()
    sys.exit(0)

def main():
    """Main function"""
    # Register signal handlers and cleanup
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    atexit.register(cleanup)
    
    # Save PID for monitoring
    save_pid()
    
    # Create and run the continuous processor
    processor = ContinuousProcessor()
    processor.run()

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        logger.error(f"Fatal error in main: {e}")
        logger.exception("Exception details:")
        cleanup()
        sys.exit(1)