#!/usr/bin/env python3
"""
Run Optimized Pipeline

This module launches the optimized token discovery pipeline
with specific parameters and monitors its execution.
"""

import os
import sys
import time
import json
import logging
import asyncio
import argparse
import subprocess
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("run_pipeline.log")
    ]
)
logger = logging.getLogger(__name__)

# Import the optimized pipeline
try:
    from optimized_pipeline import OptimizedPipeline
except ImportError as e:
    logger.error(f"Failed to import OptimizedPipeline: {e}")
    logger.error("Make sure optimized_pipeline.py is available")
    sys.exit(1)

# Constants
PID_FILE = "pipeline.pid"
KEEP_ALIVE_INTERVAL = 120  # 2 minutes

def save_pid(pid):
    """
    Save process ID to file
    
    Args:
        pid: Process ID
    """
    try:
        with open(PID_FILE, 'w') as f:
            f.write(str(pid))
        logger.info(f"Saved PID {pid} to {PID_FILE}")
    except Exception as e:
        logger.error(f"Error saving PID: {e}")

def get_saved_pid():
    """
    Get saved process ID from file
    
    Returns:
        Saved process ID or None
    """
    if not os.path.exists(PID_FILE):
        return None
        
    try:
        with open(PID_FILE, 'r') as f:
            return int(f.read().strip())
    except Exception as e:
        logger.error(f"Error reading PID: {e}")
        return None

def is_process_running(pid):
    """
    Check if process is running
    
    Args:
        pid: Process ID
        
    Returns:
        True if process is running
    """
    try:
        # Send signal 0 to check if process exists
        os.kill(pid, 0)
        return True
    except OSError:
        return False
    except Exception:
        return False

def run_as_daemon():
    """Run pipeline as daemon process"""
    logger.info("Starting pipeline as daemon process")
    
    # Check if already running
    pid = get_saved_pid()
    if pid and is_process_running(pid):
        logger.info(f"Pipeline already running with PID {pid}")
        return
    
    # Start new process
    try:
        cmd = [sys.executable, __file__, "--run-direct"]
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True
        )
        
        logger.info(f"Started pipeline as daemon with PID {process.pid}")
        save_pid(process.pid)
        
    except Exception as e:
        logger.error(f"Error starting daemon: {e}")

async def run_direct():
    """Run pipeline directly"""
    logger.info("Starting pipeline directly")
    
    # Save PID
    save_pid(os.getpid())
    
    # Create pipeline
    pipeline = OptimizedPipeline()
    
    try:
        # Start pipeline
        await pipeline.start()
        
        start_time = time.time()
        last_health_check = start_time
        
        # Run until interrupted
        while True:
            await asyncio.sleep(10)
            
            # Perform periodic health check
            now = time.time()
            if now - last_health_check >= KEEP_ALIVE_INTERVAL:
                # Get pipeline stats
                stats = pipeline.get_stats()
                
                # Log status
                runtime = now - start_time
                hours, remainder = divmod(runtime, 3600)
                minutes, seconds = divmod(remainder, 60)
                
                logger.info(f"Pipeline running for {int(hours)}h {int(minutes)}m {int(seconds)}s")
                logger.info(f"Status: {stats['pipeline_status']}")
                logger.info(f"API Status: {json.dumps(stats['api_status'])}")
                logger.info(f"Discovered: {stats['discovered_tokens']}, Filtered: {stats['filtered_tokens']}, Verified: {stats['security_verified']}, Social Verified: {stats['social_verified']}")
                
                last_health_check = now
                
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as e:
        logger.error(f"Error in pipeline: {e}")
    finally:
        # Stop pipeline
        logger.info("Stopping pipeline...")
        await pipeline.stop()
        logger.info("Pipeline stopped")
        
        # Remove PID file
        if os.path.exists(PID_FILE):
            os.remove(PID_FILE)

def stop_daemon():
    """Stop daemon process"""
    logger.info("Stopping pipeline daemon")
    
    # Get PID
    pid = get_saved_pid()
    if not pid:
        logger.info("No running pipeline found")
        return
    
    # Check if running
    if not is_process_running(pid):
        logger.info(f"Pipeline with PID {pid} is not running")
        if os.path.exists(PID_FILE):
            os.remove(PID_FILE)
        return
    
    # Stop process
    try:
        logger.info(f"Stopping pipeline with PID {pid}")
        os.kill(pid, 15)  # SIGTERM
        
        # Wait for process to stop
        for _ in range(10):
            if not is_process_running(pid):
                logger.info(f"Pipeline with PID {pid} stopped")
                if os.path.exists(PID_FILE):
                    os.remove(PID_FILE)
                return
            time.sleep(1)
        
        # Force kill if still running
        logger.warning(f"Pipeline with PID {pid} not responding, force killing")
        os.kill(pid, 9)  # SIGKILL
        if os.path.exists(PID_FILE):
            os.remove(PID_FILE)
            
    except Exception as e:
        logger.error(f"Error stopping daemon: {e}")

def get_status():
    """Get pipeline status"""
    logger.info("Checking pipeline status")
    
    # Get PID
    pid = get_saved_pid()
    if not pid:
        logger.info("No running pipeline found")
        return
    
    # Check if running
    if not is_process_running(pid):
        logger.info(f"Pipeline with PID {pid} is not running")
        if os.path.exists(PID_FILE):
            os.remove(PID_FILE)
        return
    
    logger.info(f"Pipeline is running with PID {pid}")
    
    # Try to get status file
    stats_file = "data/pipeline_stats.json"
    if os.path.exists(stats_file):
        try:
            with open(stats_file, 'r') as f:
                stats = json.load(f)
            
            # Log stats
            logger.info(f"Last update: {stats.get('timestamp')}")
            logger.info(f"Discoveries: {stats.get('discoveries', {}).get('total', 0)}")
            logger.info(f"Filtered: {stats.get('filtered', {}).get('total_passed', 0)}")
            logger.info(f"Verified: {stats.get('verified', {}).get('total_passed', 0)}")
            logger.info(f"Social verified: {stats.get('social_verified', {}).get('total_passed', 0)}")
            
        except Exception as e:
            logger.error(f"Error reading stats: {e}")

def parse_args():
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(description="Run optimized token discovery pipeline")
    
    # Define commands
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--start", action="store_true", help="Start pipeline as daemon")
    group.add_argument("--stop", action="store_true", help="Stop pipeline daemon")
    group.add_argument("--status", action="store_true", help="Get pipeline status")
    group.add_argument("--run-direct", action="store_true", help="Run pipeline directly (for internal use)")
    
    return parser.parse_args()

def main():
    """Main function"""
    args = parse_args()
    
    if args.start:
        run_as_daemon()
    elif args.stop:
        stop_daemon()
    elif args.status:
        get_status()
    elif args.run_direct:
        asyncio.run(run_direct())

if __name__ == "__main__":
    main()