#!/usr/bin/env python3
"""
Direct Event-Driven Pipeline Runner

This script directly imports and runs the event-driven pipeline without using a subprocess.
"""

import os
import sys
import asyncio
import logging
import traceback

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    filename="run_event_pipeline.log"
)
logger = logging.getLogger("event_pipeline_runner")

# Add console handler for better visibility
console = logging.StreamHandler()
console.setLevel(logging.INFO)
formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
console.setFormatter(formatter)
logger.addHandler(console)

async def main():
    """Main function to run the event-driven pipeline"""
    try:
        # Import the event-driven pipeline
        logger.info("Importing event-driven pipeline module...")
        from event_driven_pipeline import EventDrivenPipeline
        
        # Create PID file
        pid = os.getpid()
        with open("event_pipeline.pid", "w") as f:
            f.write(str(pid))
        logger.info(f"PID {pid} written to event_pipeline.pid")
        
        # Create and start the pipeline
        logger.info("Creating event-driven pipeline instance...")
        pipeline = EventDrivenPipeline()
        
        logger.info("Starting event-driven pipeline...")
        await pipeline.start()
        
    except Exception as e:
        logger.critical(f"Fatal error in event pipeline: {e}")
        logger.critical(traceback.format_exc())
        return 1
    finally:
        if os.path.exists("event_pipeline.pid"):
            os.remove("event_pipeline.pid")
    
    return 0

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received, exiting...")
    except Exception as e:
        logger.critical(f"Unhandled exception: {e}")
        logger.critical(traceback.format_exc())
        sys.exit(1)