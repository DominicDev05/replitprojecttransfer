"""
Test Telegram Messaging with Existing Session

This script uses an existing session file to send a message without requiring a new login.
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

# Use an existing session file from our list
SESSION_NAME = "memecoin_signal_bot_1744719533"  # Using one of the most recent sessions

async def test_with_existing_session():
    """
    Test sending a message using an existing session
    """
    try:
        # Check requirements
        if not TELEGRAM_API_ID or not TELEGRAM_API_HASH:
            logger.error("Missing Telegram API credentials.")
            return False
        
        if not NOTIFICATION_TELEGRAM_ID:
            logger.error("Missing notification target. Please set NOTIFICATION_TELEGRAM_ID in config.py")
            return False
        
        # Create client with existing session
        logger.info(f"Creating Telegram client with session: {SESSION_NAME}")
        client = TelegramClient(SESSION_NAME, TELEGRAM_API_ID, TELEGRAM_API_HASH)
        
        # Connect to Telegram
        logger.info("Connecting to Telegram...")
        await client.connect()
        
        # Check if authorized with the existing session
        if await client.is_user_authorized():
            logger.info("Successfully authorized with existing session!")
            
            # Send a test message
            test_message = """
🚀 *TEST MESSAGE* 🚀

Your Memecoin Signal Bot is connected and working properly!

*Enhanced Signal Criteria:*
✅ Market Cap Range: 70k-11M
✅ 5-min Volume: 10k+
✅ Security: Liquidity burned, mint disabled
✅ Whale Check: Top holder ≤35%
✅ Social: Viral content verification

_Ready to send high-quality signals!_
"""
            
            logger.info(f"Sending test message to {NOTIFICATION_TELEGRAM_ID}...")
            await client.send_message(NOTIFICATION_TELEGRAM_ID, test_message, parse_mode='markdown')
            logger.info("Test message sent successfully!")
            
            # Close the connection
            await client.disconnect()
            return True
        else:
            logger.error("Not authorized with the existing session. Need to re-authenticate.")
            await client.disconnect()
            return False
            
    except Exception as e:
        logger.error(f"Error in test_with_existing_session: {e}", exc_info=True)
        return False

async def main():
    """Main function"""
    result = await test_with_existing_session()
    
    if result:
        print("\n✅ Test successful! Message sent via Telegram.")
    else:
        print("\n❌ Test failed. See log for details.")
    
    print("\nNote: If you need to re-authenticate, you'll need to do it in an environment")
    print("where you can enter the verification code interactively.")

if __name__ == "__main__":
    asyncio.run(main())