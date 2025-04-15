"""
Telegram Session Setup

This script helps set up a Telegram session with a one-time verification code
or environment variable.

After running this script once, all other scripts will be able to use the
saved session without requiring verification codes.
"""

import os
import asyncio
import logging
from telethon import TelegramClient, errors

# Get environment variables
from config import (
    TELEGRAM_API_ID, 
    TELEGRAM_API_HASH, 
    TELEGRAM_PHONE
)

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Session name to use
SESSION_NAME = "memecoin_signal_bot"

async def setup_session():
    """Set up Telegram session"""
    try:
        logger.info(f"Setting up Telegram session with API ID: {TELEGRAM_API_ID}")
        
        # Create client with session name
        client = TelegramClient(SESSION_NAME, TELEGRAM_API_ID, TELEGRAM_API_HASH)
        
        # Connect to Telegram
        await client.connect()
        logger.info("Connected to Telegram servers")
        
        # If already authorized, we're done
        if await client.is_user_authorized():
            logger.info("Already authorized. Session is ready to use!")
            await client.disconnect()
            logger.info("Disconnected from Telegram")
            logger.info("\n--------------------------------------------------")
            logger.info("SESSION SETUP COMPLETE")
            logger.info("--------------------------------------------------")
            logger.info(f"Session file '{SESSION_NAME}.session' has been created")
            logger.info("You can now use this session for automated access without verification codes")
            logger.info("To use this session, make sure your scripts use the same session name:")
            logger.info(f"client = TelegramClient('{SESSION_NAME}', api_id, api_hash)")
            logger.info("--------------------------------------------------")
            return True
            
        # Not authorized, send code request
        logger.info(f"Not authorized. Sending code to {TELEGRAM_PHONE}")
        
        try:
            # Try to get verification code from environment variable first
            tg_code = os.environ.get("TELEGRAM_CODE")
            
            if not tg_code:
                # Send code to device
                await client.send_code_request(TELEGRAM_PHONE)
                tg_code = input("Enter the code you received on Telegram: ")
                
            # Sign in with the code
            await client.sign_in(TELEGRAM_PHONE, tg_code)
            
            logger.info("Successfully authenticated with Telegram!")
            
        except errors.SessionPasswordNeededError:
            # 2FA is enabled, need password
            password = os.environ.get("TELEGRAM_2FA") or input("Enter your 2FA password: ")
            await client.sign_in(password=password)
            logger.info("Successfully authenticated with 2FA!")
            
        except Exception as e:
            logger.error(f"Error during sign in: {e}")
            await client.disconnect()
            logger.info("Disconnected from Telegram")
            return False
            
        # Disconnect and finish
        await client.disconnect()
        logger.info("Disconnected from Telegram")
        logger.info("\n--------------------------------------------------")
        logger.info("SESSION SETUP COMPLETE")
        logger.info("--------------------------------------------------")
        logger.info(f"Session file '{SESSION_NAME}.session' has been created")
        logger.info("You can now use this session for automated access without verification codes")
        logger.info("To use this session, make sure your scripts use the same session name:")
        logger.info(f"client = TelegramClient('{SESSION_NAME}', api_id, api_hash)")
        logger.info("--------------------------------------------------")
        return True
        
    except Exception as e:
        logger.error(f"Error setting up session: {e}")
        return False

if __name__ == "__main__":
    asyncio.run(setup_session())