#!/usr/bin/env python3
"""
Simple script to send a Telegram message with the memecoin signal format.
This directly uses python-telegram-bot to send the LOA signal to your channel.
"""

import os
import logging
import json
from dotenv import load_dotenv
from telegram.ext import Application
from telegram.bot import Bot

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

# Get Telegram bot token and channel ID
BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')
CHANNEL_ID = os.environ.get('TELEGRAM_CHANNEL_ID')

async def send_signal():
    """Send a sample signal to the Telegram channel"""
    if not BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN is not set in .env file")
        return
    
    if not CHANNEL_ID:
        logger.error("TELEGRAM_CHANNEL_ID is not set in .env file")
        return
    
    logger.info(f"Using BOT_TOKEN: {BOT_TOKEN[:6]}...{BOT_TOKEN[-5:]}")
    logger.info(f"Using CHANNEL_ID: {CHANNEL_ID}")
    
    try:
        # Create bot instance
        bot = Bot(token=BOT_TOKEN)
        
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
        
        # Format message
        message = f"""🚨 *NEW MEMECOIN OPPORTUNITY DETECTED!* 🚨

🪙 {signal['name']} (${signal['symbol']})
└`{signal['address']}`

💎 Market Cap: ${signal['market_cap']:,.0f}
🕙 Created: {signal['age_hours']:.1f} hours ago
📈 5min Vol: ${signal['volume_5m']:,.0f}

🎯 *Market Cap Target*
Entry —> ${signal['market_cap']:,.0f}
Min. Target —> ${min_target_mc:,.0f} (5x)
Max. Target —> ${max_target_mc:,.0f} (12x)

🎲 *Probability Analysis:*
• Bot Confidence: {signal['confidence_score']}%

🤖 *Bullish Analysis:*
• Social Score: {signal['social_score']}%

⚠️ Risk Level: {risk_display}

🔄 *Take Profit Target:* +100%
🛑 *Stop Loss:* -10% with -0.5%/min rate

💰 [Buy on Raydium](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency={signal['address']})"""
        
        # Send message
        logger.info("Sending message to Telegram channel...")
        await bot.send_message(
            chat_id=CHANNEL_ID,
            text=message,
            parse_mode="Markdown",
            disable_web_page_preview=True
        )
        
        logger.info("Message sent successfully!")
        return True
    
    except Exception as e:
        logger.error(f"Error sending message: {e}")
        return False

if __name__ == "__main__":
    import asyncio
    asyncio.run(send_signal())