#!/usr/bin/env python3
"""
Direct signal sample for Telegram
Sends a direct signal to the Telegram channel
"""

import os
import asyncio
import logging
from telethon import TelegramClient
from telethon.errors import FloodWaitError, ChatAdminRequiredError

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("direct_signal_sample")

# Telegram credentials from environment variables
API_ID = os.environ.get("TELEGRAM_API_ID")
API_HASH = os.environ.get("TELEGRAM_API_HASH")
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHANNEL_ID = "-1002560466410"  # Your channel ID

async def send_sample_signal():
    """Send a sample signal directly to the Telegram channel"""
    
    logger.info(f"Initializing Telegram client with API_ID={API_ID} and channel ID={CHANNEL_ID}")
    
    # Create the client and connect
    client = TelegramClient('signal_bot_session', API_ID, API_HASH)
    await client.start(bot_token=BOT_TOKEN)
    
    # Check if the client is connected
    if await client.is_user_authorized():
        logger.info("Bot is authorized")
    else:
        logger.error("Bot is not authorized")
        return
    
    # Format a sample signal message
    message = """
🚀 *BUY SIGNAL: TIME* 🚀

💵 Market Cap: $80,291
⏱ Age: 1.9 hours
📊 5-min Volume: $4,668

📈 *Price Targets:*
• Min Target: $140,000 (+74%)
• Mid Target: $280,000 (+249%)
• Max Target: $480,000 (+498%)

🧠 *Bot Confidence: 80%*

📝 *Analysis:*
• Very new token with strong initial volume
• Gaining traction in social media
• Positive price action forming
• Overall positive market sentiment

🔒 *Security Check:*
• Honeypot: ✅ No
• Owner Concentration: 18.4%

⚠️ *Risk Level: ⚫⚫⚫⚪⚪*

📊 [Chart](https://birdeye.so/token/5bRJ6mHSTmb6XHy9m7J9DAYyAYdzjDS4Fuo22ScEpump?chain=solana)
"""
    
    try:
        # Send the message
        await client.send_message(
            CHANNEL_ID,
            message,
            parse_mode='md'
        )
        logger.info("Sample signal sent successfully")
    except FloodWaitError as e:
        logger.error(f"Flood wait error: Need to wait {e.seconds} seconds")
    except ChatAdminRequiredError:
        logger.error("Bot needs to be an admin of the channel")
    except Exception as e:
        logger.error(f"Error sending message: {str(e)}")
    finally:
        # Disconnect the client
        await client.disconnect()

async def main():
    """Main function"""
    await send_sample_signal()

if __name__ == "__main__":
    asyncio.run(main())