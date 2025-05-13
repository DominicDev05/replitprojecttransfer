"""
Bot Integration Module

This module integrates the Telegram bot with the main application.
"""

import os
import sys
import logging
import threading
import subprocess
import time
import signal

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("bot_integration.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("bot_integration")

# Constants
BOT_SCRIPT = "bot_listener.py"
BOT_PID_FILE = "bot_process.pid"
CHANNEL_SCRIPT = "start_channel_sender.py"
CHANNEL_PID_FILE = "channel_process.pid"
CHANNEL_NAME = "@coincatcheraibot"  # The channel to send signals to
CHECK_INTERVAL = 60  # seconds

def start_bot():
    """
    Start the bot process
    
    Returns:
    - Process ID or None on failure
    """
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

def is_bot_running():
    """
    Check if the bot is running
    
    Returns:
    - bool: Whether the bot is running
    """
    # Check if PID file exists
    if not os.path.exists(BOT_PID_FILE):
        return False
    
    # Get PID from file
    try:
        with open(BOT_PID_FILE, "r") as f:
            pid = int(f.read().strip())
    except:
        return False
    
    # Check if process exists
    try:
        os.kill(pid, 0)  # Signal 0 doesn't kill the process, just checks if it exists
        return True
    except:
        return False

def stop_bot():
    """
    Stop the bot process
    
    Returns:
    - bool: Success status
    """
    if not os.path.exists(BOT_PID_FILE):
        logger.warning("No bot PID file found")
        return False
    
    try:
        # Get PID from file
        with open(BOT_PID_FILE, "r") as f:
            pid = int(f.read().strip())
        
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

def bot_monitor():
    """
    Monitor the bot process and restart if needed
    """
    while True:
        if not is_bot_running():
            logger.warning("Bot is not running, restarting...")
            start_bot()
        
        time.sleep(CHECK_INTERVAL)

def start_channel_sender():
    """
    Start the channel signal sender process
    
    Returns:
    - Process ID or None on failure
    """
    logger.info("Starting channel signal sender process...")
    
    try:
        # Create logs directory
        os.makedirs('logs', exist_ok=True)
        
        # Open log files
        out_log = open("channel_output.log", "a")
        err_log = open("channel_error.log", "a")
        
        # Start the process with the channel name
        process = subprocess.Popen(
            [sys.executable, CHANNEL_SCRIPT, "--channel", CHANNEL_NAME, "--interval", "30"],
            stdout=out_log,
            stderr=err_log
        )
        
        # Save the PID to a file
        with open(CHANNEL_PID_FILE, "w") as f:
            f.write(str(process.pid))
        
        logger.info(f"Channel sender process started with PID {process.pid}")
        return process.pid
    
    except Exception as e:
        logger.error(f"Failed to start channel sender: {e}")
        return None

def is_channel_sender_running():
    """
    Check if the channel sender is running
    
    Returns:
    - bool: Whether the channel sender is running
    """
    # Check if PID file exists
    if not os.path.exists(CHANNEL_PID_FILE):
        return False
    
    # Get PID from file
    try:
        with open(CHANNEL_PID_FILE, "r") as f:
            pid = int(f.read().strip())
    except:
        return False
    
    # Check if process exists
    try:
        os.kill(pid, 0)  # Signal 0 doesn't kill the process, just checks if it exists
        return True
    except:
        return False

def stop_channel_sender():
    """
    Stop the channel sender process
    
    Returns:
    - bool: Success status
    """
    if not os.path.exists(CHANNEL_PID_FILE):
        logger.warning("No channel sender PID file found")
        return False
    
    try:
        # Get PID from file
        with open(CHANNEL_PID_FILE, "r") as f:
            pid = int(f.read().strip())
        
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
                logger.warning(f"Forcefully killed channel sender process {pid}")
            except OSError:
                pass
        
        # Remove PID file
        os.remove(CHANNEL_PID_FILE)
        
        logger.info("Channel sender process stopped")
        return True
    
    except Exception as e:
        logger.error(f"Error stopping channel sender: {e}")
        return False

def channel_sender_monitor():
    """
    Monitor the channel sender process and restart if needed
    """
    while True:
        if not is_channel_sender_running():
            logger.warning("Channel sender is not running, restarting...")
            start_channel_sender()
        
        time.sleep(CHECK_INTERVAL)

def init_bot_monitoring():
    """
    Initialize bot monitoring
    
    This starts the bot process and sets up a monitoring thread.
    """
    # Start the bot initially
    if not is_bot_running():
        start_bot()
    
    # Start monitoring thread
    monitor_thread = threading.Thread(target=bot_monitor, daemon=True)
    monitor_thread.start()
    
    logger.info("Bot monitoring initialized")
    
    # Start the channel sender
    if not is_channel_sender_running():
        start_channel_sender()
    
    # Start channel sender monitoring thread
    channel_monitor_thread = threading.Thread(target=channel_sender_monitor, daemon=True)
    channel_monitor_thread.start()
    
    logger.info("Channel sender monitoring initialized")