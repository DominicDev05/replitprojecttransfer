"""
Test Telegram Messaging

This script tests the ability to send messages using our Telegram bot.
It will attempt to send a test message to the configured notification recipient.
"""
import sys
import os
import logging
import asyncio
from telethon import TelegramClient
from config import TELEGRAM_API_ID, TELEGRAM_API_HASH, NOTIFICATION_TELEGRAM_ID

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def test_send_message():
    """
    Test sending a message via Telegram
    """
    # Check if we have the required credentials
    if not TELEGRAM_API_ID or not TELEGRAM_API_HASH:
        logger.error("Missing Telegram API credentials. Please provide your API ID and Hash.")
        return False
    
    if not NOTIFICATION_TELEGRAM_ID:
        logger.error("Missing notification target. Please set NOTIFICATION_TELEGRAM_ID in config.py")
        return False
    
    # Use a persistent session
    session_name = 'memecoin_signal_bot'
    
    try:
        # Create client
        logger.info(f"Creating Telegram client with API ID: {TELEGRAM_API_ID}")
        client = TelegramClient(session_name, TELEGRAM_API_ID, TELEGRAM_API_HASH)
        
        # Connect to Telegram
        logger.info("Connecting to Telegram...")
        await client.connect()
        
        # Check if already authorized
        if not await client.is_user_authorized():
            logger.error("Not authenticated. Please run auth_telegram_once.py first.")
            await client.disconnect()
            return False
        
        # Send test message
        test_message = """
🤖 *MEMECOIN SIGNAL BOT - TEST MESSAGE* 🤖

This is a test message from your Memecoin Signal Bot!

✅ Bot is connected and operational
✅ Messaging functionality is working properly
✅ Notification delivery is confirmed

*Enhanced Filtering Criteria:*
• Market Cap Range: 70k-11M
• 5-min Volume: 10k+
• Security Checks: Liquidity burned, mint disabled
• Top Holders: ≤35% by largest holder
• Social Verification: Trending, Viral Content

_Bot is ready to send you high-quality memecoin signals!_
"""
        
        logger.info(f"Sending test message to {NOTIFICATION_TELEGRAM_ID}...")
        await client.send_message(NOTIFICATION_TELEGRAM_ID, test_message, parse_mode='markdown')
        logger.info("Test message sent successfully")
        
        # Disconnect when done
        await client.disconnect()
        return True
        
    except Exception as e:
        logger.error(f"Error sending test message: {e}", exc_info=True)
        return False

async def main():
    """Main function"""
    success = await test_send_message()
    if success:
        print("\n✅ Telegram messaging test SUCCESSFUL!")
        print(f"Check your Telegram account to confirm you received the message")
    else:
        print("\n❌ Telegram messaging test FAILED!")
        print("See the log output above for details on what went wrong")

if __name__ == "__main__":
    # Run the test
    asyncio.run(main())