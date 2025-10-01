"""
Telegram Notifications Module

Sends notifications for signals via Telegram.
"""

import time
import asyncio
import requests
import traceback
from datetime import datetime
from typing import List, Dict, Any, Optional

def debug_trace(tag: str):
    """Trace Telegram send with full stack"""
    stack = "".join(traceback.format_stack(limit=5))
    print(f"\n🚨 TELEGRAM SEND TRACED [{tag}] 🚨\n{stack}\n")

from solana_token_discovery.config.settings import settings
from solana_token_discovery.utils.logger import Logger
from solana_token_discovery.models.schemas import Signal, TokenStatus, SignalType, Token
from solana_token_discovery.database.mongodb.client import mongodb_client

logger = Logger("notifications.telegram")

class TelegramNotifier:
    """
    Sends notifications for signals via Telegram.
    """
    
    def __init__(self):
        """Initialize the Telegram notifier component"""
        self.token = settings.notification.telegram_bot_token
        self.chat_id = settings.notification.telegram_chat_id
        self.db = mongodb_client
        
        # Base URL for Telegram API
        self.base_url = f"https://api.telegram.org/bot{self.token}"
        
        # Check if Telegram credentials are configured
        self.enabled = bool(self.token and self.chat_id)
        
        if self.enabled:
            logger.info("Initialized Telegram notifier")
        else:
            logger.warning("Telegram notifier disabled due to missing credentials")
    
    async def send_notifications(self) -> int:
        """🚫 SECURITY DISABLED: This sender bypassed bulletproof volume guard"""
        logger.error("🚫 SECURITY BREACH BLOCKED: solana_token_discovery telegram notifier bypassed volume guard - use unified_sender.py")
        return 0
        
        # OLD BYPASS CODE DISABLED:
        """
        Send notifications for new signals.
        
        Returns:
            Number of notifications sent
        """
        if not self.enabled:
            logger.warning("Telegram notifications are disabled")
            return 0
        
        logger.info("Checking for signals to notify")
        
        # Get signals that haven't been notified yet
        signals = self.db.signals.find({
            "sent_notification": False
        }).sort("timestamp", -1)
        
        signal_list = []
        for signal in signals:
            signal['_id'] = str(signal['_id'])
            signal_list.append(signal)
        
        if not signal_list:
            logger.info("No new signals to notify")
            return 0
        
        # Send notifications
        notifications_sent = 0
        
        for signal_data in signal_list:
            signal_id = signal_data['_id']
            
            # Create a Signal object
            signal = Signal(
                token_address=signal_data['token_address'],
                token_name=signal_data['token_name'],
                token_symbol=signal_data['token_symbol'],
                signal_type=signal_data['signal_type'],
                price_usd=signal_data['price_usd'],
                market_cap=signal_data.get('market_cap'),
                confidence_score=signal_data.get('confidence_score'),
                justification=signal_data.get('justification'),
                timestamp=signal_data['timestamp'],
                source=signal_data.get('source', 'system'),
                sent_notification=signal_data.get('sent_notification', False),
                notification_timestamp=signal_data.get('notification_timestamp')
            )
            
            # Send notification
            success = await self._send_signal_notification(signal)
            
            if success:
                # Update signal as notified
                self.db.signals.update_one(
                    {"_id": signal_data['_id']},
                    {
                        "$set": {
                            "sent_notification": True,
                            "notification_timestamp": datetime.utcnow()
                        }
                    }
                )
                notifications_sent += 1
                
                logger.info(
                    f"Sent notification for signal",
                    token_symbol=signal.token_symbol,
                    signal_type=signal.signal_type
                )
        
        logger.info(
            f"Notification process completed",
            signals_checked=len(signal_list),
            notifications_sent=notifications_sent
        )
        
        return notifications_sent
    
    async def _send_signal_notification(self, signal: Signal) -> bool:
        """
        Send a notification for a signal.
        
        Args:
            signal: Signal to notify
            
        Returns:
            True if notification was sent successfully
        """
        try:
            # Format message based on signal type
            if signal.signal_type == SignalType.BUY:
                message = self._format_buy_signal(signal)
            elif signal.signal_type == SignalType.TAKE_PROFIT:
                message = self._format_take_profit_signal(signal)
            elif signal.signal_type == SignalType.SELL:
                message = self._format_sell_signal(signal)
            else:
                message = f"Signal: {signal.signal_type} for {signal.token_symbol}"
            
            # Send message
            debug_trace("solana_token_discovery/notifications/telegram.py/_send_signal_notification")
            response = requests.post(
                f"{self.base_url}/sendMessage",
                json={
                    "chat_id": self.chat_id,
                    "text": message,
                    "parse_mode": "Markdown"
                }
            )
            
            # Check response
            if response.status_code == 200:
                return True
            else:
                logger.error(
                    f"Failed to send Telegram notification",
                    status_code=response.status_code,
                    response=response.text
                )
                return False
        except Exception as e:
            logger.error(
                f"Error sending Telegram notification",
                error=str(e)
            )
            return False
    
    def _format_buy_signal(self, signal: Signal) -> str:
        """
        Format a buy signal notification.
        
        Args:
            signal: Buy signal
            
        Returns:
            Formatted message
        """
        token_data = self.db.get_token(signal.token_address)
        
        # Format price and market cap
        price = f"${signal.price_usd:.6f}" if signal.price_usd < 0.01 else f"${signal.price_usd:.4f}"
        market_cap = f"${signal.market_cap:,.0f}" if signal.market_cap else "Unknown"
        
        # Format confidence score
        confidence = f"{signal.confidence_score:.0f}%" if signal.confidence_score else "N/A"
        
        # Get additional token data if available
        liquidity = "N/A"
        volume_24h = "N/A"
        holders = "N/A"
        top_holder = "N/A"
        
        if token_data:
            liquidity = f"${token_data.get('liquidity_usd', 0):,.0f}" if token_data.get('liquidity_usd') else "N/A"
            volume_24h = f"${token_data.get('volume_24h', 0):,.0f}" if token_data.get('volume_24h') else "N/A"
            holders = f"{token_data.get('holders_count', 0):,}" if token_data.get('holders_count') else "N/A"
            top_holder = f"{token_data.get('top_holder_percentage', 0):.1f}%" if token_data.get('top_holder_percentage') else "N/A"
        
        message = (
            f"🚨 *BUY SIGNAL* 🚨\n\n"
            f"*Token:* {signal.token_symbol}\n"
            f"*Name:* {signal.token_name}\n"
            f"*Price:* {price}\n"
            f"*Market Cap:* {market_cap}\n"
            f"*Confidence:* {confidence}\n\n"
            f"*Metrics:*\n"
            f"• Liquidity: {liquidity}\n"
            f"• 24h Volume: {volume_24h}\n"
            f"• Holders: {holders}\n"
            f"• Top Holder: {top_holder}\n\n"
        )
        
        # Add justification if available
        if signal.justification:
            message += f"*Reason:* {signal.justification}\n\n"
        
        # Add token address and time
        message += (
            f"*Address:* `{signal.token_address}`\n"
            f"*Time:* {signal.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}\n\n"
            f"_This is an automated signal. Do your own research!_"
        )
        
        return message
    
    def _format_take_profit_signal(self, signal: Signal) -> str:
        """
        Format a take profit signal notification.
        
        Args:
            signal: Take profit signal
            
        Returns:
            Formatted message
        """
        token_data = self.db.get_token(signal.token_address)
        
        # Get entry price and calculate gains
        entry_price = token_data.get('entry_price', 0) if token_data else 0
        price_change = 0
        
        if entry_price > 0:
            price_change = ((signal.price_usd / entry_price) - 1) * 100
        
        # Format price and entry price
        price = f"${signal.price_usd:.6f}" if signal.price_usd < 0.01 else f"${signal.price_usd:.4f}"
        entry = f"${entry_price:.6f}" if entry_price < 0.01 else f"${entry_price:.4f}"
        
        message = (
            f"💰 *TAKE PROFIT* 💰\n\n"
            f"*Token:* {signal.token_symbol}\n"
            f"*Price:* {price}\n"
            f"*Entry:* {entry}\n"
            f"*Gain:* +{price_change:.1f}%\n\n"
        )
        
        # Add justification if available
        if signal.justification:
            message += f"*Detail:* {signal.justification}\n\n"
        
        # Add token address and time
        message += (
            f"*Address:* `{signal.token_address}`\n"
            f"*Time:* {signal.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}\n\n"
            f"_Consider taking partial profits at this level!_"
        )
        
        return message
    
    def _format_sell_signal(self, signal: Signal) -> str:
        """
        Format a sell signal notification.
        
        Args:
            signal: Sell signal
            
        Returns:
            Formatted message
        """
        token_data = self.db.get_token(signal.token_address)
        
        # Get entry and highest prices to calculate metrics
        entry_price = token_data.get('entry_price', 0) if token_data else 0
        highest_price = token_data.get('highest_price', 0) if token_data else 0
        
        # Calculate price changes
        change_from_entry = 0
        if entry_price > 0:
            change_from_entry = ((signal.price_usd / entry_price) - 1) * 100
        
        change_from_high = 0
        if highest_price > 0:
            change_from_high = ((signal.price_usd / highest_price) - 1) * 100
        
        # Format prices
        price = f"${signal.price_usd:.6f}" if signal.price_usd < 0.01 else f"${signal.price_usd:.4f}"
        entry = f"${entry_price:.6f}" if entry_price < 0.01 else f"${entry_price:.4f}"
        high = f"${highest_price:.6f}" if highest_price < 0.01 else f"${highest_price:.4f}"
        
        message = (
            f"🔴 *SELL SIGNAL* 🔴\n\n"
            f"*Token:* {signal.token_symbol}\n"
            f"*Current Price:* {price}\n"
            f"*Entry Price:* {entry}\n"
            f"*Highest Price:* {high}\n"
            f"*Change from Entry:* {change_from_entry:+.1f}%\n"
            f"*Change from High:* {change_from_high:+.1f}%\n\n"
        )
        
        # Add justification if available
        if signal.justification:
            message += f"*Reason:* {signal.justification}\n\n"
        
        # Add token address and time
        message += (
            f"*Address:* `{signal.token_address}`\n"
            f"*Time:* {signal.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}\n\n"
            f"_Consider exiting position to protect profits/minimize losses!_"
        )
        
        return message

# Create a global Telegram notifier instance
telegram_notifier = TelegramNotifier()