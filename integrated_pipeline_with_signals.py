#!/usr/bin/env python3
"""
Integrated Pipeline with Signals

This script integrates token discovery, filtering, verification,
and signal generation with Telegram notifications.
"""

import os
import sys
import json
import time
import signal
import logging
import asyncio
import subprocess
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple, Set

# Import Telegram client
try:
    from telethon import TelegramClient, events
    from telethon.errors import SessionPasswordNeededError
    TELETHON_AVAILABLE = True
except ImportError:
    TELETHON_AVAILABLE = False

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/integrated_pipeline.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure directories exist
os.makedirs("logs", exist_ok=True)
os.makedirs("signals", exist_ok=True)

# Global flag for graceful shutdown
shutdown_requested = False

def handle_signal(sig, frame):
    """Handle termination signals"""
    global shutdown_requested
    logger.info(f"Received signal {sig}, initiating graceful shutdown")
    shutdown_requested = True

class TelegramSignalSender:
    """
    Telegram Signal Sender
    
    Sends signals to Telegram
    """
    
    def __init__(self):
        """Initialize the signal sender"""
        # API credentials
        self.api_id = os.environ.get("TELEGRAM_API_ID")
        self.api_hash = os.environ.get("TELEGRAM_API_HASH")
        self.bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
        
        # Target chat (default to your Telegram ID)
        self.target_chat = 7426699378
        
        # Client
        self.client = None
        
        # Processed signals
        self.processed_signals: Set[float] = set()
    
    async def init_telegram(self) -> bool:
        """
        Initialize Telegram client
        
        Returns:
            Whether initialization was successful
        """
        if not TELETHON_AVAILABLE:
            logger.error("Telethon library not available")
            return False
        
        if not self.api_id or not self.api_hash or not self.bot_token:
            logger.error("Missing Telegram API credentials")
            return False
        
        try:
            # Create client
            self.client = TelegramClient('bot_signal_sender', int(self.api_id), self.api_hash)
            
            # Start client
            await self.client.start(bot_token=self.bot_token)
            
            logger.info("Telegram client initialized successfully")
            return True
        except Exception as e:
            logger.error(f"Error initializing Telegram client: {str(e)}")
            return False
    
    async def format_signal_message(self, signal: Dict[str, Any]) -> str:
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
    
    async def send_signal(self, signal: Dict[str, Any]) -> bool:
        """
        Send a signal to Telegram
        
        Args:
            signal: Signal data
            
        Returns:
            Whether signal was sent successfully
        """
        if not self.client:
            logger.error("Telegram client not initialized")
            return False
        
        try:
            # Format message
            message = await self.format_signal_message(signal)
            
            # Send to Telegram
            await self.client.send_message(self.target_chat, message, parse_mode='md')
            
            logger.info(f"Sent {signal['signal_type']} signal for {signal['symbol']} to Telegram")
            return True
        except Exception as e:
            logger.error(f"Error sending message to Telegram: {str(e)}")
            return False
    
    async def process_signal_file(self, signal_file: str) -> int:
        """
        Process signals from a file
        
        Args:
            signal_file: Path to signal file
            
        Returns:
            Number of signals sent
        """
        if not os.path.exists(signal_file):
            logger.warning(f"Signal file not found: {signal_file}")
            return 0
        
        try:
            # Load signals
            with open(signal_file, "r") as f:
                data = json.load(f)
            
            if "signals" not in data or not data["signals"]:
                logger.info(f"No signals found in {signal_file}")
                return 0
            
            sent_count = 0
            
            # Process signals
            for signal in data["signals"]:
                # Skip if already processed
                if signal["timestamp"] in self.processed_signals:
                    continue
                
                # Send signal
                sent = await self.send_signal(signal)
                
                if sent:
                    # Add to processed set
                    self.processed_signals.add(signal["timestamp"])
                    sent_count += 1
            
            return sent_count
        except Exception as e:
            logger.error(f"Error processing signals from {signal_file}: {str(e)}")
            return 0
    
    async def close(self):
        """Close the client"""
        if self.client:
            await self.client.disconnect()
            self.client = None

