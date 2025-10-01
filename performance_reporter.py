"""
12-Hour Performance Reporter

Automatically generates and sends performance summaries every 12 hours
showing the bot's success rate, average gains, and key statistics.
"""
import json
import time
import logging
import os
import asyncio
import threading
import traceback
from datetime import datetime, timedelta
from typing import Dict, List, Any
import requests

def debug_trace(tag: str):
    """Trace Telegram send with full stack"""
    stack = "".join(traceback.format_stack(limit=5))
    print(f"\n🚨 TELEGRAM SEND TRACED [{tag}] 🚨\n{stack}\n")

logger = logging.getLogger(__name__)

class PerformanceReporter:
    def __init__(self):
        self.signals_file = "tracked_signals.json"
        self.last_report_file = "last_performance_report.json"
        # SECURITY: Block direct telegram access - route through unified_sender only
        if not os.environ.get("FORCE_LEGACY_SENDER") == "1":
            self.bot_token = None
            self.channel_id = None
            logger.warning("🚫 BLOCKED_LEGACY_SENDER: performance_reporter telegram access blocked")
            logger.warning("🔒 Use unified_sender for any telegram notifications")
        else:
            self.bot_token = os.environ.get("TELEGRAM_BOT_TOKEN") 
            self.channel_id = os.environ.get("TELEGRAM_CHANNEL_ID", "@coincatcheraibot")
        
        logger.info("Performance Reporter initialized")
    
    def load_tracked_signals(self) -> List[Dict[str, Any]]:
        """Load tracked signals from file"""
        try:
            with open(self.signals_file, 'r') as f:
                data = json.load(f)
                # Handle both list and dict formats
                if isinstance(data, list):
                    return data
                elif isinstance(data, dict):
                    return data.get('tracked_tokens', [])
                else:
                    return []
        except (FileNotFoundError, json.JSONDecodeError):
            logger.warning("No tracked signals file found or invalid format")
            return []
    
    def get_last_72h_signals(self, signals: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Filter signals from last 72 hours"""
        cutoff_time = time.time() - (72 * 3600)  # 72 hours ago
        
        return [
            signal for signal in signals 
            if signal.get('timestamp', 0) > cutoff_time
        ]
    
    def calculate_token_roi(self, signal: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate ROI and profit metrics for a token"""
        entry_cap = signal.get('entry_market_cap', 0)
        current_cap = signal.get('last_market_cap', signal.get('current_market_cap', entry_cap))
        
        if entry_cap <= 0:
            return {
                'roi': 1.0,
                'profit_percent': 0,
                'target_hit': False,
                'status': 'error'
            }
        
        roi = current_cap / entry_cap
        profit_percent = (roi - 1) * 100
        
        # Check if targets were hit
        min_target = signal.get('target_min_x', 2.0)
        max_target = signal.get('target_max_x', 4.0)
        alerts = signal.get('alerts_sent', {})
        target_hit = alerts.get('min_target_reached', False) or roi >= min_target
        
        # Determine status
        hours_tracked = (time.time() - signal.get('timestamp', 0)) / 3600
        if hours_tracked >= 72:
            status = 'closed'
        else:
            status = 'tracking'
        
        return {
            'roi': round(roi, 2),
            'profit_percent': round(profit_percent, 1),
            'target_hit': target_hit,
            'status': status,
            'duration_hours': round(hours_tracked, 1)
        }
    
    def generate_performance_stats(self, signals: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate comprehensive performance statistics"""
        if not signals:
            return {
                'total_calls': 0,
                'profitable': 0,
                'unprofitable': 0,
                'targets_hit': 0,
                'avg_roi': 1.0,
                'avg_gain': 0,
                'win_rate': 0,
                'best_performer': None,
                'worst_performer': None
            }
        
        # Calculate metrics for each token
        enhanced_signals = []
        for signal in signals:
            metrics = self.calculate_token_roi(signal)
            enhanced_signal = {**signal, **metrics}
            enhanced_signals.append(enhanced_signal)
        
        # Calculate aggregate statistics
        total_calls = len(enhanced_signals)
        profitable = [s for s in enhanced_signals if s['roi'] > 1.0]
        unprofitable = [s for s in enhanced_signals if s['roi'] <= 1.0]
        targets_hit = [s for s in enhanced_signals if s.get('target_hit', False)]
        
        avg_roi = sum(s['roi'] for s in enhanced_signals) / total_calls
        avg_gain = sum(s['profit_percent'] for s in enhanced_signals) / total_calls
        win_rate = (len(profitable) / total_calls) * 100
        
        # Find top 3 best and worst performers
        sorted_by_roi = sorted(enhanced_signals, key=lambda x: x['roi'], reverse=True)
        best_performers = sorted_by_roi[:3]
        worst_performers = sorted_by_roi[-3:]
        
        # Calculate additional statistics
        closed_signals = [s for s in enhanced_signals if s.get('status') == 'closed']
        avg_duration = sum(s.get('duration_hours', 0) for s in closed_signals) / max(1, len(closed_signals))
        
        # Count signals by profit range
        big_winners = len([s for s in enhanced_signals if s['roi'] >= 3.0])
        moderate_winners = len([s for s in enhanced_signals if 1.5 <= s['roi'] < 3.0])
        small_winners = len([s for s in enhanced_signals if 1.0 < s['roi'] < 1.5])
        
        return {
            'total_calls': total_calls,
            'profitable': len(profitable),
            'unprofitable': len(unprofitable),
            'targets_hit': len(targets_hit),
            'avg_roi': round(avg_roi, 2),
            'avg_gain': round(avg_gain, 1),
            'win_rate': round(win_rate, 1),
            'avg_duration': round(avg_duration, 1),
            'big_winners': big_winners,
            'moderate_winners': moderate_winners,
            'small_winners': small_winners,
            'best_performers': [
                {
                    'name': p.get('name', 'Unknown'),
                    'roi': p['roi'],
                    'profit_percent': p['profit_percent']
                } for p in best_performers
            ],
            'worst_performers': [
                {
                    'name': p.get('name', 'Unknown'),
                    'roi': p['roi'],
                    'profit_percent': p['profit_percent']
                } for p in worst_performers
            ]
        }
    
    def format_performance_message(self, stats: Dict[str, Any]) -> str:
        """Format performance statistics as Telegram message"""
        if stats['total_calls'] == 0:
            return """📊 <b>Performance Report</b>

🔍 No signals tracked in the last 72 hours.
The bot is actively discovering new opportunities.

🤖 Next report in 12 hours."""
        
        # Performance emoji based on win rate
        if stats['win_rate'] >= 70:
            performance_emoji = "🔥"
        elif stats['win_rate'] >= 50:
            performance_emoji = "📈"
        else:
            performance_emoji = "⚡"
        
        # Format top 3 best performers
        best_list = ""
        for i, performer in enumerate(stats['best_performers'], 1):
            emoji = "🥇" if i == 1 else "🥈" if i == 2 else "🥉"
            best_list += f"{emoji} {performer['name']}: {performer['roi']}x ({performer['profit_percent']:+.1f}%)\n"
        
        # Format top 3 worst performers  
        worst_list = ""
        for i, performer in enumerate(stats['worst_performers'], 1):
            emoji = "🔴" if i == 1 else "🟠" if i == 2 else "🟡"
            worst_list += f"{emoji} {performer['name']}: {performer['roi']}x ({performer['profit_percent']:+.1f}%)\n"
        
        message = f"""📊 <b>Performance Report</b> {performance_emoji}

<b>📈 OVERVIEW (72h)</b>
🪙 Total Calls: <b>{stats['total_calls']}</b>
✅ Profitable: <b>{stats['profitable']}</b> | ❌ Unprofitable: <b>{stats['unprofitable']}</b>
🎯 Targets Hit: <b>{stats['targets_hit']}</b>
⏱️ Avg Duration: <b>{stats['avg_duration']}h</b>

<b>📊 PERFORMANCE</b>
📈 Average ROI: <b>{stats['avg_roi']}x</b>
💰 Average Gain: <b>{stats['avg_gain']:+.1f}%</b>
🏆 Win Rate: <b>{stats['win_rate']}%</b>

<b>🎯 WIN BREAKDOWN</b>
🚀 Big Winners (3x+): <b>{stats['big_winners']}</b>
📈 Moderate (1.5-3x): <b>{stats['moderate_winners']}</b>
💚 Small Wins (1-1.5x): <b>{stats['small_winners']}</b>

<b>🏆 TOP PERFORMERS</b>
{best_list.rstrip()}

<b>📉 WORST PERFORMERS</b>
{worst_list.rstrip()}

🤖 <i>Stats based on real tracking data</i>"""
        
        return message
    
    def send_telegram_message(self, message: str) -> bool:
        """🚫 SECURITY DISABLED: This sender bypassed bulletproof volume guard"""
        logger.error("🚫 SECURITY BREACH BLOCKED: performance_reporter bypassed volume guard - use unified_sender.py")
        return False
        
        # OLD BYPASS CODE DISABLED:
        """Send performance report to Telegram channel"""
        if not self.bot_token:
            logger.error("TELEGRAM_BOT_TOKEN not found")
            return False
        
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        data = {
            "chat_id": self.channel_id,
            "text": message,
            "parse_mode": "HTML"
        }
        
        try:
            debug_trace("performance_reporter.py/send_telegram_message")
            response = requests.post(url, data=data, timeout=10)
            if response.status_code == 200:
                logger.info("📊 Performance report sent to Telegram")
                return True
            else:
                logger.error(f"Failed to send performance report: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"Error sending performance report: {e}")
            return False
    
    def should_send_report(self) -> bool:
        """Check if 12 hours have passed since last report"""
        try:
            with open(self.last_report_file, 'r') as f:
                data = json.load(f)
                last_report_time = data.get('timestamp', 0)
        except (FileNotFoundError, json.JSONDecodeError):
            last_report_time = 0
        
        # Send report every 12 hours (43200 seconds)
        return time.time() - last_report_time >= 43200
    
    def save_report_timestamp(self):
        """Save timestamp of last report"""
        try:
            with open(self.last_report_file, 'w') as f:
                json.dump({'timestamp': time.time()}, f)
        except Exception as e:
            logger.error(f"Error saving report timestamp: {e}")
    
    def generate_and_send_report(self) -> bool:
        """Generate and send performance report if needed"""
        if not self.should_send_report():
            logger.debug("Not time for performance report yet")
            return False
        
        try:
            # Load and process data
            signals = self.load_tracked_signals()
            recent_signals = self.get_last_72h_signals(signals)
            stats = self.generate_performance_stats(recent_signals)
            
            # Format and send message
            message = self.format_performance_message(stats)
            success = self.send_telegram_message(message)
            
            if success:
                self.save_report_timestamp()
                logger.info(f"📊 Performance report sent: {stats['total_calls']} calls, {stats['win_rate']}% win rate")
                return True
            else:
                logger.error("Failed to send performance report")
                return False
                
        except Exception as e:
            logger.error(f"Error generating performance report: {e}")
            return False
    
    def run_continuous_reporting(self, check_interval: int = 3600):
        """Run continuous performance reporting in background"""
        def report_loop():
            while True:
                try:
                    self.generate_and_send_report()
                    time.sleep(check_interval)  # Check every hour
                except Exception as e:
                    logger.error(f"Performance reporting error: {e}")
                    time.sleep(300)  # Wait 5 minutes on error
        
        # Run in daemon thread
        thread = threading.Thread(target=report_loop, daemon=True, name="PerformanceReporter")
        thread.start()
        logger.info("📊 Performance reporting system started")

def test_performance_report():
    """Test function to generate a sample report"""
    reporter = PerformanceReporter()
    
    # Force a report regardless of timing
    signals = reporter.load_tracked_signals()
    recent_signals = reporter.get_last_72h_signals(signals)
    stats = reporter.generate_performance_stats(recent_signals)
    message = reporter.format_performance_message(stats)
    
    print("📊 Sample Performance Report:")
    print(message)
    
    # Optionally send to Telegram
    success = reporter.send_telegram_message(message)
    print(f"Telegram send result: {success}")

if __name__ == "__main__":
    test_performance_report()