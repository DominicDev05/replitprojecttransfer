#!/usr/bin/env python3
"""
Test Signal Dispatcher

This script tests the signal dispatcher by creating a test signal
and sending it to the signal dispatcher.
"""

import asyncio
import logging
from datetime import datetime
from signal_dispatcher import queue_signal, process_pending_signals

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

async def test_signal_dispatcher():
    """Test the signal dispatcher with a sample signal"""
    # Create a test signal
    test_signal = {
        "type": "buy",
        "symbol": "TEST",
        "name": "Test Token",
        "address": "TestTokenAddress123456789",
        "price": 0.0001,
        "market_cap": 500000,
        "liquidity": 100000,
        "volume_24h": 800000,
        "age_hours": 5,
        "confidence": 85,
        "memecoin_probability": 0.95,
        "timestamp": datetime.now().isoformat(),
        "bullish_factors": ["High trading activity", "Strong social presence"],
        "risk_level": 2,
        "signal_type": "BUY",
        "keyword": "test"
    }
    
    # Queue the signal
    logger.info("Queueing test signal...")
    queued = await queue_signal(test_signal)
    
    if queued:
        logger.info("Test signal queued successfully")
    else:
        logger.error("Failed to queue test signal")
        return
    
    # Process the signal
    logger.info("Processing pending signals...")
    sent_count = await process_pending_signals()
    
    if sent_count > 0:
        logger.info(f"Successfully processed {sent_count} signals")
    else:
        logger.warning("No signals were processed")

async def main():
    """Main function"""
    await test_signal_dispatcher()

if __name__ == "__main__":
    asyncio.run(main())