"""
Telegram Authentication Using Environment Variables

This script helps set up a Telegram session without requiring interactive input.
It uses environment variables to avoid the need for manual code entry.
"""

import os
import asyncio
import logging
import traceback
from telethon import TelegramClient
from config import TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_PHONE, NOTIFICATION_TELEGRAM_ID

def debug_trace(tag: str):
    """Trace Telegram send with full stack"""
    stack = "".join(traceback.format_stack(limit=5))
    print(f"\n🚨 TELEGRAM SEND TRACED [{tag}] 🚨\n{stack}\n")

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Persistent session name
SESSION_NAME = "memecoin_signal_bot"

async def test_connection_only():
    """
    Test connection to Telegram without authentication
    Just to check if the API credentials are working
    """
    client = None
    try:
        logger.info("="*80)
        logger.info("TESTING TELEGRAM CONNECTION")
        logger.info("="*80)
        logger.info(f"Using API ID: {TELEGRAM_API_ID}")
        logger.info(f"Session name: {SESSION_NAME}")
        
        # Create client
        client = TelegramClient(SESSION_NAME, TELEGRAM_API_ID, TELEGRAM_API_HASH)
        
        # Connect
        await client.connect()
        
        # Check if already authorized
        if await client.is_user_authorized():
            logger.info("Authentication status: AUTHORIZED ✓")
            logger.info("The bot is already authenticated and ready to use.")
            
            # Try to send a test message if notification ID is available
            if NOTIFICATION_TELEGRAM_ID:
                try:
                    logger.info(f"Sending test message to {NOTIFICATION_TELEGRAM_ID}...")
                    debug_trace("telegram_auth_env.py/test_connection_only")
                    await client.send_message(
                        NOTIFICATION_TELEGRAM_ID, 
                        "✅ Connection test successful! The Memecoin Signal Bot is connected and ready."
                    )
                    logger.info("Test message sent successfully")
                except Exception as msg_err:
                    logger.error(f"Failed to send test message: {msg_err}")
        else:
            logger.info("Authentication status: NOT AUTHORIZED ✗")
            logger.info("The bot is not authenticated yet.")
            logger.info("Please note: authentication requires interactive verification.")
        
    except Exception as e:
        logger.error(f"Error testing connection: {e}")
    finally:
        # Always disconnect properly
        if client and client.is_connected():
            await client.disconnect()

if __name__ == "__main__":
    asyncio.run(test_connection_only())