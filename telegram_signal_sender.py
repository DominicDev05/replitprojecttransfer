#!/usr/bin/env python3
"""
Telegram Signal Sender

This script sends buy/sell signals to Telegram when new memecoin signals are found.
It monitors the signals directory and sends notifications when new signals appear.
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

# Telegram target chat (use your chat ID or username)
TARGET_CHAT = "7426699378"  # Your Telegram ID from the scratchpad

class TelegramSignalSender:
    """
    Telegram Signal Sender
    
    Monitors signal files and sends notifications to Telegram
    """
    
    def __init__(self):
        """Initialize the signal sender"""
        # Track processed signal timestamps
        self.processed_signals: Set[float] = set()
        
        # Store latest signal timestamp
        self.latest_signal_time = 0.0
        
        # Telegram client
        self.client = None
        
        # Signal paths
        self.signal_paths = {
            "memecoin": "signals/memecoin_signals.json"
        }
    
    async def init_telegram(self):
        """Initialize Telegram client"""
        # Check if we have credentials
        if not API_ID or not API_HASH or not BOT_TOKEN:
            logger.error("Missing Telegram API credentials in environment")
            return False
        
        try:
            # Create client
            self.client = TelegramClient('bot_signal_sender', API_ID, API_HASH)
            
            # Start client
            await self.client.start(bot_token=BOT_TOKEN)
            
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
        signal_emoji = "🚀" if signal["signal_type"] == "buy" else "👀"
        
        # Format message
        message = f"""
{signal_emoji} **{signal['signal_type'].upper()} Signal: {signal['symbol']}** {signal_emoji}

**Token:** {signal['name']}
**Address:** `{signal['token_address']}`
**Current Price:** ${signal['current_price']}
**Confidence:** {signal['confidence']}%
**Risk Level:** {signal['risk_level']}

**📊 Market Data:**
• Age: {signal['token_data']['age_hours']:.1f} hours
• Volume 24h: ${signal['token_data']['volume_24h_usd']:,.2f}
• Liquidity: ${signal['token_data']['liquidity_usd']:,.2f}
• Market Cap: ${signal['token_data']['market_cap_usd']:,.2f}

**📈 Trading Parameters:**
• Take Profit: ${signal['take_profit_target']}
• Stop Loss: ${signal['stop_loss']}

**🔍 Risk Factors:**
{', '.join(signal['token_data']['risk_factors']) if signal['token_data']['risk_factors'] else 'None identified'}

**🔗 Links:**
• [DexScreener](https://dexscreener.com/solana/{signal['token_data']['pair_address']})
• [Raydium](https://raydium.io/swap/?inputCurrency=sol&outputCurrency={signal['token_address']})

*Signal generated at {datetime.fromtimestamp(signal['timestamp']).strftime('%Y-%m-%d %H:%M:%S')}*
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
                
                # Format message
                message = self.format_signal_message(signal)
                
                # Send to Telegram
                if self.client:
                    try:
                        await self.client.send_message(TARGET_CHAT, message, parse_mode='md')
                        logger.info(f"Sent {signal['signal_type']} signal for {signal['symbol']} to Telegram")
                    except Exception as e:
                        logger.error(f"Error sending message to Telegram: {str(e)}")
        except Exception as e:
            logger.error(f"Error processing signals from {signal_file}: {str(e)}")
    
    async def run(self, interval_seconds=60):
        """
        Run the signal sender
        
        Args:
            interval_seconds: Interval between checks in seconds
        """
        logger.info("Starting Telegram signal sender")
        
        # Initialize Telegram
        telegram_ok = await self.init_telegram()
        if not telegram_ok:
            logger.error("Failed to initialize Telegram, continuing without it")
        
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

async def main():
    """Main function"""
    # Create signal sender
    sender = TelegramSignalSender()
    
    # Update target chat if provided
    if len(sys.argv) > 1:
        TARGET_CHAT = sys.argv[1]
    
    # Run sender
    await sender.run()

if __name__ == "__main__":
    import sys
    asyncio.run(main())