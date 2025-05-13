#!/usr/bin/env python3
"""
Start Ultimate Pipeline

This script launches and manages the Ultimate Pipeline, ensuring it remains
running and monitoring its health. It provides robust process management
with automatic recovery capabilities.
"""

import os
import sys
import time
import json
import signal
import logging
import subprocess
import traceback
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("ultimate_launcher.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("ultimate_launcher")

# Constants
PIPELINE_MODULE = "ultimate_pipeline.py"
PID_FILE = "ultimate_pipeline.pid"
KEEPALIVE_FILE = "data/pipeline_keepalive.txt"
MAX_RESTART_ATTEMPTS = 5
RESTART_COOLDOWN = 60  # Seconds

# Global variables
pipeline_process = None
stop_requested = False

def read_pid_file():
    """Read PID from file if it exists"""
    try:
        if os.path.exists(PID_FILE):
            with open(PID_FILE, "r") as f:
                return int(f.read().strip())
    except Exception as e:
        logger.error(f"Error reading PID file: {e}")
    return None

def write_pid_file(pid):
    """Write PID to file"""
    try:
        with open(PID_FILE, "w") as f:
            f.write(str(pid))
        logger.info(f"PID {pid} written to {PID_FILE}")
    except Exception as e:
        logger.error(f"Error writing PID file: {e}")

def remove_pid_file():
    """Remove PID file if it exists"""
    try:
        if os.path.exists(PID_FILE):
            os.remove(PID_FILE)
            logger.info(f"Removed PID file {PID_FILE}")
    except Exception as e:
        logger.error(f"Error removing PID file: {e}")

def is_process_running(pid):
    """Check if process with given PID is running"""
    try:
        # Send signal 0 to process to check if it's running
        os.kill(pid, 0)
        return True
    except OSError:
        return False
    except Exception:
        return False

def check_keepalive():
    """
    Check if the pipeline is still alive based on keepalive file timestamp.
    Returns True if alive, False if stale.
    """
    try:
        if not os.path.exists(KEEPALIVE_FILE):
            logger.warning("Keepalive file doesn't exist")
            return False
        
        # Read the keepalive timestamp
        with open(KEEPALIVE_FILE, "r") as f:
            keepalive_time = int(f.read().strip())
        
        # Check if keepalive is stale (older than 5 minutes)
        current_time = int(time.time())
        if current_time - keepalive_time > 300:  # 5 minutes
            logger.warning(f"Keepalive file is stale: {current_time - keepalive_time} seconds old")
            return False
        
        return True
    except Exception as e:
        logger.error(f"Error checking keepalive: {e}")
        return False

def handle_signal(signum, frame):
    """Handle termination signals"""
    global stop_requested
    logger.info(f"Received signal {signum}, initiating shutdown...")
    stop_requested = True

def start_pipeline():
    """Start the Ultimate Pipeline"""
    global pipeline_process
    
    # Check if already running
    pid = read_pid_file()
    if pid and is_process_running(pid):
        logger.warning(f"Pipeline already running with PID {pid}")
        return True
    
    # Start the pipeline as a new process
    logger.info("Starting Ultimate Pipeline...")
    try:
        # Ensure data directory exists
        os.makedirs("data", exist_ok=True)
        
        # Start the pipeline process
        process = subprocess.Popen(
            [sys.executable, PIPELINE_MODULE],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )
        
        pipeline_process = process
        
        # Write PID to file
        write_pid_file(process.pid)
        
        logger.info(f"Pipeline started with PID {process.pid}")
        
        # Wait a moment to ensure process starts properly
        time.sleep(2)
        
        # Check if the process is still running
        if not is_process_running(process.pid):
            logger.error("Pipeline process failed to start")
            return False
        
        return True
    except Exception as e:
        logger.error(f"Error starting pipeline: {e}")
        logger.error(traceback.format_exc())
        return False

def stop_pipeline():
    """Stop the running pipeline"""
    pid = read_pid_file()
    if pid and is_process_running(pid):
        logger.info(f"Stopping pipeline process with PID {pid}")
        try:
            # Try to terminate gracefully first
            os.kill(pid, signal.SIGTERM)
            
            # Wait up to 30 seconds for graceful termination
            for _ in range(30):
                if not is_process_running(pid):
                    break
                time.sleep(1)
            
            # Force kill if still running
            if is_process_running(pid):
                logger.warning(f"Pipeline did not terminate gracefully, forcing kill")
                os.kill(pid, signal.SIGKILL)
        except Exception as e:
            logger.error(f"Error stopping pipeline: {e}")
    
    # Clean up PID file
    remove_pid_file()

def monitor_pipeline():
    """Monitor the pipeline and restart if necessary"""
    restart_attempts = 0
    last_restart_time = 0
    
    while not stop_requested:
        try:
            # Check if pipeline is running
            pid = read_pid_file()
            process_alive = pid is not None and is_process_running(pid)
            keepalive_ok = check_keepalive()
            
            if not process_alive or not keepalive_ok:
                logger.warning(f"Pipeline appears to be down (process_alive={process_alive}, keepalive_ok={keepalive_ok})")
                
                # Check if we need to respect the restart cooldown
                current_time = time.time()
                if current_time - last_restart_time < RESTART_COOLDOWN:
                    logger.info(f"Waiting for restart cooldown ({RESTART_COOLDOWN - (current_time - last_restart_time):.1f}s remaining)")
                    time.sleep(5)
                    continue
                
                # Check if we've exceeded max restart attempts
                if restart_attempts >= MAX_RESTART_ATTEMPTS:
                    logger.error(f"Exceeded maximum restart attempts ({MAX_RESTART_ATTEMPTS})")
                    logger.error("Please check the logs and restart manually")
                    # Reset the counter after a longer delay
                    if current_time - last_restart_time > 1800:  # 30 minutes
                        restart_attempts = 0
                    time.sleep(60)
                    continue
                
                # Stop any existing pipeline process
                stop_pipeline()
                
                # Start a new pipeline process
                if start_pipeline():
                    logger.info("Pipeline restarted successfully")
                    restart_attempts += 1
                    last_restart_time = time.time()
                else:
                    logger.error("Failed to restart pipeline")
                    restart_attempts += 1
                    last_restart_time = time.time()
                    time.sleep(30)  # Wait a bit longer before trying again
                
            else:
                # Pipeline is running fine
                logger.debug("Pipeline is running normally")
                
                # Reset restart attempts after a period of stability
                if restart_attempts > 0 and time.time() - last_restart_time > 3600:  # 1 hour
                    logger.info("Resetting restart attempt counter due to stable operation")
                    restart_attempts = 0
            
            # Monitor loop frequency
            time.sleep(30)  # Check every 30 seconds
            
        except Exception as e:
            logger.error(f"Error in pipeline monitor: {e}")
            logger.error(traceback.format_exc())
            time.sleep(60)  # Wait a bit longer after an error

def main():
    """Main entry point"""
    # Register signal handlers
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    
    logger.info("Starting Ultimate Pipeline launcher")
    
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        
        if command == "start":
            # Start the pipeline
            if start_pipeline():
                logger.info("Pipeline started successfully")
                sys.exit(0)
            else:
                logger.error("Failed to start pipeline")
                sys.exit(1)
        
        elif command == "stop":
            # Stop the pipeline
            stop_pipeline()
            logger.info("Pipeline stopped")
            sys.exit(0)
        
        elif command == "restart":
            # Restart the pipeline
            stop_pipeline()
            time.sleep(2)
            if start_pipeline():
                logger.info("Pipeline restarted successfully")
                sys.exit(0)
            else:
                logger.error("Failed to restart pipeline")
                sys.exit(1)
        
        elif command == "status":
            # Check pipeline status
            pid = read_pid_file()
            if pid and is_process_running(pid):
                keepalive_ok = check_keepalive()
                if keepalive_ok:
                    print(f"Pipeline is running with PID {pid} and active")
                else:
                    print(f"Pipeline is running with PID {pid} but appears to be stalled")
            else:
                print("Pipeline is not running")
            sys.exit(0)
        
        else:
            print(f"Unknown command: {command}")
            print("Usage: start_ultimate_pipeline.py [start|stop|restart|status]")
            sys.exit(1)
    
    # Default behavior: start and monitor
    if not start_pipeline():
        logger.error("Failed to start pipeline")
        sys.exit(1)
    
    logger.info("Starting pipeline monitor")
    try:
        monitor_pipeline()
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as e:
        logger.error(f"Unhandled exception: {e}")
        logger.error(traceback.format_exc())
    finally:
        stop_pipeline()
        logger.info("Pipeline launcher exiting")

if __name__ == "__main__":
    main()