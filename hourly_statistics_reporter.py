"""
Hourly Statistics Reporter - Sends comprehensive pipeline statistics to Telegram every hour
Uses PostgreSQL database for persistence across republishing
"""
import os
import logging
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Any
import requests
import json
from collections import defaultdict
from models import app, db, HourlyStatistics

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class HourlyStatisticsReporter:
    """Tracks and reports comprehensive pipeline statistics every hour"""
    
    def __init__(self):
        self.telegram_token = os.environ.get('TELEGRAM_BOT_TOKEN')
        self.telegram_channel = os.environ.get('TELEGRAM_CHANNEL_ID')
        
        # 🔒 RACE CONDITION FIX: Add lock to prevent duplicate reports
        self._sending_report = False
        
        # Load persisted data or initialize fresh
        self._load_persisted_data()
        
        logger.info("📊 Hourly Statistics Reporter initialized (Database-backed)")
        logger.info(f"   Telegram Channel: {self.telegram_channel}")
        logger.info(f"   Reporting interval: Every 60 minutes")
        
        # Show time until next report
        if self.last_report_time:
            time_since = (datetime.now() - self.last_report_time).total_seconds() / 60
            time_remaining = max(0, 60 - time_since)
            logger.info(f"   ⏰ Next report in: {time_remaining:.1f} minutes")
            logger.info(f"   📊 Current stats: {self.stats['discovered']} discovered, {self.stats['telegram_sent']} sent")
    
    def _load_persisted_data(self):
        """Load persisted statistics from database with robust validation"""
        try:
            with app.app_context():
                # Get or create the first (and only) statistics row
                stats_row = db.session.query(HourlyStatistics).first()
                
                if stats_row:
                    # Load from database
                    self.stats = {
                        'discovered': stats_row.discovered,
                        'validation_passed': stats_row.validation_passed,
                        'security_passed': stats_row.security_passed,
                        'volume_blocked': stats_row.volume_blocked,
                        'chart_blocked': stats_row.chart_blocked,
                        'market_failed': stats_row.market_failed,
                        'security_failed': stats_row.security_failed,
                        'social_passed': stats_row.social_passed,
                        'social_failed': stats_row.social_failed,
                        'ai_analyzed': stats_row.ai_analyzed,
                        'buy_signals': stats_row.buy_signals,
                        'learning_signals': stats_row.learning_signals,
                        'total_signals': stats_row.total_signals,
                        'tp_signals': getattr(stats_row, 'tp_signals', 0),
                        'sell_signals': getattr(stats_row, 'sell_signals', 0),
                        'telegram_sent': stats_row.telegram_sent,
                        'telegram_failed': stats_row.telegram_failed,
                        'unique_tokens': set(json.loads(stats_row.unique_tokens)),
                        'rejected_reasons': defaultdict(int, json.loads(stats_row.rejected_reasons)),
                        'top_performers': json.loads(stats_row.top_performers),
                        'api_errors': stats_row.api_errors,
                        'rate_limits': stats_row.rate_limits
                    }
                    
                    self.last_report_time = stats_row.last_report_time
                    self.start_time = stats_row.start_time
                    
                    # Derive hour slot from last report time (zero out minutes/seconds)
                    self.last_report_slot = self.last_report_time.replace(minute=0, second=0, microsecond=0)
                    
                    logger.info("✅ Loaded persisted statistics from database")
                    logger.info(f"   Last report: {self.last_report_time.strftime('%Y-%m-%d %H:%M:%S')}")
                    logger.info(f"   Last report slot: {self.last_report_slot.strftime('%Y-%m-%d %H:00:00')}")
                else:
                    # Create new row
                    self.reset_counters()
                    self.start_time = datetime.now()
                    self.last_report_time = datetime.now()
                    # Initialize hour slot
                    self.last_report_slot = self.last_report_time.replace(minute=0, second=0, microsecond=0)
                    self._save_to_database()
                    logger.info("📝 Created new statistics in database")
        
        except Exception as e:
            logger.error(f"❌ Error loading from database: {e} - starting fresh")
            # Fall back to fresh counters
            self.reset_counters()
            self.start_time = datetime.now()
            self.last_report_time = datetime.now()
            # Initialize hour slot
            self.last_report_slot = self.last_report_time.replace(minute=0, second=0, microsecond=0)
    
    def _save_to_database(self):
        """Save current statistics to database for persistence"""
        try:
            with app.app_context():
                # Get or create the first (and only) statistics row
                stats_row = db.session.query(HourlyStatistics).first()
                
                if not stats_row:
                    # Create new row
                    stats_row = HourlyStatistics()
                    db.session.add(stats_row)
                
                # Update all fields
                stats_row.discovered = self.stats['discovered']
                stats_row.validation_passed = self.stats['validation_passed']
                stats_row.security_passed = self.stats['security_passed']
                stats_row.volume_blocked = self.stats['volume_blocked']
                stats_row.chart_blocked = self.stats['chart_blocked']
                stats_row.market_failed = self.stats['market_failed']
                stats_row.security_failed = self.stats['security_failed']
                stats_row.social_passed = self.stats['social_passed']
                stats_row.social_failed = self.stats['social_failed']
                stats_row.ai_analyzed = self.stats['ai_analyzed']
                stats_row.buy_signals = self.stats['buy_signals']
                stats_row.learning_signals = self.stats['learning_signals']
                stats_row.total_signals = self.stats['total_signals']
                stats_row.tp_signals = self.stats['tp_signals']
                stats_row.sell_signals = self.stats['sell_signals']
                stats_row.telegram_sent = self.stats['telegram_sent']
                stats_row.telegram_failed = self.stats['telegram_failed']
                stats_row.api_errors = self.stats['api_errors']
                stats_row.rate_limits = self.stats['rate_limits']
                
                # JSON fields
                stats_row.unique_tokens = json.dumps(list(self.stats['unique_tokens']))
                stats_row.rejected_reasons = json.dumps(dict(self.stats['rejected_reasons']))
                stats_row.top_performers = json.dumps(self.stats['top_performers'])
                
                # Timestamps
                stats_row.last_report_time = self.last_report_time
                stats_row.start_time = self.start_time
                
                db.session.commit()
            
        except Exception as e:
            logger.error(f"❌ Error saving statistics to database: {e}")
            with app.app_context():
                db.session.rollback()
    
    def reset_counters(self):
        """Reset all statistics counters for a new hour"""
        self.stats = {
            'discovered': 0,
            'validation_passed': 0,
            'security_passed': 0,
            'volume_blocked': 0,
            'chart_blocked': 0,
            'market_failed': 0,
            'security_failed': 0,
            'social_passed': 0,
            'social_failed': 0,
            'ai_analyzed': 0,
            'buy_signals': 0,
            'learning_signals': 0,
            'total_signals': 0,
            'tp_signals': 0,
            'sell_signals': 0,
            'telegram_sent': 0,
            'telegram_failed': 0,
            'unique_tokens': set(),
            'rejected_reasons': defaultdict(int),
            'top_performers': [],
            'api_errors': 0,
            'rate_limits': 0
        }
    
    def log_discovery(self, count: int):
        """Log discovered tokens count"""
        self.stats['discovered'] += count
        self._save_to_database()
    
    def log_validation_passed(self, token_name: str):
        """Log token passing validation"""
        self.stats['validation_passed'] += 1
        self.stats['unique_tokens'].add(token_name)
        self._save_to_database()
    
    def log_volume_blocked(self, token_name: str):
        """Log token blocked for volume manipulation"""
        self.stats['volume_blocked'] += 1
        self.stats['rejected_reasons']['Volume Manipulation'] += 1
        self._save_to_database()
    
    def log_chart_blocked(self, token_name: str, reason: str):
        """Log token blocked by chart safety filter"""
        self.stats['chart_blocked'] += 1
        self.stats['rejected_reasons'][f'Chart Safety ({reason})'] += 1
        self._save_to_database()
    
    def log_market_failed(self, token_name: str):
        """Log token failing market validation"""
        self.stats['market_failed'] += 1
        self.stats['rejected_reasons']['No Trading Pairs'] += 1
        self._save_to_database()
    
    def log_security_passed(self, token_name: str):
        """Log token passing security checks"""
        self.stats['security_passed'] += 1
        self._save_to_database()
    
    def log_security_failed(self, token_name: str, reason: str):
        """Log token failing security checks"""
        self.stats['security_failed'] += 1
        self.stats['rejected_reasons'][f'Security ({reason})'] += 1
        self._save_to_database()
    
    def log_social_passed(self, token_name: str):
        """Log token passing social verification"""
        self.stats['social_passed'] += 1
        self._save_to_database()
    
    def log_social_failed(self, token_name: str):
        """Log token failing social verification"""
        self.stats['social_failed'] += 1
        self.stats['rejected_reasons']['Social Verification'] += 1
        self._save_to_database()
    
    def log_ai_analyzed(self, token_name: str, signal_type: str, confidence: float):
        """Log AI analysis"""
        self.stats['ai_analyzed'] += 1
        
        if signal_type == 'BUY':
            self.stats['buy_signals'] += 1
            self.stats['total_signals'] += 1
        elif signal_type in ['LEARNING', 'DATA_COLLECTION']:
            self.stats['learning_signals'] += 1
            self.stats['total_signals'] += 1
        
        self._save_to_database()
    
    def log_telegram_sent(self, token_name: str, signal_type: str):
        """Log successful Telegram send"""
        self.stats['telegram_sent'] += 1
        self._save_to_database()
    
    def log_telegram_failed(self, token_name: str, error: str):
        """Log failed Telegram send"""
        self.stats['telegram_failed'] += 1
        self._save_to_database()
    
    def log_tp_signal(self, token_name: str):
        """Log take-profit signal sent"""
        self.stats['tp_signals'] += 1
        self._save_to_database()
        logger.info(f"📊 TP signal logged for {token_name} (total: {self.stats['tp_signals']})")
    
    def log_sell_signal(self, token_name: str):
        """Log sell signal sent"""
        self.stats['sell_signals'] += 1
        self._save_to_database()
        logger.info(f"📊 SELL signal logged for {token_name} (total: {self.stats['sell_signals']})")
    
    def log_api_error(self):
        """Log API error"""
        self.stats['api_errors'] += 1
        self._save_to_database()
    
    def log_rate_limit(self):
        """Log rate limit hit"""
        self.stats['rate_limits'] += 1
        self._save_to_database()
    
    def should_send_report(self) -> bool:
        """Check if it's time to send hourly report - hour-slot comparison"""
        now = datetime.now()
        
        # Compute current hour slot (zero out minutes/seconds/microseconds)
        current_slot = now.replace(minute=0, second=0, microsecond=0)
        
        # Send report if we've entered a new hour slot
        # This triggers on the FIRST check after the hour changes
        # e.g., last report at 14:21 (slot 14:00) → next check at 15:04 (slot 15:00) → SEND!
        return current_slot != self.last_report_slot
    
    def generate_report(self) -> str:
        """Generate comprehensive statistics report"""
        now = datetime.now()
        
        # Get top 3 tokens by ROI from signal tracking
        top_tokens = self._get_top_performing_tokens()
        top_tokens_text = "\n".join([f"  {i+1}. {t['name']}: {t['roi']:+.1f}%" for i, t in enumerate(top_tokens)]) if top_tokens else "  No signals tracked yet"
        
        # The report covers stats from last_report_slot to now
        # Show the period covered (e.g., "15:00-16:00" if collected during that hour)
        report_period_start = self.last_report_slot.strftime('%H:00')
        report_period_end = now.strftime('%H:00')
        
        # Build clean funnel report
        report = f"""📊 **HOURLY PIPELINE REPORT**
🕐 Period: {report_period_start}-{report_period_end}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━

**📈 TOKEN FUNNEL:**

🔍 Discovered: {self.stats['discovered']} tokens
    ↓
✅ Passed Volume: {self.stats['validation_passed']} tokens
    ↓
🔒 Passed Security: {self.stats['security_passed']} tokens
    ↓
🐦 Passed Social: {self.stats['social_passed']} tokens
    ↓
🤖 AI Analyzed: {self.stats['ai_analyzed']} tokens
    ↓
📤 Signals Sent: {self.stats['telegram_sent']} signals

━━━━━━━━━━━━━━━━━━━━━━━━━━━━

**🚀 SIGNAL BREAKDOWN:**
• BUY Signals: {self.stats['buy_signals']}
• LEARNING Signals: {self.stats['learning_signals']}
• 💰 TP Signals: {self.stats['tp_signals']}
• 🚨 SELL Signals: {self.stats['sell_signals']}

**🏆 TOP 3 TOKENS:**
{top_tokens_text}
"""
        
        return report
    
    def _get_top_performing_tokens(self) -> List[Dict[str, Any]]:
        """Get top 3 performing tokens from exit signals database"""
        try:
            with app.app_context():
                # Get top 3 completed exit signals by ROI
                from models import ExitSignal
                
                top_exits = db.session.query(ExitSignal).filter(
                    ExitSignal.exit_roi_pct.isnot(None),
                    ExitSignal.exit_type == 'SELL'  # Only completed exits
                ).order_by(
                    ExitSignal.exit_roi_pct.desc()
                ).limit(3).all()
                
                if not top_exits:
                    return []
                
                return [
                    {
                        'name': exit.token_name,
                        'roi': exit.exit_roi_pct
                    }
                    for exit in top_exits
                ]
        except Exception as e:
            logger.debug(f"Could not load top performers: {e}")
            return []
    
    def send_report_to_telegram(self, report: str):
        """Send statistics report to Telegram"""
        if not self.telegram_token or not self.telegram_channel:
            logger.error("❌ Missing Telegram credentials for statistics report")
            return False
        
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
                logger.info("✅ Hourly statistics report sent to Telegram successfully")
                return True
            else:
                logger.error(f"❌ Telegram API error: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Failed to send statistics report: {str(e)}")
            return False
    
    def send_hourly_report(self):
        """Generate and send hourly report if it's time"""
        # 🔒 RACE CONDITION FIX: Prevent duplicate sends with lock
        if self._sending_report:
            logger.debug("⏭️ Skipping report check - already sending")
            return
        
        time_since_last = (datetime.now() - self.last_report_time).total_seconds() / 60
        logger.debug(f"⏰ Time since last report: {time_since_last:.1f} minutes (need 60 for next report)")
        
        if self.should_send_report():
            # 🔒 Set lock IMMEDIATELY to prevent race condition
            self._sending_report = True
            old_time = self.last_report_time  # Initialize before try block
            old_slot = self.last_report_slot
            
            try:
                # ⏰ Update timestamp AND slot BEFORE sending to prevent duplicates
                now = datetime.now()
                self.last_report_time = now
                self.last_report_slot = now.replace(minute=0, second=0, microsecond=0)
                
                logger.info("📊 Generating hourly statistics report...")
                
                report = self.generate_report()
                success = self.send_report_to_telegram(report)
                
                if success:
                    logger.info("✅ Hourly report sent successfully")
                    # Reset counters for next hour
                    self.reset_counters()
                    # CRITICAL: Persist the reset state immediately
                    self._save_to_database()
                else:
                    logger.error("❌ Failed to send hourly report")
                    # Restore old timestamp AND slot if send failed
                    self.last_report_time = old_time
                    self.last_report_slot = old_slot
                    # Save restored state to prevent skipping next hour
                    self._save_to_database()
            
            except Exception as e:
                logger.error(f"❌ Exception during hourly report: {e}")
                # Restore old timestamp AND slot on exception
                self.last_report_time = old_time
                self.last_report_slot = old_slot
            
            finally:
                # 🔓 ALWAYS release lock, even on exceptions
                self._sending_report = False
    
    def force_send_report(self):
        """Force send report immediately (for testing or manual trigger)"""
        logger.info("📊 Forcing statistics report...")
        report = self.generate_report()
        success = self.send_report_to_telegram(report)
        
        if success:
            logger.info("✅ Manual report sent successfully")
            self.reset_counters()
            now = datetime.now()
            self.last_report_time = now
            self.last_report_slot = now.replace(minute=0, second=0, microsecond=0)
            # CRITICAL: Persist the reset state immediately
            self._save_to_database()
        
        return success


# Global instance
stats_reporter = HourlyStatisticsReporter()
