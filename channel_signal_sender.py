#!/usr/bin/env python3
"""
Channel Signal Sender

This script sends buy/sell signals to a Telegram channel when new memecoin signals are found.
It monitors the signals directory and sends notifications to a specified channel.
"""

import os
import json
import time
import logging
import asyncio
from datetime import datetime
from typing import Dict, List, Any, Set

# Import Telegram API
from telethon import TelegramClient, events
from telethon.errors import SessionPasswordNeededError

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/telegram_signals.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# Telegram API credentials
API_ID = os.environ.get("TELEGRAM_API_ID")
API_HASH = os.environ.get("TELEGRAM_API_HASH")
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")

# Telegram channel to post to (IMPORTANT: the bot must be an admin of this channel)
# Replace with your public channel name where signals should be sent
# Format: "@YourChannelName" (not your bot's username)
CHANNEL_USERNAME = "@coincatcheraibot"  # Channel provided by user

class ChannelSignalSender:
    """
    Channel Signal Sender
    
    Monitors signal files and sends notifications to Telegram channels
    """
    
    def __init__(self, channel: str):
        """
        Initialize the signal sender
        
        Args:
            channel: Telegram channel username to send to (with @ prefix)
        """
        # Track processed signal timestamps
        self.processed_signals: Set[float] = set()
        
        # Store latest signal timestamp
        self.latest_signal_time = 0.0
        
        # Telegram client
        self.client = None
        
        # Channel to send to
        self.channel = channel
        
        # Signal paths
        self.signal_paths = {
            "memecoin": "signals/memecoin_signals.json",
            "test_signals": "signals/test_signals.json"
        }
    
    async def init_telegram(self):
        """Initialize Telegram client"""
        # Check if we have credentials
        if not API_ID or not API_HASH or not BOT_TOKEN:
            logger.error("Missing Telegram API credentials in environment")
            return False
        
        try:
            # Create client
            self.client = TelegramClient('channel_signal_sender', int(API_ID), API_HASH)
            
            # Start client
            await self.client.start(bot_token=BOT_TOKEN)
            
            # Verify channel exists
            try:
                channel_entity = await self.client.get_entity(self.channel)
                logger.info(f"Successfully connected to channel: {self.channel}")
            except Exception as e:
                logger.error(f"Failed to find channel '{self.channel}': {str(e)}")
                logger.info("Ensure the channel exists and the bot is an admin of the channel")
                return False
            
            logger.info("Telegram client initialized successfully")
            return True
        except Exception as e:
            logger.error(f"Error initializing Telegram client: {str(e)}")
            return False
    
    def format_signal_message(self, signal: Dict[str, Any]) -> str:
        """
        Format a signal as a Telegram message
        
        Args:
            signal: Signal data
            
        Returns:
            Formatted Telegram message
        """
        # Calculate market cap targets
        market_cap = signal['token_data']['market_cap_usd']
        min_target_mc = market_cap * 3  # 3x target
        max_target_mc = market_cap * 10  # 10x target
        
        # Format age as hours
        age_hours = signal['token_data']['age_hours']
        created_time = f"{age_hours:.1f} hours ago"
        
        # Generate bullish reasons based on token data
        bullish_reasons = []
        
        # Add reasons based on data we have
        if signal['token_data']['volume_24h_usd'] > 1000000:
            bullish_reasons.append("High trading activity")
        if age_hours < 24:
            bullish_reasons.append("Fresh launch with momentum")
        if signal['confidence'] > 80:
            bullish_reasons.append("Strong social media presence")
        
        # Ensure we have at least one reason even if none of the above applied
        if not bullish_reasons:
            bullish_reasons = ["Early discovery opportunity"]
        
        # Limit to top 3 reasons
        bullish_reasons = bullish_reasons[:3]
        
        # Format the bullish analysis section
        bullish_analysis = "\n".join([f"• {reason}" for reason in bullish_reasons])
        
        # Format risk level with visual indicator
        risk_level = signal.get("risk_level", "low").lower()
        
        # Risk level visualization with red dots
        risk_display = ""
        if risk_level == "low":
            risk_display = "🔴⚪⚪⚪⚪"  # 1/5 risk
        elif risk_level == "medium":
            risk_display = "🔴🔴⚪⚪⚪"  # 2/5 risk
        elif risk_level == "high":
            risk_display = "🔴🔴🔴⚪⚪"  # 3/5 risk
        else:
            risk_display = "🔴⚪⚪⚪⚪"  # Default to 1/5 risk
        
        # Format the message according to the template shown in the image
        message = (
            f"🚨 NEW MEMECOIN OPPORTUNITY DETECTED! 🚨\n\n"
            f"🪙 {signal['name']} (${signal['symbol']})\n"
            f"└`{signal['token_address']}`\n\n"
            f"💎 Market Cap: ${market_cap:,.0f}\n"
            f"🕙 Created: {created_time}\n"
            f"📈 5min Vol: ${signal['token_data'].get('volume_5min', signal['token_data']['volume_24h_usd']/288):,.0f}\n\n"
            f"🎯 Market Cap Target\n"
            f"Entry —> ${market_cap:,.0f}\n"
            f"Min. Target —> ${min_target_mc:,.0f} (3.0x)\n"
            f"Max. Target —> ${max_target_mc:,.0f} (10.0x)\n\n"
            f"🎲 Probability Analysis:\n"
            f"• Bot Confidence: {signal['confidence']}%\n\n"
            f"🤖 Bullish Analysis:\n"
            f"{bullish_analysis}\n\n"
            f"⚠️ Risk Level: {risk_display}\n\n"
            f"💰 [Buy on Raydium](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency={signal['token_address']})"
        )
        
        return message
    
    async def process_signals(self, signal_file: str):
        """
        Process signals from a signal file
        
        Args:
            signal_file: Path to signal file
        """
        if not os.path.exists(signal_file):
            logger.warning(f"Signal file not found: {signal_file}")
            return
        
        try:
            # Load signals
            with open(signal_file, "r") as f:
                data = json.load(f)
            
            if "signals" not in data or not data["signals"]:
                logger.info(f"No signals found in {signal_file}")
                return
            
            # Process signals
            for signal in data["signals"]:
                # Skip if already processed
                if signal["timestamp"] in self.processed_signals:
                    continue
                
                # Update latest signal time
                if signal["timestamp"] > self.latest_signal_time:
                    self.latest_signal_time = signal["timestamp"]
                
                # Add to processed set
                self.processed_signals.add(signal["timestamp"])
                
                # Only send buy signals to channel (skip watch signals)
                if signal["signal_type"] != "buy":
                    logger.info(f"Skipping {signal['signal_type']} signal for {signal['symbol']} (only send BUY signals to channel)")
                    continue
                
                # Format message
                message = self.format_signal_message(signal)
                
                # Send to Telegram channel
                if self.client:
                    try:
                        await self.client.send_message(self.channel, message, parse_mode='md')
                        logger.info(f"Sent {signal['signal_type']} signal for {signal['symbol']} to channel {self.channel}")
                    except Exception as e:
                        logger.error(f"Error sending message to channel: {str(e)}")
        except Exception as e:
            logger.error(f"Error processing signals from {signal_file}: {str(e)}")
    
    async def run(self, interval_seconds=60):
        """
        Run the signal sender
        
        Args:
            interval_seconds: Interval between checks in seconds
        """
        logger.info(f"Starting Telegram signal sender for channel {self.channel}")
        
        # Initialize Telegram
        telegram_ok = await self.init_telegram()
        if not telegram_ok:
            logger.error("Failed to initialize Telegram, exiting")
            return
        
        try:
            while True:
                try:
                    # Process all signal files
                    for signal_type, signal_file in self.signal_paths.items():
                        await self.process_signals(signal_file)
                    
                    # Save processed signals if needed
                    if len(self.processed_signals) > 1000:
                        # Keep only the most recent 500
                        sorted_signals = sorted(self.processed_signals)
                        self.processed_signals = set(sorted_signals[-500:])
                    
                    logger.info(f"Signal check complete, processed {len(self.processed_signals)} signals")
                    
                    # Wait for next check
                    await asyncio.sleep(interval_seconds)
                except Exception as e:
                    logger.error(f"Error in signal sender: {str(e)}")
                    await asyncio.sleep(interval_seconds)
        finally:
            # Close client
            if self.client:
                await self.client.disconnect()

async def main():
    """Main function"""
    import argparse
    
    # Parse arguments
    parser = argparse.ArgumentParser(description="Send signals to a Telegram channel")
    parser.add_argument("--channel", type=str, default=CHANNEL_USERNAME, help="Telegram channel username (with @ prefix)")
    parser.add_argument("--interval", type=int, default=60, help="Interval between checks in seconds")
    args = parser.parse_args()
    
    # Create sender with channel
    channel = args.channel
    sender = ChannelSignalSender(channel)
    
    # Run sender
    await sender.run(interval_seconds=args.interval)

if __name__ == "__main__":
    asyncio.run(main())