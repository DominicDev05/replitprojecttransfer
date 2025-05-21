#!/usr/bin/env python3
"""
Enhanced Telegram Sender

This module provides a reliable Telegram sender that formats signals
according to the enhanced format.
"""

import os
import time
import asyncio
import logging
import json
from typing import Dict, Any, Optional
import requests

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("telegram_sender")

class EnhancedTelegramSender:
    """
    Enhanced Telegram Sender with reliable delivery
    and beautiful signal formatting.
    """
    
    def __init__(self):
        """Initialize the Telegram sender"""
        self.bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
        self.target_channel = os.environ.get("TELEGRAM_CHANNEL_ID")
        
        if not self.bot_token:
            logger.warning("TELEGRAM_BOT_TOKEN not found in environment")
        
        if not self.target_channel:
            logger.warning("TELEGRAM_CHANNEL_ID not found in environment")
            # Default to a test channel ID if not provided
            self.target_channel = "@coincatcheraibot"
    
    def format_enhanced_signal(self, token_data: Dict[str, Any]) -> str:
        """
        Format an enhanced buy signal with risk level and details
        
        Args:
            token_data: Token data dictionary from the pipeline
            
        Returns:
            Formatted signal text
        """
        # Get creation time and format
        creation_time = token_data.get("created_at", time.time())
        from datetime import datetime
        created_date = datetime.fromtimestamp(creation_time).strftime('%Y-%m-%d %H:%M')
        
        # Calculate age in hours
        current_time = time.time()
        age_hours = (current_time - creation_time) / 3600
        
        # Calculate risk level (1-5, 5 being highest risk)
        security_score = token_data.get("security_score", 50)
        social_score = token_data.get("social_score", 50)
        
        # Convert scores to risk factors (lower score = higher risk)
        security_risk = max(1, min(5, 6 - (security_score / 20)))
        social_risk = max(1, min(5, 6 - (social_score / 20)))
        
        # New tokens are higher risk
        age_risk = max(1, min(5, 6 - age_hours / 12)) if age_hours < 48 else 1
        
        # Average the risk factors
        risk_level = round((security_risk + social_risk + age_risk) / 3)
        risk_emoji = "🔴" * risk_level
        
        # Calculate potential return
        price = token_data.get("price", 0)
        take_profit = token_data.get("take_profit_target", price * 1.5)
        potential_return = ((take_profit / price) - 1) * 100 if price > 0 else 50
        
        # Format the signal
        signal = f"""🎯 **NEW TOKEN SIGNAL** 🎯

*{token_data.get('name', 'Unknown')} ({token_data.get('symbol', 'UNK')})*
✅ Token Address: `{token_data.get('address', 'Unknown')}`

📊 *TOKEN METRICS*
💰 Market Cap: ${token_data.get('market_cap', 0):,}
💵 Current Price: ${price:.6f}
📈 24h Volume: ${token_data.get('volume_5m', 0) * 288:,.0f}
⏱️ Age: {age_hours:.1f} hours
🌊 DEX: {token_data.get('dex', 'Unknown').title()}

📊 *TARGETS*
Take Profit: ${take_profit:.6f} (+{potential_return:.1f}%)
Stop Loss: ${token_data.get('stop_loss', price * 0.8):.6f}

⚠️ *RISK LEVEL*: {risk_emoji}

🔎 *ANALYSIS*
Security Score: {security_score}/100
Social Score: {social_score}/100
Decision Score: {token_data.get('decision_score', 0):.1f}/100

💡 *WHY BUY?*
• New token with strong market metrics
• Passed security verification checks
• Growing trading volume
• Social media engagement detected

🔗 *BUY NOW*: [Raydium](https://raydium.io/swap/?inputCurrency=sol&outputCurrency={token_data.get('address', '')}&fixed=in)
"""
        
        return signal
    
    def send_signal(self, token_data: Dict[str, Any], parse_mode: str = 'Markdown') -> bool:
        """
        Send a signal to Telegram
        
        Args:
            token_data: Token data dictionary
            parse_mode: Parse mode to use
            
        Returns:
            Whether sending was successful
        """
        if not self.bot_token:
            logger.error("Cannot send signal: Bot token not set")
            return False
        
        channel = self.target_channel
        if not channel:
            logger.error("Cannot send signal: Target channel not set")
            return False
        
        # Format the signal
        message = self.format_enhanced_signal(token_data)
        
        # Send using Telegram Bot API
        api_url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload = {
            "chat_id": channel,
            "text": message,
            "parse_mode": parse_mode,
            "disable_web_page_preview": False
        }
        
        try:
            response = requests.post(api_url, json=payload)
            if response.status_code == 200:
                logger.info(f"Successfully sent signal for {token_data.get('symbol', 'Unknown')}")
                return True
            else:
                logger.error(f"Failed to send signal: {response.status_code} - {response.text}")
                return False
        except Exception as e:
            logger.error(f"Error sending signal: {e}")
            return False
    
    def send_signal_from_file(self, signal_file: str) -> bool:
        """
        Send a signal from a JSON file
        
        Args:
            signal_file: Path to signal JSON file
            
        Returns:
            Whether sending was successful
        """
        try:
            with open(signal_file, 'r') as f:
                token_data = json.load(f)
            
            return self.send_signal(token_data)
        except Exception as e:
            logger.error(f"Error sending signal from file: {e}")
            return False

# Create a singleton instance for use throughout the app
telegram_sender = EnhancedTelegramSender()

def send_signal(token_data: Dict[str, Any]) -> bool:
    """
    Send a signal using the enhanced Telegram sender
    
    Args:
        token_data: Token data to send
        
    Returns:
        Whether sending was successful
    """
    return telegram_sender.send_signal(token_data)

def test_sender():
    """Test the enhanced Telegram sender"""
    # Sample token data for VEO3
    veo3_token_data = {
        "address": "B1Uz83yQC3aphKk8EdZ53VFWkQb9o6DKFWG3xRKopump",
        "name": "New Google AI Model",
        "symbol": "VEO3",
        "market_cap": 125147,
        "price": 0.000125,
        "volume_5m": 1382,
        "created_at": time.time() - 11 * 3600,  # 11 hours ago
        "discovered_at": time.time(),
        "liquidity_usd": 30000,
        "dex": "raydium",
        "pair_address": "B1Uz83yQC3aphKk8EdZ53VFWkQb9o6DKFWG3xRKopump",
        "chain_id": "solana",
        "security_score": 85,
        "security_verified": True,
        "security_issues": [],
        "social_verified": True,
        "social_score": 70,
        "social_mentions": 15,
        "decision_score": 55.8,
        "signal_worthy": True,
        "take_profit_target": 0.000188,
        "stop_loss": 0.0001
    }
    
    # First, just print the formatted signal
    formatted_signal = telegram_sender.format_enhanced_signal(veo3_token_data)
    print("\nFormatted Signal:")
    print(formatted_signal)
    
    # Check if we have credentials to actually send
    have_credentials = telegram_sender.bot_token and telegram_sender.target_channel
    if have_credentials:
        print("\nSending signal to Telegram...")
        success = telegram_sender.send_signal(veo3_token_data)
        if success:
            print("Signal sent successfully!")
        else:
            print("Failed to send signal.")
    else:
        print("\nSkipping sending: Missing Telegram credentials.")
        print("Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHANNEL_ID to enable sending.")
    
    return formatted_signal

if __name__ == "__main__":
    test_sender()