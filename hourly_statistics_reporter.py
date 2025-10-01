"""
Hourly Statistics Reporter - Sends comprehensive pipeline statistics to Telegram every hour
"""
import os
import logging
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Any
import requests
import json
from collections import defaultdict

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class HourlyStatisticsReporter:
    """Tracks and reports comprehensive pipeline statistics every hour"""
    
    PERSISTENCE_FILE = "/tmp/hourly_stats_data.json"
    
    def __init__(self):
        self.telegram_token = os.environ.get('TELEGRAM_BOT_TOKEN')
        self.telegram_channel = os.environ.get('TELEGRAM_CHANNEL_ID')
        
        # Load persisted data or initialize fresh
        self._load_persisted_data()
        
        logger.info("📊 Hourly Statistics Reporter initialized")
        logger.info(f"   Telegram Channel: {self.telegram_channel}")
        logger.info(f"   Reporting interval: Every 60 minutes")
        
        # Show time until next report
        if self.last_report_time:
            time_since = (datetime.now() - self.last_report_time).total_seconds() / 60
            time_remaining = max(0, 60 - time_since)
            logger.info(f"   ⏰ Next report in: {time_remaining:.1f} minutes")
            logger.info(f"   📊 Current stats: {self.stats['discovered']} discovered, {self.stats['telegram_sent']} sent")
    
    def _load_persisted_data(self):
        """Load persisted statistics from disk with robust validation"""
        try:
            if os.path.exists(self.PERSISTENCE_FILE):
                with open(self.PERSISTENCE_FILE, 'r') as f:
                    data = json.load(f)
                
                # Validate required keys exist
                if 'stats' not in data or not isinstance(data['stats'], dict):
                    logger.warning("⚠️ Corrupted persistence file: missing or invalid 'stats'")
                    raise ValueError("Invalid stats data")
                
                # Get stats with validation
                stats = data['stats']
                
                # Initialize with defaults first
                self.reset_counters()
                
                # Restore each counter safely with validation
                for key in self.stats.keys():
                    if key in stats:
                        if key == 'unique_tokens':
                            # Convert list back to set
                            self.stats['unique_tokens'] = set(stats['unique_tokens'])
                        elif key == 'rejected_reasons':
                            # Convert dict back to defaultdict
                            self.stats['rejected_reasons'] = defaultdict(int, stats['rejected_reasons'])
                        else:
                            self.stats[key] = stats[key]
                
                # Restore timestamps
                last_report_str = data.get('last_report_time')
                if last_report_str:
                    self.last_report_time = datetime.fromisoformat(last_report_str)
                else:
                    self.last_report_time = datetime.now()
                
                start_time_str = data.get('start_time')
                if start_time_str:
                    self.start_time = datetime.fromisoformat(start_time_str)
                else:
                    self.start_time = datetime.now()
                
                logger.info("✅ Loaded persisted statistics from disk")
                logger.info(f"   Last report: {self.last_report_time.strftime('%Y-%m-%d %H:%M:%S')}")
            else:
                # No persisted data, start fresh
                self.reset_counters()
                self.start_time = datetime.now()
                self.last_report_time = datetime.now()
                logger.info("📝 Starting with fresh statistics")
        
        except Exception as e:
            logger.error(f"❌ Error loading persisted data: {e} - starting fresh")
            # Fall back to fresh counters
            self.reset_counters()
            self.start_time = datetime.now()
            self.last_report_time = datetime.now()
    
    def _save_to_disk(self):
        """Save current statistics to disk for persistence"""
        try:
            # Prepare data for JSON serialization
            data = {
                'stats': {
                    **self.stats,
                    'unique_tokens': list(self.stats['unique_tokens']),  # Convert set to list
                    'rejected_reasons': dict(self.stats['rejected_reasons'])  # Convert defaultdict to dict
                },
                'last_report_time': self.last_report_time.isoformat(),
                'start_time': self.start_time.isoformat()
            }
            
            # Atomic write using temp file
            temp_file = f"{self.PERSISTENCE_FILE}.tmp"
            with open(temp_file, 'w') as f:
                json.dump(data, f, indent=2)
            
            # Atomic rename
            os.replace(temp_file, self.PERSISTENCE_FILE)
            
        except Exception as e:
            logger.error(f"❌ Error saving statistics to disk: {e}")
    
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
        self._save_to_disk()
    
    def log_validation_passed(self, token_name: str):
        """Log token passing validation"""
        self.stats['validation_passed'] += 1
        self.stats['unique_tokens'].add(token_name)
        self._save_to_disk()
    
    def log_volume_blocked(self, token_name: str):
        """Log token blocked for volume manipulation"""
        self.stats['volume_blocked'] += 1
        self.stats['rejected_reasons']['Volume Manipulation'] += 1
        self._save_to_disk()
    
    def log_chart_blocked(self, token_name: str, reason: str):
        """Log token blocked by chart safety filter"""
        self.stats['chart_blocked'] += 1
        self.stats['rejected_reasons'][f'Chart Safety ({reason})'] += 1
        self._save_to_disk()
    
    def log_market_failed(self, token_name: str):
        """Log token failing market validation"""
        self.stats['market_failed'] += 1
        self.stats['rejected_reasons']['No Trading Pairs'] += 1
        self._save_to_disk()
    
    def log_security_passed(self, token_name: str):
        """Log token passing security checks"""
        self.stats['security_passed'] += 1
        self._save_to_disk()
    
    def log_security_failed(self, token_name: str, reason: str):
        """Log token failing security checks"""
        self.stats['security_failed'] += 1
        self.stats['rejected_reasons'][f'Security ({reason})'] += 1
        self._save_to_disk()
    
    def log_social_passed(self, token_name: str):
        """Log token passing social verification"""
        self.stats['social_passed'] += 1
        self._save_to_disk()
    
    def log_social_failed(self, token_name: str):
        """Log token failing social verification"""
        self.stats['social_failed'] += 1
        self.stats['rejected_reasons']['Social Verification'] += 1
        self._save_to_disk()
    
    def log_ai_analyzed(self, token_name: str, signal_type: str, confidence: float):
        """Log AI analysis"""
        self.stats['ai_analyzed'] += 1
        
        if signal_type == 'BUY':
            self.stats['buy_signals'] += 1
            self.stats['total_signals'] += 1
        elif signal_type in ['LEARNING', 'DATA_COLLECTION']:
            self.stats['learning_signals'] += 1
            self.stats['total_signals'] += 1
        
        self._save_to_disk()
    
    def log_telegram_sent(self, token_name: str, signal_type: str):
        """Log successful Telegram send"""
        self.stats['telegram_sent'] += 1
        self._save_to_disk()
    
    def log_telegram_failed(self, token_name: str, error: str):
        """Log failed Telegram send"""
        self.stats['telegram_failed'] += 1
        self._save_to_disk()
    
    def log_api_error(self):
        """Log API error"""
        self.stats['api_errors'] += 1
        self._save_to_disk()
    
    def log_rate_limit(self):
        """Log rate limit hit"""
        self.stats['rate_limits'] += 1
        self._save_to_disk()
    
    def should_send_report(self) -> bool:
        """Check if it's time to send hourly report"""
        time_since_last_report = datetime.now() - self.last_report_time
        return time_since_last_report >= timedelta(hours=1)
    
    def generate_report(self) -> str:
        """Generate comprehensive statistics report"""
        now = datetime.now()
        duration = now - self.last_report_time
        hours = duration.total_seconds() / 3600
        
        # Calculate pass rates
        total_discovered = self.stats['discovered']
        validation_rate = (self.stats['validation_passed'] / total_discovered * 100) if total_discovered > 0 else 0
        social_total = self.stats['social_passed'] + self.stats['social_failed']
        social_rate = (self.stats['social_passed'] / social_total * 100) if social_total > 0 else 0
        
        # Build clean funnel report (ONLY passing metrics - user preference)
        report = f"""📊 **HOURLY PIPELINE REPORT**
⏰ {now.strftime('%Y-%m-%d %H:%M:%S')}
⏱️ Period: {hours:.1f} hours

━━━━━━━━━━━━━━━━━━━━━━━━━━━━

**📈 TOKEN FUNNEL (Passing Only):**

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

**📊 CONVERSION RATES:**
• Discovery → AI: {(self.stats['ai_analyzed'] / self.stats['discovered'] * 100) if self.stats['discovered'] > 0 else 0:.1f}%
• AI → Signals: {(self.stats['total_signals'] / self.stats['ai_analyzed'] * 100) if self.stats['ai_analyzed'] > 0 else 0:.1f}%

**⏱️ NEXT REPORT:** {(now + timedelta(hours=1)).strftime('%H:%M:%S')}
"""
        
        return report
    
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
        time_since_last = (datetime.now() - self.last_report_time).total_seconds() / 60
        logger.debug(f"⏰ Time since last report: {time_since_last:.1f} minutes (need 60 for next report)")
        
        if self.should_send_report():
            logger.info("📊 Generating hourly statistics report...")
            
            report = self.generate_report()
            success = self.send_report_to_telegram(report)
            
            if success:
                logger.info("✅ Hourly report sent successfully")
                # Reset counters for next hour
                self.reset_counters()
                self.last_report_time = datetime.now()
                # CRITICAL: Persist the reset state immediately
                self._save_to_disk()
            else:
                logger.error("❌ Failed to send hourly report")
    
    def force_send_report(self):
        """Force send report immediately (for testing or manual trigger)"""
        logger.info("📊 Forcing statistics report...")
        report = self.generate_report()
        success = self.send_report_to_telegram(report)
        
        if success:
            logger.info("✅ Manual report sent successfully")
            self.reset_counters()
            self.last_report_time = datetime.now()
            # CRITICAL: Persist the reset state immediately
            self._save_to_disk()
        
        return success


# Global instance
stats_reporter = HourlyStatisticsReporter()
