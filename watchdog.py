#!/usr/bin/env python3
"""
Pipeline Watchdog

This script runs in the background and checks if the pipeline is running.
If the pipeline has stopped, it will restart it.
"""

import os
import sys
import time
import subprocess
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("watchdog.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# Constants
PID_FILE = "pipeline.pid"
CHECK_INTERVAL = 300  # Check every 5 minutes

def check_process(pid):
    """Check if a process with the given PID is running"""
    try:
        # Sending signal 0 is a way to check if process exists
        os.kill(pid, 0)
        return True
    except OSError:
        return False
    except:
        return False

def restart_pipeline():
    """Restart the pipeline"""
    logger.info("Restarting pipeline...")
    
    try:
        # Kill the old process if it exists but is zombied
        if os.path.exists(PID_FILE):
            try:
                with open(PID_FILE, 'r') as f:
                    old_pid = int(f.read().strip())
                try:
                    os.kill(old_pid, 15)  # SIGTERM
                    logger.info(f"Sent SIGTERM to old process {old_pid}")
                except:
                    pass
            except:
                pass
        
        # Start a new process
        subprocess.Popen(["python", "run_24_7_pipeline.py"])
        logger.info("Pipeline restarted")
        return True
    except Exception as e:
        logger.error(f"Failed to restart pipeline: {e}")
        return False

def main():
    """Main function"""
    logger.info("Starting pipeline watchdog")
    
    while True:
        try:
            if os.path.exists(PID_FILE):
                with open(PID_FILE, 'r') as f:
                    pid = int(f.read().strip())
                
                if not check_process(pid):
                    logger.warning(f"Pipeline process (PID {pid}) is not running")
                    restart_pipeline()
                else:
                    logger.info(f"Pipeline is running with PID {pid}")
            else:
                logger.warning("PID file not found")
                restart_pipeline()
        except Exception as e:
            logger.error(f"Error checking pipeline: {e}")
        
        # Sleep until next check
        time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    main()