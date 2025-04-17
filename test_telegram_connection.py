"""
Test Telegram Connection

This script tests connecting to Telegram API using the provided credentials.
It verifies we can send a message using the bot token and
also connect to Telegram using the API credentials.
"""

import os
import sys
import asyncio
import logging
from telethon import TelegramClient
from telethon.tl.types import InputPeerChannel
from simplified_telegram_bot import send_message

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger(__name__)

# Get API credentials from environment
API_ID = os.environ.get('TELEGRAM_API_ID')
API_HASH = os.environ.get('TELEGRAM_API_HASH')
BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')
CHAT_ID = os.environ.get('TELEGRAM_CHAT_ID') or "7426699378"
SOLBIX_CHANNEL = "solbix_bot"  # Target channel to monitor

async def test_bot_messaging():
    """Test sending a message using the bot API"""
    logger.info("Testing bot message sending...")
    
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN not set in environment")
        return False
    
    try:
        # Try to send a message
        response = send_message(CHAT_ID, "🧪 *Testing Telegram Connection*\n\nVerifying bot can send messages...")
        
        if response:
            logger.info("Successfully sent message using bot API")
            return True
        else:
            logger.error("Failed to send message using bot API")
            return False
            
    except Exception as e:
        logger.error(f"Error testing bot messaging: {e}")
        return False

async def test_api_connection():
    """Test connecting to Telegram API using application credentials"""
    logger.info("Testing Telegram API connection...")
    
    if not API_ID or not API_HASH:
        logger.error("API_ID or API_HASH not set in environment")
        return False
    
    logger.info(f"Using API ID: {API_ID}")
    
    try:
        # Create client and connect
        client = TelegramClient('test_connection', API_ID, API_HASH)
        await client.connect()
        logger.info("Successfully connected to Telegram API")
        
        # Check if we can find the Solbix channel
        try:
            entity = await client.get_entity(SOLBIX_CHANNEL)
            logger.info(f"Successfully found Solbix channel: {getattr(entity, 'title', SOLBIX_CHANNEL)}")
        except Exception as e:
            logger.warning(f"Could not find Solbix channel: {e}")
        
        # Disconnect
        await client.disconnect()
        logger.info("Successfully disconnected from Telegram API")
        
        return True
        
    except Exception as e:
        logger.error(f"Error testing API connection: {e}")
        return False

async def test_send_bot_message():
    """Test sending a message using the bot API via Telethon"""
    logger.info("Testing bot message sending via Telethon...")
    
    if not API_ID or not API_HASH or not BOT_TOKEN:
        logger.error("API credentials or bot token not set")
        return False
    
    try:
        # Create bot client
        bot = TelegramClient('bot_test', API_ID, API_HASH)
        await bot.connect()
        
        # Authorize with bot token
        await bot.start(bot_token=BOT_TOKEN)
        logger.info("Successfully authorized bot with Telegram")
        
        # Try to send a message
        try:
            chat_id = int(CHAT_ID)
            await bot.send_message(chat_id, "🧪 Testing Telegram bot via Telethon...")
            logger.info("Successfully sent message using bot via Telethon")
            result = True
        except Exception as e:
            logger.error(f"Failed to send message via Telethon: {e}")
            result = False
        
        # Disconnect
        await bot.disconnect()
        return result
        
    except Exception as e:
        logger.error(f"Error testing bot via Telethon: {e}")
        return False

async def main():
    """Main function to run all tests"""
    logger.info("========== TELEGRAM CONNECTION TESTS ==========")
    
    # Test 1: Check bot messaging using simplified_telegram_bot
    bot_messaging = await test_bot_messaging()
    logger.info(f"Test 1 (Bot Messaging): {'✅ PASSED' if bot_messaging else '❌ FAILED'}")
    
    # Test 2: Check API connection
    api_connection = await test_api_connection()
    logger.info(f"Test 2 (API Connection): {'✅ PASSED' if api_connection else '❌ FAILED'}")
    
    # Test 3: Check bot messaging via Telethon
    telethon_bot = await test_send_bot_message()
    logger.info(f"Test 3 (Telethon Bot): {'✅ PASSED' if telethon_bot else '❌ FAILED'}")
    
    # Overall status
    if bot_messaging and api_connection:
        logger.info("✅ Essential tests PASSED - System ready for Solbix monitoring!")
    else:
        logger.error("❌ Some tests FAILED - Check errors above")

if __name__ == "__main__":
    asyncio.run(main())