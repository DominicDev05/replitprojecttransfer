#!/usr/bin/env python3
"""
Automatic Restart Handler for Pipeline and Watchdog

This script monitors the 'need_restart.flag' file and automatically
restarts the application when needed. This provides a secondary
recovery mechanism in addition to the built-in monitoring.

IMPORTANT STABILITY IMPROVEMENTS (May 11, 2025):
1. Added cooldown mechanisms to prevent rapid restarts (60 second minimum between restarts)
2. Increased the inactivity detection threshold from 30 minutes to 4 hours
3. Added a 2-hour cooldown between inactivity-triggered restarts
4. Extended maximum application uptime from 12 to 24 hours
5. Added additional checks to prevent restarts for fresh application instances

All these improvements are designed to make the application more stable
and avoid unnecessary restarts that can interrupt the token discovery pipeline.
"""

import os
import sys
import time
import subprocess
import logging
import signal
import json
import psutil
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
MAX_APP_AGE = 24 * 3600  # max application uptime before restart (24 hours) - extended for stability
RESTART_FLAG_FILE = "need_restart.flag"
APP_START_TIME_FILE = "app_start_time.txt"
# Use a list of possible process names to be more robust
PIPELINE_PROCESS_NAMES = ["start_ultimate_pipeline.py", "start_perfect_pipeline.py", "improved_token_pipeline.py", "continuous_pipeline.py", "run_discovery_pipeline.py", "token_pipeline.py"]
API_WATCHDOG_PROCESS_NAME = "api_watchdog.py"
BOT_PROCESS_NAME = "bot_listener.py"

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
    """Get the PID of the pipeline process using multiple methods"""
    # First try to use the PID file
    if os.path.exists("pipeline.pid"):
        try:
            with open("pipeline.pid", "r") as f:
                pid = int(f.read().strip())
                # Verify the process is running
                try:
                    os.kill(pid, 0)  # Send signal 0 to check if process exists
                    logger.info(f"Found pipeline process from PID file: {pid}")
                    return pid
                except ProcessLookupError:
                    logger.warning(f"Process with PID {pid} from pipeline.pid file not found")
                    # Remove the stale PID file
                    os.remove("pipeline.pid")
        except Exception as e:
            logger.error(f"Error reading pipeline.pid file: {e}")
    
    # If PID file method fails, try looking for the process directly
    for process_name in PIPELINE_PROCESS_NAMES:
        try:
            output = subprocess.check_output(["pgrep", "-f", process_name], stderr=subprocess.DEVNULL).decode().strip()
            if output:
                pid = int(output.split("\n")[0])
                logger.info(f"Found pipeline process: {process_name} with PID {pid}")
                return pid
        except subprocess.CalledProcessError:
            continue
    
    # If we get here, no pipeline process was found by any method
    logger.warning("No pipeline process found by any detection method")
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
    
    # Add a cooldown period to prevent rapid restart loops
    # Use a persistent file instead of function attributes to avoid LSP warnings
    RESTART_COOLDOWN_FILE = "restart_cooldown.txt"
    current_time = time.time()
    
    # Get the last restart time from the cooldown file
    last_restart_time = 0
    if os.path.exists(RESTART_COOLDOWN_FILE):
        try:
            with open(RESTART_COOLDOWN_FILE, "r") as f:
                last_restart_time = float(f.read().strip())
        except:
            last_restart_time = 0
    
    # Don't restart if less than 60 seconds have passed since the last restart
    if current_time - last_restart_time < 60:
        logger.warning(f"Skipping restart - too soon after previous restart ({int(current_time - last_restart_time)} seconds)")
        time.sleep(10)  # Sleep to prevent CPU spinning
        return False
    
    # Update last restart time
    with open(RESTART_COOLDOWN_FILE, "w") as f:
        f.write(str(current_time))
    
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
        # Kill all possible pipeline processes
        for process_name in PIPELINE_PROCESS_NAMES:
            subprocess.run(["pkill", "-f", process_name], stderr=subprocess.DEVNULL)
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
        logger.error("Pipeline is not running - will attempt to restart it")
        # Try to restart the pipeline immediately
        try:
            logger.info("Starting pipeline process with improved process management...")
            # First try start_ultimate_pipeline.py (our current pipeline)
            if os.path.exists("start_ultimate_pipeline.py"):
                # Remove stale PID file if it exists
                if os.path.exists("pipeline.pid"):
                    try:
                        os.remove("pipeline.pid")
                        logger.info("Removed stale pipeline.pid file before starting new process")
                    except Exception as e:
                        logger.error(f"Error removing stale PID file: {e}")
                
                # Use nohup to ensure the process persists
                try:
                    # Use shell=True to properly handle redirection
                    subprocess.run(
                        "nohup python start_ultimate_pipeline.py > pipeline_output.log 2>&1 &", 
                        shell=True
                    )
                    logger.info("Pipeline restarted with nohup (start_ultimate_pipeline.py)")
                    
                    # Give it a moment to create the PID file
                    time.sleep(3)
                    
                    # Verify the process is running
                    if os.path.exists("pipeline.pid"):
                        with open("pipeline.pid", "r") as f:
                            new_pid = int(f.read().strip())
                        try:
                            # Check if process exists
                            os.kill(new_pid, 0)
                            logger.info(f"Pipeline successfully started with PID {new_pid}")
                        except ProcessLookupError:
                            logger.error(f"Pipeline created PID file but process {new_pid} is not running")
                    else:
                        logger.warning("Pipeline started but no PID file was created")
                except Exception as e:
                    logger.error(f"Failed to start pipeline with nohup: {e}")
            
            # Then try improved_token_pipeline.py
            elif os.path.exists("improved_token_pipeline.py"):
                # Use nohup to ensure the process persists
                subprocess.run(
                    "nohup python improved_token_pipeline.py > pipeline_output.log 2>&1 &", 
                    shell=True
                )
                logger.info("Pipeline restarted with nohup (improved_token_pipeline.py)")
            
            # Fall back to continuous_pipeline.py if the other options don't exist
            elif os.path.exists("continuous_pipeline.py"):
                # Use nohup to ensure the process persists
                subprocess.run(
                    "nohup python continuous_pipeline.py > continuous_pipeline.log 2>&1 &", 
                    shell=True
                )
                logger.info("Pipeline restarted with nohup (continuous_pipeline.py)")
            else:
                logger.error("Could not find a suitable pipeline script to restart")
        except Exception as e:
            logger.error(f"Failed to restart pipeline: {e}")
    
    # Check if bot is running
    bot_pid = get_bot_pid()
    if not bot_pid:
        logger.error("Bot is not running - will attempt to restart it")
        # Try to restart the bot
        try:
            logger.info("Starting bot process...")
            if os.path.exists("bot_listener.py"):
                subprocess.Popen(
                    ["python", "bot_listener.py"],
                    stdout=open("bot_output.log", "a"),
                    stderr=open("bot_error.log", "a")
                )
                logger.info("Bot restarted")
            else:
                logger.error("Could not find bot_listener.py to restart")
        except Exception as e:
            logger.error(f"Failed to restart bot: {e}")
    
    # Check API health if available
    try:
        if os.path.exists("api_health.json"):
            with open("api_health.json", "r") as f:
                health_data = json.load(f)
                if health_data.get("overall_status") == "critical":
                    logger.warning("API health is critical - might need restart")
                    # Continue running but log the issue
    except Exception as e:
        logger.error(f"Error checking API health: {e}")
    
    # Check how long since the last discovery
    try:
        # Look for recently modified token files
        data_files = [
            "data/discovered_tokens.json", 
            "data/filtered_tokens.json",
            "data/verified_tokens.json"
        ]
        
        most_recent = 0
        for file_path in data_files:
            if os.path.exists(file_path):
                last_modified = os.path.getmtime(file_path)
                most_recent = max(most_recent, last_modified)
        
        # If it's been more than 4 hours since the last discovery (increased from 30 minutes)
        # This gives the pipeline much more time to process
        current_time = time.time()
        if most_recent > 0 and (current_time - most_recent) > 14400:  # 4 hours in seconds
            logger.warning(f"No recent token discovery activity (last: {time.ctime(most_recent)})")
            
            # Add a cooldown check - don't create restart flags too frequently
            # Use a persistent file instead of function attributes to avoid LSP warnings
            INACTIVITY_COOLDOWN_FILE = "inactivity_cooldown.txt"
            last_inactivity_check = 0
            
            if os.path.exists(INACTIVITY_COOLDOWN_FILE):
                try:
                    with open(INACTIVITY_COOLDOWN_FILE, "r") as f:
                        last_inactivity_check = float(f.read().strip())
                except:
                    last_inactivity_check = 0
                    
            if (current_time - last_inactivity_check) < 7200:  # 2 hour cooldown
                logger.info(f"Skipping restart flag creation - too soon after last check ({int((current_time - last_inactivity_check) / 60)} minutes)")
                return True
                
            # Only create restart flag if the app has been running for at least 2 hours
            # This prevents restarts on fresh app starts
            if os.path.exists(APP_START_TIME_FILE):
                try:
                    with open(APP_START_TIME_FILE, "r") as f:
                        start_time = int(f.read().strip())
                        if (current_time - start_time) < 7200:  # 2 hours in seconds
                            logger.info("App too fresh to restart due to inactivity - skipping")
                            return True
                except:
                    pass
            
            # This might indicate the pipeline is stuck
            logger.info("Creating restart flag due to pipeline inactivity")
            with open(RESTART_FLAG_FILE, "w") as f:
                f.write(str(int(current_time)))
                
            # Update the last check time in the cooldown file
            with open(INACTIVITY_COOLDOWN_FILE, "w") as f:
                f.write(str(current_time))
            return False
        
    except Exception as e:
        logger.error(f"Error checking token discovery activity: {e}")
    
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
                # Remove the flag file first to prevent restart loops
                try:
                    os.remove(RESTART_FLAG_FILE)
                    logger.info("Restart flag file removed")
                except Exception as e:
                    logger.error(f"Failed to remove restart flag file: {e}")
                
                # Now restart the application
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