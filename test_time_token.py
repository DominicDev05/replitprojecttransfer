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
    from token_tracking import TokenTracker
    
    # Create TIME token test data with a unique address to ensure fresh processing
    time_token = {
        "name": "What if you could buy Time?",
        "symbol": "TIME",
        "address": "UniqueTestAddr123XYZ9m7J9DAYyAYdzjDS4Fuo22ScEpump",
        "market_cap": 80291.00,
        "volume_5m": 3144.15,
        "volume_24h": 140000.00,
        "age_hours": 0.5,
        "created_at": "2025-05-19T12:00:00Z"
    }
    
    # Initialize components
    early_signals = EarlyTokenSignalGenerator()
    
    # Process the token
    logger.info(f"Testing token: {time_token['symbol']} ({time_token['name']})")
    logger.info(f"  Market Cap: ${time_token['market_cap']}")
    logger.info(f"  Volume 5m: ${time_token['volume_5m']}")
    logger.info(f"  Age: {time_token['age_hours']} hours")
    
    # Process the token through the early signals path
    tokens = [time_token]
    # Parse the volume for compatibility with qualification checks
    time_token["_parsed_volume_5m"] = time_token["volume_5m"]
    signals = await early_signals.process_token_batch(tokens)
    
    logger.info(f"Generated {len(signals)} signals")
    
    # Check for signals in the return value
    if signals:
        signal = signals[0]
        logger.info(f"Successfully generated signal for {signal['symbol']}!")
        logger.info(f"Signal details:")
        logger.info(f"  Market Cap: ${signal.get('market_cap', 'N/A')}")
        logger.info(f"  Volume 5m: ${signal.get('volume_5m', 'N/A')}")
        logger.info(f"  Age: {signal.get('age_hours', 'N/A')} hours")
        logger.info(f"  Confidence score: {signal.get('confidence_score', 'N/A')}%")
        return True
    else:
        logger.error(f"No signal generated for {time_token['symbol']}")
        return False

if __name__ == "__main__":
    asyncio.run(test_time_token())