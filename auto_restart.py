#!/usr/bin/env python3
"""
Automatic Restart Handler for Pipeline and Watchdog

This script monitors the 'need_restart.flag' file and automatically
restarts the application when needed. This provides a secondary
recovery mechanism in addition to the built-in monitoring.
"""

import os
import sys
import time
import subprocess
import logging
import signal
import json
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("auto_restart.log")
    ]
)
logger = logging.getLogger("auto_restart")

# Constants
CHECK_INTERVAL = 60  # seconds between checks
MAX_APP_AGE = 12 * 3600  # max application uptime before restart (12 hours)
RESTART_FLAG_FILE = "need_restart.flag"
APP_START_TIME_FILE = "app_start_time.txt"
PIPELINE_PROCESS_NAME = "improved_token_pipeline.py"
API_WATCHDOG_PROCESS_NAME = "api_watchdog.py"
BOT_PROCESS_NAME = "telegram_bot.py"

def get_app_pid():
    """Get the PID of the main app process"""
    try:
        output = subprocess.check_output(["pgrep", "-f", "gunicorn"], stderr=subprocess.DEVNULL).decode().strip()
        if output:
            return int(output.split("\n")[0])
        return None
    except subprocess.CalledProcessError:
        return None

def get_pipeline_pid():
    """Get the PID of the pipeline process"""
    try:
        output = subprocess.check_output(["pgrep", "-f", PIPELINE_PROCESS_NAME], stderr=subprocess.DEVNULL).decode().strip()
        if output:
            return int(output.split("\n")[0])
        return None
    except subprocess.CalledProcessError:
        return None

def get_watchdog_pid():
    """Get the PID of the API watchdog process"""
    try:
        output = subprocess.check_output(["pgrep", "-f", API_WATCHDOG_PROCESS_NAME], stderr=subprocess.DEVNULL).decode().strip()
        if output:
            return int(output.split("\n")[0])
        return None
    except subprocess.CalledProcessError:
        return None

def get_bot_pid():
    """Get the PID of the Telegram bot process"""
    try:
        output = subprocess.check_output(["pgrep", "-f", BOT_PROCESS_NAME], stderr=subprocess.DEVNULL).decode().strip()
        if output:
            return int(output.split("\n")[0])
        return None
    except subprocess.CalledProcessError:
        return None

def restart_app():
    """Restart the entire application"""
    logger.info("Restarting application...")
    
    # First, try to stop all related processes gracefully
    try:
        # Clean up any running processes
        app_pid = get_app_pid()
        pipeline_pid = get_pipeline_pid()
        watchdog_pid = get_watchdog_pid()
        bot_pid = get_bot_pid()
        
        if app_pid:
            logger.info(f"Sending SIGTERM to app process {app_pid}")
            try:
                os.kill(app_pid, signal.SIGTERM)
                # Give it a moment to shut down gracefully
                time.sleep(2)
            except Exception as e:
                logger.error(f"Error stopping app process: {e}")
        
        if pipeline_pid:
            logger.info(f"Sending SIGTERM to pipeline process {pipeline_pid}")
            try:
                os.kill(pipeline_pid, signal.SIGTERM)
                time.sleep(1)
            except Exception as e:
                logger.error(f"Error stopping pipeline process: {e}")
        
        if watchdog_pid:
            logger.info(f"Sending SIGTERM to watchdog process {watchdog_pid}")
            try:
                os.kill(watchdog_pid, signal.SIGTERM)
                time.sleep(1)
            except Exception as e:
                logger.error(f"Error stopping watchdog process: {e}")
        
        if bot_pid:
            logger.info(f"Sending SIGTERM to bot process {bot_pid}")
            try:
                os.kill(bot_pid, signal.SIGTERM)
                time.sleep(1)
            except Exception as e:
                logger.error(f"Error stopping bot process: {e}")
        
        # Final cleanup for any orphaned processes
        subprocess.run(["pkill", "-f", "gunicorn"], stderr=subprocess.DEVNULL)
        subprocess.run(["pkill", "-f", PIPELINE_PROCESS_NAME], stderr=subprocess.DEVNULL)
        subprocess.run(["pkill", "-f", API_WATCHDOG_PROCESS_NAME], stderr=subprocess.DEVNULL)
        subprocess.run(["pkill", "-f", BOT_PROCESS_NAME], stderr=subprocess.DEVNULL)
        
        # Give processes time to fully terminate
        time.sleep(3)
        
        # Clear the restart flag
        if os.path.exists(RESTART_FLAG_FILE):
            os.remove(RESTART_FLAG_FILE)
            logger.info("Cleared restart flag")
        
        # Start the application
        logger.info("Starting application...")
        subprocess.Popen(["gunicorn", "--bind", "0.0.0.0:5000", "--reuse-port", "--reload", "main:app"])
        
        # Record the start time
        with open(APP_START_TIME_FILE, "w") as f:
            f.write(str(int(time.time())))
        
        # Start the API watchdog separately after a short delay
        logger.info("Starting API watchdog...")
        time.sleep(5)  # Give the main app time to initialize
        subprocess.Popen(
            ["python", "api_watchdog.py"],
            stdout=open("api_watchdog.log", "a"),
            stderr=subprocess.STDOUT
        )
        
        logger.info("Application restart completed")
        return True
    except Exception as e:
        logger.error(f"Failed to restart application: {e}")
        return False

