#!/usr/bin/env python3
"""
Pipeline Daemon Starter

This script starts the pipeline as a daemon process that automatically
restarts if it crashes. It includes watchdog functionality to ensure
the pipeline continues running 24/7.
"""

import os
import sys
import time
import atexit
import signal
import asyncio
import logging
import traceback
import subprocess
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename="pipeline_daemon.log"
)
logger = logging.getLogger("pipeline_daemon")

# Constants
POLL_INTERVAL = 60  # seconds
RESTART_DELAY = 5  # seconds
MAX_FAILURES = 10  # maximum consecutive failures before giving up

# Get the absolute path of the current directory
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

class PipelineDaemon:
    """
    Daemon process that ensures the pipeline runs continuously.
    """
    
    def __init__(self):
        """Initialize the daemon process."""
        self.process = None
        self.running = False
        self.last_start_time = 0
        self.consecutive_failures = 0
        self.pid_file = os.path.join(BASE_DIR, "pipeline_daemon.pid")
        self.log_file = os.path.join(BASE_DIR, "pipeline_daemon_process.log")
        
    def start(self):
        """Start the daemon process."""
        self.running = True
        self.register_signals()
        self.write_pid()
        
        logger.info("Starting pipeline daemon")
        
        try:
            while self.running:
                self.check_and_start_pipeline()
                time.sleep(POLL_INTERVAL)
        except Exception as e:
            logger.error(f"Error in daemon main loop: {e}")
            logger.error(traceback.format_exc())
        
        logger.info("Pipeline daemon stopped")
        self.remove_pid()
        
    def register_signals(self):
        """Register signal handlers."""
        signal.signal(signal.SIGTERM, self.handle_signal)
        signal.signal(signal.SIGINT, self.handle_signal)
        atexit.register(self.cleanup)
        
    def handle_signal(self, signum, frame):
        """Handle signals to gracefully shutdown."""
        logger.info(f"Received signal {signum}, shutting down")
        self.running = False
        self.stop_pipeline()
        
    def cleanup(self):
        """Clean up resources."""
        self.stop_pipeline()
        self.remove_pid()
        
    def write_pid(self):
        """Write PID to file."""
        with open(self.pid_file, "w") as f:
            f.write(str(os.getpid()))
        
    def remove_pid(self):
        """Remove PID file."""
        if os.path.exists(self.pid_file):
            os.remove(self.pid_file)
            
    def check_and_start_pipeline(self):
        """Check if pipeline is running and start it if not."""
        if self.process is None or self.process.poll() is not None:
            if self.process is not None:
                # Process has terminated
                returncode = self.process.poll()
                logger.warning(f"Pipeline process terminated with code {returncode}")
                self.consecutive_failures += 1
                
                # Check if we've had too many consecutive failures
                if self.consecutive_failures >= MAX_FAILURES:
                    logger.error(f"Too many consecutive failures ({self.consecutive_failures}), giving up")
                    self.running = False
                    return
                
                # Wait before restarting
                time.sleep(RESTART_DELAY)
            
            # Start pipeline process
            self.start_pipeline()
        else:
            # Process is running
            self.consecutive_failures = 0
            
    def start_pipeline(self):
        """Start the pipeline process."""
        logger.info("Starting pipeline process")
        
        # Record start time
        self.last_start_time = time.time()
        
        try:
            # Get absolute path to pipeline script
            pipeline_script = os.path.join(BASE_DIR, "self_healing_pipeline.py")
            
            # Start process with output to log file
            with open(self.log_file, "a") as log:
                self.process = subprocess.Popen(
                    [sys.executable, pipeline_script],
                    stdout=log,
                    stderr=log,
                    cwd=BASE_DIR
                )
            
            logger.info(f"Started pipeline process with PID {self.process.pid}")
            
        except Exception as e:
            logger.error(f"Error starting pipeline process: {e}")
            logger.error(traceback.format_exc())
            self.consecutive_failures += 1
            
    def stop_pipeline(self):
        """Stop the pipeline process."""
        if self.process is not None and self.process.poll() is None:
            logger.info(f"Stopping pipeline process (PID {self.process.pid})")
            try:
                self.process.terminate()
                # Wait for process to terminate
                for _ in range(10):
                    if self.process.poll() is not None:
                        break
                    time.sleep(0.5)
                    
                # Force kill if still running
                if self.process.poll() is None:
                    logger.warning("Process did not terminate, killing")
                    self.process.kill()
            except Exception as e:
                logger.error(f"Error stopping pipeline process: {e}")
                logger.error(traceback.format_exc())
        
def main():
    """Main entry point."""
    daemon = PipelineDaemon()
    daemon.start()

if __name__ == "__main__":
    main()