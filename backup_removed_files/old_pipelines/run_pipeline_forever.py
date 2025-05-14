"""
Discovery Pipeline Launcher

This script starts the discovery pipeline in a subprocess and ensures it 
stays running. It's designed to be called from the web app.
"""

import os
import subprocess
import sys
import time
import signal
import logging
import atexit
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("pipeline_launcher.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("pipeline_launcher")

# Constants
PIPELINE_SCRIPT = "run_discovery_pipeline.py"
PID_FILE = "pipeline.pid"
PIPELINE_LOG = os.path.join("logs", "pipeline_output.log")
PIPELINE_ERROR = os.path.join("logs", "pipeline_error.log")

# Ensure log directories exist
os.makedirs("logs", exist_ok=True)

def read_pid_file():
    """Read the PID file if it exists"""
    try:
        if os.path.exists(PID_FILE):
            with open(PID_FILE, "r") as f:
                return int(f.read().strip())
        return None
    except (ValueError, OSError) as e:
        logger.error(f"Error reading PID file: {e}")
        return None

def is_process_running(pid):
    """Check if a process with the given PID is running"""
    try:
        # Sending signal 0 checks if the process exists without killing it
        os.kill(pid, 0)
        return True
    except OSError:
        return False

def stop_pipeline():
    """Stop the pipeline if it's running"""
    pid = read_pid_file()
    if pid is not None and is_process_running(pid):
        logger.info(f"Stopping pipeline process with PID {pid}")
        try:
            os.kill(pid, signal.SIGTERM)
            # Wait for the process to exit
            for _ in range(10):
                if not is_process_running(pid):
                    logger.info(f"Pipeline process {pid} stopped")
                    break
                time.sleep(1)
            else:
                # Force kill if it didn't exit gracefully
                logger.warning(f"Pipeline process {pid} did not exit, sending SIGKILL")
                os.kill(pid, signal.SIGKILL)
        except OSError as e:
            logger.error(f"Error stopping pipeline process: {e}")
    
    # Remove PID file if it exists
    if os.path.exists(PID_FILE):
        os.remove(PID_FILE)
        logger.info("Removed PID file")

def start_pipeline():
    """Start the pipeline and return its process ID"""
    # Stop any existing pipeline first
    stop_pipeline()
    
    # Clear the PID file if it exists
    if os.path.exists(PID_FILE):
        os.remove(PID_FILE)
    
    # Start the pipeline in a new process
    logger.info(f"Starting pipeline process: {PIPELINE_SCRIPT}")
    
    with open(PIPELINE_LOG, "a") as out_file, open(PIPELINE_ERROR, "a") as err_file:
        process = subprocess.Popen(
            [sys.executable, PIPELINE_SCRIPT],
            stdout=out_file,
            stderr=err_file,
            preexec_fn=os.setsid  # Creates a new process group
        )
    
    logger.info(f"Pipeline process started with PID {process.pid}")
    return process.pid

def cleanup():
    """Cleanup function to stop pipeline on exit"""
    logger.info("Cleanup: Stopping pipeline process")
    stop_pipeline()

def main():
    """Main function to start and monitor the pipeline"""
    # Register cleanup handler
    atexit.register(cleanup)
    
    logger.info("=" * 80)
    logger.info("PIPELINE LAUNCHER STARTED")
    logger.info("=" * 80)
    
    # Start the pipeline
    pid = start_pipeline()
    
    # Wait for the PID file to appear
    for _ in range(10):
        if os.path.exists(PID_FILE):
            logger.info(f"PID file created: {PID_FILE}")
            break
        time.sleep(1)
    else:
        logger.warning("PID file was not created, pipeline may not be running properly")
    
    logger.info(f"Pipeline started with PID {pid}")
    logger.info(f"Logging to: {PIPELINE_LOG}")
    logger.info("Pipeline launcher completed")

if __name__ == "__main__":
    main()