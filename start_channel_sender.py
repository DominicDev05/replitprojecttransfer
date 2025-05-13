#!/usr/bin/env python3
"""
Start Channel Sender

This script runs the channel signal sender to send signals to a Telegram channel.
"""

import os
import sys
import signal
import logging
import asyncio
import argparse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/channel_sender.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# Global flag for graceful shutdown
shutdown_requested = False

def handle_signal(sig, frame):
    """Handle termination signals"""
    global shutdown_requested
    logger.info(f"Received signal {sig}, initiating graceful shutdown")
    shutdown_requested = True

async def main():
    """Main function"""
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Start the channel signal sender")
    parser.add_argument("--channel", type=str, required=True, help="Telegram channel username (with @ prefix)")
    parser.add_argument("--interval", type=int, default=60, help="Check interval in seconds (default: 60)")
    args = parser.parse_args()
    
    # Register signal handlers
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    
    logger.info(f"Starting channel signal sender for channel {args.channel}")
    
    try:
        # Import channel sender
        from channel_signal_sender import ChannelSignalSender
        
        # Create sender
        sender = ChannelSignalSender(args.channel)
        
        # Run sender
        await sender.run(args.interval)
    except Exception as e:
        logger.error(f"Error running channel sender: {str(e)}")
    finally:
        logger.info("Channel sender stopped")

if __name__ == "__main__":
    asyncio.run(main())