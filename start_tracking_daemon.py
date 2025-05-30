#!/usr/bin/env python3
"""
Start 72-Hour Tracking Daemon

This script starts the continuous token tracking system that monitors
signaled tokens for 72 hours and sends follow-up alerts.
"""

import asyncio
import logging
from token_tracker_72h import TokenTracker72H

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/token_tracking.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("tracking_daemon")

async def main():
    """Main function"""
    logger.info("Starting 72-hour token tracking daemon...")
    
    tracker = TokenTracker72H()
    
    # Run continuous tracking (checks every 5 minutes)
    await tracker.run_continuous_tracking(check_interval=300)

if __name__ == "__main__":
    # Ensure logs directory exists
    import os
    os.makedirs("logs", exist_ok=True)
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Tracking daemon stopped by user")
    except Exception as e:
        logger.error(f"Tracking daemon error: {e}")