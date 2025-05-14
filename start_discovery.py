#!/usr/bin/env python3
"""
Simple Discovery Pipeline Starter

This script provides a simplified way to start the token discovery process
without any complex dependencies.
"""

import os
import sys
import subprocess
import time
import signal
import atexit

# Constants
PID_FILE = "discovery_process.pid"
LOG_FILE = "discovery_process.log"

def cleanup():
    """Clean up on exit"""
    if os.path.exists(PID_FILE):
        try:
            with open(PID_FILE, "r") as f:
                pid = int(f.read().strip())
            
            # Try to terminate the process
            try:
                os.kill(pid, signal.SIGTERM)
                print(f"Sent SIGTERM to process {pid}")
            except OSError:
                pass
            
            # Remove PID file
            os.remove(PID_FILE)
            print(f"Removed PID file {PID_FILE}")
        except Exception as e:
            print(f"Error during cleanup: {e}")

# Register cleanup function
atexit.register(cleanup)

def start_discovery():
    """Start the discovery process"""
    print("Starting token discovery process")
    
    # Command to run the discovery script
    cmd = [sys.executable, "self_healing_pipeline.py"]
    
    # Start process with output to log file
    with open(LOG_FILE, "w") as log:
        process = subprocess.Popen(
            cmd,
            stdout=log,
            stderr=log
        )
    
    # Write PID to file
    with open(PID_FILE, "w") as f:
        f.write(str(process.pid))
    
    print(f"Started discovery process with PID {process.pid}")
    print(f"Log file: {LOG_FILE}")
    print(f"PID file: {PID_FILE}")
    
    # Wait for process to finish
    try:
        process.wait()
    except KeyboardInterrupt:
        print("Keyboard interrupt received, stopping process")
        process.terminate()
        process.wait()

if __name__ == "__main__":
    start_discovery()