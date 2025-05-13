#!/usr/bin/env python3
"""
Run Signal Sender

This script runs the signal sender daemon in the background.
"""
import os
import sys
import time
import signal
import logging
import argparse
import subprocess
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/run_signal_sender.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

def run_signal_sender(channel):
    """
    Run the signal sender process in the background
    
    Args:
        channel: Telegram channel username (with @ prefix)
    """
    try:
        # Start the signal sender in the background
        logger.info(f"Starting channel signal sender for channel {channel}")
        process = subprocess.Popen(
            [sys.executable, "channel_signal_sender.py", "--channel", channel],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        
        # Save the process ID
        with open("signal_sender.pid", "w") as f:
            f.write(str(process.pid))
        
        logger.info(f"Signal sender started with PID {process.pid}")
        
        # Return the process
        return process
    except Exception as e:
        logger.error(f"Error starting signal sender: {str(e)}")
        return None

def monitor_signal_sender(channel, check_interval=300):
    """
    Monitor the signal sender and restart if needed
    
    Args:
        channel: Telegram channel username (with @ prefix)
        check_interval: Interval between checks in seconds
    """
    # Run initial process
    process = run_signal_sender(channel)
    if not process:
        logger.error("Failed to start signal sender")
        return
    
    try:
        while True:
            # Check if process is still running
            if process.poll() is not None:
                # Process has exited
                logger.warning(f"Signal sender process exited with code {process.returncode}")
                logger.info("Restarting signal sender...")
                process = run_signal_sender(channel)
                if not process:
                    logger.error("Failed to restart signal sender")
                    break
            
            # Sleep for check interval
            time.sleep(check_interval)
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt, stopping...")
    finally:
        # Kill the process if it's still running
        if process and process.poll() is None:
            logger.info(f"Terminating signal sender process {process.pid}")
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                logger.warning(f"Process {process.pid} did not terminate, sending SIGKILL")
                process.kill()

def main():
    """Main function"""
    parser = argparse.ArgumentParser(description="Run the signal sender daemon")
    parser.add_argument("--channel", type=str, default="@coincatcheraibot", 
                      help="Telegram channel username (with @ prefix)")
    parser.add_argument("--interval", type=int, default=300, 
                      help="Interval between process checks in seconds")
    args = parser.parse_args()
    
    # Run the monitor
    monitor_signal_sender(args.channel, args.interval)

if __name__ == "__main__":
    main()