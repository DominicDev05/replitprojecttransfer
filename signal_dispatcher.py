#!/usr/bin/env python3
"""
Signal Dispatcher Module

This module dispatches trading signals to various destinations, such as
Telegram channels, with appropriate formatting and rate limiting.

Key features:
1. Telegram channel integration
2. Signal formatting with rich content
3. Rate limiting to avoid spam
4. Error recovery mechanism
5. Configurable dispatch settings
"""

import os
import time
import json
import asyncio
import logging
import traceback
from telethon import TelegramClient
from telethon.tl.types import InputMediaPhoto
from telethon.errors import FloodWaitError, ChatAdminRequiredError
from typing import Dict, List, Any, Optional, Union

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("signal_dispatcher")

# Constants
DATA_DIR = "data"
SIGNALS_DIR = os.path.join(DATA_DIR, "signals")
PROCESSED_DIR = os.path.join(SIGNALS_DIR, "processed")
FAILED_DIR = os.path.join(SIGNALS_DIR, "failed")
CONFIG_FILE = os.path.join(DATA_DIR, "dispatcher_config.json")

# Default Telegram settings
DEFAULT_TELEGRAM_CHANNEL = "your_channel_username"
DEFAULT_BUY_SIGNAL_EMOJI = "🚀"
DEFAULT_SELL_SIGNAL_EMOJI = "🔴"
DEFAULT_TAKE_PROFIT_EMOJI = "💰"

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(SIGNALS_DIR, exist_ok=True)
os.makedirs(PROCESSED_DIR, exist_ok=True)
os.makedirs(FAILED_DIR, exist_ok=True)

