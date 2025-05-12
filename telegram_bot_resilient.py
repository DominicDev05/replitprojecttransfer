#!/usr/bin/env python3
"""
Resilient Telegram Bot

This module provides a more resilient Telegram bot implementation
that can handle API errors and automatically recover from failures.
"""

import os
import sys
import json
import time
import random
import logging
import asyncio
import traceback
from typing import Dict, Any, List, Optional, Callable, Union
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/telegram_bot.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# Try to import Telegram libraries with error handling
try:
    from telegram import Update, Bot
    from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters
    from telegram.error import TelegramError, NetworkError, BadRequest
    TELEGRAM_AVAILABLE = True
except ImportError:
    logger.warning("Telegram library not installed. Using fallback mechanism.")
    TELEGRAM_AVAILABLE = False

# Telegram bot configuration
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_RETRIES = 5
TELEGRAM_RETRY_DELAY = 5  # seconds

class ResilientTelegramBot:
    """
    Resilient Telegram bot that can recover from API errors
    """
    
    def __init__(self, token: str = None):
        """
        Initialize the bot
        
        Args:
            token: Telegram bot token
        """
        self.token = token or TELEGRAM_BOT_TOKEN
        self.app = None
        self.running = False
        self.error_count = 0
        self.last_error = None
        self.start_time = time.time()
        
        # Check if token is available
        if not self.token:
            logger.error("Telegram bot token not set. Please set TELEGRAM_BOT_TOKEN environment variable.")
            raise ValueError("Telegram bot token not set")
        
        # Check if Telegram library is available
        if not TELEGRAM_AVAILABLE:
            logger.error("Telegram library not available. Please install python-telegram-bot.")
            raise ImportError("Telegram library not available")
    
    async def send_message(self, chat_id: Union[int, str], text: str, retry_count: int = 0) -> bool:
        """
        Send a message with error handling and retry
        
        Args:
            chat_id: Telegram chat ID
            text: Message text
            retry_count: Current retry count
            
        Returns:
            Whether the message was sent successfully
        """
        if not self.token:
            logger.error("Telegram bot token not set. Cannot send message.")
            return False
        
        try:
            # Create a temporary bot instance for sending
            bot = Bot(token=self.token)
            
            # Send the message
            await bot.send_message(chat_id=chat_id, text=text)
            
            # Clean up bot
            if hasattr(bot, 'close'):
                await bot.close()
            
            return True
        except (TelegramError, NetworkError) as e:
            # Handle Telegram API errors
            logger.error(f"Telegram error sending message: {str(e)}")
            
            # Retry with exponential backoff
            if retry_count < TELEGRAM_RETRIES:
                retry_delay = TELEGRAM_RETRY_DELAY * (2 ** retry_count) + random.uniform(0, 1)
                logger.info(f"Retrying in {retry_delay:.2f} seconds (retry {retry_count + 1}/{TELEGRAM_RETRIES})")
                await asyncio.sleep(retry_delay)
                return await self.send_message(chat_id, text, retry_count + 1)
            
            self.error_count += 1
            self.last_error = {
                "timestamp": time.time(),
                "error": str(e),
                "context": "send_message",
                "chat_id": chat_id
            }
            
            return False
        except Exception as e:
            # Handle other errors
            logger.error(f"Error sending message: {str(e)}")
            
            self.error_count += 1
            self.last_error = {
                "timestamp": time.time(),
                "error": str(e),
                "context": "send_message",
                "chat_id": chat_id
            }
            
            return False
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Handle the /start command
        """
        try:
            user = update.effective_user.first_name if update.effective_user else "User"
            await update.message.reply_text(f"Hi {user}! I'm the Solana Memecoin Discovery Bot. "
                                          f"I'll help you discover promising new tokens on Solana. "
                                          f"Use /help to see available commands.")
        except Exception as e:
            logger.error(f"Error in start command: {str(e)}")
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Handle the /help command
        """
        try:
            help_text = (
                "Available commands:\n"
                "/discover - Get the latest discovered tokens\n"
                "/stats - Get pipeline statistics\n"
                "/token <address> - Get token details\n"
                "/status - Get system status"
            )
            await update.message.reply_text(help_text)
        except Exception as e:
            logger.error(f"Error in help command: {str(e)}")
    
    async def discover_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Handle the /discover command
        """
        try:
            await update.message.reply_text("Searching for latest tokens...")
            
            # Load discovered tokens
            try:
                tokens = self.load_tokens("data/verified_tokens.json")
                if not tokens:
                    tokens = self.load_tokens("data/filtered_tokens.json")
                if not tokens:
                    tokens = self.load_tokens("data/discovered_tokens.json")
                
                if tokens and 'tokens' in tokens and len(tokens['tokens']) > 0:
                    # Get the latest 5 tokens
                    latest_tokens = tokens['tokens'][:5]
                    
                    # Generate response
                    response = "📊 Latest Discovered Tokens:\n\n"
                    
                    for i, token in enumerate(latest_tokens):
                        symbol = token.get('symbol', 'Unknown')
                        address = token.get('token_address', 'Unknown')
                        price = token.get('price_usd', 0)
                        
                        response += f"{i+1}. *{symbol}*\n"
                        response += f"   Address: `{address}`\n"
                        response += f"   Price: ${price:.8f}\n"
                        
                        # Add verification info if available
                        if 'verified' in token:
                            response += f"   Verified: {'✅' if token['verified'] else '❌'}\n"
                        
                        # Add risk level if available
                        if 'security_data' in token and 'risk_level' in token['security_data']:
                            risk_level = token['security_data']['risk_level']
                            risk_emoji = '🔴' if risk_level >= 4 else '🟠' if risk_level == 3 else '🟢'
                            response += f"   Risk: {risk_emoji} Level {risk_level}/5\n"
                        
                        response += "\n"
                    
                    await update.message.reply_text(response)
                else:
                    await update.message.reply_text("No tokens discovered yet. Please try again later.")
            except Exception as e:
                logger.error(f"Error loading tokens: {str(e)}")
                await update.message.reply_text("Error loading tokens. Please try again later.")
        except Exception as e:
            logger.error(f"Error in discover command: {str(e)}")
    
    async def stats_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Handle the /stats command
        """
        try:
            await update.message.reply_text("Fetching pipeline statistics...")
            
            # Load pipeline stats
            try:
                stats = self.load_pipeline_stats()
                
                if stats:
                    # Generate response
                    response = "📈 Pipeline Statistics:\n\n"
                    
                    # Get discovered tokens count
                    discoveries = stats.get('discoveries', {})
                    discovered_count = discoveries.get('total', 0)
                    response += f"Discovered Tokens: {discovered_count}\n"
                    
                    # Get filtered tokens count
                    filtered = stats.get('filtered', {})
                    filtered_count = filtered.get('total_passed', 0)
                    filtered_rate = filtered.get('pass_rate', 0)
                    response += f"Filtered Tokens: {filtered_count} ({filtered_rate:.1f}%)\n"
                    
                    # Get verified tokens count
                    verified = stats.get('verified', {})
                    verified_count = verified.get('total_passed', 0)
                    verified_rate = verified.get('pass_rate', 0)
                    response += f"Verified Tokens: {verified_count} ({verified_rate:.1f}%)\n"
                    
                    # Add last update time
                    if 'timestamp' in stats:
                        last_update = datetime.fromtimestamp(stats['timestamp']).strftime('%Y-%m-%d %H:%M:%S')
                        response += f"\nLast Update: {last_update}"
                    
                    await update.message.reply_text(response)
                else:
                    await update.message.reply_text("No pipeline statistics available. Please try again later.")
            except Exception as e:
                logger.error(f"Error loading pipeline stats: {str(e)}")
                await update.message.reply_text("Error loading pipeline statistics. Please try again later.")
        except Exception as e:
            logger.error(f"Error in stats command: {str(e)}")
    
    async def token_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Handle the /token command
        """
        try:
            # Check if token address is provided
            if not context.args or len(context.args) < 1:
                await update.message.reply_text("Please provide a token address. Example: /token <address>")
                return
            
            token_address = context.args[0].strip()
            
            # Validate token address
            if not self.is_valid_token_address(token_address):
                await update.message.reply_text("Invalid token address. Please provide a valid Solana token address.")
                return
            
            await update.message.reply_text(f"Fetching details for token {token_address}...")
            
            # Load discovered tokens
            all_tokens = []
            for file in ["data/verified_tokens.json", "data/filtered_tokens.json", "data/discovered_tokens.json"]:
                tokens = self.load_tokens(file)
                if tokens and 'tokens' in tokens:
                    all_tokens.extend(tokens['tokens'])
            
            # Find token by address
            token = None
            for t in all_tokens:
                if t.get('token_address', '').lower() == token_address.lower():
                    token = t
                    break
            
            if token:
                # Generate response
                symbol = token.get('symbol', 'Unknown')
                name = token.get('name', 'Unknown')
                price = token.get('price_usd', 0)
                volume = token.get('volume_24h_usd', 0)
                liquidity = token.get('liquidity_usd', 0)
                
                response = f"🪙 *{symbol}* - {name}\n\n"
                response += f"Address: `{token_address}`\n"
                response += f"Price: ${price:.8f}\n"
                response += f"24h Volume: ${volume:,.2f}\n"
                response += f"Liquidity: ${liquidity:,.2f}\n"
                
                # Add verification info if available
                if 'verified' in token:
                    response += f"Verified: {'✅' if token['verified'] else '❌'}\n"
                
                # Add risk level if available
                if 'security_data' in token and 'risk_level' in token['security_data']:
                    risk_level = token['security_data']['risk_level']
                    risk_emoji = '🔴' if risk_level >= 4 else '🟠' if risk_level == 3 else '🟢'
                    response += f"Risk: {risk_emoji} Level {risk_level}/5\n"
                
                # Add risk factors if available
                if 'security_data' in token and 'risk_factors' in token['security_data']:
                    risk_factors = token['security_data']['risk_factors']
                    if risk_factors:
                        response += f"\n⚠️ Risk Factors:\n"
                        for factor in risk_factors[:5]:  # Limit to first 5
                            response += f"- {factor}\n"
                
                # Add secure factors if available
                if 'security_data' in token and 'secure_factors' in token['security_data']:
                    secure_factors = token['security_data']['secure_factors']
                    if secure_factors:
                        response += f"\n✅ Secure Factors:\n"
                        for factor in secure_factors[:5]:  # Limit to first 5
                            response += f"- {factor}\n"
                
                await update.message.reply_text(response)
            else:
                await update.message.reply_text(f"Token {token_address} not found in the discovery database.")
        except Exception as e:
            logger.error(f"Error in token command: {str(e)}")
            await update.message.reply_text("Error fetching token details. Please try again later.")
    
    async def status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Handle the /status command
        """
        try:
            # Get bot uptime
            uptime = time.time() - self.start_time
            uptime_str = self.format_uptime(uptime)
            
            # Generate response
            response = "🤖 Bot Status:\n\n"
            response += f"Uptime: {uptime_str}\n"
            response += f"Errors: {self.error_count}\n"
            
            # Check pipeline status
            pipeline_running = self.check_pipeline_running()
            response += f"Pipeline Running: {'✅' if pipeline_running else '❌'}\n"
            
            # Add API status if available
            api_status = self.load_api_status()
            if api_status:
                response += "\n📡 API Status:\n"
                for api, status in api_status.items():
                    status_emoji = '✅' if status == 'healthy' else '⚠️' if status == 'degraded' else '❌'
                    response += f"{status_emoji} {api}: {status}\n"
            
            await update.message.reply_text(response)
        except Exception as e:
            logger.error(f"Error in status command: {str(e)}")
    
    async def unknown_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Handle unknown commands
        """
        try:
            await update.message.reply_text("Unknown command. Use /help to see available commands.")
        except Exception as e:
            logger.error(f"Error in unknown command: {str(e)}")
    
    def is_valid_token_address(self, address: str) -> bool:
        """
        Validate a token address
        
        Args:
            address: Token address to validate
            
        Returns:
            Whether the address is valid
        """
        # Basic validation: check if it's a valid length and contains valid characters
        # Solana addresses are 32-44 characters base58 encoded
        import re
        return bool(re.match(r'^[1-9A-HJ-NP-Za-km-z]{32,44}$', address))
    
    def load_tokens(self, filepath: str) -> Optional[Dict[str, Any]]:
        """
        Load tokens from a file
        
        Args:
            filepath: Path to the tokens file
            
        Returns:
            Dictionary with tokens or None if file not found or invalid
        """
        try:
            if os.path.exists(filepath):
                with open(filepath, 'r') as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Error loading tokens from {filepath}: {str(e)}")
        
        return None
    
    def load_pipeline_stats(self) -> Optional[Dict[str, Any]]:
        """
        Load pipeline statistics
        
        Returns:
            Dictionary with pipeline stats or None if file not found or invalid
        """
        filepath = "data/pipeline_stats.json"
        try:
            if os.path.exists(filepath):
                with open(filepath, 'r') as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Error loading pipeline stats: {str(e)}")
        
        return None
    
    def load_api_status(self) -> Optional[Dict[str, str]]:
        """
        Load API status
        
        Returns:
            Dictionary with API status or None if file not found or invalid
        """
        filepath = "data/api_health_state.json"
        try:
            if os.path.exists(filepath):
                with open(filepath, 'r') as f:
                    data = json.load(f)
                    
                    # Extract status for each API
                    api_status = {}
                    for api, api_data in data.items():
                        api_status[api] = api_data.get('status', 'unknown')
                    
                    return api_status
        except Exception as e:
            logger.error(f"Error loading API status: {str(e)}")
        
        return None
    
    def check_pipeline_running(self) -> bool:
        """
        Check if the pipeline is running
        
        Returns:
            Whether the pipeline is running
        """
        # Check if any of the pipeline PID files exists
        pid_files = ["pipeline.pid", "resilient_pipeline.pid"]
        for pid_file in pid_files:
            if os.path.exists(pid_file):
                try:
                    with open(pid_file, 'r') as f:
                        pid = f.read().strip()
                        
                        # Check if process is running
                        if pid and os.path.exists(f"/proc/{pid}"):
                            return True
                except Exception:
                    pass
        
        return False
    
    def format_uptime(self, seconds: float) -> str:
        """
        Format uptime in seconds to a human-readable string
        
        Args:
            seconds: Uptime in seconds
            
        Returns:
            Formatted uptime string
        """
        days = int(seconds // 86400)
        seconds %= 86400
        hours = int(seconds // 3600)
        seconds %= 3600
        minutes = int(seconds // 60)
        seconds = int(seconds % 60)
        
        parts = []
        if days > 0:
            parts.append(f"{days}d")
        if hours > 0 or days > 0:
            parts.append(f"{hours}h")
        if minutes > 0 or hours > 0 or days > 0:
            parts.append(f"{minutes}m")
        parts.append(f"{seconds}s")
        
        return " ".join(parts)
    
    async def setup_application(self):
        """
        Set up the Telegram application
        """
        # Create the Application
        self.app = Application.builder().token(self.token).build()
        
        # Add command handlers
        self.app.add_handler(CommandHandler("start", self.start_command))
        self.app.add_handler(CommandHandler("help", self.help_command))
        self.app.add_handler(CommandHandler("discover", self.discover_command))
        self.app.add_handler(CommandHandler("stats", self.stats_command))
        self.app.add_handler(CommandHandler("token", self.token_command))
        self.app.add_handler(CommandHandler("status", self.status_command))
        
        # Add message handler for unknown commands
        self.app.add_handler(MessageHandler(filters.COMMAND, self.unknown_command))
        
        # Add error handler
        self.app.add_error_handler(self.error_handler)
    
    async def error_handler(self, update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Handle errors in the telegram bot
        """
        # Log the error
        logger.error(f"Telegram error: {context.error}")
        
        # Increment error count
        self.error_count += 1
        self.last_error = {
            "timestamp": time.time(),
            "error": str(context.error),
            "traceback": traceback.format_exc(),
            "update": update.to_dict() if hasattr(update, 'to_dict') else None
        }
        
        # Save error to file
        try:
            with open("logs/last_telegram_error.json", "w") as f:
                json.dump(self.last_error, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Error saving last error: {str(e)}")
    
    async def send_startup_message(self, chat_id: Union[int, str]) -> bool:
        """
        Send a startup message to a chat
        
        Args:
            chat_id: Telegram chat ID
            
        Returns:
            Whether the message was sent successfully
        """
        message = (
            "🚀 *Solana Memecoin Discovery Bot Started*\n\n"
            "I'm ready to help you discover promising new tokens on Solana.\n"
            "Use /help to see available commands."
        )
        
        return await self.send_message(chat_id, message)
    
    async def start(self):
        """
        Start the Telegram bot
        """
        if self.running:
            logger.warning("Bot is already running")
            return
        
        try:
            # Set up the application
            await self.setup_application()
            
            # Start the bot
            self.running = True
            
            # Send startup message to admin chat (if configured)
            admin_chat_id = os.environ.get("TELEGRAM_ADMIN_CHAT_ID")
            if admin_chat_id:
                await self.send_startup_message(admin_chat_id)
            
            # Start polling
            await self.app.run_polling()
        except Exception as e:
            self.running = False
            logger.error(f"Error starting bot: {str(e)}")
            
            self.error_count += 1
            self.last_error = {
                "timestamp": time.time(),
                "error": str(e),
                "traceback": traceback.format_exc(),
                "context": "start"
            }
            
            # Save error to file
            try:
                with open("logs/last_telegram_error.json", "w") as f:
                    json.dump(self.last_error, f, indent=2, default=str)
            except Exception as e2:
                logger.error(f"Error saving last error: {str(e2)}")
            
            # Raise for proper handling
            raise
    
    async def stop(self):
        """
        Stop the Telegram bot
        """
        if not self.running:
            logger.warning("Bot is not running")
            return
        
        try:
            # Stop the application
            if self.app:
                await self.app.stop()
                self.app = None
            
            self.running = False
            logger.info("Bot stopped")
        except Exception as e:
            logger.error(f"Error stopping bot: {str(e)}")
            
            self.error_count += 1
            self.last_error = {
                "timestamp": time.time(),
                "error": str(e),
                "traceback": traceback.format_exc(),
                "context": "stop"
            }

async def main():
    """
    Main function to start the bot
    """
    # Check if token is available
    if not os.environ.get("TELEGRAM_BOT_TOKEN"):
        logger.error("TELEGRAM_BOT_TOKEN environment variable not set")
        return
    
    bot = ResilientTelegramBot()
    
    try:
        # Start the bot
        await bot.start()
    except KeyboardInterrupt:
        # Handle Ctrl+C
        logger.info("Keyboard interrupt received, stopping bot...")
        await bot.stop()
    except Exception as e:
        # Handle other errors
        logger.error(f"Error in main function: {str(e)}")
        
        # Try to stop the bot
        try:
            await bot.stop()
        except Exception as e2:
            logger.error(f"Error stopping bot after error: {str(e2)}")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received, exiting...")