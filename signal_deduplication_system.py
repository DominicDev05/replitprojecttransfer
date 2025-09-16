"""
Signal Deduplication System
Bulletproof system to ensure each buy signal is sent only ONCE per token
"""

import os
import json
import time
import logging
from typing import Set, Dict, Any

logger = logging.getLogger("signal_dedup")

class SignalDeduplicationSystem:
    """Persistent file-based deduplication system for buy signals"""
    
    def __init__(self):
        self.signals_file = "data/sent_signals.json"
        self.session_file = "data/session_signals.json"
        self.sent_signals: Dict[str, float] = {}
        self.session_signals: Set[str] = set()
        self.cleanup_interval = 24 * 3600  # 24 hours
        
        # Ensure data directory exists
        os.makedirs("data", exist_ok=True)
        
        # Load existing data
        self._load_sent_signals()
        self._load_session_signals()
    
    def _load_sent_signals(self):
        """Load persistent sent signals from file"""
        try:
            if os.path.exists(self.signals_file):
                with open(self.signals_file, 'r') as f:
                    data = json.load(f)
                    self.sent_signals = data.get('sent_signals', {})
                logger.info(f"📂 Loaded {len(self.sent_signals)} historical signals")
            else:
                logger.info("📂 No historical signals file found - starting fresh")
        except Exception as e:
            logger.error(f"❌ Failed to load sent signals: {e}")
            self.sent_signals = {}
    
    def _load_session_signals(self):
        """Load session signals from file"""
        try:
            if os.path.exists(self.session_file):
                with open(self.session_file, 'r') as f:
                    data = json.load(f)
                    self.session_signals = set(data.get('session_signals', []))
                logger.info(f"📂 Loaded {len(self.session_signals)} session signals")
            else:
                logger.info("📂 No session signals file found - starting fresh")
        except Exception as e:
            logger.error(f"❌ Failed to load session signals: {e}")
            self.session_signals = set()
    
    def _save_sent_signals(self):
        """Save persistent sent signals to file"""
        try:
            data = {
                'sent_signals': self.sent_signals,
                'last_updated': time.time()
            }
            with open(self.signals_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"❌ Failed to save sent signals: {e}")
    
    def _save_session_signals(self):
        """Save session signals to file"""
        try:
            data = {
                'session_signals': list(self.session_signals),
                'last_updated': time.time()
            }
            with open(self.session_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"❌ Failed to save session signals: {e}")
    
    def _cleanup_old_signals(self):
        """Remove signals older than cleanup_interval"""
        current_time = time.time()
        old_signals = [
            addr for addr, timestamp in self.sent_signals.items()
            if current_time - timestamp > self.cleanup_interval
        ]
        
        for addr in old_signals:
            del self.sent_signals[addr]
        
        if old_signals:
            logger.info(f"🧹 Cleaned up {len(old_signals)} old signals")
            self._save_sent_signals()
    
    def is_duplicate(self, token_address: str, token_name: str) -> bool:
        """
        Check if signal is a duplicate
        
        Args:
            token_address: Token contract address
            token_name: Token name for logging
            
        Returns:
            True if duplicate, False if safe to send
        """
        current_time = time.time()
        
        # Clean up old signals periodically
        if len(self.sent_signals) % 50 == 0:  # Every 50 checks
            self._cleanup_old_signals()
        
        # Check session duplicates (immediate protection)
        if token_address in self.session_signals:
            logger.warning(f"🚫 SESSION DUPLICATE BLOCKED: {token_name} ({token_address[:8]}...)")
            return True
        
        # Check persistent duplicates (24h protection)
        if token_address in self.sent_signals:
            time_since = current_time - self.sent_signals[token_address]
            hours_since = time_since / 3600
            
            if time_since < self.cleanup_interval:
                logger.warning(f"🚫 PERSISTENT DUPLICATE BLOCKED: {token_name} sent {hours_since:.1f}h ago")
                return True
        
        return False
    
    def mark_as_sent(self, token_address: str, token_name: str):
        """
        Mark signal as sent
        
        Args:
            token_address: Token contract address
            token_name: Token name for logging
        """
        current_time = time.time()
        
        # Add to both session and persistent tracking
        self.session_signals.add(token_address)
        self.sent_signals[token_address] = current_time
        
        # Save to files
        self._save_sent_signals()
        self._save_session_signals()
        
        logger.info(f"✅ MARKED AS SENT: {token_name} ({token_address[:8]}...) - duplicate protection active")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get deduplication statistics"""
        return {
            'session_signals': len(self.session_signals),
            'persistent_signals': len(self.sent_signals),
            'total_protection': len(self.session_signals) + len(self.sent_signals)
        }

# Global instance
signal_dedup = SignalDeduplicationSystem()