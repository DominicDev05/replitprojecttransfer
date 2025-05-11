"""
Restart Bot Script

This script stops and restarts the Telegram bot with updated privacy settings.
"""

import os
import sys
import logging
import subprocess
import time
import signal

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Constants
BOT_SCRIPT = "bot_listener.py"
BOT_PID_FILE = "bot_process.pid"

def stop_bot():
    """Stop the bot process"""
    if not os.path.exists(BOT_PID_FILE):
        logger.warning("No bot PID file found")
        return False
    
    try:
        # Get PID from file
        with open(BOT_PID_FILE, "r") as f:
            pid = int(f.read().strip())
        
        logger.info(f"Stopping bot process with PID {pid}")
        
        # Try to terminate gracefully
        os.kill(pid, signal.SIGTERM)
        
        # Wait for process to terminate
        for _ in range(5):
            time.sleep(1)
            try:
                os.kill(pid, 0)
            except OSError:
                # Process has terminated
                break
        else:
            # Force kill if still running
            try:
                os.kill(pid, signal.SIGKILL)
                logger.warning(f"Forcefully killed bot process {pid}")
            except OSError:
                pass
        
        # Remove PID file
        os.remove(BOT_PID_FILE)
        
        logger.info("Bot process stopped")
        return True
    
    except Exception as e:
        logger.error(f"Error stopping bot: {e}")
        return False

def start_bot():
    """Start the bot process"""
    logger.info("Starting Telegram bot process...")
    
    try:
        # Create logs directory
        os.makedirs('logs', exist_ok=True)
        
        # Open log files
        out_log = open("bot_output.log", "a")
        err_log = open("bot_error.log", "a")
        
        # Start the process
        process = subprocess.Popen(
            [sys.executable, BOT_SCRIPT],
            stdout=out_log,
            stderr=err_log
        )
        
        # Save the PID to a file
        with open(BOT_PID_FILE, "w") as f:
            f.write(str(process.pid))
        
        logger.info(f"Bot process started with PID {process.pid}")
        return process.pid
    
    except Exception as e:
        logger.error(f"Failed to start bot: {e}")
        return None

def restart_bot():
    """Restart the bot process"""
    logger.info("Restarting bot process...")
    
    # Stop the bot
    stop_bot()
    
    # Wait a bit
    time.sleep(2)
    
    # Start the bot
    start_bot()
    
    logger.info("Bot process restarted with privacy settings updated")

if __name__ == "__main__":
    restart_bot()