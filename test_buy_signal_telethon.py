"""
Test Buy Signal with Telethon

This script tests sending a buy signal using the Telethon client
which has more permissions than the bot API.
"""

import logging
import sys
import asyncio
import random
from datetime import datetime
from telegram_client_sender import telegram_sender

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("telethon_test.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("telethon_test")

async def test_buy_signal():
    """Test sending a buy signal"""
    # Sample token data
    token_data = {
        'symbol': 'TEST',
        'name': 'Test Token',
        'address': 'Soln3Ah3XVVdS5YKRmTJagw6G7FKzk5ZWj3CeLSKSKNS',
        'confidence_score': 85,
        'market_cap': 750000,
        'volume_5min': 40000,
        'liquidity': 65000,
        'age_hours': 6,
        'social_score': 75,
        'risk_level': 2
    }
    
    # Target channel (without @ symbol)
    target = "coincatcheraibot"
    
    # Connect to Telegram
    await telegram_sender.connect()
    
    # Send a test message first
    logger.info(f"Sending test message to {target}")
    await telegram_sender.send_message(
        target,
        "🧪 *TEST MESSAGE* 🧪\n\nThis is a test of the Telethon client sender."
    )
    
    # Send buy signal
    logger.info(f"Sending buy signal to {target}")
    success = await telegram_sender.send_buy_signal(target, token_data)
    
    # Disconnect
    await telegram_sender.disconnect()
    
    if success:
        logger.info("Buy signal sent successfully!")
    else:
        logger.error("Failed to send buy signal!")
    
    return success

async def main():
    """Main function"""
    success = await test_buy_signal()
    if success:
        print("\n✅ Buy signal test SUCCESSFUL!")
        print("Check the Coin Catcher channel to confirm you received the test messages.")
    else:
        print("\n❌ Buy signal test FAILED!")
        print("See the log output above for details on what went wrong.")
        print("Make sure you've run auth_telegram_client.py first!")

if __name__ == "__main__":
    asyncio.run(main())