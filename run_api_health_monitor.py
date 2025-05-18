#!/usr/bin/env python3
"""
Run API Health Monitor

This script runs the API health monitor as a background process.
"""

import asyncio
import logging
import signal
import sys
import time
import os
from api_health_monitor import start_monitoring

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_monitor.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_monitor")

# Create necessary directories
os.makedirs("data", exist_ok=True)
os.makedirs("data/diagnostics", exist_ok=True)

# Signal handling
shutdown_event = asyncio.Event()

def handle_signal(sig, frame):
    """Handle signal (SIGINT, SIGTERM)"""
    logger.info(f"Received signal {sig}, shutting down...")
    shutdown_event.set()

# Register signal handlers
signal.signal(signal.SIGINT, handle_signal)
signal.signal(signal.SIGTERM, handle_signal)

async def run_with_cancellation():
    """Run the monitoring with cancellation support"""
    # Start the monitoring task
    monitor_task = asyncio.create_task(start_monitoring())
    
    # Wait for shutdown event
    await shutdown_event.wait()
    
    # Cancel the monitoring task
    monitor_task.cancel()
    
    # Wait for cancellation to complete
    try:
        await monitor_task
    except asyncio.CancelledError:
        logger.info("API health monitoring cancelled")

def main():
    """Main entry point"""
    logger.info("Starting API health monitor process")
    
    try:
        # Create PID file
        with open("api_monitor.pid", "w") as f:
            f.write(str(os.getpid()))
            
        # Run the monitoring process
        asyncio.run(run_with_cancellation())
        
    except KeyboardInterrupt:
        logger.info("API health monitor interrupted")
    except Exception as e:
        logger.error(f"Error in API health monitor: {e}", exc_info=True)
    finally:
        # Remove PID file
        if os.path.exists("api_monitor.pid"):
            os.remove("api_monitor.pid")
            
        logger.info("API health monitor process stopped")

if __name__ == "__main__":
    main()