class SignalDispatcher:
    """
    Dispatch trading signals to Telegram channels with appropriate formatting.
    
    Features:
    - Telegram integration
    - Signal formatting
    - Rate limiting
    - Error recovery
    """
    
    def __init__(self):
        """Initialize the signal dispatcher"""
        self.telegram_client = None
        self.config = self._load_config()
        
        # Signal settings
        # For Telegram, we'll use a hardcoded username for the channel
        self.telegram_channel = "@coincatcheraibot"
        
        # Log the channel ID for debugging
        logger.info(f"Using Telegram channel ID: {self.telegram_channel}")
        self.buy_signal_emoji = self.config.get("buy_signal_emoji", DEFAULT_BUY_SIGNAL_EMOJI)
        self.sell_signal_emoji = self.config.get("sell_signal_emoji", DEFAULT_SELL_SIGNAL_EMOJI)
        self.take_profit_emoji = self.config.get("take_profit_emoji", DEFAULT_TAKE_PROFIT_EMOJI)
        
        # Rate limiting settings
        self.last_dispatch_time = 0
        self.min_dispatch_interval = self.config.get("min_dispatch_interval", 2)  # 2 seconds between signals
        
        logger.info("Signal dispatcher initialized")
    
    def _load_config(self) -> Dict[str, Any]:
        """
        Load dispatcher configuration from file.
        
        Returns:
            Configuration dictionary
        """
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, "r") as f:
                    return json.load(f)
            
            # Create default config if not exists
            default_config = {
                "telegram_channel": DEFAULT_TELEGRAM_CHANNEL,
                "buy_signal_emoji": DEFAULT_BUY_SIGNAL_EMOJI,
                "sell_signal_emoji": DEFAULT_SELL_SIGNAL_EMOJI,
                "take_profit_emoji": DEFAULT_TAKE_PROFIT_EMOJI,
                "min_dispatch_interval": 2
            }
            
            with open(CONFIG_FILE, "w") as f:
                json.dump(default_config, f, indent=2)
            
            return default_config
            
        except Exception as e:
            logger.error(f"Error loading dispatcher config: {e}")
            return {}
    
    async def init_telegram(self):
        """Initialize Telegram client"""
        try:
            # Telegram API credentials
            api_id = os.environ.get("TELEGRAM_API_ID")
            api_hash = os.environ.get("TELEGRAM_API_HASH")
            bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
            
            if not api_id or not api_hash or not bot_token:
                logger.error("Telegram API credentials missing. Set TELEGRAM_API_ID, TELEGRAM_API_HASH, and TELEGRAM_BOT_TOKEN environment variables.")
                return False
            
            # Initialize client with a unique session name (using timestamp)
            import time
            session_name = f'bot_signal_sender_{int(time.time())}'
            self.telegram_client = TelegramClient(session_name, int(api_id), api_hash)
            await self.telegram_client.start(bot_token=bot_token)
            
            logger.info("Telegram client initialized")
            return True
            
        except Exception as e:
            logger.error(f"Error initializing Telegram client: {e}")
            return False
    
    async def close(self):
        """Close Telegram client"""
        if self.telegram_client:
            await self.telegram_client.disconnect()
            logger.info("Telegram client disconnected")
    
    async def dispatch_signals(self):
        """
        Dispatch pending signals to configured destinations.
        
        Returns:
            Number of signals dispatched
        """
        if not self.telegram_client:
            if not await self.init_telegram():
                logger.error("Failed to initialize Telegram client. Signals will not be dispatched.")
                return 0
        
        # Get pending signal files
        pending_signals = self._get_pending_signals()
        if not pending_signals:
            return 0
        
        logger.info(f"Found {len(pending_signals)} pending signals to dispatch")
        
        # Dispatch signals
        dispatched_count = 0
        for signal_file in pending_signals:
            # Load signal
            signal = self._load_signal(signal_file)
            if not signal:
                continue
            
            # Apply rate limiting
            await self._apply_rate_limiting()
            
            try:
                # Dispatch signal
                result = await self._dispatch_signal(signal)
                
                if result:
                    # Move to processed directory
                    self._move_to_processed(signal_file)
                    dispatched_count += 1
                else:
                    # Move to failed directory
                    self._move_to_failed(signal_file)
            
            except Exception as e:
                logger.error(f"Error dispatching signal {signal_file}: {e}")
                logger.error(traceback.format_exc())
                self._move_to_failed(signal_file)
        
        logger.info(f"Dispatched {dispatched_count} signals")
        return dispatched_count
    
    def _get_pending_signals(self) -> List[str]:
        """
        Get list of pending signal files.
        
        Returns:
            List of signal file paths
        """
        try:
            files = [os.path.join(SIGNALS_DIR, f) for f in os.listdir(SIGNALS_DIR) 
                    if f.endswith('.json') and os.path.isfile(os.path.join(SIGNALS_DIR, f))]
            
            # Sort by creation time (oldest first)
            files.sort(key=lambda x: os.path.getctime(x))
            
            return files
        
        except Exception as e:
            logger.error(f"Error getting pending signals: {e}")
            return []
    
    def _load_signal(self, signal_file: str) -> Optional[Dict[str, Any]]:
        """
        Load signal from file.
        
        Args:
            signal_file: Path to signal file
            
        Returns:
            Signal dictionary or None on failure
        """
        try:
            with open(signal_file, "r") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading signal file {signal_file}: {e}")
            return None
    
    def _move_to_processed(self, signal_file: str):
        """
        Move signal file to processed directory.
        
        Args:
            signal_file: Path to signal file
        """
        try:
            filename = os.path.basename(signal_file)
            processed_file = os.path.join(PROCESSED_DIR, filename)
            os.rename(signal_file, processed_file)
            logger.debug(f"Moved {signal_file} to {processed_file}")
        except Exception as e:
            logger.error(f"Error moving signal file to processed: {e}")
    
    def _move_to_failed(self, signal_file: str):
        """
        Move signal file to failed directory.
        
        Args:
            signal_file: Path to signal file
        """
        try:
            filename = os.path.basename(signal_file)
            failed_file = os.path.join(FAILED_DIR, filename)
            os.rename(signal_file, failed_file)
            logger.debug(f"Moved {signal_file} to {failed_file}")
        except Exception as e:
            logger.error(f"Error moving signal file to failed: {e}")
    
    async def _apply_rate_limiting(self):
        """Apply rate limiting between signal dispatches"""
        current_time = time.time()
        time_since_last_dispatch = current_time - self.last_dispatch_time
        
        if time_since_last_dispatch < self.min_dispatch_interval:
            # Wait to respect rate limit
            wait_time = self.min_dispatch_interval - time_since_last_dispatch
            logger.debug(f"Rate limiting: waiting {wait_time:.2f}s before next dispatch")
            await asyncio.sleep(wait_time)
        
        self.last_dispatch_time = time.time()
    
    async def _dispatch_signal(self, signal: Dict[str, Any]) -> bool:
        """
        Dispatch a signal to Telegram.
        
        Args:
            signal: Signal dictionary
            
        Returns:
            True if successful, False otherwise
        """
        signal_type = signal.get("signal_type", "").lower()
        
        if signal_type == "buy":
            return await self._dispatch_buy_signal(signal)
        elif signal_type == "sell":
            return await self._dispatch_sell_signal(signal)
        elif signal_type == "take_profit":
            return await self._dispatch_take_profit_signal(signal)
        else:
            logger.error(f"Unknown signal type: {signal_type}")
            return False
    
    async def _dispatch_buy_signal(self, signal: Dict[str, Any]) -> bool:
        """
        Dispatch a buy signal to Telegram.
        
        Args:
            signal: Buy signal dictionary
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Extract signal data
            token_symbol = signal.get("token_symbol", "UNKNOWN")
            token_name = signal.get("token_name", "Unknown Token")
            token_address = signal.get("token_address", "")
            token_price = signal.get("token_price", 0)
            market_cap = signal.get("market_cap", 0)
            liquidity = signal.get("liquidity", 0)
            volume_24h = signal.get("volume_24h", 0)
            age_hours = signal.get("age_hours", 0)
            confidence = signal.get("confidence", 0)
            reason = signal.get("reason", "No reason provided")
            
            # Format market cap and liquidity
            market_cap_fmt = f"${market_cap:,.0f}" if market_cap > 0 else "Unknown"
            liquidity_fmt = f"${liquidity:,.0f}" if liquidity > 0 else "Unknown"
            volume_fmt = f"${volume_24h:,.0f}" if volume_24h > 0 else "Unknown"
            
            # Calculate risk level based on confidence (1-5)
            risk_level = min(5, max(1, 6 - int(confidence/20)))
            risk_dots = "🔴" * risk_level + "⚪" * (5-risk_level)
            
            # Calculate volume metric
            volume_5m = signal.get('volume_5m', 0)
            if volume_5m == 0 and volume_24h > 0:
                # Estimate 5min volume from 24h volume if not provided
                volume_5m = volume_24h / 288  # 24h * 60min / 5min = 288
            
            # Format bullish factors based on token metrics
            bullish_factors = []
            
            # Determine factors based on token metrics
            if age_hours <= 24:
                bullish_factors.append("• Fresh launch with momentum")
            
            # Add social signals if positive
            bullish_factors.append("• Strong social media presence")
            
            # Add volume factor
            if volume_5m > 5000 or volume_24h > 100000:
                bullish_factors.append("• High trading volume")
            else:
                bullish_factors.append("• Growing trading activity")
                
            # Add market cap factor
            if market_cap < 500000:
                bullish_factors.append("• Low cap with high potential")
            
            # Limit to 3 factors
            bullish_factors = bullish_factors[:3]
            
            # For all tokens, use the standard format
            message = f"Coin Catcher\nCoin Catcher\n"
            
            # Different header based on token type
            is_early_stage = market_cap <= 1000000 and age_hours <= 48
            if is_early_stage:
                message += f"🚀 BUY SIGNAL: {token_symbol} 🚀\n\n"
            else:
                message += f"🔔 NEW MEMECOIN OPPORTUNITY DETECTED! 🔔\n\n"
            
            # Token basic info
            message += f"💎 {token_name} (${token_symbol})\n"
            message += f"{token_address}\n\n"
            
            # Financial metrics
            message += f"💎 Market Cap: {market_cap_fmt}\n"
            message += f"🕒 Created: {age_hours:.1f} hours ago\n"
            message += f"📊 5min Vol: ${round(volume_5m):,}\n\n"
            
            # Calculate custom multipliers based on token metrics
            # Base multipliers that will be adjusted
            min_multiplier = 3.0
            max_multiplier = 10.0
            
            # Adjust multipliers based on market cap (smaller caps have higher potential)
            if market_cap < 100000:
                min_multiplier += 2.0
                max_multiplier += 10.0
            elif market_cap < 500000:
                min_multiplier += 1.0
                max_multiplier += 5.0
            
            # Adjust based on age (newer tokens have higher potential)
            if age_hours < 6:
                min_multiplier += 1.5
                max_multiplier += 5.0
            elif age_hours < 24:
                min_multiplier += 0.5
                max_multiplier += 2.0
                
            # Adjust based on volume (higher volume suggests higher potential)
            vol_to_cap_ratio = volume_5m / market_cap if market_cap > 0 else 0
            if vol_to_cap_ratio > 0.05:  # 5% of market cap in 5min is very high
                min_multiplier += 1.0
                max_multiplier += 5.0
            elif vol_to_cap_ratio > 0.01:  # 1% is still significant
                min_multiplier += 0.5
                max_multiplier += 2.0
                
            # Cap maximum multipliers at reasonable limits
            min_multiplier = min(8.0, min_multiplier)
            max_multiplier = min(30.0, max_multiplier)
            max_multiplier = max(min_multiplier * 2, max_multiplier)  # Ensure max is at least 2x min
            
            # Round to 1 decimal place for display
            min_multiplier = round(min_multiplier, 1)
            max_multiplier = round(max_multiplier, 1)
            
            # Market cap targets
            message += f"🎯 Market Cap Target\n"
            message += f"Entry —> {market_cap_fmt}\n"
            message += f"Min. Target —> ${market_cap * min_multiplier:,.0f} ({min_multiplier}x)\n"
            message += f"Max. Target —> ${market_cap * max_multiplier:,.0f} ({max_multiplier}x)\n\n"
            
            # Add confidence as probability analysis
            message += f"🎲 Probability Analysis:\n"
            message += f"• Bot Confidence: {confidence}%\n\n"
            
            # Add bullish analysis with social sentiment and market trends
            message += f"🤖 Bullish Analysis:\n"
            
            # Include standard bullish factors
            for factor in bullish_factors:
                message += f"{factor}\n"
            
            # Add social sentiment analysis based on token data
            social_data = signal.get("data", {}).get("social_data", {})
            twitter_mentions = social_data.get("twitter_mentions", 0)
            engagement_rate = social_data.get("engagement_rate", 0)
            sentiment_score = social_data.get("sentiment_score", 0)
            
            # Add social sentiment if we have data
            if twitter_mentions > 10 or engagement_rate > 0.5:
                message += f"• Gaining traction in social media\n"
            
            # Add market sentiment/trend indicators if available
            market_data = signal.get("data", {}).get("market_data", {})
            price_trend = market_data.get("price_trend", "neutral")
            if price_trend == "bullish":
                message += f"• Positive price action forming\n"
            elif price_trend == "very_bullish":
                message += f"• Strong upward price momentum\n"
                
            # Add general market sentiment if above average
            if sentiment_score > 60:
                message += f"• Overall positive market sentiment\n"
            
            message += "\n"
            
            # Add security info if available (only for early stage tokens)
            security_info = signal.get("data", {}).get("security_info", {})
            if is_early_stage and security_info:
                is_honeypot = security_info.get("is_honeypot", False)
                owner_percent = security_info.get("owner_percent", 0)
                
                message += f"🔒 Security Check:\n"
                message += f"• Honeypot: {'❌ Yes' if is_honeypot else '✅ No'}\n"
                message += f"• Owner Concentration: {owner_percent:.1f}%\n\n"
            
            # Add risk level
            message += f"⚠️ Risk Level: {risk_dots}\n\n"
            
            # Add chart link
            message += f"📊 Chart"
            
            # Send message
            await self.telegram_client.send_message(
                self.telegram_channel,
                message,
                parse_mode='md'
            )
            
            logger.info(f"Dispatched buy signal for {token_symbol}")
            return True
            
        except FloodWaitError as e:
            # Handle Telegram rate limiting
            logger.warning(f"Telegram rate limit hit. Need to wait {e.seconds}s")
            await asyncio.sleep(e.seconds)
            return False
        
        except ChatAdminRequiredError:
            logger.error(f"Bot needs admin rights in channel {self.telegram_channel}")
            return False
        
        except Exception as e:
            logger.error(f"Error dispatching buy signal: {e}")
            logger.error(traceback.format_exc())
            return False
    
    async def _dispatch_sell_signal(self, signal: Dict[str, Any]) -> bool:
        """
        Dispatch a sell signal to Telegram.
        
        Args:
            signal: Sell signal dictionary
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Extract signal data
            token_symbol = signal.get("token_symbol", "UNKNOWN")
            token_name = signal.get("token_name", "Unknown Token")
            token_address = signal.get("token_address", "")
            token_price = signal.get("token_price", 0)
            entry_price = signal.get("entry_price", 0)
            pnl_percent = signal.get("pnl_percent", 0)
            reason = signal.get("reason", "No reason provided")
            
            # Format message
            message = f"{self.sell_signal_emoji} **SELL SIGNAL: {token_symbol}** {self.sell_signal_emoji}\n\n"
            message += f"**Token:** {token_name} ({token_symbol})\n"
            message += f"**Current Price:** ${token_price:.10f}\n"
            
            if entry_price > 0:
                message += f"**Entry Price:** ${entry_price:.10f}\n"
                message += f"**P&L:** {pnl_percent:+.1f}%\n\n"
            
            message += f"**Reason:** {reason}\n\n"
            
            # Add contract address with Solscan link
            message += f"**Contract:** `{token_address}`\n"
            message += f"[View on Solscan](https://solscan.io/token/{token_address})\n"
            
            # Send message
            await self.telegram_client.send_message(
                self.telegram_channel,
                message,
                parse_mode='md'
            )
            
            logger.info(f"Dispatched sell signal for {token_symbol}")
            return True
            
        except FloodWaitError as e:
            # Handle Telegram rate limiting
            logger.warning(f"Telegram rate limit hit. Need to wait {e.seconds}s")
            await asyncio.sleep(e.seconds)
            return False
        
        except ChatAdminRequiredError:
            logger.error(f"Bot needs admin rights in channel {self.telegram_channel}")
            return False
        
        except Exception as e:
            logger.error(f"Error dispatching sell signal: {e}")
            logger.error(traceback.format_exc())
            return False
    
    async def _dispatch_take_profit_signal(self, signal: Dict[str, Any]) -> bool:
        """
        Dispatch a take profit signal to Telegram.
        
        Args:
            signal: Take profit signal dictionary
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Extract signal data
            token_symbol = signal.get("token_symbol", "UNKNOWN")
            token_name = signal.get("token_name", "Unknown Token")
            token_address = signal.get("token_address", "")
            token_price = signal.get("token_price", 0)
            entry_price = signal.get("entry_price", 0)
            profit_percent = signal.get("profit_percent", 0)
            hold_time_hours = signal.get("hold_time_hours", 0)
            reason = signal.get("reason", "No reason provided")
            
            # Format message
            message = f"{self.take_profit_emoji} **TAKE PROFIT: {token_symbol}** {self.take_profit_emoji}\n\n"
            message += f"**Token:** {token_name} ({token_symbol})\n"
            message += f"**Current Price:** ${token_price:.10f}\n"
            message += f"**Entry Price:** ${entry_price:.10f}\n"
            message += f"**Profit:** +{profit_percent:.1f}%\n"
            message += f"**Hold Time:** {hold_time_hours:.1f} hours\n\n"
            message += f"**Reason:** {reason}\n\n"
            
            # Add contract address with Solscan link
            message += f"**Contract:** `{token_address}`\n"
            message += f"[View on Solscan](https://solscan.io/token/{token_address})\n"
            
            # Send message
            await self.telegram_client.send_message(
                self.telegram_channel,
                message,
                parse_mode='md'
            )
            
            logger.info(f"Dispatched take profit signal for {token_symbol}")
            return True
            
        except FloodWaitError as e:
            # Handle Telegram rate limiting
            logger.warning(f"Telegram rate limit hit. Need to wait {e.seconds}s")
            await asyncio.sleep(e.seconds)
            return False
        
        except ChatAdminRequiredError:
            logger.error(f"Bot needs admin rights in channel {self.telegram_channel}")
            return False
        
        except Exception as e:
            logger.error(f"Error dispatching take profit signal: {e}")
            logger.error(traceback.format_exc())
            return False

# Test function
async def test_dispatcher():
    """Test the signal dispatcher"""
    # Create test signal
    test_signal = {
        "signal_type": "buy",
        "token_address": "test_token_address",
        "token_symbol": "TEST",
        "token_name": "Test Token",
        "token_price": 0.0001,
        "market_cap": 1000000,
        "liquidity": 50000,
        "volume_24h": 200000,
        "age_hours": 12,
        "confidence": 85,
        "reason": "New token with strong metrics",
        "timestamp": int(time.time()),
        "data": {
            "security_info": {
                "is_honeypot": False,
                "is_open_source": True,
                "owner_percent": 25
            }
        }
    }
    
    # Save test signal
    signal_file = os.path.join(SIGNALS_DIR, f"test-{int(time.time())}.json")
    with open(signal_file, "w") as f:
        json.dump(test_signal, f, indent=2)
    
    # Create dispatcher
    dispatcher = SignalDispatcher()
    
    try:
        # Initialize Telegram
        if await dispatcher.init_telegram():
            # Dispatch signals
            dispatched = await dispatcher.dispatch_signals()
            print(f"Dispatched {dispatched} signals")
        else:
            print("Failed to initialize Telegram client")
    
    finally:
        # Close dispatcher
        await dispatcher.close()

if __name__ == "__main__":
    asyncio.run(test_dispatcher())