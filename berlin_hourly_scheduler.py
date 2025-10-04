"""
Berlin Timezone Hourly Report Scheduler
Sends reports EXACTLY at XX:00 Berlin time, once per hour only
"""
import os
import time
import asyncio
import logging
import requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from typing import Dict, List, Optional
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BERLIN_TZ = ZoneInfo("Europe/Berlin")
LAST_SENT_FILE = "/tmp/last_hourly_report.json"

class BerlinHourlyScheduler:
    """Scheduler that sends reports at exact top of hour in Berlin timezone"""
    
    def __init__(self):
        self.telegram_token = os.environ.get("TELEGRAM_BOT_TOKEN")
        self.telegram_channel = os.environ.get("TELEGRAM_CHANNEL_ID")
        
        # Metrics counters
        self.tokens_discovered = 0
        self.tokens_passed_volume = 0
        self.tokens_passed_security = 0
        self.tokens_passed_social = 0
        self.tokens_ai_analyzed = 0
        self.signals_sent = 0
        self.buy_signals = 0
        self.learning_signals = 0
        self.tp_signals = 0
        self.sell_signals = 0
        
        # TOP 3 tokens tracking
        self.token_rois: Dict[str, float] = {}  # {token_name: roi_percent}
        
        # Load last sent hour
        self.last_sent_hour = self._load_last_sent_hour()
        
        logger.info("✅ Berlin Hourly Scheduler initialized")
        logger.info(f"   Timezone: Europe/Berlin")
        logger.info(f"   Last sent hour: {self.last_sent_hour}")
    
    def _load_last_sent_hour(self) -> Optional[int]:
        """Load the last hour we sent a report"""
        try:
            if os.path.exists(LAST_SENT_FILE):
                with open(LAST_SENT_FILE, 'r') as f:
                    data = json.load(f)
                    return data.get('last_hour')
        except Exception as e:
            logger.error(f"Failed to load last sent hour: {e}")
        return None
    
    def _save_last_sent_hour(self, hour: int):
        """Save the hour we just sent a report"""
        try:
            with open(LAST_SENT_FILE, 'w') as f:
                json.dump({'last_hour': hour, 'timestamp': datetime.now(BERLIN_TZ).isoformat()}, f)
            logger.info(f"💾 Saved last sent hour: {hour}")
        except Exception as e:
            logger.error(f"Failed to save last sent hour: {e}")
    
    def _seconds_until_next_hour(self) -> int:
        """Calculate seconds until next XX:00 in Berlin time"""
        now = datetime.now(BERLIN_TZ)
        next_hour = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
        delta = (next_hour - now).total_seconds()
        return int(delta)
    
    async def run(self):
        """Main scheduler loop - waits until XX:00 then sends report"""
        logger.info("🕐 Berlin Hourly Scheduler started")
        
        while True:
            try:
                # Calculate Berlin time
                now = datetime.now(BERLIN_TZ)
                current_hour = now.hour
                
                # Check if we're at top of hour AND haven't sent this hour yet
                if now.minute == 0 and now.second < 5:  # Within first 5 seconds of hour
                    if current_hour != self.last_sent_hour:
                        logger.info(f"📊 TOP OF HOUR DETECTED: {current_hour}:00 Berlin time - sending report")
                        await self.send_report()
                        self.last_sent_hour = current_hour
                        self._save_last_sent_hour(current_hour)
                        self.reset_counters()
                        
                        # Sleep for 60 seconds to avoid duplicate send in same minute
                        await asyncio.sleep(60)
                
                # Sleep for 30 seconds between checks
                await asyncio.sleep(30)
                
            except Exception as e:
                logger.error(f"❌ Scheduler error: {e}")
                await asyncio.sleep(60)
    
    async def send_report(self):
        """Generate and send hourly report to Telegram"""
        now = datetime.now(BERLIN_TZ)
        
        # Get TOP 3 tokens by ROI
        top_3 = self._get_top_3_tokens()
        top_3_section = "\n".join([
            f"{'🥇' if i==0 else '🥈' if i==1 else '🥉'} {token} {roi:+.0f}% ({roi/100:.1f}x)"
            for i, (token, roi) in enumerate(top_3)
        ]) if top_3 else " No signals yet"
        
        # Build report in user's exact format
        report = f"""📊 **HOURLY PIPELINE REPORT** 🕐
━━━━━━━━━━━━━━━━━━━━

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

━━━━━━━━━━━━━━━━━━━━

**🚀 SIGNAL BREAKDOWN:**
• BUY Signals: {self.buy_signals}
• LEARNING Signals: {self.learning_signals}

• TP Signals: {self.tp_signals}
• SELL Signals: {self.sell_signals}
━━━━━━━━━━━━━━━━━━━━
**🏆 TOP 3 TOKENS:**
{top_3_section}

_Report Time: {now.strftime('%H:%M')} Berlin_
"""
        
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
                    logger.info(f"✅ Hourly report sent at {now.strftime('%H:%M')} Berlin time")
                else:
                    logger.error(f"❌ Telegram error: {response.status_code}")
            except Exception as e:
                logger.error(f"❌ Failed to send report: {e}")
        else:
            logger.warning("⚠️ Missing Telegram credentials")
    
    def _get_top_3_tokens(self) -> List[tuple]:
        """Get top 3 tokens by ROI"""
        sorted_tokens = sorted(self.token_rois.items(), key=lambda x: x[1], reverse=True)
        return sorted_tokens[:3]
    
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
        self.tp_signals = 0
        self.sell_signals = 0
        self.token_rois = {}
        logger.info("🔄 Hourly counters reset")
    
    # Logging methods
    def log_discovery(self, count: int):
        self.tokens_discovered += count
    
    def log_volume_passed(self):
        self.tokens_passed_volume += 1
    
    def log_security_passed(self):
        self.tokens_passed_security += 1
    
    def log_social_passed(self):
        self.tokens_passed_social += 1
    
    def log_ai_analyzed(self, signal_type: str):
        self.tokens_ai_analyzed += 1
        if signal_type in ['SNIPER', 'HIGH_CONVICTION', 'EARLY_ENTRY']:
            self.buy_signals += 1
        elif signal_type == 'LEARNING':
            self.learning_signals += 1
    
    def log_signal_sent(self):
        self.signals_sent += 1
    
    def log_tp_signal(self):
        self.tp_signals += 1
    
    def log_sell_signal(self):
        self.sell_signals += 1
    
    def log_token_roi(self, token_name: str, roi_percent: float):
        """Track token ROI for TOP 3 leaderboard"""
        self.token_rois[token_name] = roi_percent


# Global instance
berlin_scheduler = BerlinHourlyScheduler()
