"""
Pipeline Supervisor

This script runs the Solana token discovery pipeline and restarts it if it crashes.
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
        logging.FileHandler("pipeline_supervisor.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("pipeline_supervisor")

# Constants
PIPELINE_SCRIPT = "start_ultimate_pipeline.py"
PID_FILE = "pipeline_process.pid"
MAX_RESTARTS = 20  # More restarts allowed for the pipeline
RESTART_DELAY = 5  # seconds
MONITOR_INTERVAL = 15  # seconds
HEALTH_LOG_INTERVAL = 300  # seconds (5 minutes)
MEMORY_LIMIT_MB = 1000  # Restart if memory usage exceeds this value (in MB)
CPU_LIMIT = 90  # Restart if CPU usage exceeds this percentage for extended period

def start_pipeline():
    """
    Start the pipeline process and return its PID
    
    Returns:
    - int: Process ID or None on failure
    """
    logger.info("Starting pipeline process...")
    
    try:
        # Open log files
        out_log = open("pipeline_output.log", "a")
        err_log = open("pipeline_error.log", "a")
        
        # Add timestamp to logs
        out_log.write(f"\n\n--- Pipeline started at {datetime.now()} ---\n\n")
        err_log.write(f"\n\n--- Pipeline started at {datetime.now()} ---\n\n")
        
        # Start the process
        process = subprocess.Popen(
            [sys.executable, PIPELINE_SCRIPT],
            stdout=out_log,
            stderr=err_log
        )
        
        # Save the process ID
        with open(PID_FILE, "w") as pid_file:
            pid_file.write(str(process.pid))
        
        logger.info(f"Pipeline process started with PID {process.pid}")
        return process.pid
    
    except Exception as e:
        logger.error(f"Failed to start pipeline: {e}")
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

def stop_pipeline(pid):
    """
    Stop the pipeline process
    
    Parameters:
    - pid: Process ID to stop
    
    Returns:
    - bool: Success status
    """
    if pid is None:
        return False
    
    logger.info(f"Stopping pipeline process (PID: {pid})...")
    
    try:
        process = psutil.Process(pid)
        
        # Try to terminate gracefully first
        process.terminate()
        gone, still_alive = psutil.wait_procs([process], timeout=5)
        
        # Force kill if still alive
        for p in still_alive:
            p.kill()
        
        logger.info(f"Pipeline process stopped")
        return True
    
    except Exception as e:
        logger.error(f"Error stopping pipeline process: {e}")
        return False

def cleanup():
    """Clean up resources when supervisor exits"""
    logger.info("Cleaning up resources...")
    
    # Read PID from file if it exists
    if os.path.exists(PID_FILE):
        try:
            with open(PID_FILE, "r") as pid_file:
                pid = int(pid_file.read().strip())
                stop_pipeline(pid)
        except:
            pass
        
        # Remove PID file
        try:
            os.remove(PID_FILE)
        except:
            pass
    
    logger.info("Cleanup completed")

def check_process_health(pid):
    """
    Check if the process is healthy based on resource usage
    
    Parameters:
    - pid: Process ID to check
    
    Returns:
    - tuple: (healthy, reason) where healthy is a boolean and reason is a string or None
    """
    try:
        process = psutil.Process(pid)
        
        # Check memory usage
        mem_info = process.memory_info()
        memory_mb = mem_info.rss / (1024 * 1024)
        if memory_mb > MEMORY_LIMIT_MB:
            return False, f"Memory usage too high: {memory_mb:.1f}MB > {MEMORY_LIMIT_MB}MB"
        
        # Check CPU usage
        cpu_percent = process.cpu_percent(interval=0.5)
        if cpu_percent > CPU_LIMIT:
            return False, f"CPU usage too high: {cpu_percent:.1f}% > {CPU_LIMIT}%"
        
        return True, None
    
    except Exception as e:
        logger.warning(f"Failed to check process health: {e}")
        return True, None  # Assume healthy if we can't check

def monitor_loop():
    """Main monitoring loop"""
    logger.info("Starting pipeline supervisor...")
    
    # Register signal handlers for clean shutdown
    def signal_handler(sig, frame):
        logger.info(f"Received signal {sig}, shutting down...")
        cleanup()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    restart_count = 0
    last_health_log = time.time()
    high_resource_usage_start = None
    
    # Start the pipeline initially
    pid = start_pipeline()
    
    try:
        while True:
            current_time = time.time()
            
            # Check if process is running
            if pid is None or not is_running(pid):
                logger.warning(f"Pipeline process is not running (last PID: {pid})")
                
                # Restart if not exceeded max restarts
                if restart_count < MAX_RESTARTS:
                    restart_count += 1
                    logger.info(f"Restarting pipeline (attempt {restart_count}/{MAX_RESTARTS})...")
                    time.sleep(RESTART_DELAY)
                    pid = start_pipeline()
                else:
                    logger.error(f"Maximum restart attempts ({MAX_RESTARTS}) reached. Exiting supervisor.")
                    break
            else:
                # Check health of running process
                healthy, reason = check_process_health(pid)
                
                if not healthy:
                    if high_resource_usage_start is None:
                        # Start tracking high resource usage
                        high_resource_usage_start = current_time
                        logger.warning(f"Pipeline process health issue detected: {reason}")
                    elif current_time - high_resource_usage_start > 60:  # Allow 60 seconds of high usage
                        # Restart process if high resource usage persists
                        logger.warning(f"Pipeline resource usage issue persisted for >60s: {reason}. Restarting...")
                        stop_pipeline(pid)
                        time.sleep(RESTART_DELAY)
                        pid = start_pipeline()
                        high_resource_usage_start = None
                else:
                    # Reset high resource tracking if usage returns to normal
                    high_resource_usage_start = None
                
                # Reset restart count gradually if pipeline has been running for a while
                if restart_count > 0 and current_time - last_health_log > 3600:  # 1 hour
                    restart_count = max(0, restart_count - 1)  # Gradually reduce restart count
                
                # Log health status periodically
                if current_time - last_health_log > HEALTH_LOG_INTERVAL:
                    try:
                        process = psutil.Process(pid)
                        mem_info = process.memory_info()
                        cpu_percent = process.cpu_percent(interval=1)
                        runtime = time.time() - process.create_time()
                        
                        # Check log file for token discovery stats
                        discovery_stats = "No stats available"
                        try:
                            with open("pipeline_output.log", "r") as log_file:
                                last_lines = log_file.readlines()[-100:]  # Get last 100 lines
                                for line in reversed(last_lines):
                                    if "Found" in line and "tokens" in line:
                                        discovery_stats = line.strip()
                                        break
                        except:
                            pass
                        
                        logger.info(f"Pipeline health check: PID={pid}, "
                                   f"CPU={cpu_percent:.1f}%, "
                                   f"Memory={mem_info.rss / (1024*1024):.1f}MB, "
                                   f"Runtime={runtime/3600:.1f}h, "
                                   f"Restarts={restart_count}, "
                                   f"Discovery: {discovery_stats}")
                        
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