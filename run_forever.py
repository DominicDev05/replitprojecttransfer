"""
Run Forever Script

This script ensures the Memecoin Signal Bot runs continuously 24/7.
It monitors the main process, automatically restarts it if it crashes,
and logs all activity for troubleshooting.
"""

import os
import sys
import time
import logging
import subprocess
import signal
import datetime
import argparse
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Set up logging with rotation
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("bot_supervisor.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("supervisor")

# Global flag for graceful shutdown
running = True

def signal_handler(sig, frame):
    """Handle termination signals gracefully"""
    global running
    logger.info(f"Received signal {sig}, shutting down gracefully...")
    running = False

# Register signal handlers
signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

def run_command(command):
    """
    Run a command with proper error handling
    
    Parameters:
    - command: The command to run as a list of strings
    
    Returns:
    - The process object
    """
    try:
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True
        )
        logger.info(f"Started process with PID {process.pid}: {' '.join(command)}")
        return process
    except Exception as e:
        logger.error(f"Failed to start process: {e}")
        return None

def monitor_process(process, command):
    """
    Monitor a process and restart it if needed
    
    Parameters:
    - process: The process object
    - command: The command to restart if needed
    
    Returns:
    - None
    """
    global running
    
    if not process:
        time.sleep(10)  # Wait before retrying
        return run_command(command)
        
    # Check if process is still running
    returncode = process.poll()
    
    if returncode is not None:
        logger.warning(f"Process exited with code {returncode}, restarting...")
        time.sleep(10)  # Wait before restarting
        return run_command(command)
    
    # Process stdout to capture any errors
    try:
        while True:
            line = process.stdout.readline()
            if not line:
                break
            line = line.strip()
            if line:
                print(f"[BOT] {line}")
                if "error" in line.lower() or "exception" in line.lower():
                    logger.warning(f"Detected error in output: {line}")
    except Exception as e:
        logger.error(f"Error reading process output: {e}")
    
    return process

def run_forever(command):
    """
    Keep a command running forever, restarting as needed
    
    Parameters:
    - command: The command to run as a list of strings
    """
    global running
    
    logger.info(f"Starting eternal process: {' '.join(command)}")
    
    # Track consecutive failures
    failures = 0
    last_start_time = time.time()
    
    process = run_command(command)
    
    while running:
        # Record time before monitoring
        before_monitor = time.time()
        
        # Monitor and potentially restart the process
        process = monitor_process(process, command)
        
        # If we're cycling too quickly, slow down with backoff
        if process is None or process.poll() is not None:
            failures += 1
            since_last_start = time.time() - last_start_time
            
            if since_last_start < 30:  # If failing within 30 seconds
                backoff_time = min(300, failures * 30)  # Max 5 minutes
                logger.warning(f"Too many rapid failures ({failures}), backing off for {backoff_time} seconds")
                time.sleep(backoff_time)
            
            last_start_time = time.time()
        else:
            failures = max(0, failures - 1)  # Reduce failure count if stable
        
        # Sleep briefly between checks
        time.sleep(5)
    
    # Graceful shutdown
    if process and process.poll() is None:
        logger.info("Terminating bot process for shutdown...")
        process.terminate()
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            logger.warning("Process didn't terminate gracefully, forcing...")
            process.kill()
    
    logger.info("Supervisor exiting")

def run_with_watchdog(mode):
    """
    Run the specified mode with watchdog protection
    
    Parameters:
    - mode: The mode to run ('monitor', 'real', or 'analyze')
    """
    if mode == 'monitor':
        command = ["python", "monitor_solbix_signals.py"]
    elif mode == 'real':
        command = ["python", "real_solbix_monitor.py"]
    elif mode == 'analyze':
        command = ["python", "enhanced_signal_analyzer.py"]
    else:
        logger.error(f"Unknown mode: {mode}")
        return
    
    run_forever(command)

if __name__ == "__main__":
    # Parse command-line arguments
    parser = argparse.ArgumentParser(description='Run Memecoin Signal Bot Forever')
    parser.add_argument('--mode', choices=['monitor', 'real', 'analyze'], default='real',
                        help='Mode to run (real for actual Solbix channel, monitor for simulated data, analyze for periodic analysis)')
    args = parser.parse_args()
    
    # Log startup
    logger.info("=" * 50)
    logger.info(f"Starting Memecoin Signal Bot Supervisor - Mode: {args.mode}")
    logger.info(f"Started at: {datetime.datetime.now()}")
    logger.info("=" * 50)
    
    # Run with watchdog
    run_with_watchdog(args.mode)