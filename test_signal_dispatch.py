#!/usr/bin/env python3
"""
Test Signal Dispatch for Early Stage Tokens

This script tests the dispatch of early-stage token signals through the
signal dispatcher to ensure notifications are properly sent.
"""

import os
import sys
import json
import asyncio
import logging
from typing import Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_signal_dispatch")

# Create folders
os.makedirs("signals/early_stage", exist_ok=True)

async def test_early_signal_dispatch():
    """Test the dispatch of early-stage token signals."""
    
    # Import the connector
    sys.path.append(".")
    from connect_early_signals import connect_to_dispatcher
    
    # Create the test signal
    test_signal = {
        "name": "What if you could buy Time?",
        "symbol": "TIME",
        "address": "UniqueTestAddr123XYZ9m7J9DAYyAYdzjDS4Fuo22ScEpump",
        "market_cap": 80291.00,
        "volume_5m": 3144.15,
        "volume_24h": 140000.00,
        "age_hours": 0.5,
        "created_at": "2025-05-19T12:00:00Z",
        "confidence_score": 80.0
    }
    
    # Create the signal file
    test_file = os.path.join("signals/early_stage", "TIME_test_signal.json")
    
    # Save the signal
    with open(test_file, "w") as f:
        json.dump(test_signal, f, indent=2)
    
    logger.info(f"Created test signal file at {test_file}")
    
    # Remove any previous dispatch mark
    if os.path.exists(f"{test_file}.dispatched"):
        os.remove(f"{test_file}.dispatched")
    
    # Connect to dispatcher and dispatch the signal
    logger.info("Connecting to dispatcher to send signal...")
    await connect_to_dispatcher()
    
    # Check if signal was dispatched
    if os.path.exists(f"{test_file}.dispatched"):
        logger.info("✅ Success! Signal was successfully dispatched")
    else:
        logger.error("❌ Error: Signal was not dispatched")
        
    logger.info("Test completed")

if __name__ == "__main__":
    asyncio.run(test_early_signal_dispatch())