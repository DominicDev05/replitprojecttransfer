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
CHANNEL_USERNAME = "@your_channel_name"  # ← REPLACE THIS with your channel name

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
        # Signal emoji based on type
        if signal["signal_type"] == "buy":
            signal_emoji = "🚀"
            title = "BUY SIGNAL"
        elif signal["signal_type"] == "sell":
            signal_emoji = "🔴"
            title = "SELL SIGNAL"
        elif signal["signal_type"] == "take_profit":
            signal_emoji = "💰"
            title = "TAKE PROFIT"
        else:
            signal_emoji = "👀"
            title = "WATCH SIGNAL"
        
        # Format risk level with emoji
        risk_level = signal.get("risk_level", "unknown")
        if risk_level == "low":
            risk_emoji = "🟢"
        elif risk_level == "medium":
            risk_emoji = "🟡"
        elif risk_level == "high":
            risk_emoji = "🔴"
        else:
            risk_emoji = "⚪"
            
        # Format message
        message = f"""{signal_emoji} **{title}: {signal['symbol']}** {signal_emoji}

🪙 **{signal['name']}** ({signal['symbol']})
💰 **Price**: ${signal['current_price']:.8f}
✨ **Confidence**: {signal['confidence']}%
{risk_emoji} **Risk Level**: {risk_level.upper()}

📊 **Market Data**:
• Market Cap: ${signal['token_data']['market_cap_usd']:,.0f}
• Liquidity: ${signal['token_data']['liquidity_usd']:,.0f} 
• 24h Volume: ${signal['token_data']['volume_24h_usd']:,.0f}
• Age: {signal['token_data']['age_hours']:.1f} hours

📈 **Trade Parameters**:
• Take Profit Target: ${signal['take_profit_target']:.8f}
• Stop Loss: ${signal['stop_loss']:.8f}

🔍 **Risk Factors**:
{', '.join(signal['token_data']['risk_factors']) if 'risk_factors' in signal['token_data'] and signal['token_data']['risk_factors'] else 'None identified'}

🔗 **Trade Links**:
• [Raydium Swap](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency={signal['token_address']})
• [Birdeye Chart](https://birdeye.so/token/{signal['token_address']}?chain=solana)
• [DexScreener](https://dexscreener.com/solana/{signal['token_data'].get('pair_address', signal['token_address'])})

🤖 Discovered by CoinCatcher | DYOR Before Trading
"""
        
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