class IntegratedPipeline:
    """
    Integrated Pipeline
    
    Run token discovery, filtering, verification, and signal generation
    with Telegram notifications.
    """
    
    def __init__(self):
        """Initialize the integrated pipeline"""
        self.telegram = TelegramSignalSender()
        self.discovery_process = None
        self.telegram_initialized = False
    
    async def run_discovery(self) -> bool:
        """
        Run token discovery
        
        Returns:
            Whether discovery was successful
        """
        try:
            logger.info("Starting token discovery")
            
            # Import discoverer
            from integrated_memecoin_discoverer import MemecoinDiscoverer
            
            # Create discoverer
            discoverer = MemecoinDiscoverer()
            
            # Run discovery
            await discoverer.run_discovery()
            
            logger.info("Token discovery completed")
            return True
        except Exception as e:
            logger.error(f"Error running token discovery: {str(e)}")
            return False
    
    async def process_signals(self) -> bool:
        """
        Process generated signals
        
        Returns:
            Whether signals were processed successfully
        """
        try:
            # Signal file
            signal_file = "signals/memecoin_signals.json"
            
            # Check if file exists
            if not os.path.exists(signal_file):
                logger.warning(f"Signal file not found: {signal_file}")
                return False
            
            # Process signals
            sent_count = await self.telegram.process_signal_file(signal_file)
            
            if sent_count > 0:
                logger.info(f"Sent {sent_count} signals to Telegram")
                return True
            else:
                logger.info("No new signals to send")
                return False
        except Exception as e:
            logger.error(f"Error processing signals: {str(e)}")
            return False
    
    async def run(self, interval_seconds: int = 3600, telegram_target: Optional[int] = None):
        """
        Run the integrated pipeline
        
        Args:
            interval_seconds: Interval between pipeline runs in seconds
            telegram_target: Optional target chat ID for Telegram
        """
        # Register signal handlers
        signal.signal(signal.SIGINT, handle_signal)
        signal.signal(signal.SIGTERM, handle_signal)
        
        logger.info("Starting integrated pipeline")
        
        # Update Telegram target if provided
        if telegram_target:
            self.telegram.target_chat = telegram_target
        
        # Initialize Telegram
        if TELETHON_AVAILABLE:
            self.telegram_initialized = await self.telegram.init_telegram()
            
            if not self.telegram_initialized:
                logger.warning("Failed to initialize Telegram, continuing without signal notifications")
        else:
            logger.warning("Telethon library not available, continuing without Telegram integration")
        
        run_count = 0
        last_run_time = 0
        
        try:
            while not shutdown_requested:
                current_time = time.time()
                
                # Check if it's time to run again
                if current_time - last_run_time >= interval_seconds:
                    run_count += 1
                    last_run_time = current_time
                    
                    logger.info(f"Starting pipeline run #{run_count}")
                    
                    # Run discovery
                    discovery_ok = await self.run_discovery()
                    
                    if discovery_ok:
                        # Process signals
                        if self.telegram_initialized:
                            await self.process_signals()
                    
                    logger.info(f"Pipeline run #{run_count} completed")
                
                # Wait before checking again
                for _ in range(10):  # Check every 6 seconds
                    if shutdown_requested:
                        break
                    await asyncio.sleep(6)
        finally:
            # Clean up
            if self.telegram_initialized:
                await self.telegram.close()
            
            logger.info("Integrated pipeline stopped")

async def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Run integrated pipeline with Telegram signals")
    parser.add_argument("--interval", type=int, default=3600, help="Interval between pipeline runs in seconds")
    parser.add_argument("--target", type=int, help="Telegram target chat ID")
    args = parser.parse_args()
    
    pipeline = IntegratedPipeline()
    await pipeline.run(args.interval, args.target)

if __name__ == "__main__":
    asyncio.run(main())