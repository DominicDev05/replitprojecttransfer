#!/usr/bin/env python3
"""
Telegram Channel Sender

SECURITY WARNING: This legacy channel sender bypasses all signal security controls.
Only the unified_sender should be used for new signals.
"""
import os
import sys
import time
import logging
import argparse
import asyncio
from telethon import TelegramClient, functions, types
from telethon.errors import ChatAdminRequiredError, ChannelPrivateError

# SECURITY GUARD: Block unauthorized signal sending
if not os.environ.get("FORCE_LEGACY_SENDER") == "1":
    logging.error("🚫 BLOCKED_LEGACY_SENDER: start_telegram_channel_sender.py blocked for security")
    logging.error("🔒 All signals must go through unified_sender with SignalSecurityMonitor validation")
    logging.error("💡 Use FORCE_LEGACY_SENDER=1 only for emergency testing")
    
    # Block further execution
    import sys
    sys.exit("🚫 Legacy sender blocked - use unified_sender instead")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger(__name__)

# Telegram API credentials
API_ID = os.environ.get("TELEGRAM_API_ID")
API_HASH = os.environ.get("TELEGRAM_API_HASH")
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")

# Default target channel (if one exists, otherwise we'll create it)
DEFAULT_CHANNEL_NAME = "CoinCatcherSignals"

async def create_or_get_channel(client, channel_name):
    """
    Get or create a channel for the bot to post to
    
    Args:
        client: Telegram client instance
        channel_name: Name of the channel to create or get
        
    Returns:
        Channel entity
    """
    try:
        # Try to find channel by username first
        try:
            channel = await client.get_entity(f"@{channel_name}")
            logger.info(f"Found existing channel: @{channel_name}")
            return channel
        except Exception:
            # Channel doesn't exist by that username, let's check by title
            logger.info(f"Channel @{channel_name} not found, searching by title...")
            
        # Search for channels with this title that the bot is already admin of
        async for dialog in client.iter_dialogs():
            if dialog.is_channel and dialog.title == channel_name:
                logger.info(f"Found existing channel with title: {channel_name}")
                return dialog.entity
                
        # No channel found, so let's create one
        logger.info(f"No channel found, creating new channel: {channel_name}")
        result = await client(functions.channels.CreateChannelRequest(
            title=channel_name,
            about=f"Signals from the CoinCatcher trading system",
            megagroup=False  # This makes it a broadcast channel, not a supergroup
        ))
        
        # Get the channel entity
        channel = result.chats[0]
        
        # Try to set a username for the channel
        try:
            await client(functions.channels.UpdateUsernameRequest(
                channel=channel,
                username=channel_name
            ))
            logger.info(f"Channel username set to @{channel_name}")
        except Exception as e:
            logger.warning(f"Could not set channel username: {str(e)}")
            
        logger.info(f"Created new channel: {channel_name}")
        
        # Set the channel photo
        # (This is optional and requires a photo file)
        
        return channel
    except Exception as e:
        logger.error(f"Error creating/getting channel: {str(e)}")
        raise

async def send_welcome_message(client, channel):
    """
    Send a welcome message to the channel
    
    Args:
        client: Telegram client instance
        channel: Channel entity
    """
    try:
        welcome_message = """🚀 **CoinCatcher Signal Channel** 🚀

Welcome to the official CoinCatcher Signal Channel!

This channel provides real-time signals for promising Solana memecoins based on our automatic discovery system that:

✅ Finds new tokens less than 48 hours old
✅ Verifies security and liquidity metrics
✅ Analyzes market performance patterns
✅ Generates buy, sell and take-profit signals

**Signal Types**:
• 🚀 BUY - New token opportunity detected
• 💰 TAKE PROFIT - Price target reached 
• 🔴 SELL - Exit signal triggered

All signals are generated automatically and require your own research (DYOR) before trading.

Stay tuned for the latest signals!
"""
        await client.send_message(channel, welcome_message)
        logger.info("Welcome message sent to channel")
    except Exception as e:
        logger.error(f"Error sending welcome message: {str(e)}")

async def setup_channel():
    """
    Set up a channel for the bot to post to
    """
    try:
        # Create client
        client = TelegramClient('channel_setup', int(API_ID), API_HASH)
        
        # Start client
        await client.start(bot_token=BOT_TOKEN)
        logger.info("Connected to Telegram API")
        
        # Create or get channel
        channel = await create_or_get_channel(client, DEFAULT_CHANNEL_NAME)
        
        # Send welcome message
        await send_welcome_message(client, channel)
        
        # Print channel info
        if hasattr(channel, 'username') and channel.username:
            logger.info(f"Channel username: @{channel.username}")
            print(f"\nCONFIGURATION INFO:")
            print(f"Channel Username: @{channel.username}")
            print(f"Use this username in the CHANNEL_USERNAME variable in channel_signal_sender.py")
        else:
            logger.info(f"Channel ID: {channel.id}")
            print(f"\nCONFIGURATION INFO:")
            print(f"Channel ID: {channel.id}")
            print(f"Use this ID in the CHANNEL_USERNAME variable in channel_signal_sender.py")
        
        # Disconnect
        await client.disconnect()
        return True
    except Exception as e:
        logger.error(f"Error setting up channel: {str(e)}")
        return False

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Set up a Telegram channel for signal delivery")
    parser.add_argument("--channel", type=str, default=DEFAULT_CHANNEL_NAME, 
                        help="Channel name to create or use (without the @ symbol)")
    args = parser.parse_args()
    
    # Verify we have API credentials
    if not API_ID or not API_HASH or not BOT_TOKEN:
        logger.error("Missing Telegram API credentials. Please set TELEGRAM_API_ID, TELEGRAM_API_HASH, and TELEGRAM_BOT_TOKEN environment variables.")
        sys.exit(1)
    
    # Set up channel
    success = asyncio.run(setup_channel())
    
    # Exit with appropriate code
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()