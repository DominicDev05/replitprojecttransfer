#!/usr/bin/env python3
"""
Launch Event-Driven Pipeline

This script launches the event-driven pipeline directly, bypassing the perfect pipeline implementation.
"""

import os
import sys
import asyncio
import logging
import time
import signal
import traceback

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    filename="launch_event_pipeline.log"
)
logger = logging.getLogger("launcher")

# Add console output
console = logging.StreamHandler()
console.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
console.setFormatter(formatter)
logger.addHandler(console)

# Global variables
SHUTDOWN_REQUESTED = False

def signal_handler(signum, frame):
    """Handle shutdown signals gracefully"""
    global SHUTDOWN_REQUESTED
    logger.info(f"Received signal {signum}, initiating shutdown...")
    SHUTDOWN_REQUESTED = True

async def main():
    """Main function to run the event-driven pipeline"""
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        # Import the event-driven pipeline
        logger.info("Importing event-driven pipeline module...")
        from event_driven_pipeline import EventDrivenPipeline
        
        # Create and start the pipeline
        logger.info("Creating event-driven pipeline instance...")
        pipeline = EventDrivenPipeline()
        
        # Write PID to file for monitoring
        pid = os.getpid()
        with open("event_pipeline.pid", "w") as f:
            f.write(str(pid))
        logger.info(f"PID {pid} written to event_pipeline.pid")
        
        logger.info("Starting event-driven pipeline...")
        await pipeline.start()
        
        # Keep running until shutdown requested
        while not SHUTDOWN_REQUESTED:
            await asyncio.sleep(1)
    
    except Exception as e:
        logger.critical(f"Fatal error in event pipeline: {e}")
        logger.critical(traceback.format_exc())
        return 1
    
    finally:
        logger.info("Launcher shutting down, removing PID file...")
        if os.path.exists("event_pipeline.pid"):
            os.remove("event_pipeline.pid")
    
    return 0

if __name__ == "__main__":
    # Run the async main function
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received, exiting...")
    except Exception as e:
        logger.critical(f"Unhandled exception: {e}")
        logger.critical(traceback.format_exc())
        sys.exit(1)