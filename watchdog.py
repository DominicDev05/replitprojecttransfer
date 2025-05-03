#!/usr/bin/env python3
"""
Token Discovery Pipeline Watchdog

This script monitors the continuous processor and restarts it if it crashes
or stops for any reason. This ensures 24/7 operation of the token discovery pipeline.
"""

import os
import sys
import time
import signal
import subprocess
import logging
import datetime
import atexit

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("watchdog.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("watchdog")

# Constants
PROCESSOR_PID_FILE = "continuous_processor.pid"
WATCHDOG_PID_FILE = "watchdog.pid"
CHECK_INTERVAL = 30  # seconds
MAX_RESTARTS = 1000  # Maximum number of restarts before giving up (high value for 24/7 operation)
RESTART_COOLDOWN = 5  # seconds to wait between restarts

class PipelineWatchdog:
    """
    Watchdog for the token discovery pipeline that ensures 24/7 operation
    by automatically restarting the processor if it stops.
    """
    def __init__(self):
        """Initialize the pipeline watchdog"""
        self.restart_count = 0
        self.last_restart_time = 0
        self.processor_process = None
        
    def save_pid(self):
        """Save watchdog PID to file"""
        with open(WATCHDOG_PID_FILE, "w") as f:
            f.write(str(os.getpid()))
        logger.info(f"Saved watchdog PID {os.getpid()} to {WATCHDOG_PID_FILE}")
        
    def cleanup(self):
        """Clean up resources on exit"""
        if os.path.exists(WATCHDOG_PID_FILE):
            os.remove(WATCHDOG_PID_FILE)
            logger.info(f"Removed watchdog PID file")
    
    def is_processor_running(self) -> bool:
        """
        Check if the continuous processor is running
        
        Returns:
            True if running, False otherwise
        """
        # Check if PID file exists
        if not os.path.exists(PROCESSOR_PID_FILE):
            logger.warning("Processor PID file does not exist")
            return False
            
        # Read PID from file
        try:
            with open(PROCESSOR_PID_FILE, "r") as f:
                processor_pid = int(f.read().strip())
        except Exception as e:
            logger.error(f"Error reading processor PID: {e}")
            return False
            
        # Check if process is running
        try:
            # Send signal 0 to check if process exists
            os.kill(processor_pid, 0)
            return True
        except OSError:
            logger.warning(f"Processor with PID {processor_pid} is not running")
            return False
        except Exception as e:
            logger.error(f"Error checking processor process: {e}")
            return False
    
    def start_processor(self) -> bool:
        """
        Start the continuous processor
        
        Returns:
            True if successful, False otherwise
        """
        now = time.time()
        if now - self.last_restart_time < RESTART_COOLDOWN:
            time.sleep(RESTART_COOLDOWN - (now - self.last_restart_time))
            
        try:
            logger.info("Starting continuous processor...")
            self.processor_process = subprocess.Popen(
                ["python", "run_continuous_processor.py"],
                stdout=open("continuous_processor.log", "a"),
                stderr=subprocess.STDOUT
            )
            
            self.last_restart_time = time.time()
            self.restart_count += 1
            
            # Wait a moment for the process to initialize
            time.sleep(2)
            
            # Verify it started successfully
            if self.is_processor_running():
                logger.info(f"Continuous processor started successfully (restart #{self.restart_count})")
                return True
            else:
                logger.error("Continuous processor failed to start properly")
                return False
        except Exception as e:
            logger.error(f"Error starting continuous processor: {e}")
            return False
    
    def run(self):
        """Run the watchdog monitoring loop"""
        logger.info("Starting pipeline watchdog...")
        
        try:
            while self.restart_count < MAX_RESTARTS:
                # Check if processor is running
                if not self.is_processor_running():
                    logger.warning("Continuous processor is not running, restarting...")
                    self.start_processor()
                
                # Wait before checking again
                time.sleep(CHECK_INTERVAL)
                
            logger.error(f"Reached maximum restart limit ({MAX_RESTARTS}), stopping watchdog")
        except KeyboardInterrupt:
            logger.info("Received keyboard interrupt, stopping watchdog")
        except Exception as e:
            logger.error(f"Unexpected error in watchdog: {e}")
            logger.exception("Exception details:")

def signal_handler(sig, frame):
    """Handle termination signals"""
    logger.info(f"Received signal {sig}, exiting...")
    sys.exit(0)

def main():
    """Main function"""
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Create and run the watchdog
    watchdog = PipelineWatchdog()
    atexit.register(watchdog.cleanup)
    watchdog.save_pid()
    watchdog.run()

if __name__ == "__main__":
    main()