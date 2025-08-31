#!/usr/bin/env python3
"""
Fix Duplicate Signal Issue

Identifies and fixes the root cause of triple duplicate signals
"""

import logging
import json
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def analyze_duplicate_issue():
    """Analyze the duplicate signal issue"""
    
    print("🔍 ANALYZING DUPLICATE SIGNAL ROOT CAUSE")
    print("=" * 50)
    
    # Load signals
    signals_file = Path("signal_performance/signals_2025-08-31.json")
    with open(signals_file, 'r') as f:
        signals = json.load(f)
    
    # Group by address to find duplicates
    by_address = {}
    for signal in signals:
        address = signal.get('token_address', '')
        if address not in by_address:
            by_address[address] = []
        by_address[address].append(signal)
    
    print("DUPLICATE PATTERNS FOUND:")
    
    for address, signal_list in by_address.items():
        if len(signal_list) > 1 and signal_list[0].get('telegram_sent', False):
            name = signal_list[0].get('token_name', 'Unknown')
            print(f"\n📊 {name} ({address[:10]}...): {len(signal_list)} duplicates")
            
            for i, signal in enumerate(signal_list):
                sender = signal.get('sender_type', 'unknown')
                timestamp = signal.get('timestamp', '')
                conviction = signal.get('conviction_score', 0)
                
                try:
                    dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                    time_str = dt.strftime('%H:%M:%S.%f')[:-3]
                except:
                    time_str = 'Unknown'
                
                print(f"  {i+1}. {time_str} - Sender: {sender} - Score: {conviction}")
    
    print("\n🎯 ROOT CAUSE ANALYSIS:")
    print("1. Multiple tracking systems running simultaneously")
    print("2. 'reliable_sender', 'start_bot_sender', and 'unknown' all tracking same signal")
    print("3. No deduplication mechanism in place")
    print("4. Each tracking system thinks it's the only one")
    
    print("\n🔧 SOLUTION REQUIRED:")
    print("1. Implement signal deduplication by token address")
    print("2. Single tracking entry point")
    print("3. Prevent multiple senders from triggering")

def create_deduplication_system():
    """Create signal deduplication system"""
    
    dedup_code = '''#!/usr/bin/env python3
"""
Signal Deduplication System

Prevents duplicate signals from being sent for the same token
"""

import json
import logging
import threading
from datetime import datetime, timedelta
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SignalDeduplicator:
    """Prevents duplicate signals"""
    
    def __init__(self):
        self.recent_signals = {}  # address -> timestamp
        self.lock = threading.Lock()
        self.cooldown_minutes = 30  # No duplicates within 30 minutes
        
    def is_duplicate(self, token_address: str) -> bool:
        """Check if signal would be duplicate"""
        with self.lock:
            if token_address in self.recent_signals:
                last_time = self.recent_signals[token_address]
                time_diff = datetime.now() - last_time
                
                if time_diff.total_seconds() < (self.cooldown_minutes * 60):
                    logger.warning(f"🚫 DUPLICATE BLOCKED: {token_address[:10]}... sent {time_diff.total_seconds():.0f}s ago")
                    return True
            
            # Not a duplicate, record this signal
            self.recent_signals[token_address] = datetime.now()
            
            # Clean old entries (older than 1 hour)
            cutoff = datetime.now() - timedelta(hours=1)
            self.recent_signals = {
                addr: timestamp for addr, timestamp in self.recent_signals.items()
                if timestamp > cutoff
            }
            
            return False

# Global deduplicator
_deduplicator = SignalDeduplicator()

def should_send_signal(token_address: str) -> bool:
    """Check if signal should be sent (not duplicate)"""
    return not _deduplicator.is_duplicate(token_address)

def mark_signal_sent(token_address: str):
    """Mark signal as sent"""
    _deduplicator.recent_signals[token_address] = datetime.now()
'''
    
    with open('signal_deduplicator.py', 'w') as f:
        f.write(dedup_code)
    
    print("✅ Created signal_deduplicator.py")

if __name__ == "__main__":
    analyze_duplicate_issue()
    create_deduplication_system()