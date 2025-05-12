#!/usr/bin/env python3
"""
Event-Driven Token Pipeline Launcher

This script launches the event-driven token pipeline, which uses a continuous 
processing approach with back-pressure management for enhanced efficiency.
"""

import os
import sys
import time
import logging
import asyncio
import signal
import subprocess
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    filename="pipeline_launcher.log"
)
logger = logging.getLogger("pipeline_launcher")

# Add console handler
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)

# Global variables
PIPELINE_PID_FILE = "event_pipeline.pid"
PIPELINE_MODULE = "event_driven_pipeline.py"
SHUTDOWN_REQUESTED = False

def signal_handler(signum, frame):
    """Handle termination signals"""
    global SHUTDOWN_REQUESTED
    logger.info(f"Received signal {signum}, initiating graceful shutdown")
    SHUTDOWN_REQUESTED = True

def write_pid_file(pid):
    """Write the PID to a file"""
    try:
        with open(PIPELINE_PID_FILE, "w") as f:
            f.write(str(pid))
        logger.info(f"Wrote PID {pid} to {PIPELINE_PID_FILE}")
    except Exception as e:
        logger.error(f"Error writing PID file: {e}")

def read_pid_file():
    """Read the PID from the file"""
    try:
        if os.path.exists(PIPELINE_PID_FILE):
            with open(PIPELINE_PID_FILE, "r") as f:
                pid = int(f.read().strip())
            return pid
        return None
    except Exception as e:
        logger.error(f"Error reading PID file: {e}")
        return None

def is_process_running(pid):
    """Check if a process with the given PID is running"""
    try:
        os.kill(pid, 0)  # Signal 0 doesn't kill the process but checks if it exists
        return True
    except OSError:
        return False
    except Exception as e:
        logger.error(f"Error checking process status: {e}")
        return False

def stop_pipeline():
    """Stop the pipeline process if it's running"""
    pid = read_pid_file()
    if pid and is_process_running(pid):
        logger.info(f"Stopping pipeline process with PID {pid}")
        try:
            os.kill(pid, signal.SIGTERM)
            # Wait up to 10 seconds for graceful shutdown
            for _ in range(10):
                if not is_process_running(pid):
                    logger.info(f"Pipeline process {pid} terminated")
                    break
                time.sleep(1)
            
            # Force kill if still running
            if is_process_running(pid):
                logger.warning(f"Pipeline didn't terminate gracefully, force killing PID {pid}")
                os.kill(pid, signal.SIGKILL)
        except Exception as e:
            logger.error(f"Error stopping pipeline: {e}")
    
    # Remove PID file
    if os.path.exists(PIPELINE_PID_FILE):
        os.remove(PIPELINE_PID_FILE)

def start_pipeline():
    """Start the event-driven pipeline"""
    # Check if already running
    pid = read_pid_file()
    if pid and is_process_running(pid):
        logger.warning(f"Pipeline already running with PID {pid}")
        return pid

    # Start the pipeline as a separate process
    logger.info("Starting event-driven pipeline...")
    try:
        process = subprocess.Popen(
            [sys.executable, PIPELINE_MODULE],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )
        
        # Write PID to file
        write_pid_file(process.pid)
        
        logger.info(f"Pipeline started with PID {process.pid}")
        return process.pid
    except Exception as e:
        logger.error(f"Error starting pipeline: {e}")
        return None

def main():
    """Main function to start and monitor the pipeline"""
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    logger.info("Event-driven pipeline launcher starting")
    
    # Stop any existing pipeline
    stop_pipeline()
    
    # Start the pipeline
    pipeline_pid = start_pipeline()
    if not pipeline_pid:
        logger.error("Failed to start pipeline, exiting")
        return 1
    
    # Monitor the pipeline
    try:
        while not SHUTDOWN_REQUESTED:
            if not is_process_running(pipeline_pid):
                logger.warning("Pipeline process terminated unexpectedly, restarting")
                pipeline_pid = start_pipeline()
                if not pipeline_pid:
                    logger.error("Failed to restart pipeline, exiting")
                    return 1
            
            # Check every 5 seconds
            time.sleep(5)
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received")
    finally:
        # Stop the pipeline
        logger.info("Stopping pipeline...")
        stop_pipeline()
        logger.info("Pipeline stopped, exiting")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())