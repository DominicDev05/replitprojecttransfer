#!/usr/bin/env python3
"""
Test Telegram Integration

This script tests the Telegram bot integration by sending a test message to the specified channel.
"""
import os
import sys
import logging
import argparse
import asyncio
from telethon import TelegramClient, errors
from datetime import datetime

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Telegram API credentials
API_ID = os.environ.get("TELEGRAM_API_ID")
API_HASH = os.environ.get("TELEGRAM_API_HASH")
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")

async def send_test_message(channel):
    """
    Send a test message to the specified channel
    
    Args:
        channel: Channel username (with @ prefix)
    """
    # Check if we have credentials
    if not API_ID or not API_HASH or not BOT_TOKEN:
        logger.error("Missing Telegram API credentials. Please set TELEGRAM_API_ID, TELEGRAM_API_HASH, and TELEGRAM_BOT_TOKEN environment variables.")
        return False
    
    try:
        # Create client
        client = TelegramClient('test_telegram_integration', int(API_ID), API_HASH)
        
        # Start client
        await client.start(bot_token=BOT_TOKEN)
        logger.info(f"Successfully connected to Telegram API")

        # Format test message
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        test_message = f"""🧪 **TELEGRAM INTEGRATION TEST** 🧪

✅ Bot is properly connected to the channel
✅ Message formatting is working correctly
✅ Signal delivery system is operational

🕐 Test completed at: {current_time}

🔍 Next steps: The system will now start sending real token signals as they are discovered."""

        # Send message
        await client.send_message(channel, test_message)
        logger.info(f"Test message sent to {channel}")
        
        # Disconnect
        await client.disconnect()
        return True
    
    except errors.FloodWaitError as e:
        logger.error(f"Rate limit exceeded. Need to wait {e.seconds} seconds.")
        return False
    except errors.ChatAdminRequiredError:
        logger.error(f"The bot is not an admin in the channel {channel}")
        return False
    except errors.ChannelPrivateError:
        logger.error(f"The bot does not have access to the channel {channel}")
        return False
    except Exception as e:
        logger.error(f"Error sending message: {str(e)}")
        return False

def main():
    """Main function"""
    parser = argparse.ArgumentParser(description="Test Telegram bot integration")
    parser.add_argument("--channel", type=str, default="@CoinCatcherBot", help="Telegram channel username (with @ prefix)")
    args = parser.parse_args()
    
    # Run the test
    success = asyncio.run(send_test_message(args.channel))
    
    # Exit with appropriate code
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()