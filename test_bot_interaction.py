#!/usr/bin/env python3
"""
Test Bot Interaction

This script simulates a user sending messages to the bot.
"""

import os
import time
import asyncio
import logging
from telethon import TelegramClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_bot_interaction")

# Telegram API credentials
API_ID = os.getenv('TELEGRAM_API_ID')
API_HASH = os.getenv('TELEGRAM_API_HASH')
BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')

# Bot username
BOT_USERNAME = ""  # Will be filled in from the token

async def main():
    """Main function"""
    global BOT_USERNAME
    
    # Extract bot username from token
    if BOT_TOKEN:
        bot_id = BOT_TOKEN.split(':')[0]
        logger.info(f"Using bot ID: {bot_id}")
        
        # Create a temporary session to test connection
        client = TelegramClient('test_interaction', API_ID, API_HASH)
        await client.start(bot_token=BOT_TOKEN)
        
        # Get bot info
        me = await client.get_me()
        BOT_USERNAME = me.username
        logger.info(f"Bot username: {BOT_USERNAME}")
        
        # Send a few test commands
        logger.info("Sending test commands to bot...")
        
        # Send /start command
        logger.info("Sending /start command")
        await client.send_message(BOT_USERNAME, "/start")
        time.sleep(2)
        
        # Send /help command
        logger.info("Sending /help command")
        await client.send_message(BOT_USERNAME, "/help")
        time.sleep(2)
        
        # Send /status command
        logger.info("Sending /status command")
        await client.send_message(BOT_USERNAME, "/status")
        time.sleep(2)
        
        # Send /discover command
        logger.info("Sending /discover command")
        await client.send_message(BOT_USERNAME, "/discover")
        time.sleep(2)
        
        # Send a contract address
        test_address = "BMTEpjqxwMSuNmugQJv7sYjACMcvKM5UMQ4Z1MC8pump"
        logger.info(f"Sending contract address: {test_address}")
        await client.send_message(BOT_USERNAME, test_address)
        
        # Close the client
        await client.disconnect()
        logger.info("Test completed successfully")
    else:
        logger.error("BOT_TOKEN environment variable not set")

if __name__ == "__main__":
    asyncio.run(main())