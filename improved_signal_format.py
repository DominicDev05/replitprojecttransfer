#!/usr/bin/env python3
"""
Improved Signal Format

This module implements an improved signal format that matches the example
provided by the user.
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
logger = logging.getLogger("improved_signal_format")

# Telegram credentials from environment variables
API_ID = os.environ.get("TELEGRAM_API_ID")
API_HASH = os.environ.get("TELEGRAM_API_HASH")
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHANNEL_ID = "coincatcheraibot"  # Channel username without @

async def send_improved_signal(token_name, token_symbol, token_address, token_price, 
                        market_cap, volume_5m, age_hours, confidence,
                        social_presence=True, momentum=True, target_min_multiple=5.6,
                        target_max_multiple=19.9):
    """
    Send a signal with improved formatting matching the example
    """
    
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
    
    # Format entry and target prices based on market cap
    min_target = int(market_cap * target_min_multiple)
    max_target = int(market_cap * target_max_multiple)
    
    # Format risk level based on confidence
    if confidence >= 90:
        risk_level = "🔴🔴⚪⚪⚪"  # Lower risk (higher confidence)
    elif confidence >= 80:
        risk_level = "🔴🔴🔴⚪⚪"  # Medium risk
    else:
        risk_level = "🔴🔴🔴🔴⚪"  # Higher risk (lower confidence)
    
    # Build bullish analysis points
    bullish_points = []
    if age_hours < 1:
        bullish_points.append("• Fresh launch with momentum")
    else:
        bullish_points.append("• Recent launch with momentum")
    
    if social_presence:
        bullish_points.append("• Strong social media presence")
    
    if market_cap < 500000:
        bullish_points.append("• Low cap with good volume")
    else:
        bullish_points.append("• Good volume relative to market cap")
    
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
        logger.info(f"Signal for {token_symbol} sent successfully with improved format")
    except FloodWaitError as e:
        logger.error(f"Flood wait error: Need to wait {e.seconds} seconds")
    except ChatAdminRequiredError:
        logger.error("Bot needs to be an admin of the channel")
    except Exception as e:
        logger.error(f"Error sending message: {str(e)}")
    finally:
        # Disconnect the client
        await client.disconnect()

async def send_sample_token():
    """Send a sample token using the improved format"""
    await send_improved_signal(
        token_name="UTILITY COIN",
        token_symbol="UTILITY",
        token_address="LEgvH6btkEA0jyVSzcdtya82HABMtfbBVfCxhw7dsPePZ",
        token_price=0.000023,  # Not used in display, but kept for future
        market_cap=415731,
        volume_5m=7011,
        age_hours=0.4,
        confidence=93.0,
        target_min_multiple=5.6,
        target_max_multiple=19.9
    )

async def main():
    """Main function"""
    await send_sample_token()

if __name__ == "__main__":
    asyncio.run(main())