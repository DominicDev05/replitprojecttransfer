"""
Start background token discovery process that saves results to files.
"""

import os
import subprocess
import time
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("background_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("background")

# Create logs directory
os.makedirs("logs", exist_ok=True)

def start_discovery():
    """Start the discovery process in the background"""
    cmd = [
        "python", "run_discovery.py"
    ]
    
    with open("logs/discovery_stdout.log", "a") as stdout_file:
        with open("logs/discovery_stderr.log", "a") as stderr_file:
            process = subprocess.Popen(
                cmd,
                stdout=stdout_file,
                stderr=stderr_file
            )
            
    logger.info(f"Started discovery process with PID {process.pid}")
    
    return process.pid

if __name__ == "__main__":
    try:
        # Start discovery
        pid = start_discovery()
        
        # Write PID to file
        with open("discovery.pid", "w") as f:
            f.write(str(pid))
            
        logger.info(f"Discovery process started with PID {pid}")
        logger.info("PID written to discovery.pid")
        logger.info("Logs will be written to logs/discovery_stdout.log and logs/discovery_stderr.log")
        logger.info("Results will be saved to data/discovery_results/discovered_tokens.json")
        
    except Exception as e:
        logger.error(f"Error starting discovery: {e}")