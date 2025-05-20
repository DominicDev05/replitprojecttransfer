#!/usr/bin/env python3
"""
Send Improved Signals to Telegram

This script sends improved token signals to the Telegram channel
using the enhanced format with realistic market cap targets and bullish analysis.
"""

import os
import sys
import json
import time
import logging
import asyncio
from typing import Dict, Any, List, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("signal_sender")

# Try to import Telegram module
try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    logger.warning("Requests library not available. Install with: pip install requests")
    REQUESTS_AVAILABLE = False

# Get Telegram credentials from environment
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHANNEL_ID = "@coincatcheraibot"  # Your Coin Catcher channel

class ImprovedSignalSender:
    """
    Improved signal sender that uses the enhanced signal format
    and sends to Telegram
    """
    
    def __init__(self, channel_id=None):
        """
        Initialize the signal sender
        
        Args:
            channel_id: Target channel ID (defaults to @coincatcheraibot)
        """
        self.channel_id = channel_id or CHANNEL_ID
        
        # Check if we have the required components
        if not BOT_TOKEN:
            logger.error("TELEGRAM_BOT_TOKEN environment variable is not set")
            raise ValueError("TELEGRAM_BOT_TOKEN is not set")
            
        if not REQUESTS_AVAILABLE:
            logger.error("Requests library is not available")
            raise ImportError("Requests library is not available")
        
        logger.info(f"Initialized ImprovedSignalSender with target channel: {self.channel_id}")
    
    def format_signal_message(self, signal: Dict[str, Any]) -> str:
        """
        Format a signal using the improved format
        
        Args:
            signal: Signal data
            
        Returns:
            Formatted message
        """
        try:
            # Extract token info
            token = signal.get("token", {})
            symbol = token.get("symbol", "UNKNOWN")
            name = token.get("name", "Unknown Token")
            address = token.get("address", "")
            market_cap = token.get("market_cap", 0)
            volume_5m = token.get("volume_5m", 0)
            created_time = token.get("created_time", "recently")
            
            # Extract targets
            targets = signal.get("targets", {})
            min_target = targets.get("min_target", market_cap * 5)
            min_multiplier = targets.get("min_multiplier", 5.0)
            max_target = targets.get("max_target", market_cap * 12)
            max_multiplier = targets.get("max_multiplier", 12.0)
            
            # Extract confidence and bullish reasons
            confidence = signal.get("confidence_score", 75)
            bullish_reasons = signal.get("bullish_reasons", [])
            
            # Extract risk level
            risk = signal.get("risk", {})
            risk_display = risk.get("display", "🔴🔴🔴⚪⚪ (3/5)")
            
            # Format the message
            message = (
                f"🚨 *NEW MEMECOIN OPPORTUNITY DETECTED!* 🚨\n\n"
                f"🪙 {name} (${symbol})\n"
                f"└`{address}`\n\n"
                f"💎 Market Cap: ${market_cap:,.0f}\n"
                f"🕙 Created: {created_time}\n"
                f"📈 5min Vol: ${volume_5m:,.0f}\n\n"
                f"🎯 *Market Cap Target*\n"
                f"Entry —> ${market_cap:,.0f}\n"
                f"Min. Target —> ${min_target:,.0f} ({min_multiplier:.1f}x)\n"
                f"Max. Target —> ${max_target:,.0f} ({max_multiplier:.1f}x)\n\n"
                f"🎲 *Probability Analysis:*\n"
                f"• Bot Confidence: {confidence}%\n\n"
                f"🤖 *Bullish Analysis:*\n"
            )
            
            # Add bullish reasons
            if bullish_reasons:
                for reason in bullish_reasons:
                    message += f"• {reason}\n"
            else:
                message += f"• Bullish indicators identified in market analysis\n"
            
            # Add risk level and trading parameters
            message += (
                f"\n⚠️ Risk Level: {risk_display}\n\n"
                f"🔄 *Take Profit Target:* +100%\n"
                f"🛑 *Stop Loss:* -10% with -0.5%/min rate\n\n"
                f"💰 [Buy on Raydium](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency={address})"
            )
            
            return message
            
        except Exception as e:
            logger.error(f"Error formatting signal message: {e}")
            return ""
    
    def send_telegram_message(self, message: str) -> bool:
        """
        Send a message to Telegram
        
        Args:
            message: Message to send
            
        Returns:
            Success status
        """
        try:
            logger.info(f"Sending message to Telegram channel: {self.channel_id}")
            
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
            payload = {
                "chat_id": self.channel_id,
                "text": message,
                "parse_mode": "Markdown",
                "disable_web_page_preview": True
            }
            
            response = requests.post(url, data=payload)
            
            if response.status_code == 200:
                logger.info("Message sent successfully")
                return True
            else:
                logger.error(f"Failed to send message: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Error sending message: {e}")
            return False
    
    def send_signal(self, signal: Dict[str, Any]) -> bool:
        """
        Format and send a signal to Telegram
        
        Args:
            signal: Signal data
            
        Returns:
            Success status
        """
        # Format the message
        message = self.format_signal_message(signal)
        if not message:
            return False
            
        # Send the message
        return self.send_telegram_message(message)

def load_signal_file(file_path: str) -> Optional[Dict[str, Any]]:
    """
    Load a signal from a JSON file
    
    Args:
        file_path: Path to the signal file
        
    Returns:
        Signal data or None on error
    """
    try:
        with open(file_path, "r") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Error loading signal file {file_path}: {e}")
        return None

def main():
    """Main function"""
    # Parse arguments
    import argparse
    parser = argparse.ArgumentParser(description="Send improved signals to Telegram")
    parser.add_argument("--signal", type=str, help="Path to signal JSON file")
    parser.add_argument("--channel", type=str, help="Target channel ID")
    args = parser.parse_args()
    
    try:
        # Initialize sender
        sender = ImprovedSignalSender(args.channel)
        
        # If signal file is provided, send it
        if args.signal:
            if os.path.exists(args.signal):
                signal = load_signal_file(args.signal)
                if signal:
                    success = sender.send_signal(signal)
                    sys.exit(0 if success else 1)
                else:
                    logger.error(f"Failed to load signal from {args.signal}")
                    sys.exit(1)
            else:
                logger.error(f"Signal file not found: {args.signal}")
                sys.exit(1)
        
        # Otherwise, test with a sample signal
        else:
            logger.info("No signal file provided, sending test signal")
            
            # Try to find signal files
            signal_files = []
            for filename in os.listdir("signals"):
                if filename.endswith(".json") and not filename.startswith("processed") and not filename.startswith("test"):
                    signal_files.append(os.path.join("signals", filename))
            
            if signal_files:
                # Send the newest signal
                signal_files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
                newest_file = signal_files[0]
                logger.info(f"Using newest signal file: {newest_file}")
                
                signal = load_signal_file(newest_file)
                if signal:
                    success = sender.send_signal(signal)
                    sys.exit(0 if success else 1)
                else:
                    logger.error(f"Failed to load newest signal")
                    sys.exit(1)
            else:
                logger.error("No signal files found")
                sys.exit(1)
                
    except Exception as e:
        logger.error(f"Error in main: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()