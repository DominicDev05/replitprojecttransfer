#!/usr/bin/env python3
"""
Pipeline Launcher

This script starts both the discovery system and
the complete pipeline connector to ensure tokens flow
through all stages from discovery to signal generation.
"""

import os
import sys
import time
import asyncio
import subprocess
import logging

# Configure logging
os.makedirs('logs', exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename='logs/pipeline_launcher.log'
)
logger = logging.getLogger("pipeline_launcher")

def start_process(script_name, log_file):
    """
    Start a Python script as a background process.
    
    Args:
        script_name: Name of the script to run
        log_file: Log file for the process
        
    Returns:
        Process object
    """
    logger.info(f"Starting {script_name}")
    
    with open(log_file, 'w') as f:
        process = subprocess.Popen(
            [sys.executable, script_name],
            stdout=f,
            stderr=subprocess.STDOUT,
            text=True
        )
    
    logger.info(f"Started {script_name} with PID {process.pid}")
    return process

def main():
    """Main entry point"""
    print("\n===== COMPLETE PIPELINE LAUNCHER =====")
    print("Starting all pipeline components")
    print("Press Ctrl+C to stop\n")
    
    # Create logs directory
    os.makedirs('logs', exist_ok=True)
    
    try:
        # Start the robust discovery bot
        discovery_process = start_process('robust_discovery_bot.py', 'logs/discovery_output.log')
        
        # Wait a moment to let discovery initialize
        time.sleep(5)
        
        # Start the pipeline connector
        connector_process = start_process('complete_pipeline_connector.py', 'logs/connector_output.log')
        
        print("\nAll pipeline components started successfully")
        print("Discovery bot PID:", discovery_process.pid)
        print("Pipeline connector PID:", connector_process.pid)
        print("\nThe system is now running and will:")
        print("1. Discover new tokens from multiple sources")
        print("2. Process them through security verification")
        print("3. Check their social media presence")
        print("4. Make intelligent decisions on signal generation")
        print("5. Generate trading signals for qualified tokens")
        print("\nLogs are available in the logs/ directory")
        print("\nPress Ctrl+C to stop all processes")
        
        # Wait for processes
        while True:
            # Check if processes are still running
            if discovery_process.poll() is not None:
                print(f"Warning: Discovery bot stopped with code {discovery_process.returncode}")
                # Restart it
                discovery_process = start_process('robust_discovery_bot.py', 'logs/discovery_output.log')
            
            if connector_process.poll() is not None:
                print(f"Warning: Pipeline connector stopped with code {connector_process.returncode}")
                # Restart it
                connector_process = start_process('complete_pipeline_connector.py', 'logs/connector_output.log')
            
            # Wait a bit before checking again
            time.sleep(10)
            
    except KeyboardInterrupt:
        print("\nStopping all processes...")
        
        # Terminate processes
        if 'discovery_process' in locals():
            discovery_process.terminate()
        
        if 'connector_process' in locals():
            connector_process.terminate()
        
        print("All processes stopped")
    
    except Exception as e:
        logger.error(f"Error in pipeline launcher: {e}")
        print(f"Error: {e}")
        
        # Ensure processes are terminated on error
        if 'discovery_process' in locals():
            discovery_process.terminate()
        
        if 'connector_process' in locals():
            connector_process.terminate()

if __name__ == "__main__":
    main()