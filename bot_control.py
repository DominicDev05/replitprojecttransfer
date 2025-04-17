"""
Bot Control Script

This script provides an easy way to start and stop the Memecoin Signal Bot.
It allows for running the bot as a background process that will continue
even if you close the terminal.
"""

import os
import sys
import time
import argparse
import subprocess
import signal
import logging
from datetime import datetime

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

# PID file location
PID_FILE = "bot_process.pid"

def start_bot(mode="real"):
    """
    Start the bot as a background process
    
    Parameters:
    - mode: The monitoring mode ('real', 'monitor', or 'analyze')
    
    Returns:
    - bool: Success status
    """
    # Check if already running
    if is_bot_running():
        logger.warning("Bot is already running!")
        return False
    
    try:
        # Build the command
        command = ["nohup", "python", "run_forever.py", "--mode", mode]
        
        # Start the process, redirecting output to log files
        with open("bot_output.log", "a") as out, open("bot_error.log", "a") as err:
            process = subprocess.Popen(
                command,
                stdout=out,
                stderr=err,
                preexec_fn=os.setpgrp,  # Create a new process group
                start_new_session=True  # Detach from terminal
            )
        
        # Save the PID
        with open(PID_FILE, "w") as f:
            f.write(str(process.pid))
        
        logger.info(f"Bot started in {mode} mode with PID {process.pid}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to start bot: {e}")
        return False

def stop_bot():
    """
    Stop the running bot process
    
    Returns:
    - bool: Success status
    """
    if not is_bot_running():
        logger.warning("No running bot found")
        return False
    
    try:
        # Read the PID
        with open(PID_FILE, "r") as f:
            pid = int(f.read().strip())
        
        # Try to terminate gracefully
        os.kill(pid, signal.SIGTERM)
        
        # Wait for process to terminate
        for _ in range(10):  # Try for up to 10 seconds
            try:
                os.kill(pid, 0)  # Check if process exists
                time.sleep(1)
            except OSError:
                break  # Process has terminated
        
        # Kill forcefully if still running
        try:
            os.kill(pid, 0)
            os.kill(pid, signal.SIGKILL)
            logger.warning(f"Had to force kill process {pid}")
        except OSError:
            pass  # Process already terminated
        
        # Remove PID file
        os.remove(PID_FILE)
        
        logger.info(f"Bot process (PID {pid}) stopped")
        return True
        
    except Exception as e:
        logger.error(f"Failed to stop bot: {e}")
        return False

def is_bot_running():
    """
    Check if the bot is running
    
    Returns:
    - bool: True if running, False otherwise
    """
    if not os.path.exists(PID_FILE):
        return False
        
    try:
        with open(PID_FILE, "r") as f:
            pid = int(f.read().strip())
            
        # Check if process exists
        os.kill(pid, 0)
        
        # Try reading /proc/{pid}/cmdline to verify it's our process
        if os.path.exists(f"/proc/{pid}/cmdline"):
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                cmdline = f.read().decode('utf-8', errors='ignore')
                if "run_forever.py" in cmdline:
                    return True
        
        # If we're on a system without /proc, just assume it's our process
        return True
        
    except (OSError, ValueError):
        # Process doesn't exist
        if os.path.exists(PID_FILE):
            os.remove(PID_FILE)
        return False

def bot_status():
    """
    Get the current status of the bot
    
    Returns:
    - str: Status message
    """
    if not is_bot_running():
        return "Bot is not running"
    
    try:
        with open(PID_FILE, "r") as f:
            pid = f.read().strip()
            
        # Get uptime by reading the creation time from process
        try:
            # Try to get process start time
            if os.path.exists(f"/proc/{pid}/stat"):
                with open(f"/proc/{pid}/stat", "r") as f:
                    stat = f.read().split()
                    # starttime is field 22
                    starttime = float(stat[21]) / os.sysconf(os.sysconf_names['SC_CLK_TCK'])
                    # Boot time
                    with open("/proc/uptime", "r") as uptime_file:
                        uptime = float(uptime_file.read().split()[0])
                    # Calculate start time
                    start_secs_since_boot = starttime
                    process_uptime = uptime - start_secs_since_boot
                    
                    # Format nicely
                    hours, remainder = divmod(process_uptime, 3600)
                    minutes, seconds = divmod(remainder, 60)
                    uptime_str = f"{int(hours)}h {int(minutes)}m {int(seconds)}s"
            else:
                uptime_str = "unknown"
        except:
            uptime_str = "unknown"
            
        # Check the last few log lines
        log_tail = ""
        try:
            log_file = "bot_output.log"
            if os.path.exists(log_file):
                with open(log_file, "r") as f:
                    logs = f.readlines()
                    log_tail = "".join(logs[-5:])  # Last 5 lines
        except:
            log_tail = "Could not read log file"
        
        return f"Bot is running (PID {pid})\nUptime: {uptime_str}\n\nRecent logs:\n{log_tail}"
        
    except Exception as e:
        return f"Error checking status: {e}"

def main():
    """Main function"""
    # Parse command-line arguments
    parser = argparse.ArgumentParser(description='Control the Memecoin Signal Bot')
    parser.add_argument('action', choices=['start', 'stop', 'restart', 'status'], 
                        help='Action to perform')
    parser.add_argument('--mode', choices=['real', 'monitor', 'analyze'], default='real',
                        help='Mode to run in (default: real)')
    args = parser.parse_args()
    
    # Execute the requested action
    if args.action == 'start':
        if start_bot(args.mode):
            print(f"Bot started in {args.mode} mode")
        else:
            print("Failed to start bot")
            
    elif args.action == 'stop':
        if stop_bot():
            print("Bot stopped")
        else:
            print("Failed to stop bot")
            
    elif args.action == 'restart':
        stop_bot()
        time.sleep(2)  # Wait a bit
        if start_bot(args.mode):
            print(f"Bot restarted in {args.mode} mode")
        else:
            print("Failed to restart bot")
            
    elif args.action == 'status':
        print(bot_status())
        
if __name__ == "__main__":
    main()