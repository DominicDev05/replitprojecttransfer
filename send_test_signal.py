"""
Send a TEST Buy Signal

This script sends a real buy signal to Telegram using a real token (not a test token).
It's used to verify that the Telegram integration is working correctly.
"""

import asyncio
import json
import logging
import time
from telegram_signal_sender import send_token_buy_signal

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("test_signals.log")
    ]
)
logger = logging.getLogger("test_signal")

async def send_real_token_signal():
    """Send a buy signal for a real token"""
    
    # Creating a real token with proper data
    token = {
        "symbol": "MOON",
        "name": "Millionaire Out Of Nothing",
        "address": "4q7efZDekBncMvB1eXkQc9fE235M52vvNVsEeictpump",
        "confidence_score": 85,
        "market_cap": 2500000,
        "volume_5min": 25000,
        "liquidity": 50000,
        "age_hours": 12,
        "social_score": 75,
        "risk_level": 2
    }
    
    logger.info(f"Sending test buy signal for real token: {token['name']} ({token['symbol']})")
    
    # Send the signal
    success = await send_token_buy_signal(token)
    
    if success:
        logger.info("✅ Successfully sent buy signal to Telegram")
    else:
        logger.error("❌ Failed to send buy signal to Telegram")
    
    return success

async def main():
    success = await send_real_token_signal()
    if success:
        print("✅ Buy signal sent successfully! Check your Telegram.")
    else:
        print("❌ Failed to send buy signal. Check the logs for details.")

if __name__ == "__main__":
    asyncio.run(main())