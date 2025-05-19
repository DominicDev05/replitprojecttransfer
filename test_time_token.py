"""
Test script to verify that the TIME token generates a proper buy signal.
"""

import asyncio
import json
import logging
import os
import sys

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("time_token_test")

# Create signal directories if they don't exist
os.makedirs("signals", exist_ok=True)
os.makedirs("signals/early_stage", exist_ok=True)
os.makedirs("data/token_tracking", exist_ok=True)

async def test_time_token():
    """Test the TIME token through the pipeline."""
    
    # Import modules
    sys.path.append(".")
    from early_token_signals import EarlyTokenSignalGenerator
    from token_tracking import TokenTracking
    
    # Create TIME token test data
    time_token = {
        "name": "What if you could buy Time?",
        "symbol": "TIME",
        "address": "5bRJ6mHSTmb6XHy9m7J9DAYyAYdzjDS4Fuo22ScEpump",
        "market_cap": 80291.00,
        "volume_5m": 3144.15,
        "volume_24h": 140000.00,
        "age_hours": 0.5,
        "created_at": "2025-05-19T12:00:00Z"
    }
    
    # Initialize components
    token_tracking = TokenTracking()
    early_signals = EarlyTokenSignalGenerator(token_tracking)
    
    # Process the token
    logger.info(f"Testing token: {time_token['symbol']} ({time_token['name']})")
    logger.info(f"  Market Cap: ${time_token['market_cap']}")
    logger.info(f"  Volume 5m: ${time_token['volume_5m']}")
    logger.info(f"  Age: {time_token['age_hours']} hours")
    
    # Process the token through the early signals path
    tokens = [time_token]
    results = await early_signals.process_discovered_tokens(tokens)
    
    logger.info(f"Results: {results}")
    
    # Check if signal was created
    early_signal_file = os.path.join("signals/early_stage", f"{time_token['symbol']}_{time_token['address']}.json")
    
    if os.path.exists(early_signal_file):
        with open(early_signal_file, "r") as f:
            signal_data = json.load(f)
        logger.info(f"Successfully generated signal for {time_token['symbol']}!")
        logger.info(f"Signal details: {signal_data}")
        logger.info(f"Confidence score: {signal_data.get('confidence_score', 'N/A')}%")
        return True
    else:
        logger.error(f"No signal file found for {time_token['symbol']}")
        return False

if __name__ == "__main__":
    asyncio.run(test_time_token())