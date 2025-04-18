"""
Memecoin Discovery Pipeline Daemon

This script runs the pipeline in daemon mode, ensuring it restarts if it crashes.
It provides robust error handling and logging for long-term operation.
"""

import asyncio
import logging
import time
import os
import sys
import signal
import datetime
import traceback
import json
from typing import Dict, Any, Optional

# Configure logging
log_dir = "logs"
os.makedirs(log_dir, exist_ok=True)

# Set up file logger
file_handler = logging.FileHandler(f"{log_dir}/pipeline_daemon_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
file_handler.setLevel(logging.INFO)
file_formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
file_handler.setFormatter(file_formatter)

# Set up console logger
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.INFO)
console_formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
console_handler.setFormatter(console_formatter)

# Configure root logger
logging.basicConfig(level=logging.INFO, handlers=[file_handler, console_handler])
logger = logging.getLogger("pipeline_daemon")

# Global variables for daemon control
running = True
restart_count = 0
last_restart_time = time.time()
pipeline_process = None

# Configuration
class DaemonConfig:
    max_tokens = 25
    max_age_hours = 48
    interval_minutes = 30
    max_restarts_per_hour = 5
    restart_backoff_minutes = 5

async def run_pipeline():
    """Run the pipeline process with proper error handling"""
    global restart_count, last_restart_time
    
    try:
        logger.info("Starting pipeline process")
        from complete_pipeline import run_pipeline_once
        
        while running:
            try:
                start_time = time.time()
                logger.info(f"Running pipeline iteration (max tokens: {DaemonConfig.max_tokens})")
                
                # Run the pipeline once
                results = await run_pipeline_once(
                    max_tokens=DaemonConfig.max_tokens,
                    max_age_hours=DaemonConfig.max_age_hours,
                    save_results=True
                )
                
                # Log results summary
                if results.get("final_signals"):
                    logger.info(f"Pipeline found {len(results['final_signals'])} signals")
                    
                    # Save final signals to a dedicated file
                    signals_file = f"data/final_signals_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                    with open(signals_file, "w") as f:
                        json.dump(results["final_signals"], f, indent=2)
                    logger.info(f"Saved final signals to {signals_file}")
                else:
                    logger.info("Pipeline found no signals in this iteration")
                
                # Calculate time until next run
                execution_time = time.time() - start_time
                wait_time = max(0, DaemonConfig.interval_minutes * 60 - execution_time)
                
                if wait_time > 0:
                    logger.info(f"Waiting {wait_time:.1f} seconds until next run")
                    await asyncio.sleep(wait_time)
                
            except Exception as e:
                logger.error(f"Pipeline iteration error: {e}")
                logger.error(traceback.format_exc())
                
                # Wait before restarting
                await asyncio.sleep(60)  # Wait 1 minute after an error
    
    except Exception as e:
        logger.error(f"Pipeline process error: {e}")
        logger.error(traceback.format_exc())
        
        # Update restart stats
        current_time = time.time()
        hours_since_last_restart = (current_time - last_restart_time) / 3600
        
        if hours_since_last_restart > 1:
            # Reset restart count after an hour
            restart_count = 0
            last_restart_time = current_time
        
        restart_count += 1
        
        # Check if we're restarting too often
        if restart_count > DaemonConfig.max_restarts_per_hour:
            logger.warning(f"Too many restarts ({restart_count}) in the last hour. Backing off.")
            await asyncio.sleep(DaemonConfig.restart_backoff_minutes * 60)
        
        return False
    
    return True

def signal_handler(sig, frame):
    """Handle termination signals"""
    global running
    logger.info(f"Received signal {sig}, shutting down gracefully")
    running = False

async def main():
    """Main daemon function"""
    global running
    
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Parse command-line arguments
    if len(sys.argv) > 1:
        try:
            DaemonConfig.max_tokens = int(sys.argv[1])
        except ValueError:
            logger.warning(f"Invalid max_tokens value: {sys.argv[1]}. Using default: {DaemonConfig.max_tokens}")
    
    if len(sys.argv) > 2:
        try:
            DaemonConfig.interval_minutes = int(sys.argv[2])
        except ValueError:
            logger.warning(f"Invalid interval value: {sys.argv[2]}. Using default: {DaemonConfig.interval_minutes} minutes")
    
    logger.info("Starting Memecoin Discovery Pipeline Daemon")
    logger.info(f"Configuration:")
    logger.info(f"- Max Tokens: {DaemonConfig.max_tokens}")
    logger.info(f"- Max Age: {DaemonConfig.max_age_hours} hours")
    logger.info(f"- Run Interval: {DaemonConfig.interval_minutes} minutes")
    
    # Create PID file
    pid = os.getpid()
    with open("pipeline.pid", "w") as f:
        f.write(str(pid))
    logger.info(f"Daemon running with PID: {pid}")
    
    # Run the pipeline with automatic restarts
    while running:
        success = await run_pipeline()
        
        if not success and running:
            logger.warning("Pipeline failed, restarting...")
            await asyncio.sleep(5)  # Wait 5 seconds before restarting
        elif not running:
            logger.info("Daemon shutdown requested")
            break
    
    # Clean up
    if os.path.exists("pipeline.pid"):
        os.remove("pipeline.pid")
    
    logger.info("Pipeline daemon stopped")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        logger.error(f"Daemon error: {e}", exc_info=True)