def check_app_health():
    """Check if the application and related processes are healthy"""
    # Check if main app is running
    app_pid = get_app_pid()
    if not app_pid:
        logger.error("Main application is not running")
        return False
    
    # Check if pipeline is running
    pipeline_pid = get_pipeline_pid()
    if not pipeline_pid:
        logger.warning("Pipeline is not running")
        # The app's built-in monitoring should handle this, but we'll note it
    
    # Check API health if available
    try:
        if os.path.exists("api_health.json"):
            with open("api_health.json", "r") as f:
                health_data = json.load(f)
                if health_data.get("overall_status") == "critical":
                    logger.warning("API health is critical - might need restart")
    except Exception as e:
        logger.error(f"Error checking API health: {e}")
    
    return True

def handle_scheduled_restart():
    """Check if app has been running too long and needs a scheduled restart"""
    try:
        if os.path.exists(APP_START_TIME_FILE):
            with open(APP_START_TIME_FILE, "r") as f:
                start_time = int(f.read().strip())
                current_time = int(time.time())
                uptime = current_time - start_time
                
                if uptime > MAX_APP_AGE:
                    logger.info(f"Application has been running for {uptime/3600:.1f} hours, scheduling restart")
                    # Create restart flag
                    with open(RESTART_FLAG_FILE, "w") as f:
                        f.write(str(current_time))
                    return True
    except Exception as e:
        logger.error(f"Error checking for scheduled restart: {e}")
    
    return False

def main():
    """Main function that runs the restart monitor"""
    logger.info("Starting auto-restart monitor")
    
    # Initialize app start time if not already set
    if not os.path.exists(APP_START_TIME_FILE):
        with open(APP_START_TIME_FILE, "w") as f:
            f.write(str(int(time.time())))
    
    # Main monitoring loop
    while True:
        try:
            # Check if restart flag exists
            if os.path.exists(RESTART_FLAG_FILE):
                logger.info("Restart flag detected")
                restart_app()
            
            # Check app health
            if not check_app_health():
                logger.warning("Application health check failed")
                # Wait a bit before attempting to restart to avoid rapid restart loops
                time.sleep(5)
                restart_app()
            
            # Handle scheduled restarts
            handle_scheduled_restart()
            
        except Exception as e:
            logger.error(f"Error in auto-restart monitor: {e}")
        
        # Wait before next check
        time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    main()