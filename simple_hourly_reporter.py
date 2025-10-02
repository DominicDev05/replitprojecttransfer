"""
Simple Hourly Reporter - Sends clean hourly statistics to Telegram
Sends reports at the top of each hour (e.g., 17:00, 18:00, 19:00)
"""
import os
import requests
import logging
from datetime import datetime, timezone

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SimpleHourlyReporter:
    """Simple hourly statistics reporter - sends at top of each hour"""
    
    def __init__(self):
        self.telegram_token = os.environ.get("TELEGRAM_BOT_TOKEN")
        self.telegram_channel = os.environ.get("TELEGRAM_CHANNEL_ID")
        self.last_hour_sent = None  # Track which hour we last sent (0-23)
        
        # Simple counters
        self.tokens_discovered = 0
        self.tokens_passed_volume = 0
        self.tokens_passed_security = 0
        self.tokens_passed_social = 0
        self.tokens_ai_analyzed = 0
        self.signals_sent = 0
        self.buy_signals = 0
        self.learning_signals = 0
        
        logger.info("✅ Simple Hourly Reporter initialized")
        logger.info(f"   Next report will send at top of hour (e.g., 17:00, 18:00, 19:00)")
    
    def check_and_send(self):
        """Check if we should send a report (at top of each hour)"""
        now = datetime.now()
        current_hour = now.hour
        
        # Send if we're at a new hour and haven't sent for this hour yet
        if current_hour != self.last_hour_sent:
            logger.info(f"📊 New hour detected ({current_hour}:00) - sending hourly report")
            self.send_report()
            self.last_hour_sent = current_hour
            self.reset_counters()
        else:
            logger.debug(f"⏰ Same hour ({current_hour}), skipping report")
    
    def send_report(self):
        """Generate and send hourly report to Telegram"""
        now = datetime.now()
        
        # Calculate the period this report covers
        if self.last_hour_sent is None:
            period_text = f"Period: Startup - {now.hour}:00"
        else:
            period_text = f"Period: {self.last_hour_sent:02d}:00-{now.hour:02d}:00"
        
        # Build simple funnel report
        report = f"""📊 **HOURLY PIPELINE REPORT**
🕐 {period_text}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━

**📈 TOKEN FUNNEL:**

🔍 Discovered: {self.tokens_discovered} tokens
    ↓
✅ Passed Volume: {self.tokens_passed_volume} tokens
    ↓
🔒 Passed Security: {self.tokens_passed_security} tokens
    ↓
🐦 Passed Social: {self.tokens_passed_social} tokens
    ↓
🤖 AI Analyzed: {self.tokens_ai_analyzed} tokens
    ↓
📤 Signals Sent: {self.signals_sent} signals

━━━━━━━━━━━━━━━━━━━━━━━━━━━━

**🚀 SIGNAL BREAKDOWN:**
• BUY Signals: {self.buy_signals}
• LEARNING Signals: {self.learning_signals}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━"""
        
        # Send to Telegram
        if self.telegram_token and self.telegram_channel:
            try:
                url = f"https://api.telegram.org/bot{self.telegram_token}/sendMessage"
                payload = {
                    'chat_id': self.telegram_channel,
                    'text': report,
                    'parse_mode': 'Markdown',
                    'disable_web_page_preview': True
                }
                response = requests.post(url, json=payload, timeout=10)
                if response.status_code == 200:
                    logger.info("✅ Hourly report sent successfully")
                else:
                    logger.error(f"❌ Telegram error: {response.status_code}")
            except Exception as e:
                logger.error(f"❌ Failed to send report: {e}")
        else:
            logger.warning("⚠️ Missing Telegram credentials, skipping report")
    
    def reset_counters(self):
        """Reset all counters for next hour"""
        self.tokens_discovered = 0
        self.tokens_passed_volume = 0
        self.tokens_passed_security = 0
        self.tokens_passed_social = 0
        self.tokens_ai_analyzed = 0
        self.signals_sent = 0
        self.buy_signals = 0
        self.learning_signals = 0
        logger.info("🔄 Counters reset for next hour")
    
    # Simple logging methods
    def log_discovery(self, count):
        self.tokens_discovered += count
    
    def log_volume_passed(self):
        self.tokens_passed_volume += 1
    
    def log_security_passed(self):
        self.tokens_passed_security += 1
    
    def log_social_passed(self):
        self.tokens_passed_social += 1
    
    def log_ai_analyzed(self, signal_type):
        self.tokens_ai_analyzed += 1
        if signal_type in ['SNIPER', 'HIGH_CONVICTION', 'EARLY_ENTRY']:
            self.buy_signals += 1
        elif signal_type == 'LEARNING':
            self.learning_signals += 1
    
    def log_signal_sent(self):
        self.signals_sent += 1


# Global instance
simple_reporter = SimpleHourlyReporter()
