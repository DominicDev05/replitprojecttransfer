#!/usr/bin/env python3
"""
Simplified Telegram Bot for Memecoin Signals

This script sends new memecoin signals to your Telegram channel.
It reads signal files from the signals directory and formats them into user-friendly messages.
"""

import os
import json
import time
import logging
import asyncio
from datetime import datetime
from typing import Dict, Any, List
import glob
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Import python-telegram-bot
import telegram
from telegram.constants import ParseMode

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("telegram_bot.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Get Telegram credentials from environment
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHANNEL_ID = os.environ.get("TELEGRAM_CHANNEL_ID")

class SimpleSignalBot:
    """
    Simplified Telegram bot for sending memecoin signals
    """
    
    def __init__(self):
        """Initialize the bot"""
        self.processed_files = set()
        self.bot = None
    
    async def initialize(self):
        """Initialize the Telegram bot"""
        if not BOT_TOKEN:
            logger.error("TELEGRAM_BOT_TOKEN environment variable is missing")
            return False
            
        if not CHANNEL_ID:
            logger.error("TELEGRAM_CHANNEL_ID environment variable is missing")
            return False
            
        try:
            self.bot = Bot(token=BOT_TOKEN)
            bot_info = await self.bot.get_me()
            logger.info(f"Bot initialized: {bot_info.first_name} (@{bot_info.username})")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize bot: {e}")
            return False
    
    async def format_and_send_signal(self, signal_data):
        """
        🚫 SECURITY DISABLED: This old signal sender bypassed volume manipulation checks
        All signals must now go through the bulletproof volume guard system.
        """
        logger.error("🚫 LEGACY SIGNAL SENDER BLOCKED: simplified_telegram_bot bypassed unified sender")
        logger.error("🚨 THIS IS THE SOURCE OF BROKEN FORMATTING: 'Bot Confidence: 0%' and '1.0596386575 hours ago'")
        logger.error("🚫 USE unified_sender.py INSTEAD")
        return False
        
        # OLD CODE DISABLED FOR SECURITY:
        try:
            # Extract token info
            token = signal_data.get("token", {})
            symbol = token.get("symbol", "UNKNOWN")
            name = token.get("name", "Unknown Token")
            address = token.get("address", "")
            market_cap = token.get("market_cap", 0)
            volume_5m = token.get("volume_5m", 0)
            age_hours = token.get("age_hours", 0)
            
            # Extract security and social info
            security = signal_data.get("security", {})
            social = signal_data.get("social", {})
            decision = signal_data.get("decision", {})
            
            # Calculate target projections
            min_target_mc = market_cap * 5  # 5x
            max_target_mc = market_cap * 12  # 12x
            
            # Get confidence score
            confidence_score = signal_data.get("confidence_score", 0)
            social_score = social.get("social_score", 0)
            
            # Determine risk level display
            risk_level = security.get("risk_level", "medium")
            if risk_level == "low":
                risk_display = "🔴🔴⚪⚪⚪ (2/5)"
            elif risk_level == "medium":
                risk_display = "🔴🔴🔴⚪⚪ (3/5)"
            else:
                risk_display = "🔴🔴🔴🔴⚪ (4/5)"
            
            # Format the message using the new format
            message = f"""🚨 *NEW MEMECOIN OPPORTUNITY DETECTED!* 🚨

🪙 {name} (${symbol})
└`{address}`

💎 Market Cap: ${market_cap:,.0f}
🕙 Created: {age_hours:.1f} hours ago
📈 5min Vol: ${volume_5m:,.0f}

🎯 *Market Cap Target*
Entry —> ${market_cap:,.0f}
Min. Target —> ${min_target_mc:,.0f} (5x)
Max. Target —> ${max_target_mc:,.0f} (12x)

🎲 *Probability Analysis:*
• Bot Confidence: {confidence_score}%

🤖 *Bullish Analysis:*
• Social Score: {social_score}%

⚠️ Risk Level: {risk_display}

🔄 *Take Profit Target:* +100%
🛑 *Stop Loss:* -10% with -0.5%/min rate

💰 [Buy on Raydium](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency={address})"""
            
            # Send the message
            await self.bot.send_message(
                chat_id=CHANNEL_ID,
                text=message,
                parse_mode=ParseMode.MARKDOWN,
                disable_web_page_preview=True
            )
            
            logger.info(f"Sent signal for {symbol} to Telegram channel {CHANNEL_ID}")
            return True
        except Exception as e:
            logger.error(f"Error formatting or sending signal: {e}")
            return False
    
    async def process_signal_file(self, file_path):
        """
        Process a signal file
        
        Args:
            file_path: Path to the signal file
        """
        try:
            # Read the signal file
            with open(file_path, "r") as f:
                signal_data = json.load(f)
            
            # Send the signal
            result = await self.format_and_send_signal(signal_data)
            
            # Mark as processed
            if result:
                self.processed_files.add(os.path.basename(file_path))
                logger.info(f"Processed signal file: {file_path}")
                
                # Rename file to indicate it's been processed
                processed_path = file_path.replace(".json", "_processed.json")
                os.rename(file_path, processed_path)
                logger.info(f"Renamed to: {processed_path}")
            
            return result
        except Exception as e:
            logger.error(f"Error processing signal file {file_path}: {e}")
            return False
    
    async def check_for_new_signals(self):
        """Check for new signal files"""
        # Ensure signals directory exists
        os.makedirs("signals", exist_ok=True)
        
        # Get all signal files
        signal_files = glob.glob("signals/*.json")
        new_files = []
        
        # Filter out processed files
        for file_path in signal_files:
            filename = os.path.basename(file_path)
            if (filename not in self.processed_files and 
                "processed" not in filename and
                "pending" not in filename):
                new_files.append(file_path)
        
        logger.info(f"Found {len(new_files)} new signal files")
        
        # Process new files
        for file_path in new_files:
            await self.process_signal_file(file_path)
    
    async def run(self, check_interval=30):
        """
        Run the bot
        
        Args:
            check_interval: Interval between checks in seconds
        """
        logger.info("Starting simplified Telegram signal bot")
        
        # Initialize the bot
        initialized = await self.initialize()
        if not initialized:
            logger.error("Failed to initialize bot, exiting")
            return
        
        # Send test message to verify connectivity
        try:
            chat = await self.bot.get_chat(chat_id=CHANNEL_ID)
            logger.info(f"Connected to channel: {chat.title} ({chat.id})")
            
            await self.bot.send_message(
                chat_id=CHANNEL_ID,
                text="🤖 Signal bot is now online and monitoring for new memecoin opportunities!",
                disable_notification=True
            )
            logger.info("Sent test message successfully")
        except Exception as e:
            logger.error(f"Failed to send test message to channel {CHANNEL_ID}: {e}")
            logger.error("Bot will continue running, but messages may not be delivered")
        
        # Process any existing signals first
        logger.info("Checking for existing signals...")
        await self.check_for_new_signals()
        
        # Start the main loop
        logger.info(f"Starting main loop with {check_interval} second intervals")
        while True:
            try:
                await self.check_for_new_signals()
                await asyncio.sleep(check_interval)
            except Exception as e:
                logger.error(f"Error in main loop: {e}")
                await asyncio.sleep(check_interval)

async def main():
    """Main function"""
    bot = SimpleSignalBot()
    await bot.run()

if __name__ == "__main__":
    asyncio.run(main())