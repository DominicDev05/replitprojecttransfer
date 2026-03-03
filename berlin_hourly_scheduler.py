"""
Berlin Timezone Hourly Report Scheduler
Sends reports EXACTLY at XX:00 Berlin time, once per hour only
Shows overall bot performance and all currently tracked positions
DURABLE PERSISTENCE: All metrics stored in PostgreSQL database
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
from hourly_metrics_db import metrics_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BERLIN_TZ = ZoneInfo("Europe/Berlin")
SCHEDULER_LOCK_FILE = "/tmp/berlin_scheduler.lock"

class BerlinHourlyScheduler:
    """Scheduler that sends reports at exact top of hour in Berlin timezone"""
    
    def __init__(self, state_manager=None):
        self.telegram_token = os.environ.get("TELEGRAM_BOT_TOKEN")
        # Admin channel for hourly reports only
        self.admin_channel = "-1002792384211"
        
        # Reference to the global state manager (injected to avoid circular imports)
        self.state_manager = state_manager
        
        # DURABLE METRICS: All counters now persisted in PostgreSQL via metrics_db
        # No more in-memory counters - everything survives restarts
        
        logger.info("✅ Berlin Hourly Scheduler initialized with DURABLE PostgreSQL persistence")
        logger.info(f"   Timezone: Europe/Berlin")
    
    def _get_last_report_slot_from_db(self) -> Optional[datetime]:
        """Load the last report slot from PostgreSQL database"""
        return metrics_db.get_last_report_slot()
    
    def _save_report_timestamp_to_db(self, report_slot: datetime):
        """Save the report timestamp to PostgreSQL database"""
        metrics_db.update_last_report_time(report_slot)
    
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
                # SAFETY CHECK: Ensure we're truly at or past the hour boundary
                # Prevents 04:59:XX wake-ups from being treated as 05:00:00
                now = datetime.now(BERLIN_TZ)
                if now.minute > 0:
                    # We woke up BEFORE the hour boundary (e.g., 04:59:30) - sleep to next hour
                    next_hour_boundary = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
                    seconds_to_sleep = (next_hour_boundary - now).total_seconds()
                    logger.warning(f"⚠️ EARLY WAKE-UP: {now.strftime('%H:%M:%S')} - sleeping {seconds_to_sleep:.1f}s more to reach {next_hour_boundary.strftime('%H:%M')}")
                    await asyncio.sleep(seconds_to_sleep + 0.1)  # Add 100ms buffer
                    now = datetime.now(BERLIN_TZ)
                
                # Now we're guaranteed to be at or past the hour boundary
                current_hour_timestamp = self._get_current_hour_timestamp()
                
                logger.info("="*80)
                logger.info(f"🕐 TOP OF HOUR CHECK: {now.strftime('%Y-%m-%d %H:%M:%S')} Berlin")
                logger.info(f"📌 Current hour timestamp: {current_hour_timestamp}")
                logger.info("="*80)
                
                # CROSS-PROCESS LOCK: Acquire exclusive lock to prevent duplicate sends
                # This prevents both old and new bot processes from sending simultaneously
                lock_file = None
                try:
                    lock_file = open(SCHEDULER_LOCK_FILE, 'w')
                    # Try to acquire exclusive lock (blocks until available)
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
                    logger.info("🔒 Acquired file lock - performing atomic DB check-and-set")
                    
                    # Create datetime object for this hour slot (for database comparison)
                    # Now safe because we're guaranteed to be at XX:00:YY or later
                    current_hour_dt = now.replace(minute=0, second=0, microsecond=0)
                    
                    # 🚀 ATOMIC DATABASE CHECK-AND-SET: Prevents ALL race conditions
                    # This uses SELECT FOR UPDATE to lock the database row during check+update
                    should_send = metrics_db.check_and_set_report_slot(current_hour_dt)
                    
                    if should_send:
                        logger.info(f"📊 SENDING REPORT: {current_hour_dt.strftime('%H:%M')} Berlin")
                        logger.info(f"   [AUDIT] Report slot {current_hour_timestamp} atomically reserved")
                        
                        # Send the report with exact hour slot (prevents 04:59 vs 05:00 display bugs)
                        await self.send_report(hour_slot=current_hour_dt)
                        
                        logger.info(f"✅ Report sent successfully for {current_hour_timestamp}")
                    else:
                        logger.warning(f"⏭️ SKIPPING: Another scheduler already sent report for {current_hour_timestamp}")
                        logger.warning(f"   [AUDIT] Database lock prevented duplicate")
                    
                finally:
                    # Release file lock
                    if lock_file:
                        fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
                        lock_file.close()
                        logger.debug("🔓 Released file lock")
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
    
    async def send_report(self, hour_slot: Optional[datetime] = None):
        """Generate and send hourly report in funnel format - reads from PostgreSQL"""
        # Use hour slot for accurate report time (not current time which could be 04:59 or 05:01)
        if hour_slot is None:
            hour_slot = datetime.now(BERLIN_TZ).replace(minute=0, second=0, microsecond=0)
        
        logger.info(f"📝 Generating report for hour slot: {hour_slot.strftime('%H:%M')} Berlin...")
        
        # ATOMIC: Get stats snapshot and reset in single transaction (prevents race condition)
        stats = metrics_db.get_and_reset_stats()
        logger.info(f"📊 Atomic snapshot: {stats['discovered']} discovered, {stats['buy_signals']} buy signals (stats now reset)")
        
        # Calculate hours since last report (default 1.0)
        period_hours = 1.0
        
        # Get all actively monitored positions from injected state manager
        active_positions = []
        if self.state_manager:
            try:
                logger.info(f"📊 Fetching active positions from state_manager...")
                active_positions = self.state_manager.get_all_active_states()
                logger.info(f"📊 Retrieved {len(active_positions)} active positions")
                for pos in active_positions:
                    logger.info(f"   - {pos.symbol}: {pos.current_roi_pct:+.1f}% ROI")
            except Exception as e:
                logger.error(f"Failed to get active positions: {e}", exc_info=True)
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
        
        # Calculate next report time (always 1 hour from this hour slot)
        next_hour = (hour_slot + timedelta(hours=1))
        next_report_time = next_hour.strftime('%H:%M:%S')
        
        # Build watchlist section from shared JSON file written by start_bot.py watchlist scan
        watchlist_text = ""
        try:
            with open('/tmp/watchlist_hourly.json', 'r') as _wf:
                _wl_data = json.load(_wf)
            _wl_total = _wl_data.get('total', 0)
            _wl_tiers = _wl_data.get('tiers', {})
            _wl_triggered = _wl_data.get('triggered_this_hour', 0)
            if _wl_total > 0 or _wl_triggered > 0:
                watchlist_text = (
                    f"\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                    f"📋 WATCHLIST (24/7 Monitoring):\n"
                    f"   Tokens tracked: {_wl_total}\n"
                    f"   Active (HIGH tier): {_wl_tiers.get('HIGH', 0)}\n"
                    f"   Watching (MEDIUM): {_wl_tiers.get('MEDIUM', 0)}\n"
                    f"   Low priority: {_wl_tiers.get('LOW', 0)}\n"
                    f"   Triggered full analysis this hour: {_wl_triggered}\n"
                )
            # Reset triggered_this_hour so next hour starts from 0
            _wl_data['triggered_this_hour'] = 0
            with open('/tmp/watchlist_hourly.json', 'w') as _wf:
                json.dump(_wl_data, _wf)
        except Exception:
            watchlist_text = ""

        # Build gate breakdown section from rejected_reasons if tokens were evaluated but dropped
        gate_breakdown_text = ""
        rejected_reasons = stats.get('rejected_reasons', {})
        social_passed = stats.get('social_passed', 0)
        ai_analyzed = stats.get('ai_analyzed', 0)
        tokens_blocked = social_passed - ai_analyzed
        if rejected_reasons and tokens_blocked > 0:
            sorted_reasons = sorted(rejected_reasons.items(), key=lambda x: x[1], reverse=True)[:6]
            gate_lines = "\n".join(f"   {label}: {count}" for label, count in sorted_reasons)
            gate_breakdown_text = f"\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n🔬 GATE BREAKDOWN ({social_passed} evaluated → {ai_analyzed} passed):\n{gate_lines}\n"

        # Build funnel-based report using DATABASE stats and HOUR SLOT time
        report = f"""📊 HOURLY PIPELINE REPORT
