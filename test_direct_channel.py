"""
Test Direct Channel Access

This script tests sending a message directly to the Coin Catcher channel
using Telethon instead of the bot API.
"""

import os
import sys
import logging
import asyncio
from telethon import TelegramClient
from config import TELEGRAM_API_ID, TELEGRAM_API_HASH

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("direct_channel_test.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("direct_channel_test")

async def test_direct_channel_access():
    """Test sending a message directly to the Coin Catcher channel"""
    # Channel username for Coin Catcher
    channel_username = "coincatcheraibot"
    
    # Use a persistent session
    session_name = 'test_channel_session'
    
    logger.info(f"Creating Telegram client with API ID: {TELEGRAM_API_ID}")
    
    try:
        # Initialize client
        client = TelegramClient(session_name, TELEGRAM_API_ID, TELEGRAM_API_HASH)
        
        # Connect to Telegram
        await client.connect()
        logger.info("Connected to Telegram")
        
        # Check if already authorized
        if not await client.is_user_authorized():
            logger.error("Not authenticated. Please run auth_telegram_once.py first")
            await client.disconnect()
            return False
        
        logger.info(f"Trying to send message to channel: {channel_username}")
        
        # Format test message
        message = (
            "🧪 *TEST MESSAGE*\n\n"
            "This is a test of the Solana memecoin signal bot.\n"
            "If you can see this message, the bot is correctly configured to post in this channel."
        )
        
        # Try to send message
        await client.send_message(channel_username, message, parse_mode='markdown')
        logger.info("Message sent successfully to channel!")
        
        # Send a test buy signal
        buy_signal = (
            "🚨 *TEST BUY SIGNAL* 🚨\n\n"
            "Token: TestCoin (TEST)\n"
            "Contract: `Soln3Ah3XVVdS5YKRmTJagw6G7FKzk5ZWj3CeLSKSKNS`\n\n"
            "Market Cap: $650,000\n"
            "Created: 5 hours ago\n"
            "5min Vol: $35,000\n\n"
            "Target Projections:\n"
            "Entry → $650,000\n"
            "Min. Target → $3,250,000 (5x)\n"
            "Max. Target → $7,800,000 (12x)\n\n"
            "Risk Level: 🔴🔴⚪⚪⚪ (2/5)\n"
            "Confidence Score: 85%\n\n"
            "This is just a test signal."
        )
        
        await client.send_message(channel_username, buy_signal, parse_mode='markdown')
        logger.info("Buy signal sent successfully to channel!")
        
        # Disconnect and return success
        await client.disconnect()
        return True
    
    except Exception as e:
        logger.error(f"Error testing channel access: {e}", exc_info=True)
        return False

async def main():
    """Main function"""
    success = await test_direct_channel_access()
    if success:
        print("\n✅ Direct channel test SUCCESSFUL!")
        print("Check the Coin Catcher channel to confirm you received the test messages.")
    else:
        print("\n❌ Direct channel test FAILED!")
        print("See the log output above for details on what went wrong.")

if __name__ == "__main__":
    asyncio.run(main())