#!/usr/bin/env python3
"""
Continuous Processor Runner

This script runs and monitors the continuous token discovery pipeline,
ensuring it stays running 24/7 even when Replit goes idle.
"""

import os
import sys
import time
import signal
import logging
import datetime
import subprocess
from typing import Optional, Tuple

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
PIPELINE_PID_FILE = "continuous_pipeline.pid"
PROCESSOR_PID_FILE = "continuous_processor.pid"
KEEP_ALIVE_FILE = "last_active.txt"
MAX_INACTIVE_TIME = 60 * 10  # 10 minutes
CHECK_INTERVAL = 60  # 1 minute

def save_pid():
    """Save our process ID"""
    try:
        with open(PROCESSOR_PID_FILE, 'w') as f:
            f.write(str(os.getpid()))
        logger.info(f"Saved processor PID {os.getpid()} to {PROCESSOR_PID_FILE}")
    except Exception as e:
        logger.error(f"Error saving PID: {e}")

def cleanup():
    """Clean up on exit"""
    if os.path.exists(PROCESSOR_PID_FILE):
        os.remove(PROCESSOR_PID_FILE)
        logger.info(f"Removed PID file {PROCESSOR_PID_FILE}")

def check_pipeline_process() -> Tuple[bool, Optional[int]]:
    """
    Check if the pipeline process is running
    
    Returns:
        Tuple of (is_running, pid)
    """
    # First check if PID file exists
    if not os.path.exists(PIPELINE_PID_FILE):
        logger.warning(f"Pipeline PID file {PIPELINE_PID_FILE} not found")
        return False, None
    
    # Read PID from file
    try:
        with open(PIPELINE_PID_FILE, 'r') as f:
            pid = int(f.read().strip())
    except Exception as e:
        logger.error(f"Error reading pipeline PID: {e}")
        return False, None
    
    # Check if process is running
    try:
        os.kill(pid, 0)  # Doesn't actually kill, just checks if process exists
        # Process exists, now check if it's active
        return check_process_activity(pid), pid
    except OSError:
        # Process doesn't exist
        logger.warning(f"Pipeline process with PID {pid} not running")
        return False, pid

def check_process_activity(pid: int) -> bool:
    """
    Check if the process has been active recently
    
    Args:
        pid: Process ID to check
        
    Returns:
        True if active, False if inactive/stale
    """
    # Check last active time
    if os.path.exists(KEEP_ALIVE_FILE):
        try:
            with open(KEEP_ALIVE_FILE, 'r') as f:
                last_active = float(f.read().strip())
                
            # Check if it's been too long since last activity
            if time.time() - last_active > MAX_INACTIVE_TIME:
                logger.warning(f"Pipeline process with PID {pid} seems inactive (last activity: {datetime.datetime.fromtimestamp(last_active)})")
                return False
            else:
                return True
        except Exception as e:
            logger.error(f"Error checking activity: {e}")
            # If we can't check activity, assume it's active to avoid unnecessary restarts
            return True
    else:
        # No activity file, assume it just started
        logger.info(f"No activity file for PID {pid}, assuming new process")
        return True

def start_pipeline_process() -> Optional[int]:
    """
    Start the pipeline process
    
    Returns:
        PID of the started process, or None on failure
    """
    logger.info("Starting pipeline process...")
    try:
        process = subprocess.Popen(
            ["python", "continuous_pipeline.py"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True
        )
        logger.info(f"Started pipeline process with PID {process.pid}")
        return process.pid
    except Exception as e:
        logger.error(f"Error starting pipeline: {e}")
        return None

def kill_stale_process(pid: int) -> bool:
    """
    Kill a stale process
    
    Args:
        pid: Process ID to kill
        
    Returns:
        True if killed, False otherwise
    """
    logger.warning(f"Killing stale pipeline process with PID {pid}")
    try:
        os.kill(pid, signal.SIGTERM)
        # Give it a chance to exit gracefully
        time.sleep(5)
        
        # Check if it's still running
        try:
            os.kill(pid, 0)
            # Still running, force kill
            logger.warning(f"Process {pid} still running, force killing...")
            os.kill(pid, signal.SIGKILL)
        except OSError:
            # Already dead
            pass
            
        return True
    except Exception as e:
        logger.error(f"Error killing process {pid}: {e}")
        return False

def monitor_loop():
    """Main monitoring loop"""
    while True:
        # Check if pipeline is running
        is_running, pid = check_pipeline_process()
        
        if not is_running:
            # If process exists but is inactive, kill it
            if pid is not None:
                kill_stale_process(pid)
                
            # Start a new process
            start_pipeline_process()
            
        # Sleep before next check
        logger.debug(f"Sleeping for {CHECK_INTERVAL} seconds...")
        time.sleep(CHECK_INTERVAL)

def signal_handler(sig, frame):
    """Handle termination signals"""
    logger.info(f"Received signal {sig}, exiting...")
    cleanup()
    sys.exit(0)

def main():
    """Main function"""
    # Set up signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Save our PID
    save_pid()
    
    logger.info("=" * 80)
    logger.info("Starting Continuous Processor Monitor")
    logger.info("This process ensures the pipeline runs continuously 24/7")
    logger.info("=" * 80)
    
    # Start the monitoring loop
    try:
        monitor_loop()
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received, shutting down...")
    except Exception as e:
        logger.error(f"Error in monitor: {e}")
    finally:
        cleanup()

if __name__ == "__main__":
    main()