"""
Telegram Session Setup

This script helps create a persistent Telegram session that can be reused
without requiring authentication codes in the future.

Usage:
1. Run this script once: python telegram_session_setup.py
2. Enter the verification code when prompted (sent to your phone)
3. The session file will be created and saved for future use
"""

import asyncio
import logging
import os
from telethon import TelegramClient, events
from telethon.errors import SessionPasswordNeededError
from config import TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_PHONE, TARGET_CHANNEL

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Session file name
SESSION_NAME = "memecoin_signal_bot"

async def setup_session():
    """Set up a persistent Telegram session"""
    try:
        logger.info(f"Setting up Telegram session with API ID: {TELEGRAM_API_ID}")
        
        # Create the client with API credentials
        client = TelegramClient(SESSION_NAME, TELEGRAM_API_ID, TELEGRAM_API_HASH)
        
        # Connect to Telegram servers
        await client.connect()
        logger.info("Connected to Telegram servers")
        
        # Check if we're already authorized
        if await client.is_user_authorized():
            logger.info("Already authorized, no need for verification code")
            logger.info(f"Session saved as {SESSION_NAME}.session")
            
            # Test channel access
            try:
                channel = await client.get_entity(TARGET_CHANNEL)
                logger.info(f"Successfully accessed channel: {channel.title}")
                
                # Get a sample message to verify access
                messages = await client.get_messages(channel, limit=1)
                if messages:
                    logger.info("Successfully retrieved messages from channel")
                    logger.info(f"Sample message: {messages[0].text[:100]}...")
                else:
                    logger.warning("No messages found in channel")
            except Exception as e:
                logger.error(f"Error accessing channel: {e}")
                
        else:
            logger.info(f"Not authorized. Sending code to {TELEGRAM_PHONE}")
            # Send code request to the phone number
            await client.send_code_request(TELEGRAM_PHONE)
            
            try:
                # Get the verification code from user input
                verification_code = input("Enter the code you received on Telegram: ")
                
                # Sign in with the code
                await client.sign_in(TELEGRAM_PHONE, verification_code)
                
                logger.info("Successfully signed in!")
                logger.info(f"Session saved as {SESSION_NAME}.session")
                
                # Test channel access
                try:
                    channel = await client.get_entity(TARGET_CHANNEL)
                    logger.info(f"Successfully accessed channel: {channel.title}")
                    
                    # Get a sample message to verify access
                    messages = await client.get_messages(channel, limit=1)
                    if messages:
                        logger.info("Successfully retrieved messages from channel")
                        logger.info(f"Sample message: {messages[0].text[:100]}...")
                    else:
                        logger.warning("No messages found in channel")
                except Exception as e:
                    logger.error(f"Error accessing channel: {e}")
                    
            except SessionPasswordNeededError:
                logger.error("Two-factor authentication is enabled")
                password = input("Enter your 2FA password: ")
                await client.sign_in(password=password)
                logger.info("Successfully signed in with 2FA!")
                
            except Exception as e:
                logger.error(f"Error during sign in: {e}")
                
        # Disconnect when done
        await client.disconnect()
        logger.info("Disconnected from Telegram")
        
        # Provide info on usage
        logger.info("\n" + "-"*50)
        logger.info("SESSION SETUP COMPLETE")
        logger.info("-"*50)
        logger.info(f"Session file '{SESSION_NAME}.session' has been created")
        logger.info("You can now use this session for automated access without verification codes")
        logger.info("To use this session, make sure your scripts use the same session name:")
        logger.info(f"client = TelegramClient('{SESSION_NAME}', api_id, api_hash)")
        logger.info("-"*50)
        
    except Exception as e:
        logger.error(f"Unexpected error during session setup: {e}", exc_info=True)

if __name__ == "__main__":
    # Run the async function
    asyncio.run(setup_session())