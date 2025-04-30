"""
Bot Supervisor

This script runs the Telegram bot and restarts it if it crashes.
Designed for continuous 24/7 operation with automated monitoring.
"""

import os
import sys
import time
import logging
import subprocess
import signal
import psutil
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("bot_supervisor.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("supervisor")

# Constants
BOT_SCRIPT = "bot_listener.py"
PID_FILE = "bot_process.pid"
MAX_RESTARTS = 10
RESTART_DELAY = 10  # seconds
MONITOR_INTERVAL = 30  # seconds
HEALTH_LOG_INTERVAL = 300  # seconds (5 minutes)

def start_bot():
    """
    Start the bot process and return its PID
    
    Returns:
    - int: Process ID or None on failure
    """
    logger.info("Starting bot process...")
    
    try:
        # Open log files
        out_log = open("bot_output.log", "a")
        err_log = open("bot_error.log", "a")
        
        # Add timestamp to logs
        out_log.write(f"\n\n--- Bot started at {datetime.now()} ---\n\n")
        err_log.write(f"\n\n--- Bot started at {datetime.now()} ---\n\n")
        
        # Start the process
        process = subprocess.Popen(
            [sys.executable, BOT_SCRIPT],
            stdout=out_log,
            stderr=err_log
        )
        
        # Save the process ID
        with open(PID_FILE, "w") as pid_file:
            pid_file.write(str(process.pid))
        
        logger.info(f"Bot process started with PID {process.pid}")
        return process.pid
    
    except Exception as e:
        logger.error(f"Failed to start bot: {e}")
        return None

def is_running(pid):
    """
    Check if process with given PID is still running
    
    Parameters:
    - pid: Process ID to check
    
    Returns:
    - bool: True if running, False otherwise
    """
    try:
        process = psutil.Process(pid)
        return process.is_running() and process.status() != psutil.STATUS_ZOMBIE
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return False

def stop_bot(pid):
    """
    Stop the bot process
    
    Parameters:
    - pid: Process ID to stop
    
    Returns:
    - bool: Success status
    """
    if pid is None:
        return False
    
    logger.info(f"Stopping bot process (PID: {pid})...")
    
    try:
        process = psutil.Process(pid)
        
        # Terminate process and wait for it to exit
        process.terminate()
        gone, still_alive = psutil.wait_procs([process], timeout=3)
        
        # Force kill if still alive
        for p in still_alive:
            p.kill()
        
        logger.info(f"Bot process stopped")
        return True
    
    except Exception as e:
        logger.error(f"Error stopping bot process: {e}")
        return False

def cleanup():
    """Clean up resources when supervisor exits"""
    logger.info("Cleaning up resources...")
    
    # Read PID from file if it exists
    if os.path.exists(PID_FILE):
        try:
            with open(PID_FILE, "r") as pid_file:
                pid = int(pid_file.read().strip())
                stop_bot(pid)
        except:
            pass
        
        # Remove PID file
        try:
            os.remove(PID_FILE)
        except:
            pass
    
    logger.info("Cleanup completed")

def monitor_loop():
    """Main monitoring loop"""
    logger.info("Starting bot supervisor...")
    
    # Register signal handlers for clean shutdown
    def signal_handler(sig, frame):
        logger.info(f"Received signal {sig}, shutting down...")
        cleanup()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    restart_count = 0
    last_health_log = time.time()
    
    # Start the bot initially
    pid = start_bot()
    
    try:
        while True:
            current_time = time.time()
            
            # Check if process is running
            if pid is None or not is_running(pid):
                logger.warning(f"Bot process is not running (last PID: {pid})")
                
                # Restart if not exceeded max restarts
                if restart_count < MAX_RESTARTS:
                    restart_count += 1
                    logger.info(f"Restarting bot (attempt {restart_count}/{MAX_RESTARTS})...")
                    time.sleep(RESTART_DELAY)
                    pid = start_bot()
                else:
                    logger.error(f"Maximum restart attempts ({MAX_RESTARTS}) reached. Exiting supervisor.")
                    break
            else:
                # Reset restart count if bot has been running for a while
                if restart_count > 0 and current_time - last_health_log > 3600:  # 1 hour
                    restart_count = max(0, restart_count - 1)  # Gradually reduce restart count
                
                # Log health status periodically
                if current_time - last_health_log > HEALTH_LOG_INTERVAL:
                    try:
                        process = psutil.Process(pid)
                        mem_info = process.memory_info()
                        cpu_percent = process.cpu_percent(interval=1)
                        runtime = time.time() - process.create_time()
                        
                        logger.info(f"Bot health check: PID={pid}, "
                                    f"CPU={cpu_percent:.1f}%, "
                                    f"Memory={mem_info.rss / (1024*1024):.1f}MB, "
                                    f"Runtime={runtime/3600:.1f}h, "
                                    f"Restarts={restart_count}")
                        
                        last_health_log = current_time
                    except Exception as e:
                        logger.warning(f"Failed to collect health metrics: {e}")
            
            # Wait before next check
            time.sleep(MONITOR_INTERVAL)
    
    except Exception as e:
        logger.error(f"Supervisor error: {e}")
    
    finally:
        cleanup()

if __name__ == "__main__":
    monitor_loop()