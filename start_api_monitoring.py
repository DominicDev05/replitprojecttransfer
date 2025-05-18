#!/usr/bin/env python3
"""
Start API Monitoring

This script starts the enhanced API healing system in monitoring mode
as a background process.
"""

import os
import sys
import time
import logging
import subprocess
import signal
import atexit

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_monitor.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_monitor")

def start_monitor():
    """Start the API monitoring process"""
    logger.info("Starting API monitoring process...")
    
    # Check if PID file exists
    if os.path.exists("api_monitor.pid"):
        try:
            with open("api_monitor.pid", "r") as f:
                pid = int(f.read().strip())
                
            # Check if process is running
            try:
                os.kill(pid, 0)
                logger.info(f"API monitoring process already running (PID: {pid})")
                return
            except OSError:
                # Process not running, remove PID file
                os.remove("api_monitor.pid")
        except Exception as e:
            logger.error(f"Error checking existing PID file: {e}")
            if os.path.exists("api_monitor.pid"):
                os.remove("api_monitor.pid")
    
    # Start the monitoring process
    try:
        # Create a monitoring process
        process = subprocess.Popen(
            [sys.executable, "enhanced_api_healing.py", "monitor"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True
        )
        
        # Save PID to file
        with open("api_monitor.pid", "w") as f:
            f.write(str(process.pid))
            
        logger.info(f"Started API monitoring process (PID: {process.pid})")
        
        # Register cleanup function
        atexit.register(cleanup)
        
        # Wait a moment to see if process crashes immediately
        time.sleep(2)
        
        # Check if process is still running
        if process.poll() is None:
            logger.info("API monitoring process started successfully")
        else:
            stdout, stderr = process.communicate()
            logger.error(f"API monitoring process failed to start")
            logger.error(f"STDOUT: {stdout.decode()}")
            logger.error(f"STDERR: {stderr.decode()}")
    
    except Exception as e:
        logger.error(f"Error starting API monitoring process: {e}")

def stop_monitor():
    """Stop the API monitoring process"""
    logger.info("Stopping API monitoring process...")
    
    # Check if PID file exists
    if os.path.exists("api_monitor.pid"):
        try:
            with open("api_monitor.pid", "r") as f:
                pid = int(f.read().strip())
                
            # Try to terminate the process
            try:
                os.kill(pid, signal.SIGTERM)
                logger.info(f"Sent SIGTERM to process {pid}")
                
                # Wait a moment for process to exit
                time.sleep(2)
                
                # Check if process is still running
                try:
                    os.kill(pid, 0)
                    logger.warning(f"Process {pid} still running, sending SIGKILL")
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    logger.info(f"Process {pid} terminated successfully")
            except OSError as e:
                logger.warning(f"Could not terminate process {pid}: {e}")
            
            # Remove PID file
            os.remove("api_monitor.pid")
            logger.info("API monitoring process stopped")
            
        except Exception as e:
            logger.error(f"Error stopping monitoring process: {e}")
            if os.path.exists("api_monitor.pid"):
                os.remove("api_monitor.pid")
    else:
        logger.info("No API monitoring process found")

def cleanup():
    """Cleanup function to run at exit"""
    logger.info("Cleaning up API monitoring process...")
    stop_monitor()

def status_monitor():
    """Check status of the API monitoring process"""
    if os.path.exists("api_monitor.pid"):
        try:
            with open("api_monitor.pid", "r") as f:
                pid = int(f.read().strip())
                
            # Check if process is running
            try:
                os.kill(pid, 0)
                logger.info(f"API monitoring process is running (PID: {pid})")
                return True
            except OSError:
                logger.info("API monitoring process is not running (stale PID file)")
                os.remove("api_monitor.pid")
                return False
        except Exception as e:
            logger.error(f"Error checking API monitoring status: {e}")
            return False
    else:
        logger.info("API monitoring process is not running (no PID file)")
        return False
        
def main():
    """Main entry point"""
    if len(sys.argv) < 2:
        print("Usage: python start_api_monitoring.py [start|stop|status|restart]")
        return
        
    command = sys.argv[1].lower()
    
    if command == "start":
        start_monitor()
        # Don't call atexit cleanup function when using the command line
        atexit.unregister(cleanup)
    elif command == "stop":
        stop_monitor()
    elif command == "status":
        status_monitor()
    elif command == "restart":
        stop_monitor()
        time.sleep(2)
        start_monitor()
        # Don't call atexit cleanup function when using the command line
        atexit.unregister(cleanup)
    else:
        print(f"Unknown command: {command}")
        print("Usage: python start_api_monitoring.py [start|stop|status|restart]")

if __name__ == "__main__":
    main()