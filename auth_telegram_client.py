"""
Authenticate Telegram Client

This script authenticates with Telegram using the API ID and hash.
It creates a persistent session file that can be used by the bot.
"""

import os
import sys
import logging
import asyncio
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError
from config import TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_PHONE

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("auth_telegram.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("auth_telegram")

# Persistent session name
SESSION_NAME = "memecoin_signal_bot"

async def authenticate():
    """Authenticate with Telegram"""
    try:
        # Initialize client
        client = TelegramClient(SESSION_NAME, TELEGRAM_API_ID, TELEGRAM_API_HASH)
        
        # Connect to Telegram
        await client.connect()
        logger.info("Connected to Telegram")
        
        # Check if already authorized
        if await client.is_user_authorized():
            logger.info("Already authenticated")
            await client.disconnect()
            return True
        
        # Start authorization process
        logger.info(f"Starting authentication process with phone: {TELEGRAM_PHONE}")
        await client.send_code_request(TELEGRAM_PHONE)
        
        # Print instructions
        print("\n======================================")
        print("A verification code has been sent to your phone.")
        print("Please enter the code below.")
        print("======================================\n")
        
        # Get verification code from user
        verification_code = input("Enter the verification code: ")
        
        # Sign in with the code
        try:
            await client.sign_in(TELEGRAM_PHONE, verification_code)
        except SessionPasswordNeededError:
            # 2FA is enabled
            print("\n======================================")
            print("Two-factor authentication is enabled.")
            print("Please enter your password below.")
            print("======================================\n")
            
            password = input("Enter your 2FA password: ")
            await client.sign_in(password=password)
        
        # Check if authentication was successful
        if await client.is_user_authorized():
            logger.info("Authentication successful")
            print("\n✅ Authentication successful!")
            print(f"Session saved as {SESSION_NAME}")
            print("You can now use the Telegram client for sending messages.")
        else:
            logger.error("Authentication failed")
            print("\n❌ Authentication failed!")
            
        # Disconnect
        await client.disconnect()
        
    except Exception as e:
        logger.error(f"Error authenticating: {e}", exc_info=True)
        print(f"\n❌ Error: {e}")
        return False
        
    return True

if __name__ == "__main__":
    asyncio.run(authenticate())