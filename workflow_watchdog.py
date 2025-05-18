#!/usr/bin/env python3
"""
Workflow Watchdog

This script monitors the application workflow and automatically restarts it
if it stops. It runs as a separate process to ensure high availability.
"""

import os
import time
import logging
import subprocess
import signal
import sys
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename='logs/workflow_watchdog.log',
    filemode='a'
)
logger = logging.getLogger("workflow_watchdog")

# Constants
CHECK_INTERVAL = 30  # Check every 30 seconds
MAX_RESTARTS = 10  # Maximum number of restarts per hour
RESTART_COMMAND = "gunicorn --bind 0.0.0.0:5000 --reuse-port --reload main:app"
LOG_FILE = "logs/workflow_watchdog.log"

# Create logs directory if it doesn't exist
os.makedirs("logs", exist_ok=True)

def is_workflow_running():
    """Check if the workflow is running by looking for gunicorn process"""
    try:
        result = subprocess.run(
            "ps aux | grep gunicorn | grep -v grep", 
            shell=True, 
            capture_output=True, 
            text=True
        )
        return result.returncode == 0 and "main:app" in result.stdout
    except Exception as e:
        logger.error(f"Error checking workflow status: {e}")
        return False

def restart_workflow():
    """Restart the workflow"""
    try:
        # Kill any existing gunicorn processes
        subprocess.run("pkill -f gunicorn", shell=True, stderr=subprocess.DEVNULL)
        time.sleep(2)  # Give processes time to terminate
        
        # Start the workflow in a new process
        process = subprocess.Popen(
            RESTART_COMMAND,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            preexec_fn=os.setsid
        )
        
        logger.info(f"Restarted workflow with PID {process.pid}")
        return True
    except Exception as e:
        logger.error(f"Error restarting workflow: {e}")
        return False

def main():
    """Main watchdog function"""
    logger.info("Workflow watchdog started")
    
    restart_count = 0
    restart_hour = datetime.now().hour
    
    try:
        while True:
            current_hour = datetime.now().hour
            
            # Reset restart count at the beginning of a new hour
            if current_hour != restart_hour:
                restart_count = 0
                restart_hour = current_hour
            
            # Check if workflow is running
            if not is_workflow_running():
                logger.warning("Workflow is not running, attempting to restart")
                
                # Check if we've exceeded the maximum number of restarts
                if restart_count >= MAX_RESTARTS:
                    logger.error(f"Exceeded maximum number of restarts ({MAX_RESTARTS}) in one hour")
                    time.sleep(CHECK_INTERVAL)
                    continue
                
                # Restart the workflow
                if restart_workflow():
                    restart_count += 1
                    logger.info(f"Workflow restarted successfully. Restart count: {restart_count}/{MAX_RESTARTS}")
                else:
                    logger.error("Failed to restart workflow")
            
            # Wait for next check
            time.sleep(CHECK_INTERVAL)
    
    except KeyboardInterrupt:
        logger.info("Watchdog stopped by user")
    except Exception as e:
        logger.error(f"Unexpected error in watchdog: {e}")
    
    logger.info("Workflow watchdog stopped")

if __name__ == "__main__":
    main()