#!/usr/bin/env python3
"""
Send a Woolly token signal with improved format
"""

import os
import asyncio
import logging
from telethon import TelegramClient
from telethon.errors import FloodWaitError, ChatAdminRequiredError
from telethon import Button

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("woolly_signal")

# Telegram credentials from environment variables
API_ID = os.environ.get("TELEGRAM_API_ID")
API_HASH = os.environ.get("TELEGRAM_API_HASH")
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHANNEL_ID = "coincatcheraibot"  # Channel username without @

async def send_woolly_signal():
    """Send Woolly token signal with improved format"""
    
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
    
    # Woolly token data extracted from logs
    token_name = "New X Crypto Account"
    token_symbol = "WOOLLY"
    token_address = "47CsNM9ySEK4RMZDQij5vDJ7hnHR9D8M25q7yfPppump"
    market_cap = 1262115
    volume_5m = 2143
    age_hours = 64.2
    confidence = 89.5
    
    # Calculate target prices based on market cap
    target_min_multiple = 3.2  # Lower multiple due to higher market cap
    target_max_multiple = 9.5  # Lower max multiple due to token age > 48h
    
    min_target = int(market_cap * target_min_multiple)
    max_target = int(market_cap * target_max_multiple)
    
    # Risk level based on confidence and age
    risk_level = "🔴🔴⚪⚪⚪"  # Lower risk due to established token
    
    # Build bullish analysis points - customized for this token
    bullish_points = [
        "• X-related token with strong momentum",
        "• Strong social media presence",
        "• Consistent volume for over 2 days"
    ]
    
    # Format the message with emojis and exact formatting
    message = f"""🔥 NEW MEMECOIN OPPORTUNITY DETECTED! 🔥

🪙 {token_name} (${token_symbol})
{token_address}

💎 Market Cap: ${market_cap:,}
🕒 Created: {age_hours:.1f} hours ago
📈 5min Vol: ${volume_5m:,}

🎯 Market Cap Target
Entry —> ${market_cap:,}
Min. Target —> ${min_target:,} ({target_min_multiple}x)
Max. Target —> ${max_target:,} ({target_max_multiple}x)

🧠 Probability Analysis:
• Bot Confidence: {confidence:.1f}%

📊 Bullish Analysis:
{chr(10).join(bullish_points)}

⚠️ Risk Level: {risk_level}"""
    
    # Create button for chart
    chart_button = Button.url("📈 Chart", f"https://birdeye.so/token/{token_address}?chain=solana")
    
    try:
        # Send the message with button
        await client.send_message(
            CHANNEL_ID,
            message,
            buttons=chart_button
        )
        logger.info(f"Woolly token signal sent successfully")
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
    await send_woolly_signal()

if __name__ == "__main__":
    asyncio.run(main())