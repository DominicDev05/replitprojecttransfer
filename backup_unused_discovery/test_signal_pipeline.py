#!/usr/bin/env python3
"""
Test End-to-End Signal Pipeline

This script tests if early-stage tokens get properly processed and sent as buy signals
through the full pipeline, including both signal generation and dispatch.
"""

import os
import sys
import json
import asyncio
import logging
import time
from typing import Dict, Any, List, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_signal_pipeline")

# Constants
EARLY_SIGNALS_DIR = "signals/early_stage"
BUY_SIGNALS_DIR = "signals/buy"

async def test_end_to_end_pipeline():
    """Test the full signal pipeline from detection to dispatch."""
    
    # Import needed components
    sys.path.append(".")
    from early_token_signals import EarlyTokenSignalGenerator
    from token_tracking import TokenTracker
    from connect_early_signals import connect_to_dispatcher
    
    # Create unique test token to ensure it's not already processed
    timestamp = int(time.time())
    token_address = f"TestAddress{timestamp}XYZ9m7J9DAYyAYdzjDS4Fuo22ScEpump"
    
    test_token = {
        "name": "What if you could buy Time?",
        "symbol": "TIME",
        "address": token_address,
        "market_cap": 80291.00,
        "volume_5m": 3144.15,
        "volume_24h": 140000.00,
        "_parsed_volume_5m": 3144.15,  # Added parsed volume field
        "age_hours": 0.5,
        "created_at": "2025-05-19T12:00:00Z"
    }
    
    logger.info(f"Testing pipeline with token: {test_token['symbol']} ({test_token['name']})")
    logger.info(f"  Market Cap: ${test_token['market_cap']}")
    logger.info(f"  Volume 5m: ${test_token['volume_5m']}")
    logger.info(f"  Age: {test_token['age_hours']} hours")
    
    # Create folders
    os.makedirs(EARLY_SIGNALS_DIR, exist_ok=True)
    os.makedirs(BUY_SIGNALS_DIR, exist_ok=True)
    
    # Initialize components
    early_signals = EarlyTokenSignalGenerator()
    token_tracker = TokenTracker()
    
    # Step 1: Create early signal
    logger.info("Step 1: Generating early signal...")
    
    # Ensure token isn't already processed
    if token_tracker.is_token_processed(test_token["address"]):
        # Remove from processed tokens if already there
        token_tracker.remove_token_from_processed(test_token["address"])
        logger.info("Removed token from processed list to ensure fresh test")
    
    signal = await early_signals.generate_signal(test_token)
    
    if not signal:
        logger.error("Failed to generate early signal")
        return
    
    logger.info(f"Successfully generated early signal with confidence: {signal['confidence']}%")
    
    # Step 2: Connect early signals to dispatcher
    logger.info("Step 2: Connecting early signals to dispatcher...")
    
    # Get early signal files before
    early_files_before = [f for f in os.listdir(EARLY_SIGNALS_DIR) if f.endswith(".json")]
    buy_files_before = [f for f in os.listdir(BUY_SIGNALS_DIR) if f.endswith(".json")]
    
    logger.info(f"Before connection: {len(early_files_before)} early signals, {len(buy_files_before)} buy signals")
    
    # Run the connector
    await connect_to_dispatcher()
    
    # Get signal files after
    early_files_after = [f for f in os.listdir(EARLY_SIGNALS_DIR) if f.endswith(".json")]
    buy_files_after = [f for f in os.listdir(BUY_SIGNALS_DIR) if f.endswith(".json")]
    
    # Check if new buy signals were created
    new_buy_signals = len(buy_files_after) - len(buy_files_before)
    logger.info(f"After connection: {len(early_files_after)} early signals, {len(buy_files_after)} buy signals")
    logger.info(f"New buy signals created: {new_buy_signals}")
    
    # Find our specific token in buy signals
    time_buy_signals = []
    for filename in buy_files_after:
        try:
            with open(os.path.join(BUY_SIGNALS_DIR, filename), 'r') as f:
                signal_data = json.load(f)
                if signal_data.get("symbol") == "TIME":
                    time_buy_signals.append(signal_data)
        except Exception as e:
            logger.error(f"Error reading signal file {filename}: {e}")
    
    # Check results
    if time_buy_signals:
        logger.info(f"✅ SUCCESS: Found {len(time_buy_signals)} TIME buy signals")
        for i, signal in enumerate(time_buy_signals):
            logger.info(f"Signal {i+1}:")
            logger.info(f"  Symbol: {signal.get('symbol')}")
            logger.info(f"  Market Cap: ${signal.get('market_cap', 0):,.2f}")
            logger.info(f"  Confidence: {signal.get('confidence_score', 'N/A')}%")
    else:
        logger.error("❌ ERROR: No TIME buy signals were created")

if __name__ == "__main__":
    asyncio.run(test_end_to_end_pipeline())