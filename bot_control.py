"""
Bot Control Script

This script provides an easy way to start and stop the Memecoin Signal Bot.
It allows for running the bot as a background process that will continue
even if you close the terminal.
"""

import os
import sys
import logging
import subprocess
import psutil
import time
import signal

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("bot_control.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("controller")

# Constants
PID_FILE = "bot_process.pid"
LOG_FILE = "bot_output.log"
ERROR_LOG = "bot_error.log"

def start_bot(mode="real"):
    """
    Start the bot as a background process
    
    Parameters:
    - mode: The monitoring mode ('real', 'monitor', or 'analyze')
    
    Returns:
    - bool: Success status
    """
    # Check if bot is already running
    if is_bot_running():
        logger.warning("Bot is already running")
        return False
    
    # Determine which script to run based on mode
    if mode == "real":
        script = "bot_listener.py"
    elif mode == "monitor":
        script = "webhook_monitor.py"
    elif mode == "analyze":
        script = "test_specific_token.py"
    else:
        logger.error(f"Invalid mode: {mode}")
        return False
    
    # Start the bot process
    logger.info(f"Starting bot process (mode: {mode})")
    
    try:
        # Open log files
        out_log = open(LOG_FILE, "a")
        err_log = open(ERROR_LOG, "a")
        
        # Start the process
        process = subprocess.Popen(
            [sys.executable, script],
            stdout=out_log,
            stderr=err_log,
            preexec_fn=os.setpgrp
        )
        
        # Save the process ID
        with open(PID_FILE, "w") as pid_file:
            pid_file.write(str(process.pid))
        
        logger.info(f"Bot process started with PID {process.pid}")
        return True
    
    except Exception as e:
        logger.error(f"Failed to start bot: {e}")
        print(f"Failed to start bot")
        return False

def stop_bot():
    """
    Stop the running bot process
    
    Returns:
    - bool: Success status
    """
    if not os.path.exists(PID_FILE):
        logger.warning("PID file not found, bot may not be running")
        return False
    
    # Read the PID from file
    try:
        with open(PID_FILE, "r") as pid_file:
            pid = int(pid_file.read().strip())
    except (IOError, ValueError) as e:
        logger.error(f"Error reading PID file: {e}")
        return False
    
    # Check if process exists
    if not psutil.pid_exists(pid):
        logger.warning(f"Process with PID {pid} not found")
        os.remove(PID_FILE)  # Clean up stale PID file
        return False
    
    # Terminate the process group
    logger.info(f"Stopping bot process with PID {pid}")
    
    try:
        process = psutil.Process(pid)
        
        # Terminate child processes
        for child in process.children(recursive=True):
            child.terminate()
            time.sleep(0.5)
            if child.is_running():
                child.kill()
        
        # Terminate the main process
        process.terminate()
        time.sleep(0.5)
        if process.is_running():
            process.kill()
        
        # Clean up PID file
        os.remove(PID_FILE)
        
        logger.info("Bot process stopped successfully")
        return True
    
    except Exception as e:
        logger.error(f"Error stopping bot process: {e}")
        return False

def is_bot_running():
    """
    Check if the bot is running
    
    Returns:
    - bool: True if running, False otherwise
    """
    if not os.path.exists(PID_FILE):
        return False
    
    # Read the PID from file
    try:
        with open(PID_FILE, "r") as pid_file:
            pid = int(pid_file.read().strip())
    except (IOError, ValueError):
        return False
    
    # Check if process exists
    return psutil.pid_exists(pid)

def bot_status():
    """
    Get the current status of the bot
    
    Returns:
    - str: Status message
    """
    if is_bot_running():
        # Read the PID from file
        with open(PID_FILE, "r") as pid_file:
            pid = int(pid_file.read().strip())
        
        # Get process info
        process = psutil.Process(pid)
        runtime = time.time() - process.create_time()
        
        # Format runtime
        if runtime < 60:
            runtime_str = f"{runtime:.0f} seconds"
        elif runtime < 3600:
            runtime_str = f"{runtime/60:.1f} minutes"
        else:
            runtime_str = f"{runtime/3600:.1f} hours"
        
        return f"Bot is running (PID: {pid}, Runtime: {runtime_str})"
    else:
        return "Bot is not running"

def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Control the Memecoin Signal Bot')
    parser.add_argument('action', choices=['start', 'stop', 'restart', 'status'],
                       help='Action to perform')
    parser.add_argument('--mode', choices=['real', 'monitor', 'analyze'],
                       default='real', help='Bot mode (for start/restart)')
    
    args = parser.parse_args()
    
    if args.action == 'start':
        if start_bot(args.mode):
            print("Bot started successfully")
        else:
            print("Failed to start bot")
    
    elif args.action == 'stop':
        if stop_bot():
            print("Bot stopped successfully")
        else:
            print("Failed to stop bot")
    
    elif args.action == 'restart':
        stop_bot()
        time.sleep(1)
        if start_bot(args.mode):
            print("Bot restarted successfully")
        else:
            print("Failed to restart bot")
    
    elif args.action == 'status':
        print(bot_status())

if __name__ == "__main__":
    main()