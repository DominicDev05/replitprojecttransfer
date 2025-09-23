"""
Telegram Client Sender

This module provides more reliable direct channel access using Telethon.
It has higher permissions than the Bot API and can be used as a fallback
when the bot API fails.
"""

import os
import sys
import logging
import asyncio
import time
from telethon import TelegramClient
from config import TELEGRAM_API_ID, TELEGRAM_API_HASH

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("telegram_client_sender.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("telegram_client_sender")

# Use a persistent session name
SESSION_NAME = 'memecoin_signal_bot'

class TelegramClientSender:
    """
    Handles sending messages to Telegram channels via the Telethon client
    which has more permissions than the Bot API.
    """
    
    def __init__(self):
        """Initialize the Telegram client sender"""
        self.client = None
        self.connected = False
        
    async def connect(self):
        """Connect to Telegram"""
        if self.connected:
            return True
            
        try:
            # Initialize client
            self.client = TelegramClient(SESSION_NAME, TELEGRAM_API_ID, TELEGRAM_API_HASH)
            
            # Connect to Telegram
            await self.client.connect()
            logger.info("Connected to Telegram")
            
            # Check if already authorized
            if not await self.client.is_user_authorized():
                logger.error("Not authenticated. Please run auth_telegram_once.py first")
                await self.client.disconnect()
                self.connected = False
                return False
                
            self.connected = True
            return True
            
        except Exception as e:
            logger.error(f"Error connecting to Telegram: {e}", exc_info=True)
            self.connected = False
            return False
    
    async def disconnect(self):
        """Disconnect from Telegram"""
        if not self.connected or not self.client:
            return
            
        try:
            await self.client.disconnect()
            self.connected = False
            logger.info("Disconnected from Telegram")
        except Exception as e:
            logger.error(f"Error disconnecting from Telegram: {e}")
    
    async def send_message(self, target, message, parse_mode='markdown'):
        """🚫 SECURITY DISABLED: This sender bypassed bulletproof volume guard"""
        logger.error("🚫 SECURITY BREACH BLOCKED: telegram_client_sender bypassed volume guard - use unified_sender.py")
        return False
        
        # OLD BYPASS CODE DISABLED:
        """
        Send a message to a Telegram user or channel
        
        Args:
            target: The username or ID to send to
            message: The message to send
            parse_mode: The parse mode to use
            
        Returns:
            Success status
        """
        if not self.connected:
            if not await self.connect():
                return False
        
        try:
            # Clean up target (remove @ if present)
            if isinstance(target, str) and target.startswith('@'):
                target = target[1:]
                
            logger.info(f"Sending message to {target}")
            
            # Send the message
            await self.client.send_message(target, message, parse_mode=parse_mode)
            logger.info(f"Message sent successfully to {target}")
            return True
            
        except Exception as e:
            logger.error(f"Error sending message to {target}: {e}", exc_info=True)
            return False
    
    async def send_buy_signal(self, target, token_data):
        """🚫 LEGACY BYPASSER BLOCKED: Use unified_sender.py instead"""
        logger.error("🚫 CRITICAL BYPASSER BLOCKED: telegram_client_sender.send_buy_signal bypassed unified sender")
        logger.error("🚨 THIS IS THE SOURCE OF: 'Bot Confidence: 0%' and '1.0596386575 hours ago'")
        logger.error("🚫 USE unified_sender.py INSTEAD")
        return False
        """🚫 SECURITY DISABLED: This sender bypassed bulletproof volume guard"""
        logger.error("🚫 SECURITY BREACH BLOCKED: telegram_client_sender buy signal bypassed volume guard - use unified_sender.py")
        return False
        
        # OLD BYPASS CODE DISABLED:
        """
        Send a buy signal for a token
        
        Args:
            target: The username or ID to send to
            token_data: The token data
            
        Returns:
            Success status
        """
        try:
            # Extract token data
            symbol = token_data.get('symbol', 'UNKNOWN')
            name = token_data.get('name', 'Unknown Token')
            address = token_data.get('address', '')
            confidence = token_data.get('confidence_score', 75)
            market_cap = token_data.get('market_cap', 0)
            volume_5min = token_data.get('volume_5min', 0)
            liquidity = token_data.get('liquidity', 0)
            created_hours_ago = token_data.get('age_hours', 24)
            social_score = token_data.get('social_score', 0)
            risk_level = token_data.get('risk_level', 3)
            
            # Format created time (rounded, no decimals)
            if created_hours_ago <= 1:
                created_time = "just now"
            elif created_hours_ago < 24:
                created_time = f"{int(round(created_hours_ago))} hours ago"
            else:
                days = int(created_hours_ago // 24)
                created_time = f"{days} day{'s' if days > 1 else ''} ago"
            
            # Format risk level display
            risk_display = "🔴" * min(risk_level, 5) + "⚪" * (5 - min(risk_level, 5))
            
            # Calculate market cap targets
            min_target_mc = market_cap * 5  # 5x
            max_target_mc = market_cap * 12  # 12x
            
            # Format the message
            message = (
                f"🚨 *NEW MEMECOIN OPPORTUNITY DETECTED!* 🚨\n\n"
                f"🪙 {name} (${symbol})\n"
                f"└`{address}`\n\n"
                f"💎 Market Cap: ${market_cap:,.0f}\n"
                f"🕙 Created: {created_time}\n"
                f"📈 5min Vol: ${volume_5min:,.0f}\n\n"
                f"🎯 *Market Cap Target*\n"
                f"Entry —> ${market_cap:,.0f}\n"
                f"Min. Target —> ${min_target_mc:,.0f} (5x)\n"
                f"Max. Target —> ${max_target_mc:,.0f} (12x)\n\n"
                f"🎲 *Probability Analysis:*\n"
                f"• Bot Confidence: {confidence}%\n\n"
                f"🤖 *Bullish Analysis:*\n"
                f"• Social Score: {social_score}%\n\n"
                f"⚠️ Risk Level: {risk_display}\n\n"
                f"🔄 *Take Profit Target:* +100%\n"
                f"🛑 *Stop Loss:* -10% with -0.5%/min rate\n\n"
                f"💰 [Buy on Raydium](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency={address})"
            )
            
            # SECURITY CHECK: Validate signal before sending
            try:
                from signal_security_monitor import validate_signal_security
                conviction_score = token_data.get('conviction_score', 0)
                
                if not validate_signal_security(token_data, "telegram_client", conviction_score):
                    logger.error(f"🚨 SECURITY BLOCK: Signal for {name} failed security validation")
                    return False
            except Exception as e:
                logger.error(f"Security validation failed for {name}: {e}")
                return False
            
            # Send the message
            telegram_success = await self.send_message(target, message)
            
            # CRITICAL: Track this signal attempt
            try:
                from centralized_signal_tracker import track_signal
                track_signal(token_data, telegram_success, "telegram_client")
            except Exception as e:
                logger.error(f"Failed to track signal for {name}: {e}")
            
            return telegram_success
            
        except Exception as e:
            logger.error(f"Error sending buy signal: {e}", exc_info=True)
            return False

# Create a singleton instance
telegram_sender = TelegramClientSender()

async def send_notification(target, message, parse_mode='markdown'):
    """🚫 SECURITY DISABLED: This sender bypassed bulletproof volume guard"""
    logger.error("🚫 SECURITY BREACH BLOCKED: telegram_client_sender notification bypassed volume guard - use unified_sender.py")
    return False
    
    # OLD BYPASS CODE DISABLED:
    """
    Send a notification via the Telegram client
    
    Args:
        target: Target username or ID
        message: Message to send
        parse_mode: Parse mode to use
        
    Returns:
        Success status
    """
    return await telegram_sender.send_message(target, message, parse_mode)

async def send_buy_notification(target, token_data):
    """🚫 SECURITY DISABLED: This sender bypassed bulletproof volume guard"""
    logger.error("🚫 SECURITY BREACH BLOCKED: telegram_client_sender buy notification bypassed volume guard - use unified_sender.py")
    return False
    
    # OLD BYPASS CODE DISABLED:
    """
    Send a buy notification via the Telegram client
    
    Args:
        target: Target username or ID
        token_data: Token data dictionary
        
    Returns:
        Success status
    """
    return await telegram_sender.send_buy_signal(target, token_data)

async def test_channel():
    """Test sending to a specific channel"""
    channel = "coincatcheraibot"  # Without @ symbol
    
    await telegram_sender.connect()
    
    success = await telegram_sender.send_message(
        channel,
        "🧪 *TEST MESSAGE* 🧪\n\nThis is a test from the Telegram client sender."
    )
    
    if success:
        logger.info("Test message sent successfully!")
    else:
        logger.error("Failed to send test message!")
    
    await telegram_sender.disconnect()
    return success

if __name__ == "__main__":
    # Run a test
    asyncio.run(test_channel())