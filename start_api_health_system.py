"""
Start API Health System

This script starts the API health monitoring and self-healing system as a background
daemon process. It ensures all API services remain operational even when external
services experience issues.
"""

import os
import sys
import time
import argparse
import subprocess
import logging
import atexit
import signal

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_health_system_daemon.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_health_system_daemon")

def start_daemon(log_file="api_health_system.log"):
    """
    Start the API health system as a daemon process.
    
    Args:
        log_file: Log file for the daemon
    """
    try:
        # Create pid file directory if it doesn't exist
        os.makedirs("data", exist_ok=True)
        
        # Check if already running
        if os.path.exists("data/api_health_system.pid"):
            with open("data/api_health_system.pid", "r") as f:
                pid = int(f.read().strip())
                
                # Check if process is still running
                try:
                    os.kill(pid, 0)
                    logger.info(f"API Health System already running with PID {pid}")
                    return
                except OSError:
                    # Process not running, remove stale pid file
                    os.remove("data/api_health_system.pid")
                    logger.info(f"Removed stale PID file for {pid}")
        
        # Launch the health system process
        process = subprocess.Popen(
            [sys.executable, "api_health_system_launcher.py", "--daemon"],
            stdout=open(log_file, "a"),
            stderr=subprocess.STDOUT,
            start_new_session=True
        )
        
        # Wait a moment to ensure process starts
        time.sleep(1)
        
        if process.poll() is None:
            # Process is running, save PID
            with open("data/api_health_system.pid", "w") as f:
                f.write(str(process.pid))
                
            logger.info(f"Started API Health System with PID {process.pid}")
        else:
            logger.error(f"Failed to start API Health System: {process.returncode}")
            
    except Exception as e:
        logger.error(f"Error starting API Health System: {e}")

def stop_daemon():
    """Stop the API health system daemon"""
    try:
        if os.path.exists("data/api_health_system.pid"):
            with open("data/api_health_system.pid", "r") as f:
                pid = int(f.read().strip())
                
                # Try to terminate gracefully
                try:
                    os.kill(pid, signal.SIGTERM)
                    logger.info(f"Sent SIGTERM to PID {pid}")
                    
                    # Wait for process to terminate
                    for _ in range(10):
                        try:
                            os.kill(pid, 0)
                            time.sleep(0.5)
                        except OSError:
                            break
                    else:
                        # Process still running, force kill
                        os.kill(pid, signal.SIGKILL)
                        logger.info(f"Sent SIGKILL to PID {pid}")
                        
                    # Remove pid file
                    os.remove("data/api_health_system.pid")
                    logger.info("API Health System stopped")
                    
                except OSError:
                    # Process not running
                    os.remove("data/api_health_system.pid")
                    logger.info("API Health System not running")
        else:
            logger.info("API Health System not running")
            
    except Exception as e:
        logger.error(f"Error stopping API Health System: {e}")

def status():
    """Check the status of the API health system daemon"""
    try:
        if os.path.exists("data/api_health_system.pid"):
            with open("data/api_health_system.pid", "r") as f:
                pid = int(f.read().strip())
                
                # Check if process is running
                try:
                    os.kill(pid, 0)
                    logger.info(f"API Health System running with PID {pid}")
                    return True
                except OSError:
                    # Process not running
                    os.remove("data/api_health_system.pid")
                    logger.info("API Health System not running (stale PID file)")
                    return False
        else:
            logger.info("API Health System not running")
            return False
            
    except Exception as e:
        logger.error(f"Error checking API Health System status: {e}")
        return False

def register_hooks():
    """Register exit hooks"""
    atexit.register(stop_daemon)
    signal.signal(signal.SIGTERM, lambda sig, frame: stop_daemon())
    signal.signal(signal.SIGINT, lambda sig, frame: stop_daemon())

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="API Health System Daemon Control")
    parser.add_argument("action", choices=["start", "stop", "restart", "status"],
                       help="Action to perform")
    args = parser.parse_args()
    
    if args.action == "start":
        start_daemon()
    elif args.action == "stop":
        stop_daemon()
    elif args.action == "restart":
        stop_daemon()
        time.sleep(1)
        start_daemon()
    elif args.action == "status":
        status()

if __name__ == "__main__":
    main()