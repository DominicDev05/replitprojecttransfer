"""
Run Forever Script

This script ensures the Solbix monitor bot runs continuously even if
it crashes or encounters errors. It will automatically restart the bot
and implement exponential backoff to avoid overwhelming the system.

Usage:
    python run_forever.py --mode real
    python run_forever.py --mode monitor
    python run_forever.py --mode analyze
"""

import os
import sys
import time
import signal
import logging
import argparse
import subprocess
import traceback
from datetime import datetime

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("bot_supervisor.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("supervisor")

# Global variable to track if we should continue running
RUNNING = True

def signal_handler(sig, frame):
    """Handle Ctrl+C and graceful shutdown signals"""
    global RUNNING
    logger.info("Shutdown signal received. Stopping supervisor...")
    RUNNING = False
    sys.exit(0)

def run_bot_process(mode="real"):
    """
    Run the appropriate bot script based on the mode
    
    Parameters:
    - mode: The monitoring mode ('real', 'monitor', or 'analyze')
    
    Returns:
    - subprocess.Popen: The running process
    """
    if mode == "real":
        # Run the real Solbix monitor
        script_path = "real_solbix_monitor.py"
    elif mode == "monitor":
        # Run the monitoring script
        script_path = "monitor_solbix_signals.py" 
    elif mode == "analyze":
        # Run the analysis script
        script_path = "analyze_solbix_history.py"
    else:
        raise ValueError(f"Invalid mode: {mode}")
    
    # Start the process with output redirect
    process = subprocess.Popen(
        [sys.executable, script_path],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True
    )
    
    return process

def monitor_process_output(process):
    """
    Monitor and log the output from the bot process
    
    Parameters:
    - process: subprocess.Popen object
    """
    try:
        # Non-blocking read from stdout
        for line in iter(process.stdout.readline, ""):
            if line:
                print(line.rstrip())
        
        # Check for errors
        for line in iter(process.stderr.readline, ""):
            if line:
                logger.error(f"Bot error: {line.rstrip()}")
    except Exception as e:
        logger.error(f"Error monitoring process output: {e}")

def supervisor_main(mode="real"):
    """
    Main supervisor function that keeps the bot running forever
    
    Parameters:
    - mode: The monitoring mode ('real', 'monitor', or 'analyze')
    """
    global RUNNING
    
    # Register signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Initialize backoff parameters
    backoff_time = 1  # Initial backoff in seconds
    max_backoff = 300  # Maximum backoff (5 minutes)
    consecutive_failures = 0
    max_consecutive_failures = 20  # After this many failures, take longer break
    
    logger.info(f"Starting bot supervisor in {mode} mode")
    
    while RUNNING:
        try:
            # Start the bot process
            logger.info(f"Starting bot process (mode: {mode})")
            process = run_bot_process(mode)
            logger.info(f"Bot process started with PID {process.pid}")
            
            # Monitor output in real-time
            monitor_process_output(process)
            
            # Wait for process to finish or be killed
            exit_code = process.wait()
            
            if exit_code == 0:
                # Normal exit, reset backoff
                logger.info("Bot process exited normally")
                backoff_time = 1
                consecutive_failures = 0
                time.sleep(1)  # Brief pause before restart
            else:
                # Abnormal exit, apply backoff
                consecutive_failures += 1
                logger.warning(f"Bot process exited with code {exit_code} (failure {consecutive_failures})")
                
                if consecutive_failures >= max_consecutive_failures:
                    # Too many failures, take a longer break
                    long_break = 900  # 15 minutes
                    logger.warning(f"Too many consecutive failures. Taking a {long_break/60} minute break")
                    time.sleep(long_break)
                    consecutive_failures = 0
                    backoff_time = 1
                else:
                    # Apply exponential backoff
                    logger.info(f"Waiting {backoff_time} seconds before restart")
                    time.sleep(backoff_time)
                    backoff_time = min(backoff_time * 2, max_backoff)
        
        except Exception as e:
            # Handle supervisor-level exceptions
            logger.error(f"Supervisor error: {e}")
            logger.error(traceback.format_exc())
            time.sleep(5)  # Wait a bit before trying again

def main():
    """Main entry point"""
    # Parse command-line arguments
    parser = argparse.ArgumentParser(description='Run the Solbix signal bot forever')
    parser.add_argument('--mode', choices=['real', 'monitor', 'analyze'], default='real',
                        help='Mode to run in (default: real)')
    args = parser.parse_args()
    
    # Start the supervisor
    try:
        supervisor_main(args.mode)
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received. Exiting...")
    except Exception as e:
        logger.critical(f"Critical supervisor error: {e}")
        logger.critical(traceback.format_exc())
    
    logger.info("Bot supervisor has stopped")

if __name__ == "__main__":
    main()