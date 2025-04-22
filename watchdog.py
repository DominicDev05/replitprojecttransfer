#!/usr/bin/env python
"""
Watchdog for Pipeline

This script monitors the pipeline process and restarts it if it's not running.
"""
import os
import time
import subprocess
import logging
import signal

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename='watchdog.log'
)
logger = logging.getLogger(__name__)

PID_FILE = "pipeline.pid"
CHECK_INTERVAL = 60  # Check every 60 seconds

def check_pipeline_running():
    """Check if the pipeline is running"""
    if os.path.exists(PID_FILE):
        try:
            with open(PID_FILE, 'r') as f:
                pid_str = f.read().strip()
                if not pid_str:
                    return False
                pid = int(pid_str)
            
            # Check if process with this PID exists
            try:
                os.kill(pid, 0)  # This will raise an exception if process doesn't exist
                return True
            except OSError:
                # Process not running
                return False
        except (ValueError, FileNotFoundError):
            # Process ID invalid or file issues
            return False
    return False

def start_pipeline():
    """Start the pipeline process"""
    try:
        logger.info("Starting pipeline process...")
        process = subprocess.Popen(
            ["nohup", "python", "real_pipeline.py", "&"],
            stdout=open("pipeline.log", "a"),
            stderr=subprocess.STDOUT,
            preexec_fn=os.setpgrp
        )
        logger.info(f"Pipeline started with PID {process.pid}")
        return True
    except Exception as e:
        logger.error(f"Error starting pipeline: {e}")
        return False

def main():
    """Main watchdog loop"""
    logger.info("Starting pipeline watchdog...")
    
    # Handle termination gracefully
    def signal_handler(sig, frame):
        logger.info("Watchdog shutting down...")
        exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    while True:
        if not check_pipeline_running():
            logger.warning("Pipeline not running, restarting...")
            if start_pipeline():
                logger.info("Pipeline restarted successfully")
            else:
                logger.error("Failed to restart pipeline")
        else:
            logger.info("Pipeline is running")
        
        # Sleep for the check interval
        time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    main()