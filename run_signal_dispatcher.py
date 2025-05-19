#!/usr/bin/env python3
"""
Signal Dispatcher Daemon Script

This script runs the signal dispatcher as a daemon process to continually
check for new signal files and dispatch them to the configured channels.
"""

import os
import sys
import time
import asyncio
import logging
import json
import glob
from signal_dispatcher import SignalDispatcher

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("run_signal_dispatcher")

# Constants
SIGNALS_DIR = "data/signals"
PROCESSED_DIR = os.path.join(SIGNALS_DIR, "processed")
FAILED_DIR = os.path.join(SIGNALS_DIR, "failed")

# Ensure directories exist
os.makedirs(SIGNALS_DIR, exist_ok=True)
os.makedirs(PROCESSED_DIR, exist_ok=True)
os.makedirs(FAILED_DIR, exist_ok=True)

async def process_signals():
    """Check for and process signal files"""
    
    # Custom Telegram channel ID
    custom_channel_id = "-1002560466410"  # From the user
    
    # Create dispatcher with custom channel ID
    dispatcher = SignalDispatcher()
    
    # Set the custom channel ID
    dispatcher.telegram_channel = custom_channel_id
    
    logger.info(f"Running signal dispatcher with channel ID: {custom_channel_id}")
    
    # Find all signal files
    signal_files = glob.glob(os.path.join(SIGNALS_DIR, "*.json"))
    
    if not signal_files:
        logger.info("No signal files found")
        return
    
    logger.info(f"Found {len(signal_files)} signal files to process")
    
    # Process each signal file
    for signal_file in signal_files:
        logger.info(f"Processing signal file: {signal_file}")
        
        try:
            # Read signal data from file
            with open(signal_file, "r") as f:
                signal_data = json.load(f)
            
            # Dispatch signal
            result = await dispatcher.format_and_send_signal(signal_data)
            
            if result:
                # Move to processed directory
                processed_file = os.path.join(PROCESSED_DIR, os.path.basename(signal_file))
                os.rename(signal_file, processed_file)
                logger.info(f"Successfully processed signal file: {signal_file}")
            else:
                # Move to failed directory
                failed_file = os.path.join(FAILED_DIR, os.path.basename(signal_file))
                os.rename(signal_file, failed_file)
                logger.warning(f"Failed to process signal file: {signal_file}")
        
        except Exception as e:
            logger.error(f"Error processing signal file {signal_file}: {e}")
            
            # Move to failed directory
            failed_file = os.path.join(FAILED_DIR, os.path.basename(signal_file))
            os.rename(signal_file, failed_file)
    
    # Close the dispatcher
    await dispatcher.close()

async def main():
    """Main function"""
    await process_signals()

if __name__ == "__main__":
    asyncio.run(main())