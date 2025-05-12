#!/usr/bin/env python3
"""
Start Resilient System

This script starts the entire resilient token discovery system,
including the pipeline, bot, and API monitoring components.
"""

import os
import sys
import time
import logging
import asyncio
import subprocess
import threading
from typing import List, Dict, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/resilient_system.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

def start_process(script_path: str, process_name: str) -> Optional[subprocess.Popen]:
    """
    Start a Python process
    
    Args:
        script_path: Path to the Python script to run
        process_name: Name of the process for logging
        
    Returns:
        Process object or None if failed
    """
    try:
        # Check if script exists
        if not os.path.exists(script_path):
            logger.error(f"{process_name} script {script_path} not found")
            return None
        
        # Start the process
        logger.info(f"Starting {process_name} process")
        process = subprocess.Popen(
            [sys.executable, script_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        
        # Check if process started successfully
        if process.poll() is None:
            logger.info(f"{process_name} process started with PID {process.pid}")
            
            # Save PID to file
            with open(f"{process_name}_process.pid", "w") as f:
                f.write(str(process.pid))
            
            return process
        else:
            stdout, stderr = process.communicate()
            logger.error(f"{process_name} process failed to start: {stderr.decode('utf-8')}")
            return None
    except Exception as e:
        logger.error(f"Error starting {process_name} process: {str(e)}")
        return None

def monitor_process(process: subprocess.Popen, process_name: str, restart_func):
    """
    Monitor a process and restart it if it crashes
    
    Args:
        process: Process to monitor
        process_name: Name of the process for logging
        restart_func: Function to call to restart the process
    """
    logger.info(f"Starting {process_name} monitor")
    
    while True:
        # Check if process is still running
        if process.poll() is not None:
            # Process has exited
            returncode = process.poll()
            logger.warning(f"{process_name} process exited with code {returncode}")
            
            # Get output if available
            try:
                stdout, stderr = process.communicate(timeout=1)
                if stderr:
                    logger.error(f"{process_name} stderr: {stderr.decode('utf-8')}")
            except Exception:
                pass
            
            # Restart the process
            logger.info(f"Restarting {process_name} process")
            new_process = restart_func()
            
            if new_process:
                # Update the process to monitor
                process = new_process
            else:
                # Failed to restart, sleep before trying again
                logger.error(f"Failed to restart {process_name} process, will retry in 10 seconds")
                time.sleep(10)
        
        # Sleep before checking again
        time.sleep(5)

def start_pipeline():
    """
    Start the resilient pipeline
    
    Returns:
        Process object or None if failed
    """
    return start_process("run_resilient_pipeline.py", "pipeline")

def start_bot():
    """
    Start the resilient Telegram bot
    
    Returns:
        Process object or None if failed
    """
    return start_process("telegram_bot_resilient.py", "bot")

def start_api_monitor():
    """
    Start the API health monitor
    
    Returns:
        Process object or None if failed
    """
    return start_process("api_health_monitor.py", "api_monitor")

def start_all_components():
    """
    Start all system components
    
    Returns:
        Dictionary of component processes
    """
    processes = {}
    
    # Start API monitor first
    api_monitor_process = start_api_monitor()
    if api_monitor_process:
        processes["api_monitor"] = api_monitor_process
    
    # Give the API monitor time to initialize
    time.sleep(2)
    
    # Start the pipeline
    pipeline_process = start_pipeline()
    if pipeline_process:
        processes["pipeline"] = pipeline_process
    
    # Give the pipeline time to initialize
    time.sleep(2)
    
    # Start the bot
    bot_process = start_bot()
    if bot_process:
        processes["bot"] = bot_process
    
    return processes

def create_monitor_threads(processes: Dict[str, subprocess.Popen]) -> List[threading.Thread]:
    """
    Create monitor threads for each process
    
    Args:
        processes: Dictionary of processes to monitor
        
    Returns:
        List of monitor threads
    """
    monitor_threads = []
    
    # Create monitor thread for pipeline
    if "pipeline" in processes:
        pipeline_thread = threading.Thread(
            target=monitor_process,
            args=(processes["pipeline"], "pipeline", start_pipeline),
            daemon=True
        )
        monitor_threads.append(pipeline_thread)
    
    # Create monitor thread for bot
    if "bot" in processes:
        bot_thread = threading.Thread(
            target=monitor_process,
            args=(processes["bot"], "bot", start_bot),
            daemon=True
        )
        monitor_threads.append(bot_thread)
    
    # Create monitor thread for API monitor
    if "api_monitor" in processes:
        api_monitor_thread = threading.Thread(
            target=monitor_process,
            args=(processes["api_monitor"], "api_monitor", start_api_monitor),
            daemon=True
        )
        monitor_threads.append(api_monitor_thread)
    
    return monitor_threads

def stop_all_processes(processes: Dict[str, subprocess.Popen]):
    """
    Stop all processes
    
    Args:
        processes: Dictionary of processes to stop
    """
    logger.info("Stopping all processes")
    
    for name, process in processes.items():
        try:
            logger.info(f"Stopping {name} process (PID: {process.pid})")
            process.terminate()
            
            # Wait for process to terminate
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                # Force kill if it doesn't terminate
                logger.warning(f"{name} process did not terminate, force killing")
                process.kill()
        except Exception as e:
            logger.error(f"Error stopping {name} process: {str(e)}")

def main():
    """Main function"""
    logger.info("Starting resilient token discovery system")
    
    # Start all components
    processes = start_all_components()
    
    if not processes:
        logger.error("Failed to start any system components")
        return
    
    # Create monitor threads
    monitor_threads = create_monitor_threads(processes)
    
    # Start monitor threads
    for thread in monitor_threads:
        thread.start()
    
    try:
        # Keep the main thread running
        while True:
            # Print status
            logger.info("System status:")
            for name, process in processes.items():
                status = "Running" if process.poll() is None else f"Exited ({process.poll()})"
                logger.info(f"  {name}: {status} (PID: {process.pid})")
            
            # Sleep before checking again
            time.sleep(30)
    except KeyboardInterrupt:
        # Handle Ctrl+C
        logger.info("Keyboard interrupt received, stopping system...")
        stop_all_processes(processes)
        logger.info("System stopped")

if __name__ == "__main__":
    main()