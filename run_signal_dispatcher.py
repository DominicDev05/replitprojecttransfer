#!/usr/bin/env python3
"""
Test the signal dispatcher with our newly created test signals
"""

import asyncio
import logging
import os
import sys
import json
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("run_signal_dispatcher")

async def process_signals():
    """Process any pending signals in the signals directory"""
    
    # Import dispatcher
    from signal_dispatcher import SignalDispatcher
    
    # Create dispatcher instance
    dispatcher = SignalDispatcher()
    await dispatcher.initialize()
    
    # Process all signals in the directory
    signals_dir = "data/signals"
    if not os.path.exists(signals_dir):
        logger.error(f"Signals directory {signals_dir} does not exist")
        return
    
    # List and process all signal files
    signal_files = [f for f in os.listdir(signals_dir) if f.endswith('.json')]
    logger.info(f"Found {len(signal_files)} signal files to process")
    
    for signal_file in signal_files:
        signal_path = os.path.join(signals_dir, signal_file)
        try:
            # Load signal data
            with open(signal_path, 'r') as f:
                signal_data = json.load(f)
            
            # Process signal
            logger.info(f"Processing signal for {signal_data['token']['symbol']}")
            
            # Format the message using our enhanced format
            await dispatcher.dispatch_signal(signal_data)
            
            # Move to processed directory
            processed_dir = os.path.join(signals_dir, "processed")
            os.makedirs(processed_dir, exist_ok=True)
            processed_path = os.path.join(processed_dir, signal_file)
            os.rename(signal_path, processed_path)
            
        except Exception as e:
            logger.error(f"Error processing signal {signal_file}: {e}")
    
    # Close the dispatcher
    await dispatcher.close()

if __name__ == "__main__":
    loop = asyncio.get_event_loop()
    loop.run_until_complete(process_signals())