#!/usr/bin/env python3
"""
Run Continuous Pipeline

This script starts the continuous discovery pipeline and keeps it running 24/7.
"""

import os
import sys
import logging
import subprocess
import time
import signal
import atexit

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("pipeline_runner.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Settings
PIPELINE_SCRIPT = "continuous_pipeline.py"
OUTPUT_LOG = "continuous_pipeline_output.log"
PID_FILE = "direct_pipeline.pid"
CHECK_INTERVAL = 60  # Check every 60 seconds

def write_pid_file(pid):
    """Write process ID to file"""
    try:
        with open(PID_FILE, 'w') as f:
            f.write(str(pid))
        logger.info(f"Wrote PID {pid} to {PID_FILE}")
    except Exception as e:
        logger.error(f"Failed to write PID file: {e}")

def is_process_running(pid):
    """Check if a process is running"""
    try:
        # Send signal 0 to process - doesn't kill it but checks if it exists
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:  # Process exists but we don't have permission to send a signal
        return True
    except Exception:
        return False

def start_pipeline():
    """Start the continuous pipeline in a subprocess"""
    logger.info("Starting continuous pipeline...")
    
    try:
        # Start the pipeline
        with open(OUTPUT_LOG, 'a') as log_file:
            process = subprocess.Popen(
                [sys.executable, PIPELINE_SCRIPT],
                stdout=log_file,
                stderr=subprocess.STDOUT,
                start_new_session=True  # Detach from parent process
            )
        
        pid = process.pid
        logger.info(f"Pipeline started with PID {pid}")
        
        # Write PID to file
        write_pid_file(pid)
        
        # Return the process and PID
        return process, pid
    
    except Exception as e:
        logger.error(f"Failed to start pipeline: {e}")
        return None, None

def monitor_pipeline():
    """Monitor the pipeline and restart if it dies"""
    logger.info("Starting pipeline monitor...")
    
    process, pid = start_pipeline()
    
    try:
        while True:
            # Check if process is still running
            if process is not None and pid is not None:
                if not is_process_running(pid):
                    logger.warning(f"Pipeline (PID {pid}) is not running, restarting...")
                    process, pid = start_pipeline()
                else:
                    logger.info(f"Pipeline (PID {pid}) is running")
            else:
                logger.warning("Pipeline process not initialized, starting...")
                process, pid = start_pipeline()
            
            # Sleep for a while
            time.sleep(CHECK_INTERVAL)
    
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received, shutting down...")
        
        # Try to terminate the process gracefully
        if process is not None:
            logger.info(f"Terminating pipeline process (PID {pid})...")
            try:
                # Send SIGTERM
                os.kill(pid, signal.SIGTERM)
                # Wait for up to 5 seconds for process to terminate
                for _ in range(5):
                    if not is_process_running(pid):
                        break
                    time.sleep(1)
                # If process is still running, force kill
                if is_process_running(pid):
                    logger.warning(f"Process didn't terminate gracefully, sending SIGKILL...")
                    os.kill(pid, signal.SIGKILL)
            except Exception as e:
                logger.error(f"Error terminating process: {e}")

def cleanup():
    """Cleanup function to run on exit"""
    logger.info("Cleaning up...")
    
    # Try to read PID file
    if os.path.exists(PID_FILE):
        try:
            with open(PID_FILE, 'r') as f:
                pid = int(f.read().strip())
            
            # Try to terminate the process gracefully
            if is_process_running(pid):
                logger.info(f"Terminating pipeline process (PID {pid})...")
                try:
                    # Send SIGTERM
                    os.kill(pid, signal.SIGTERM)
                    # Wait for up to 5 seconds for process to terminate
                    for _ in range(5):
                        if not is_process_running(pid):
                            break
                        time.sleep(1)
                    # If process is still running, force kill
                    if is_process_running(pid):
                        logger.warning(f"Process didn't terminate gracefully, sending SIGKILL...")
                        os.kill(pid, signal.SIGKILL)
                except Exception as e:
                    logger.error(f"Error terminating process: {e}")
        
        except Exception as e:
            logger.error(f"Error reading PID file: {e}")
    
    # Remove PID file
    if os.path.exists(PID_FILE):
        try:
            os.remove(PID_FILE)
            logger.info(f"Removed PID file {PID_FILE}")
        except Exception as e:
            logger.error(f"Error removing PID file: {e}")

def main():
    """Main function"""
    # Register cleanup function
    atexit.register(cleanup)
    
    # Create data directory if it doesn't exist
    if not os.path.exists("data"):
        os.makedirs("data")
        os.makedirs("data/reports", exist_ok=True)
    
    # Start the monitor
    monitor_pipeline()

if __name__ == "__main__":
    main()