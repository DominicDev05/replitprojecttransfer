"""
One-Time Telegram Authentication

This script helps set up a Telegram session with a one-time verification code.
After running this script once, all other scripts will be able to use the
saved session without requiring verification codes.

INSTRUCTIONS:
1. Run this script: python auth_telegram_once.py
2. You'll receive a verification code on your Telegram app
3. Enter the code when prompted
4. The session will be saved for future use without verification
"""

import asyncio
import logging
from telethon import TelegramClient
from config import TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_PHONE

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Persistent session name
SESSION_NAME = "memecoin_signal_bot"

async def authenticate_once():
    """
    Authenticate with Telegram using a verification code once
    and save the session for future use
    """
    try:
        logger.info("="*80)
        logger.info("TELEGRAM ONE-TIME AUTHENTICATION")
        logger.info("="*80)
        logger.info(f"Using API ID: {TELEGRAM_API_ID}")
        logger.info(f"Phone number: {TELEGRAM_PHONE}")
        logger.info(f"Session name: {SESSION_NAME}")
        logger.info("="*80)
        
        # Create client
        client = TelegramClient(SESSION_NAME, TELEGRAM_API_ID, TELEGRAM_API_HASH)
        
        # Connect
        await client.connect()
        
        # Check if already authorized
        if await client.is_user_authorized():
            logger.info("You're already authenticated!")
            logger.info("This session can be used by other scripts without requiring verification codes.")
            await client.disconnect()
            return
            
        # Not authorized, need to authenticate
        logger.info("Sending verification code to your Telegram account...")
        await client.send_code_request(TELEGRAM_PHONE)
        
        # Get verification code from user
        code = input("Enter the verification code you received on Telegram: ")
        
        # Sign in
        await client.sign_in(TELEGRAM_PHONE, code)
        
        # Check if successful
        if await client.is_user_authorized():
            logger.info("="*80)
            logger.info("AUTHENTICATION SUCCESSFUL!")
            logger.info("="*80)
            logger.info(f"Session saved as {SESSION_NAME}.session")
            logger.info("You can now use other scripts without verification codes")
            logger.info("="*80)
        else:
            logger.error("Authentication failed. Please try again.")
            
        # Disconnect
        await client.disconnect()
        
    except Exception as e:
        logger.error(f"Error during authentication: {e}")

if __name__ == "__main__":
    asyncio.run(authenticate_once())