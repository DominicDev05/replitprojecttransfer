#!/usr/bin/env python3
"""
Complete Pipeline Restart Script

This script fully restarts the pipeline to ensure all code changes are loaded.
It terminates any existing pipeline processes and starts a fresh instance.
"""

import os
import sys
import time
import signal
import subprocess
import logging
import traceback

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    filename="restart_fixed_pipeline.log"
)
logger = logging.getLogger("pipeline_restart")

# Add console handler for better visibility
console = logging.StreamHandler()
console.setLevel(logging.INFO)
formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
console.setFormatter(formatter)
logger.addHandler(console)

def kill_existing_processes():
    """Kill any existing pipeline processes"""
    logger.info("Stopping existing pipeline processes...")
    
    # List of process patterns to terminate
    patterns = [
        "perfect_pipeline",
        "event_driven_pipeline",
        "start_perfect_pipeline.py",
        "run_event_pipeline.py",
        "run_perfect_pipeline.py"
    ]
    
    for pattern in patterns:
        try:
            # Find processes matching the pattern
            cmd = f"pgrep -f {pattern}"
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            
            if result.stdout.strip():
                pids = result.stdout.strip().split('\n')
                logger.info(f"Found {len(pids)} processes matching {pattern}: {pids}")
                
                # Terminate each matching process
                for pid in pids:
                    if pid.strip():
                        pid = int(pid.strip())
                        try:
                            logger.info(f"Terminating process {pid}...")
                            os.kill(pid, signal.SIGTERM)
                        except ProcessLookupError:
                            logger.info(f"Process {pid} no longer exists")
                        except Exception as e:
                            logger.warning(f"Error terminating process {pid}: {e}")
            else:
                logger.info(f"No processes found matching pattern: {pattern}")
        except Exception as e:
            logger.warning(f"Error searching for processes with pattern {pattern}: {e}")
    
    # Wait for processes to terminate
    logger.info("Waiting for processes to terminate...")
    time.sleep(2)
    
    # Check if any processes are still running and kill forcefully
    for pattern in patterns:
        try:
            cmd = f"pgrep -f {pattern}"
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            
            if result.stdout.strip():
                pids = result.stdout.strip().split('\n')
                logger.warning(f"Processes still running after SIGTERM: {pids}")
                
                # Force kill each remaining process
                for pid in pids:
                    if pid.strip():
                        pid = int(pid.strip())
                        try:
                            logger.info(f"Force killing process {pid}...")
                            os.kill(pid, signal.SIGKILL)
                        except ProcessLookupError:
                            logger.info(f"Process {pid} no longer exists")
                        except Exception as e:
                            logger.warning(f"Error force killing process {pid}: {e}")
        except Exception as e:
            logger.warning(f"Error checking for remaining processes: {e}")
    
    # Wait for processes to terminate
    logger.info("Waiting for processes to terminate after SIGKILL...")
    time.sleep(2)
    
def clean_pid_files():
    """Remove any stale PID files"""
    logger.info("Cleaning up PID files...")
    
    pid_files = [
        "pipeline.pid",
        "event_pipeline.pid",
        "bot_process.pid",
        "bot_keeper.pid"
    ]
    
    for pid_file in pid_files:
        try:
            if os.path.exists(pid_file):
                logger.info(f"Removing PID file: {pid_file}")
                os.remove(pid_file)
        except Exception as e:
            logger.warning(f"Error removing PID file {pid_file}: {e}")

def verify_fixes():
    """Verify that our type conversion fixes are properly loaded"""
    logger.info("Verifying type conversion fixes...")
    
    try:
        # Test the utils.conversion module
        import utils.conversion
        test_values = ["123", None, "invalid"]
        results = []
        
        for value in test_values:
            result = utils.conversion.safe_int(value)
            results.append(f"{value} -> {result}")
        
        logger.info(f"Conversion tests: {', '.join(results)}")
        logger.info("Type conversion module verified successfully")
        return True
    except Exception as e:
        logger.error(f"Error verifying type conversion fixes: {e}")
        logger.error(traceback.format_exc())
        return False

def start_fixed_pipeline():
    """Start the pipeline with our fixed code"""
    logger.info("Starting pipeline with fixed code...")
    
    try:
        # Start the pipeline
        cmd = "python run_event_pipeline.py"
        logger.info(f"Executing command: {cmd}")
        
        # Start the process detached from this process
        process = subprocess.Popen(
            cmd, 
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True  # Detach from this process
        )
        
        # Wait a bit to check if the process started successfully
        time.sleep(2)
        
        if process.poll() is None:
            logger.info(f"Pipeline started successfully with PID {process.pid}")
            return True
        else:
            stdout, stderr = process.communicate()
            logger.error(f"Pipeline failed to start. Exit code: {process.returncode}")
            logger.error(f"STDOUT: {stdout}")
            logger.error(f"STDERR: {stderr}")
            return False
    except Exception as e:
        logger.error(f"Error starting pipeline: {e}")
        logger.error(traceback.format_exc())
        return False

def main():
    """Main function to restart the pipeline"""
    logger.info("===== STARTING PIPELINE RESTART PROCEDURE =====")
    
    # Kill existing processes
    kill_existing_processes()
    
    # Clean up PID files
    clean_pid_files()
    
    # Verify our fixes
    if not verify_fixes():
        logger.error("Failed to verify type conversion fixes. Aborting pipeline restart.")
        return 1
    
    # Start the fixed pipeline
    if not start_fixed_pipeline():
        logger.error("Failed to start fixed pipeline. Please check the logs for details.")
        return 1
    
    logger.info("===== PIPELINE RESTART COMPLETED SUCCESSFULLY =====")
    return 0

if __name__ == "__main__":
    sys.exit(main())