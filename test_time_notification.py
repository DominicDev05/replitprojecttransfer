#!/usr/bin/env python3
"""
Test TIME Token Notification Script

This script tests the full pipeline for detecting and dispatching signals
for the TIME token, focusing specifically on making sure Telegram notifications
are properly sent.
"""

import os
import json
import asyncio
import logging
from datetime import datetime, timezone

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_time_notification")

# Constants
DATA_DIR = "data"
SIGNALS_DIR = os.path.join(DATA_DIR, "signals")

# Ensure directories exist
os.makedirs(SIGNALS_DIR, exist_ok=True)

async def test_time_notification():
    """Test TIME token notification through Telegram."""
    
    # Create a direct buy signal for TIME token
    signal = {
        "signal_type": "buy",
        "token_symbol": "TIME",
        "token_name": "What if you could buy Time?",
        "token_address": "5bRJ6mHSTmb6XHy9m7J9DAYyAYdzjDS4Fuo22ScEpump",
        "token_price": 0.000000754,
        "market_cap": 80291.00,
        "liquidity": 124500.00,
        "volume_24h": 140000.00,
        "age_hours": 1.3,
        "confidence": 80,
        "reason": "Early-stage token with strong momentum and positive social signals",
        "timestamp": int(datetime.now(timezone.utc).timestamp()),
        "data": {
            "security_info": {
                "is_honeypot": False,
                "is_open_source": True,
                "owner_percent": 15
            }
        }
    }
    
    # Save the signal directly to the signals directory
    signal_file = os.path.join(SIGNALS_DIR, f"TIME_direct_test_{int(datetime.now().timestamp())}.json")
    with open(signal_file, "w") as f:
        json.dump(signal, f, indent=2)
    
    logger.info(f"Created TIME token signal at {signal_file}")
    
    # Import signal dispatcher and run it
    from signal_dispatcher import SignalDispatcher
    
    # Create and initialize dispatcher
    dispatcher = SignalDispatcher()
    try:
        # Initialize Telegram
        logger.info("Initializing Telegram client...")
        if await dispatcher.init_telegram():
            # Dispatch signals
            logger.info("Dispatching TIME token signal...")
            dispatched = await dispatcher.dispatch_signals()
            logger.info(f"✅ Dispatched {dispatched} signals")
        else:
            logger.error("❌ Failed to initialize Telegram client")
    
    finally:
        # Close dispatcher
        await dispatcher.close()

if __name__ == "__main__":
    asyncio.run(test_time_notification())