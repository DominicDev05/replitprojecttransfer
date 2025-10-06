"""
Berlin Timezone Hourly Report Scheduler
Sends reports EXACTLY at XX:00 Berlin time, once per hour only
Shows overall bot performance and all currently tracked positions
"""
import os
import time
import asyncio
import logging
import requests
import math
import fcntl
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from typing import Dict, List, Optional
import json
import threading
from token_tracking_state import TrackingStateManager, MonitoringStatus

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BERLIN_TZ = ZoneInfo("Europe/Berlin")
LAST_SENT_FILE = "/tmp/last_hourly_report.json"
SCHEDULER_LOCK_FILE = "/tmp/berlin_scheduler.lock"

class BerlinHourlyScheduler:
    """Scheduler that sends reports at exact top of hour in Berlin timezone"""
    
    def __init__(self, state_manager=None):
        self.telegram_token = os.environ.get("TELEGRAM_BOT_TOKEN")
        # Admin channel for hourly reports only
        self.admin_channel = "-1002792384211"
        
        # Reference to the global state manager (injected to avoid circular imports)
        self.state_manager = state_manager
        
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
        
        # Load last sent timestamp
        self.last_sent_timestamp = self._load_last_sent_timestamp()
        
        logger.info("✅ Berlin Hourly Scheduler initialized")
        logger.info(f"   Timezone: Europe/Berlin")
        logger.info(f"   Last sent: {self.last_sent_timestamp}")
    
    def _load_last_sent_timestamp(self) -> Optional[str]:
        """Load the last timestamp we sent a report (ISO format with date+hour)"""
        try:
            if os.path.exists(LAST_SENT_FILE):
                with open(LAST_SENT_FILE, 'r') as f:
                    data = json.load(f)
                    return data.get('last_sent_timestamp')
        except Exception as e:
            logger.error(f"Failed to load last sent timestamp: {e}")
        return None
    
    def _save_last_sent_timestamp(self, timestamp_str: str):
        """Save the timestamp we just sent a report (ISO format) - atomic operation"""
        try:
            # Write to temp file first, then atomically rename
            temp_file = LAST_SENT_FILE + ".tmp"
            with open(temp_file, 'w') as f:
                json.dump({'last_sent_timestamp': timestamp_str}, f)
            # Atomic rename - this prevents race conditions
            os.replace(temp_file, LAST_SENT_FILE)
            logger.info(f"💾 Saved last sent timestamp: {timestamp_str}")
        except Exception as e:
            logger.error(f"Failed to save last sent timestamp: {e}")
    
    def _get_current_hour_timestamp(self) -> str:
        """Get current hour timestamp in format: YYYY-MM-DD-HH (e.g., 2025-10-04-18)"""
        now = datetime.now(BERLIN_TZ)
        return now.strftime("%Y-%m-%d-%H")
    
    def _seconds_until_next_hour(self) -> int:
        """Calculate seconds until next XX:00 in Berlin time"""
        now = datetime.now(BERLIN_TZ)
        next_hour = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
        delta = (next_hour - now).total_seconds()
        # Use ceil() to round up - ensures we wake AFTER hour boundary, not before
        # Prevents early wake-ups (e.g., 10:59:59 → waits until 11:00:00+)
        return math.ceil(delta)
    
    async def run(self):
        """Main scheduler loop - sleeps until XX:00 then sends report"""
        logger.info("="*80)
        logger.info("🕐 Berlin Hourly Scheduler STARTING")
        logger.info("="*80)
        
        # Initial sleep to next top of hour
        now_berlin = datetime.now(BERLIN_TZ)
        initial_sleep = self._seconds_until_next_hour()
        next_hour = now_berlin + timedelta(seconds=initial_sleep)
        logger.info(f"⏰ Current Berlin time: {now_berlin.strftime('%H:%M:%S')}")
        logger.info(f"⏰ Sleeping {initial_sleep}s until next top of hour: {next_hour.strftime('%H:%M:%S')}")
        await asyncio.sleep(initial_sleep)
        
        logger.info("✅ Wake up! Starting hourly loop...")
        
        while True:
            try:
                # We're now at or just past top of hour in Berlin time
                current_hour_timestamp = self._get_current_hour_timestamp()
                now = datetime.now(BERLIN_TZ)
                
                logger.info("="*80)
                logger.info(f"🕐 TOP OF HOUR CHECK: {now.strftime('%Y-%m-%d %H:%M:%S')} Berlin")
                logger.info(f"📌 Current hour timestamp: {current_hour_timestamp}")
                logger.info(f"📌 Last sent timestamp: {self.last_sent_timestamp}")
                logger.info("="*80)
                
                # CROSS-PROCESS LOCK: Acquire exclusive lock to prevent duplicate sends
                # This prevents both old and new bot processes from sending simultaneously
                lock_file = None
                try:
                    lock_file = open(SCHEDULER_LOCK_FILE, 'w')
                    # Try to acquire exclusive lock (blocks until available)
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
                    logger.info("🔒 Acquired scheduler lock - checking if report needed")
                    
                    # Re-load timestamp from file to catch reports sent by other processes
                    file_timestamp = self._load_last_sent_timestamp()
                    
                    if file_timestamp == current_hour_timestamp:
                        logger.warning(f"⏭️ SKIPPING: Another scheduler already sent report for {current_hour_timestamp}")
                        # Update our in-memory timestamp
                        self.last_sent_timestamp = file_timestamp
                    elif current_hour_timestamp != self.last_sent_timestamp:
                        logger.info(f"📊 SENDING REPORT: {now.strftime('%H:%M')} Berlin")
                        
                        await self.send_report()
                        
                        # Save AFTER successful send - atomic operation
                        self.last_sent_timestamp = current_hour_timestamp
                        self._save_last_sent_timestamp(current_hour_timestamp)
                        self.reset_counters()
                        
                        logger.info(f"✅ Report sent successfully for {current_hour_timestamp}")
                    else:
                        logger.warning(f"⏭️ SKIPPING: Already sent report for {current_hour_timestamp}")
                    
                finally:
                    # Release lock
                    if lock_file:
                        fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
                        lock_file.close()
                        logger.info("🔓 Released scheduler lock")
                
                # Sleep until next top of hour
                sleep_duration = self._seconds_until_next_hour()
                
                # Prevent tight loop: minimum 10 seconds sleep
                if sleep_duration < 10:
                    sleep_duration = max(10, 3600 - sleep_duration % 3600)
                
                next_report_time = (now + timedelta(seconds=sleep_duration)).strftime('%H:%M:%S')
                logger.info(f"⏰ Sleeping {sleep_duration}s until next report at {next_report_time} Berlin")
                await asyncio.sleep(sleep_duration)
                
            except Exception as e:
                logger.error(f"❌ SCHEDULER ERROR: {e}", exc_info=True)
                # On error, sleep 1 minute then retry
                logger.info("⏰ Error recovery: sleeping 60s then retrying...")
                await asyncio.sleep(60)
    
    async def send_report(self):
        """Generate and send hourly report in funnel format"""
        now = datetime.now(BERLIN_TZ)
        logger.info(f"📝 Generating report for {now.strftime('%H:%M')} Berlin...")
        
        # Calculate hours since last report (default 1.0)
        period_hours = 1.0
        
        # Get all actively monitored positions from injected state manager
        active_positions = []
        if self.state_manager:
            try:
                active_positions = self.state_manager.get_all_active_states()
            except Exception as e:
                logger.error(f"Failed to get active positions: {e}")
        else:
            logger.warning("⚠️ No state manager available - cannot show active positions")
        
        # Sort by ROI descending for TOP 3
        active_positions.sort(key=lambda s: s.current_roi_pct, reverse=True)
        
        # Build TOP 3 TOKENS section
        top_3_text = ""
        if active_positions:
            for i, state in enumerate(active_positions[:3], 1):
                emoji = "🥇" if i == 1 else "🥈" if i == 2 else "🥉"
                multiplier = (state.current_roi_pct / 100) + 1
                
                # Calculate time held
                hours_held = (time.time() - state.entry_time) / 3600
                if hours_held < 1:
                    time_held = f"{int(hours_held * 60)}m"
                else:
                    time_held = f"{hours_held:.1f}h"
                
                # Format with MC progression (Entry MC → NOW MC)
                entry_mc = state.entry_market_cap if hasattr(state, 'entry_market_cap') else state.current_market_cap / multiplier
                top_3_text += f"{emoji} {state.symbol} {state.current_roi_pct:+.0f}% ({multiplier:.2f}x)\n"
                top_3_text += f"Entry: ${entry_mc:,.0f} --> NOW: ${state.current_market_cap:,.0f} | Held: {time_held}\n\n"
        
        if not top_3_text:
            top_3_text = "No active positions yet\n"
        
        # Calculate next report time (always at least 1 hour from now, rounded to top of hour)
        # Add 1 hour + 1 minute to ensure we always get the NEXT hourly boundary
        next_hour = (now + timedelta(hours=1, minutes=1)).replace(minute=0, second=0, microsecond=0)
        next_report_time = next_hour.strftime('%H:%M:%S')
        
        # Build funnel-based report
        report = f"""📊 HOURLY PIPELINE REPORT
⏰ {now.strftime('%Y-%m-%d %H:%M')}
⏱️ Period: {period_hours} hours

━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📈 TOKEN FUNNEL (Passing Only):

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

🚀 SIGNAL BREAKDOWN:
• BUY Signals: {self.buy_signals}
• LEARNING Signals: {self.learning_signals}
• TP Signals: {self.tp_signals}
• Sell Signals: {self.sell_signals}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🏆 TOP 3 TOKENS:
{top_3_text}
Report Time: {now.strftime('%H:%M')} Berlin

⏱️ NEXT REPORT: {next_report_time}
"""
        
        # Send to Admin Telegram channel
        if self.telegram_token and self.admin_channel:
            try:
                url = f"https://api.telegram.org/bot{self.telegram_token}/sendMessage"
                payload = {
                    'chat_id': self.admin_channel,
                    'text': report,
                    'disable_web_page_preview': True
                }
                logger.info(f"📤 Sending report to ADMIN channel {self.admin_channel}...")
                logger.info(f"📝 Report length: {len(report)} characters")
                
                response = requests.post(url, json=payload, timeout=10)
                
                logger.info(f"📡 Telegram response status: {response.status_code}")
                
                if response.status_code == 200:
                    logger.info(f"✅ REPORT SENT SUCCESSFULLY to ADMIN channel at {now.strftime('%H:%M')} Berlin time")
                    logger.info(f"✅ Message delivered to channel {self.admin_channel}")
                else:
                    logger.error(f"❌ Telegram API error: {response.status_code}")
                    logger.error(f"❌ Response: {response.text}")
            except Exception as e:
                logger.error(f"❌ Failed to send report: {e}", exc_info=True)
        else:
            logger.error("⚠️ Missing Telegram credentials!")
            logger.error(f"   Token present: {bool(self.telegram_token)}")
            logger.error(f"   Channel ID: {self.admin_channel}")
    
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
    
    def log_volume_passed(self, count: int = 1):
        """Log tokens that passed volume screening (supports batch counts)"""
        self.tokens_passed_volume += count
    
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


# Global instance - state_manager will be injected after initialization in start_bot.py
berlin_scheduler = BerlinHourlyScheduler(state_manager=None)
