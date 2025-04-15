"""
Telegram Authentication with Environment Variables

This script authenticates with Telegram using a verification code from 
an environment variable rather than interactive input.

USAGE:
1. Set the environment variable TELEGRAM_CODE with your code:
   export TELEGRAM_CODE="12345"
   
2. Run this script:
   python telegram_auth_env.py
   
The script will use the code from the environment variable to authenticate
and create a persistent session.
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

async def auth_with_env_code():
    """Authenticate with Telegram using code from environment variable"""
    try:
        logger.info(f"Setting up Telegram session with API ID: {TELEGRAM_API_ID}")
        
        # Get verification code from environment variable
        verification_code = os.environ.get("TELEGRAM_CODE")
        
        if not verification_code:
            logger.error("TELEGRAM_CODE environment variable not set.")
            logger.error("Please set the TELEGRAM_CODE environment variable with your verification code.")
            logger.error("Example: export TELEGRAM_CODE='12345'")
            return False
            
        logger.info(f"Using verification code from environment variable: {verification_code}")
        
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
            logger.info(f"Session file '{SESSION_NAME}.session' is already configured")
            logger.info("--------------------------------------------------")
            return True
        
        # Not authorized, need to log in
        try:
            # Send the code request first
            await client.send_code_request(TELEGRAM_PHONE)
            logger.info(f"Code request sent to {TELEGRAM_PHONE}")
            
            # Sign in with the code from environment variable
            await client.sign_in(TELEGRAM_PHONE, verification_code)
            
            # Check if logged in successfully
            if await client.is_user_authorized():
                logger.info("Authentication successful!")
                
                # Now we can disconnect
                await client.disconnect()
                logger.info("Disconnected from Telegram")
                
                logger.info("\n--------------------------------------------------")
                logger.info("SESSION SETUP COMPLETE")
                logger.info("--------------------------------------------------")
                logger.info(f"Session file '{SESSION_NAME}.session' has been created")
                logger.info("You can now use this session for automated access without verification codes")
                logger.info("--------------------------------------------------")
                return True
            else:
                logger.error("Failed to authenticate for unknown reasons")
                await client.disconnect()
                return False
                
        except errors.SessionPasswordNeededError:
            # 2FA is enabled, need password
            password = os.environ.get("TELEGRAM_2FA")
            
            if not password:
                logger.error("2FA password required but TELEGRAM_2FA environment variable not set")
                await client.disconnect()
                return False
                
            # Sign in with 2FA password
            await client.sign_in(password=password)
            logger.info("Successfully authenticated with 2FA!")
            
            # Now we can disconnect
            await client.disconnect()
            logger.info("Disconnected from Telegram")
            
            logger.info("\n--------------------------------------------------")
            logger.info("SESSION SETUP COMPLETE")
            logger.info("--------------------------------------------------")
            logger.info(f"Session file '{SESSION_NAME}.session' has been created")
            logger.info("You can now use this session for automated access without verification codes")
            logger.info("--------------------------------------------------")
            return True
            
        except Exception as e:
            logger.error(f"Error during sign in: {e}")
            await client.disconnect()
            logger.info("Disconnected from Telegram")
            return False
            
    except Exception as e:
        logger.error(f"Error setting up session: {e}")
        return False

if __name__ == "__main__":
    success = asyncio.run(auth_with_env_code())
    if success:
        logger.info("Authentication completed successfully")
    else:
        logger.error("Authentication failed")