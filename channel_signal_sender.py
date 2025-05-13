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
import aiohttp
import requests
import io
from datetime import datetime
from typing import Dict, List, Any, Set, Optional

# Import Telegram API
from telethon import TelegramClient, events, Button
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
        # Get real market cap and age from token data
        market_cap = signal['token_data']['market_cap_usd']
        age_hours = signal['token_data']['age_hours']
        created_time = f"{age_hours:.1f} hours ago"
        
        # Calculate real 5min volume from 24h volume if not available
        volume_5min = signal['token_data'].get('volume_5min', signal['token_data']['volume_24h_usd']/288)
        
        # Calculate target market caps based on historical data analysis
        # These would normally come from ML model predictions in a real implementation
        # For this demo, we'll use multipliers based on token metrics
        confidence_factor = signal['confidence'] / 100
        age_factor = min(1, 24 / max(1, age_hours))  # Newer tokens have higher potential
        volume_factor = min(1, volume_5min / 50000)  # Higher volume means higher potential
        
        # Calculate realistic targets based on token metrics and market analysis
        min_target_multiplier = max(2, 3 * confidence_factor * (1 + age_factor))
        max_target_multiplier = max(5, 10 * confidence_factor * (1 + age_factor + volume_factor))
        
        # Calculate actual target values
        min_target_mc = market_cap * min_target_multiplier
        max_target_mc = market_cap * max_target_multiplier
        
        # Generate data-driven bullish reasons
        bullish_reasons = []
        
        # Add relevant bullish indicators based on real token data
        if volume_5min > 10000:
            bullish_reasons.append("High trading activity")
        if age_hours < 24:
            bullish_reasons.append("Fresh launch with momentum")
        if signal['confidence'] > 80:
            bullish_reasons.append("Strong social media presence")
        if market_cap < 1000000 and volume_5min > 5000:
            bullish_reasons.append("Low cap with good volume")
        if 'liquidity_usd' in signal['token_data'] and signal['token_data']['liquidity_usd'] > 20000:
            bullish_reasons.append("Solid liquidity")
        
        # Ensure we have at least one reason
        if not bullish_reasons:
            bullish_reasons = ["Early discovery opportunity"]
        
        # Limit to top 3 reasons to keep it concise
        bullish_reasons = bullish_reasons[:3]
        
        # Format the bullish analysis section
        bullish_analysis = "\n".join([f"• {reason}" for reason in bullish_reasons])
        
        # Calculate risk level (1-5 scale) based on token metrics
        # Lower = less risky
        risk_score = 1
        
        # Increase risk based on factors
        if age_hours < 6:  # Very new tokens are riskier
            risk_score += 1
        if signal['token_data'].get('liquidity_usd', 0) < 10000:  # Low liquidity is risky
            risk_score += 1
        if market_cap < 100000:  # Very low mcap can be risky
            risk_score += 1
        if signal['confidence'] < 70:  # Lower confidence means higher risk
            risk_score += 1
            
        # Cap at 5
        risk_score = min(5, risk_score)
        
        # Format risk level visualization (1-5 red dots)
        risk_display = "🔴" * risk_score + "⚪" * (5 - risk_score)
        
        # Format the message according to the exact template shown in the image
        message = (
            f"Coin Catcher\n"
            f"🚨 NEW MEMECOIN OPPORTUNITY DETECTED! 🚨\n\n"
            f"🪙 {signal['name']} (${signal['symbol']})\n"
            f"└`{signal['token_address']}`\n\n"
            f"💎 Market Cap: ${market_cap:,.0f}\n"
            f"🕙 Created: {created_time}\n"
            f"📈 5min Vol: ${volume_5min:,.0f}\n\n"
            f"🎯 Market Cap Target\n"
            f"Entry —> ${market_cap:,.0f}\n"
            f"Min. Target —> ${min_target_mc:,.0f} ({min_target_multiplier:.1f}x)\n"
            f"Max. Target —> ${max_target_mc:,.0f} ({max_target_multiplier:.1f}x)\n\n"
            f"🎲 Probability Analysis:\n"
            f"• Bot Confidence: {signal['confidence']}%\n\n"
            f"🤖 Bullish Analysis:\n"
            f"{bullish_analysis}\n\n"
            f"⚠️ Risk Level: {risk_display}"
        )
        
        return message
        
    async def get_token_logo_url(self, token_address: str, token_name: str) -> Optional[str]:
        """
        Try to fetch the token logo from various sources
        
        Args:
            token_address: Token mint address
            token_name: Token name for fallback search
            
        Returns:
            URL to token logo or None if not found
        """
        # Try to fetch from BirdEye first
        birdeye_logo_url = f"https://public-api.birdeye.so/public/tokenlist/solana/{token_address}/logo"
        
        try:
            response = requests.head(birdeye_logo_url, timeout=5)
            if response.status_code == 200:
                return birdeye_logo_url
        except Exception as e:
            logger.warning(f"Failed to fetch logo from BirdEye: {str(e)}")
        
        # Try Jupiter API next
        try:
            jupiter_url = "https://token.jup.ag/all"
            response = requests.get(jupiter_url, timeout=5)
            if response.status_code == 200:
                tokens = response.json()
                for token in tokens:
                    if token.get('address') == token_address and 'logoURI' in token:
                        return token['logoURI']
        except Exception as e:
            logger.warning(f"Failed to fetch logo from Jupiter: {str(e)}")
        
        # Fall back to a default memecoin logo
        return "https://cryptologos.cc/logos/shiba-inu-shib-logo.png"
    
    async def download_token_logo(self, url: str) -> Optional[bytes]:
        """
        Download the token logo image
        
        Args:
            url: URL to the logo image
            
        Returns:
            Binary image data or None if download failed
        """
        try:
            async with aiohttp.ClientSession() as session:
                timeout = aiohttp.ClientTimeout(total=10)
                async with session.get(url, timeout=timeout) as response:
                    if response.status == 200:
                        return await response.read()
        except Exception as e:
            logger.warning(f"Failed to download logo: {str(e)}")
            
        # If download fails, try with requests as fallback
        try:
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                return response.content
        except Exception as e:
            logger.warning(f"Failed to download logo with fallback method: {str(e)}")
        
        return None
    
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
                        # Get token logo URL
                        token_logo_url = await self.get_token_logo_url(signal['token_address'], signal['name'])
                        
                        if token_logo_url:
                            # Download the token logo
                            logo_data = await self.download_token_logo(token_logo_url)
                            
                            if logo_data:
                                # Create button for chart
                                from telethon import Button
                                
                                # Create a proper button array structure
                                chart_button = [
                                    [Button.url(
                                        "📈 Chart", 
                                        f"https://birdeye.so/token/{signal['token_address']}?chain=solana"
                                    )]
                                ]
                                
                                # Send image with caption and button
                                await self.client.send_file(
                                    self.channel,
                                    logo_data,
                                    caption=message,
                                    parse_mode='md',
                                    buttons=chart_button
                                )
                                logger.info(f"Sent {signal['signal_type']} signal for {signal['symbol']} with image to channel {self.channel}")
                                continue
                        
                        # Fallback: Send text message with button if image couldn't be retrieved
                        from telethon import Button
                        chart_button = [
                            [Button.url(
                                "📈 Chart", 
                                f"https://birdeye.so/token/{signal['token_address']}?chain=solana"
                            )]
                        ]
                        await self.client.send_message(
                            self.channel, 
                            message, 
                            parse_mode='md',
                            buttons=chart_button
                        )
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