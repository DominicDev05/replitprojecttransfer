"""
Telegram Authentication Handler

This module provides an interface for handling Telegram authentication with 
support for verification code input.
"""

import os
import logging
import asyncio
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError, PhoneNumberInvalidError
from telethon.errors.rpcerrorlist import ApiIdInvalidError
from config import TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_PHONE

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class TelegramAuth:
    """Class for handling Telegram authentication with code verification"""
    
    def __init__(self, session_name="telegram_auth"):
        """
        Initialize the TelegramAuth instance
        
        Parameters:
        - session_name: Name for the Telethon session file
        """
        self.session_name = session_name
        self.client = TelegramClient(
            session_name, 
            TELEGRAM_API_ID, 
            TELEGRAM_API_HASH
        )
        self.authorized = False
        
    async def get_verification_code(self):
        """
        Get the verification code from the user via console input
        
        Returns:
        - str: The verification code entered by the user
        """
        return input("Please enter the Telegram verification code sent to your phone: ")
        
    async def authenticate(self):
        """
        Authenticate with Telegram API
        
        Returns:
        - bool: True if authentication was successful, False otherwise
        """
        try:
            logger.info(f"Starting authentication process with phone {TELEGRAM_PHONE}")
            
            # Define code callback for verification code
            async def code_callback():
                return await self.get_verification_code()
            
            # Start the client with our phone number
            await self.client.start(
                phone=TELEGRAM_PHONE,
                code_callback=code_callback
            )
            
            # Check if we're logged in
            if await self.client.is_user_authorized():
                logger.info("Successfully authenticated with Telegram")
                self.authorized = True
                return True
            else:
                logger.error("Authentication failed")
                return False
                
        except ApiIdInvalidError:
            logger.error("API ID/Hash combination is invalid. Please check your configuration.")
            return False
        except PhoneNumberInvalidError:
            logger.error(f"Phone number {TELEGRAM_PHONE} is invalid. Please check your configuration.")
            return False
        except SessionPasswordNeededError:
            logger.error("Two-factor authentication is enabled. Password handling not implemented.")
            return False
        except Exception as e:
            logger.error(f"Error during authentication: {e}", exc_info=True)
            return False
            
    async def disconnect(self):
        """Disconnect the client"""
        if self.client.is_connected():
            await self.client.disconnect()
            logger.info("Disconnected from Telegram")
            
    async def get_client(self):
        """
        Get an authorized client
        
        Returns:
        - TelegramClient: Authorized client if authentication was successful, None otherwise
        """
        if not self.authorized:
            success = await self.authenticate()
            if not success:
                return None
                
        return self.client
        
    async def get_channel_messages(self, channel_username, limit=1000):
        """
        Get messages from a channel
        
        Parameters:
        - channel_username: Username of the channel
        - limit: Maximum number of messages to retrieve
        
        Returns:
        - list: List of messages if successful, empty list otherwise
        """
        client = await self.get_client()
        if not client:
            return []
            
        try:
            # Get the channel entity
            channel = await client.get_entity(channel_username)
            logger.info(f"Found channel: {channel.title if hasattr(channel, 'title') else channel_username}")
            
            # Get messages
            messages = await client.get_messages(channel, limit=limit)
            logger.info(f"Retrieved {len(messages)} messages from {channel_username}")
            
            return messages
            
        except Exception as e:
            logger.error(f"Error retrieving messages from {channel_username}: {e}", exc_info=True)
            return []
            
async def get_historical_messages(channel_username, limit=1000, session_name="history_analyzer"):
    """
    Helper function to get historical messages from a channel
    
    Parameters:
    - channel_username: Username of the channel
    - limit: Maximum number of messages to retrieve
    - session_name: Name for the Telethon session
    
    Returns:
    - list: List of messages if successful, empty list otherwise
    """
    auth = TelegramAuth(session_name)
    messages = await auth.get_channel_messages(channel_username, limit)
    await auth.disconnect()
    return messages