#!/usr/bin/env python3
"""
Continuous Pipeline Runner

This script ensures the pipeline runs continuously in a background process.
It's designed to be called from the web dashboard or as a standalone service.
"""

import os
import subprocess
import sys
import time
import signal
import atexit
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("pipeline_continuous.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("pipeline_runner")

# Constants
PIPELINE_SCRIPT = "run_discovery_pipeline.py"
PID_FILE = "pipeline.pid"
MAX_RESTART_ATTEMPTS = 5
RESTART_COOLDOWN = 60  # seconds

# Global state
pipeline_process = None
restart_attempts = 0
start_time = datetime.now()


def is_process_running(pid):
    """Check if a process with the given PID is running"""
    try:
        # Sending signal 0 doesn't affect the process,
        # but raises an error if the process doesn't exist
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def read_pid_file():
    """Read the PID from the PID file if it exists"""
    try:
        if os.path.exists(PID_FILE):
            with open(PID_FILE, "r") as f:
                pid = int(f.read().strip())
            if is_process_running(pid):
                return pid
    except Exception as e:
        logger.error(f"Error reading PID file: {e}")
    return None


def start_pipeline():
    """Start the pipeline process"""
    global pipeline_process, restart_attempts
    
    # Check if already running
    pid = read_pid_file()
    if pid:
        logger.info(f"Pipeline already running with PID {pid}")
        return pid
    
    try:
        logger.info("Starting pipeline process...")
        # Start the pipeline in a new process group
        pipeline_process = subprocess.Popen(
            [sys.executable, PIPELINE_SCRIPT],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True
        )
        
        logger.info(f"Pipeline started with PID {pipeline_process.pid}")
        restart_attempts = 0
        time.sleep(2)  # Give it time to initialize
        
        # Verify process is still running
        if pipeline_process.poll() is not None:
            logger.error(f"Pipeline process exited immediately with code {pipeline_process.returncode}")
            return None
        
        return pipeline_process.pid
    except Exception as e:
        logger.error(f"Failed to start pipeline: {e}")
        return None


def stop_pipeline():
    """Stop the pipeline process"""
    global pipeline_process
    
    pid = read_pid_file()
    if pid:
        try:
            logger.info(f"Stopping pipeline process with PID {pid}...")
            os.kill(pid, signal.SIGTERM)
            time.sleep(2)
            
            # Force kill if still running
            if is_process_running(pid):
                logger.info(f"Process {pid} still running, sending SIGKILL...")
                os.kill(pid, signal.SIGKILL)
                
            logger.info("Pipeline stopped")
        except Exception as e:
            logger.error(f"Error stopping pipeline: {e}")
    
    # Also try to stop the directly managed process if any
    if pipeline_process and pipeline_process.poll() is None:
        try:
            pipeline_process.terminate()
            time.sleep(2)
            if pipeline_process.poll() is None:
                pipeline_process.kill()
        except Exception as e:
            logger.error(f"Error terminating managed process: {e}")
    
    pipeline_process = None


def monitor_pipeline():
    """Monitor the pipeline and restart it if it stops"""
    global restart_attempts
    
    # Check if the pipeline is running
    pid = read_pid_file()
    
    if pid is None or not is_process_running(pid):
        logger.warning("Pipeline not running, attempting to restart...")
        
        # Check if we've reached the maximum restart attempts
        if restart_attempts >= MAX_RESTART_ATTEMPTS:
            logger.error(f"Maximum restart attempts ({MAX_RESTART_ATTEMPTS}) reached")
            logger.info(f"Cooling down for {RESTART_COOLDOWN} seconds...")
            time.sleep(RESTART_COOLDOWN)
            restart_attempts = 0
        
        # Try to start the pipeline
        restart_attempts += 1
        start_pipeline()
    else:
        # Pipeline is running, reset restart attempts
        restart_attempts = 0


def cleanup():
    """Cleanup function to be called when the process exits"""
    logger.info("Cleaning up before exit...")
    stop_pipeline()


def signal_handler(sig, frame):
    """Handle signals (e.g., SIGINT, SIGTERM)"""
    logger.info(f"Received signal {sig}, shutting down...")
    cleanup()
    sys.exit(0)


if __name__ == "__main__":
    # Register cleanup and signal handlers
    atexit.register(cleanup)
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    logger.info("=" * 80)
    logger.info("STARTING CONTINUOUS PIPELINE MONITOR")
    logger.info("=" * 80)
    logger.info(f"Start time: {start_time.isoformat()}")
    
    # Start the pipeline
    pid = start_pipeline()
    if pid:
        logger.info(f"Initial pipeline started with PID {pid}")
    else:
        logger.error("Failed to start initial pipeline")
    
    # Main monitoring loop
    try:
        while True:
            monitor_pipeline()
            time.sleep(30)  # Check every 30 seconds
    except KeyboardInterrupt:
        logger.info("Interrupted by user, shutting down...")
    except Exception as e:
        logger.error(f"Unhandled exception: {e}", exc_info=True)
    finally:
        cleanup()