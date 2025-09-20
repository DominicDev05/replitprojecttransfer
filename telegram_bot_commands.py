"""
Telegram Bot Command Handler

Handles bot commands like /stats to provide on-demand performance reports
and other interactive features for the CoinCatcher channel.
"""
import os
import json
import logging
import threading
import time
from typing import Dict, Any
import requests
from performance_reporter import PerformanceReporter

logger = logging.getLogger(__name__)

class TelegramBotCommandHandler:
    def __init__(self):
        self.bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
        self.channel_id = os.environ.get("TELEGRAM_CHANNEL_ID", "@coincatcheraibot")
        self.performance_reporter = PerformanceReporter()
        self.last_update_id = 0
        self.running = False
        
        logger.info("Telegram bot command handler initialized")
    
    def send_message(self, text: str, chat_id: str = None) -> bool:
        """🚫 SECURITY DISABLED: This sender bypassed bulletproof volume guard"""
        logger.error("🚫 SECURITY BREACH BLOCKED: telegram_bot_commands bypassed volume guard - use unified_sender.py")
        return False
        
        # OLD BYPASS CODE DISABLED:
        """Send a message to Telegram"""
        if not self.bot_token:
            logger.error("TELEGRAM_BOT_TOKEN not found")
            return False
        
        target_chat = chat_id if chat_id else self.channel_id
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        data = {
            "chat_id": target_chat,
            "text": text,
            "parse_mode": "HTML"
        }
        
        try:
            response = requests.post(url, data=data, timeout=10)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"Error sending message: {e}")
            return False
    
    def get_updates(self) -> Dict[str, Any]:
        """Get updates from Telegram Bot API"""
        if not self.bot_token:
            return {}
        
        url = f"https://api.telegram.org/bot{self.bot_token}/getUpdates"
        params = {
            "offset": self.last_update_id + 1,
            "timeout": 30,
            "limit": 10
        }
        
        try:
            response = requests.get(url, params=params, timeout=35)
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            logger.error(f"Error getting updates: {e}")
        
        return {}
    
    def handle_stats_command(self, chat_id: str, user_name: str = "User") -> bool:
        """Handle /stats command - generate and send performance report"""
        try:
            # Generate performance report
            signals = self.performance_reporter.load_tracked_signals()
            recent_signals = self.performance_reporter.get_last_72h_signals(signals)
            stats = self.performance_reporter.generate_performance_stats(recent_signals)
            message = self.performance_reporter.format_performance_message(stats)
            
            # Add command context
            header = f"📊 <b>Performance Report</b> (requested by {user_name})\n\n"
            full_message = header + message.replace("📊 <b>12-Hour Bot Performance Report</b>", "")
            
            # Send the report
            success = self.send_message(full_message, chat_id)
            
            if success:
                logger.info(f"📊 Stats report sent to {chat_id} (requested by {user_name})")
            else:
                logger.error(f"Failed to send stats report to {chat_id}")
            
            return success
            
        except Exception as e:
            logger.error(f"Error handling stats command: {e}")
            error_msg = "❌ Sorry, I couldn't generate the performance report right now. Please try again later."
            return self.send_message(error_msg, chat_id)
    
    def handle_help_command(self, chat_id: str) -> bool:
        """Handle /help command"""
        help_text = """
🤖 <b>CoinCatcher Bot Commands</b>

/stats - Get current performance report
/help - Show this help message

📊 The bot automatically sends performance reports every 12 hours and signals new token opportunities as they're discovered.
"""
        return self.send_message(help_text, chat_id)
    
    def process_message(self, message: Dict[str, Any]) -> None:
        """Process a single message"""
        try:
            # Extract message data
            chat_id = str(message.get("chat", {}).get("id", ""))
            text = message.get("text", "").strip()
            user = message.get("from", {})
            user_name = user.get("first_name", "User")
            
            if user.get("last_name"):
                user_name += f" {user.get('last_name')}"
            
            # Handle commands
            if text.lower() in ["/stats", "/stats@coincatcheraibot"]:
                logger.info(f"Stats command received from {user_name} ({chat_id})")
                self.handle_stats_command(chat_id, user_name)
            
            elif text.lower() in ["/help", "/help@coincatcheraibot", "/start"]:
                logger.info(f"Help command received from {user_name} ({chat_id})")
                self.handle_help_command(chat_id)
            
        except Exception as e:
            logger.error(f"Error processing message: {e}")
    
    def run_command_listener(self):
        """Main loop to listen for commands"""
        self.running = True
        logger.info("🤖 Telegram bot command listener started")
        
        while self.running:
            try:
                # Get updates from Telegram
                updates = self.get_updates()
                
                if updates.get("ok") and updates.get("result"):
                    for update in updates["result"]:
                        self.last_update_id = update["update_id"]
                        
                        # Process messages with text (commands)
                        if "message" in update and "text" in update["message"]:
                            self.process_message(update["message"])
                
                # Small delay to prevent excessive API calls
                time.sleep(1)
                
            except Exception as e:
                logger.error(f"Error in command listener: {e}")
                time.sleep(5)  # Wait longer on error
    
    def start_background_listener(self):
        """Start the command listener in a background thread"""
        if not self.bot_token:
            logger.warning("TELEGRAM_BOT_TOKEN not found - command listener disabled")
            return
        
        thread = threading.Thread(target=self.run_command_listener, daemon=True, name="BotCommandListener")
        thread.start()
        logger.info("🤖 Background command listener started")
    
    def stop(self):
        """Stop the command listener"""
        self.running = False
        logger.info("🤖 Telegram bot command listener stopped")

# Global instance
bot_command_handler = None

def initialize_bot_commands():
    """Initialize and start the bot command handler"""
    global bot_command_handler
    
    try:
        bot_command_handler = TelegramBotCommandHandler()
        bot_command_handler.start_background_listener()
        logger.info("🤖 Telegram bot commands initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize bot commands: {e}")

def test_stats_command():
    """Test function for the stats command"""
    handler = TelegramBotCommandHandler()
    
    # Test stats generation
    success = handler.handle_stats_command(handler.channel_id, "Test User")
    print(f"Stats command test result: {success}")

if __name__ == "__main__":
    test_stats_command()