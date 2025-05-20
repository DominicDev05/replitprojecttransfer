#!/usr/bin/env python3
"""
This script sends a test memecoin signal to your Telegram channel.
It uses the python-telegram-bot library with the correct channel ID.
"""

import os
import asyncio
import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Get credentials from environment
BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')
CHANNEL_ID = os.environ.get('TELEGRAM_CHANNEL_ID')

async def send_test_signal():
    """
    Send a test signal to the Telegram channel
    """
    try:
        # We're importing here to handle import errors gracefully
        from telegram import Bot
        from telegram.error import TelegramError
        from telegram.constants import ParseMode
        
        # Verify credentials
        if not BOT_TOKEN:
            logger.error("TELEGRAM_BOT_TOKEN is not set in environment variables")
            return False
            
        if not CHANNEL_ID:
            logger.error("TELEGRAM_CHANNEL_ID is not set in environment variables")
            return False
            
        logger.info(f"Using channel ID: {CHANNEL_ID}")
        
        # Signal data for LOA token
        signal = {
            "symbol": "LOA",
            "name": "League of Ancients",
            "address": "LoAFSZVVQwMCkzKZQmMrAW3rBt7AjR9njGZwixnzqBB",
            "market_cap": 3500000,
            "age_hours": 8.0,
            "volume_5m": 7500,
            "risk_level": "medium",
            "confidence_score": 80,
            "social_score": 85
        }
        
        # Calculate target projections
        min_target_mc = signal["market_cap"] * 5  # 5x
        max_target_mc = signal["market_cap"] * 12  # 12x
        
        # Determine risk level display
        risk_level = signal.get("risk_level", "medium")
        if risk_level == "low":
            risk_display = "🔴🔴⚪⚪⚪ (2/5)"
        elif risk_level == "medium":
            risk_display = "🔴🔴🔴⚪⚪ (3/5)"
        else:
            risk_display = "🔴🔴🔴🔴⚪ (4/5)"
        
        # Create the formatted message
        message = f"""🚨 *NEW MEMECOIN OPPORTUNITY DETECTED\\!* 🚨

🪙 {signal['name']} \\(${signal['symbol']}\\)
└`{signal['address']}`

💎 Market Cap: ${signal['market_cap']:,.0f}
🕙 Created: {signal['age_hours']:.1f} hours ago
📈 5min Vol: ${signal['volume_5m']:,.0f}

🎯 *Market Cap Target*
Entry —> ${signal['market_cap']:,.0f}
Min\\. Target —> ${min_target_mc:,.0f} \\(5x\\)
Max\\. Target —> ${max_target_mc:,.0f} \\(12x\\)

🎲 *Probability Analysis:*
• Bot Confidence: {signal['confidence_score']}%

🤖 *Bullish Analysis:*
• Social Score: {signal['social_score']}%

⚠️ Risk Level: {risk_display}

🔄 *Take Profit Target:* \\+100%
🛑 *Stop Loss:* \\-10% with \\-0\\.5%/min rate

💰 [Buy on Raydium](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency={signal['address']})"""
        
        # Initialize bot and send message
        bot = Bot(token=BOT_TOKEN)
        
        # Check if the bot can access the channel
        logger.info("Checking channel access...")
        try:
            # First try to send a simple message to check access
            await bot.send_message(
                chat_id=CHANNEL_ID,
                text="🤖 Signal Bot is testing connection...",
                disable_notification=True
            )
            logger.info("Channel access confirmed!")
        except TelegramError as e:
            logger.error(f"Failed to access channel: {e}")
            logger.info("Make sure the bot is added to the channel as an admin with posting privileges")
            return False
        
        # Send the actual signal
        logger.info("Sending signal message...")
        await bot.send_message(
            chat_id=CHANNEL_ID,
            text=message,
            parse_mode=ParseMode.MARKDOWN_V2,
            disable_web_page_preview=True
        )
        
        logger.info("Signal message sent successfully!")
        return True
        
    except ImportError as e:
        logger.error(f"Error importing Telegram modules: {e}")
        logger.info("Make sure python-telegram-bot is properly installed")
        return False
    except Exception as e:
        logger.error(f"Error sending signal: {e}")
        return False

if __name__ == "__main__":
    asyncio.run(send_test_signal())