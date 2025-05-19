#!/usr/bin/env python3
"""
Send a direct signal to Telegram channel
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
logger = logging.getLogger("send_direct_signal")

# Telegram credentials from environment variables
API_ID = os.environ.get("TELEGRAM_API_ID")
API_HASH = os.environ.get("TELEGRAM_API_HASH")
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHANNEL_ID = "coincatcheraibot"  # Channel username without @

async def send_time_token():
    """Send TIME token signal directly to the Telegram channel"""
    
    logger.info(f"Initializing Telegram client with channel ID={CHANNEL_ID}")
    
    # Create the client and connect
    client = TelegramClient('signal_bot_session', API_ID, API_HASH)
    await client.start(bot_token=BOT_TOKEN)
    
    # Check if the client is connected
    if await client.is_user_authorized():
        logger.info("Bot is authorized")
    else:
        logger.error("Bot is not authorized")
        return
    
    # TIME token - early stage
    message = """
🚀 *BUY SIGNAL: TIME* 🚀

💵 Market Cap: $80,291
⏱ Age: 2.2 hours
📊 5-min Volume: $5,401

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
        logger.info("TIME token signal sent successfully")
        
        # Wait a bit before sending next signal
        await asyncio.sleep(5)
        
        # FAIR token - very early stage with higher volume
        message = """
🚀 *BUY SIGNAL: FAIR* 🚀

💵 Market Cap: $219,201
⏱ Age: 0.3 hours
📊 5-min Volume: $7,647

📈 *Price Targets:*
• Min Target: $438,000 (+100%)
• Mid Target: $876,000 (+300%)
• Max Target: $1,752,000 (+700%)

🧠 *Bot Confidence: 88%*

📝 *Analysis:*
• Just launched token with exceptional volume
• Strong upward price momentum
• High engagement rate in social media
• Trending among Solana communities

🔒 *Security Check:*
• Honeypot: ✅ No
• Owner Concentration: 15.2%

⚠️ *Risk Level: ⚫⚫⚫⚫⚪*

📊 [Chart](https://birdeye.so/token/5nHqoAxRVMey7zVdy96S3nfusk54H5f1HCPgfdSfqNmA?chain=solana)
"""
        
        await client.send_message(
            CHANNEL_ID,
            message,
            parse_mode='md'
        )
        logger.info("FAIR token signal sent successfully")
        
        # Wait a bit before sending next signal
        await asyncio.sleep(5)
        
        # DOPAMINE token - small cap with high volume
        message = """
💥 *NEW MEMECOIN OPPORTUNITY DETECTED: DOPAMINE* 💥

💵 Market Cap: $97,854
⏱ Age: 21.9 hours
📊 5-min Volume: $1,247

📈 *Price Targets:*
• Min Target: $195,000 (+100%)
• Mid Target: $489,000 (+400%)
• Max Target: $978,000 (+900%)

🧠 *Bot Confidence: 93%*

📝 *Analysis:*
• High volume-to-market cap ratio (4x daily)
• Strong social sentiment score (76/100)
• Overall positive market sentiment
• Gaining traction in social media

⚠️ *Risk Level: ⚫⚫⚫⚪⚪*

📊 [Chart](https://birdeye.so/token/47ALSR8TTgb3QxFmRnHwbHmsfB6zDGELitrsF2Hxpump?chain=solana)
"""
        
        await client.send_message(
            CHANNEL_ID,
            message,
            parse_mode='md'
        )
        logger.info("DOPAMINE token signal sent successfully")
        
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
    await send_time_token()

if __name__ == "__main__":
    asyncio.run(main())