⏰ {hour_slot.strftime('%Y-%m-%d %H:%M')}
⏱️ Period: {period_hours} hours

━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📈 TOKEN FUNNEL (Passing Only):

🔍 Discovered: {stats['discovered']} tokens
    ↓
✅ Passed Volume: {stats['validation_passed']} tokens
    ↓
🔒 Passed Security: {stats['security_passed']} tokens
    ↓
🐦 Passed Social: {stats['social_passed']} tokens
    ↓
🤖 AI Analyzed: {stats['ai_analyzed']} tokens
    ↓
📤 Signals Sent: {stats['total_signals']} signals
{gate_breakdown_text}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🚀 SIGNAL BREAKDOWN:
• BUY Signals: {stats['buy_signals']}
• LEARNING Signals: {stats['learning_signals']}

📊 Currently Monitoring: {len(active_positions)} tokens

• TP Signals: {stats['tp_signals']}
• Sell Signals: {stats['sell_signals']}
{watchlist_text}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🏆 TOP 3 TOKENS:
{top_3_text}
Report Time: {hour_slot.strftime('%H:%M')} Berlin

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
                    logger.info(f"✅ REPORT SENT SUCCESSFULLY to ADMIN channel at {hour_slot.strftime('%H:%M')} Berlin time")
                    logger.info(f"✅ Message delivered to channel {self.admin_channel}")
                    
                    # Log successful send to audit table
                    metrics_db.log_telegram_send(
                        message_type='HOURLY_REPORT',
                        channel_id=self.admin_channel,
                        message_text=report,
                        status_code=response.status_code,
                        success=True,
                        report_hour_slot=hour_slot,
                        telegram_response=response.text[:500]  # Truncate response
                    )
                    
                    # Stats already reset atomically by get_and_reset_stats() - no separate reset needed
                    logger.info("✅ Report sent and stats reset atomically")
                else:
                    logger.error(f"❌ Telegram API error: {response.status_code}")
                    logger.error(f"❌ Response: {response.text}")
                    
                    # Log failed send to audit table
                    metrics_db.log_telegram_send(
                        message_type='HOURLY_REPORT',
                        channel_id=self.admin_channel,
                        message_text=report,
                        status_code=response.status_code,
                        success=False,
                        error_message=response.text[:500],
                        report_hour_slot=hour_slot
                    )
            except Exception as e:
                logger.error(f"❌ Failed to send report: {e}", exc_info=True)
                
                # Log exception to audit table
                metrics_db.log_telegram_send(
                    message_type='HOURLY_REPORT',
                    channel_id=self.admin_channel,
                    message_text=report if 'report' in locals() else 'Report generation failed',
                    status_code=None,
                    success=False,
                    error_message=str(e),
                    report_hour_slot=hour_slot
                )
        else:
            logger.error("⚠️ Missing Telegram credentials!")
            logger.error(f"   Token present: {bool(self.telegram_token)}")
            logger.error(f"   Channel ID: {self.admin_channel}")
    
    # ===== DATABASE LOGGING METHODS =====
    # All metrics now persisted in PostgreSQL for durability
    
    def log_discovery(self, count: int):
        """Log discovered tokens count to PostgreSQL"""
        metrics_db.increment_counter('discovered', count)
    
    def log_volume_passed(self, count: int = 1):
        """Log tokens that passed volume screening to PostgreSQL"""
        metrics_db.increment_counter('validation_passed', count)
    
    def log_security_passed(self):
        """Log security verification passed to PostgreSQL"""
        metrics_db.increment_counter('security_passed', 1)
    
    def log_social_passed(self):
        """Log social verification passed to PostgreSQL"""
        metrics_db.increment_counter('social_passed', 1)
    
    def log_ai_analyzed(self, signal_type: str):
        """Log AI analysis to PostgreSQL (tracks all AI-analyzed tokens regardless of send status)"""
        metrics_db.increment_counter('ai_analyzed', 1)
    
    def log_signal_sent(self, signal_type: str):
        """
        Log signal sent to PostgreSQL after successful Telegram delivery.
        This increments buy_signals/learning_signals counters only for actually sent signals.
        Args:
            signal_type: The signal type (SNIPER, HIGH_CONVICTION, EARLY_ENTRY, LEARNING, DATA_COLLECTION)
        """
        metrics_db.increment_counter('total_signals', 1)
        
        if signal_type in ['SNIPER', 'HIGH_CONVICTION', 'EARLY_ENTRY']:
            metrics_db.increment_counter('buy_signals', 1)
        elif signal_type in ['LEARNING', 'DATA_COLLECTION']:
            metrics_db.increment_counter('learning_signals', 1)
    
    def log_tp_signal(self):
        """Log take-profit signal to PostgreSQL"""
        metrics_db.increment_counter('tp_signals', 1)
    
    def log_sell_signal(self):
        """Log sell signal to PostgreSQL"""
        metrics_db.increment_counter('sell_signals', 1)
    
    def log_token_roi(self, token_name: str, roi_percent: float):
        """Log token ROI for exit signals (TP/SELL)"""
        try:
            logger.info(f"📊 Recording ROI: {token_name} at {roi_percent:+.1f}%")
            # Store ROI data in PostgreSQL for performance tracking
            # This helps track average exit ROI and improve AI learning
            metrics_db.log_exit_roi(token_name, roi_percent)
        except Exception as e:
            logger.error(f"❌ Failed to log token ROI: {e}")


# Global instance - state_manager will be injected after initialization in start_bot.py
berlin_scheduler = BerlinHourlyScheduler(state_manager=None)
