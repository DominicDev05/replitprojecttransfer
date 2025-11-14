#!/usr/bin/env python3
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
        """
        Check if signal would be duplicate (READ-ONLY check)
        
        CRITICAL: This method ONLY checks, does NOT record.
        Recording happens in mark_signal_sent() after successful send.
        This prevents failed sends from blocking retries.
        """
        with self.lock:
            if token_address in self.recent_signals:
                last_time = self.recent_signals[token_address]
                time_diff = datetime.now() - last_time
                
                if time_diff.total_seconds() < (self.cooldown_minutes * 60):
                    logger.warning(f"🚫 DUPLICATE BLOCKED: {token_address[:10]}... sent {time_diff.total_seconds():.0f}s ago")
                    return True
            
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
