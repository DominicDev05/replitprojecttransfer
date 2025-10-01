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
    
    def __init__(self):
        self.telegram_token = os.environ.get('TELEGRAM_BOT_TOKEN')
        self.telegram_channel = os.environ.get('TELEGRAM_CHANNEL_ID')
        
        # Statistics counters
        self.reset_counters()
        self.start_time = datetime.now()
        self.last_report_time = datetime.now()
        
        logger.info("📊 Hourly Statistics Reporter initialized")
        logger.info(f"   Telegram Channel: {self.telegram_channel}")
        logger.info(f"   Reporting interval: Every 60 minutes")
    
    def reset_counters(self):
        """Reset all statistics counters for a new hour"""
        self.stats = {
            'discovered': 0,
            'validation_passed': 0,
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
    
    def log_validation_passed(self, token_name: str):
        """Log token passing validation"""
        self.stats['validation_passed'] += 1
        self.stats['unique_tokens'].add(token_name)
    
    def log_volume_blocked(self, token_name: str):
        """Log token blocked for volume manipulation"""
        self.stats['volume_blocked'] += 1
        self.stats['rejected_reasons']['Volume Manipulation'] += 1
    
    def log_chart_blocked(self, token_name: str, reason: str):
        """Log token blocked by chart safety filter"""
        self.stats['chart_blocked'] += 1
        self.stats['rejected_reasons'][f'Chart Safety ({reason})'] += 1
    
    def log_market_failed(self, token_name: str):
        """Log token failing market validation"""
        self.stats['market_failed'] += 1
        self.stats['rejected_reasons']['No Trading Pairs'] += 1
    
    def log_security_failed(self, token_name: str, reason: str):
        """Log token failing security checks"""
        self.stats['security_failed'] += 1
        self.stats['rejected_reasons'][f'Security ({reason})'] += 1
    
    def log_social_passed(self, token_name: str):
        """Log token passing social verification"""
        self.stats['social_passed'] += 1
    
    def log_social_failed(self, token_name: str):
        """Log token failing social verification"""
        self.stats['social_failed'] += 1
        self.stats['rejected_reasons']['Social Verification'] += 1
    
    def log_ai_analyzed(self, token_name: str, signal_type: str, confidence: float):
        """Log AI analysis"""
        self.stats['ai_analyzed'] += 1
        
        if signal_type == 'BUY':
            self.stats['buy_signals'] += 1
            self.stats['total_signals'] += 1
        elif signal_type in ['LEARNING', 'DATA_COLLECTION']:
            self.stats['learning_signals'] += 1
            self.stats['total_signals'] += 1
    
    def log_telegram_sent(self, token_name: str, signal_type: str):
        """Log successful Telegram send"""
        self.stats['telegram_sent'] += 1
    
    def log_telegram_failed(self, token_name: str, error: str):
        """Log failed Telegram send"""
        self.stats['telegram_failed'] += 1
    
    def log_api_error(self):
        """Log API error"""
        self.stats['api_errors'] += 1
    
    def log_rate_limit(self):
        """Log rate limit hit"""
        self.stats['rate_limits'] += 1
    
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
        
        # Build report
        report = f"""📊 **HOURLY PIPELINE STATISTICS**
⏰ {now.strftime('%Y-%m-%d %H:%M:%S')}
⏱️ Reporting Period: {hours:.1f} hours

━━━━━━━━━━━━━━━━━━━━━━━━━━━━

**🔍 DISCOVERY STAGE:**
• Tokens Discovered: **{self.stats['discovered']}**
• Unique Tokens Processed: **{len(self.stats['unique_tokens'])}**
• API Errors: {self.stats['api_errors']}
• Rate Limits Hit: {self.stats['rate_limits']}

**✅ VALIDATION PIPELINE:**
• Passed Initial Validation: **{self.stats['validation_passed']}** ({validation_rate:.1f}%)
• Volume Manipulation Blocked: **{self.stats['volume_blocked']}**
• Chart Safety Blocked: **{self.stats['chart_blocked']}**
• Market Validation Failed: **{self.stats['market_failed']}**
• Security Failed: **{self.stats['security_failed']}**

**🐦 SOCIAL VERIFICATION:**
• Passed: **{self.stats['social_passed']}** ({social_rate:.1f}%)
• Failed: **{self.stats['social_failed']}**

**🤖 AI ANALYSIS STAGE:**
• Tokens Analyzed: **{self.stats['ai_analyzed']}**
• BUY Signals: **{self.stats['buy_signals']}** 🚀
• LEARNING Signals: **{self.stats['learning_signals']}** 📚
• Total Signals: **{self.stats['total_signals']}**

**📤 TELEGRAM DELIVERY:**
• Successfully Sent: **{self.stats['telegram_sent']}** ✅
• Failed to Send: **{self.stats['telegram_failed']}** ❌

━━━━━━━━━━━━━━━━━━━━━━━━━━━

**📉 TOP REJECTION REASONS:**"""

        # Add top rejection reasons
        if self.stats['rejected_reasons']:
            sorted_reasons = sorted(self.stats['rejected_reasons'].items(), key=lambda x: x[1], reverse=True)[:5]
            for reason, count in sorted_reasons:
                report += f"\n• {reason}: **{count}** tokens"
        else:
            report += "\n• No rejections this hour"

        report += f"""

━━━━━━━━━━━━━━━━━━━━━━━━━━━

**📊 PIPELINE EFFICIENCY:**
• Discovery → Validation: **{validation_rate:.1f}%**
• Validation → Social: **{(self.stats['social_passed'] / self.stats['validation_passed'] * 100) if self.stats['validation_passed'] > 0 else 0:.1f}%**
• Social → AI: **{(self.stats['ai_analyzed'] / self.stats['social_passed'] * 100) if self.stats['social_passed'] > 0 else 0:.1f}%**
• AI → Signals: **{(self.stats['total_signals'] / self.stats['ai_analyzed'] * 100) if self.stats['ai_analyzed'] > 0 else 0:.1f}%**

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
        if self.should_send_report():
            logger.info("📊 Generating hourly statistics report...")
            
            report = self.generate_report()
            success = self.send_report_to_telegram(report)
            
            if success:
                logger.info("✅ Hourly report sent successfully")
                # Reset counters for next hour
                self.reset_counters()
                self.last_report_time = datetime.now()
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
        
        return success


# Global instance
stats_reporter = HourlyStatisticsReporter()
