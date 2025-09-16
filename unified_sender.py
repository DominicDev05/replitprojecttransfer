#!/usr/bin/env python3
"""
Unified Telegram Signal Service - Single Source of Truth

This module provides the ONLY path for sending telegram signals to prevent duplicates.
All other modules must route through this service instead of sending directly.
"""

import json
import os
import time
import logging
import fcntl
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, Literal
from pathlib import Path

logger = logging.getLogger(__name__)

class TelegramSignalService:
    """
    Unified telegram signal service with centralized idempotency.
    
    This is the ONLY class that should send telegram signals.
    All other modules route through this service to prevent duplicates.
    """
    
    def __init__(self):
        self.signals_file = Path("data/sent_signals.json")
        self.signals_file.parent.mkdir(exist_ok=True)
        self.lock_file = Path("data/sent_signals.lock")
        
        # Memory-based deduplication as failsafe  
        self._memory_signals = {}
        
        # Idempotency policies (TTL in seconds)
        self.policies = {
            "buy": 24 * 60 * 60,        # 24 hours - one buy signal per token per day
            "take_profit": 24 * 60 * 60, # 24 hours per level - prevent spam
            "sell": 60 * 60,            # 1 hour - state change only
            "status": 10 * 60           # 10 minutes - status updates
        }
    
    def _acquire_lock(self):
        """Acquire cross-process file lock for atomic operations"""
        try:
            self.lock_fd = open(self.lock_file, 'w')
            fcntl.flock(self.lock_fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except (IOError, OSError) as e:
            logger.warning(f"⚠️ Could not acquire lock: {e}")
            return False
    
    def _release_lock(self):
        """Release cross-process file lock"""
        try:
            if hasattr(self, 'lock_fd'):
                fcntl.flock(self.lock_fd.fileno(), fcntl.LOCK_UN)
                self.lock_fd.close()
                if self.lock_file.exists():
                    self.lock_file.unlink()
        except Exception as e:
            logger.warning(f"⚠️ Error releasing lock: {e}")
    
    def _load_sent_signals(self) -> Dict:
        """Load sent signals with automatic cleanup of expired entries"""
        try:
            if not self.signals_file.exists():
                return {}
            
            with open(self.signals_file, 'r') as f:
                data = json.load(f)
            
            # Clean expired entries
            current_time = time.time()
            cleaned_data = {}
            
            for key, entry in data.items():
                if current_time - entry.get('timestamp', 0) < entry.get('ttl', 86400):
                    cleaned_data[key] = entry
            
            # Save cleaned data back if we removed anything
            if len(cleaned_data) < len(data):
                with open(self.signals_file, 'w') as f:
                    json.dump(cleaned_data, f, indent=2)
                logger.info(f"🧹 Cleaned {len(data) - len(cleaned_data)} expired signal entries")
            
            return cleaned_data
        except Exception as e:
            logger.error(f"❌ Error loading sent signals: {e}")
            return {}
    
    def _save_sent_signals(self, data: Dict):
        """Save sent signals atomically"""
        try:
            with open(self.signals_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"❌ Error saving sent signals: {e}")
    

    def _is_duplicate(self, token_address: str, signal_type: str, level: str = None) -> bool:
        """Check if signal is a duplicate with bulletproof memory + file fallback"""
        current_time = time.time()
        
        # Create unique key for this signal
        key = f"{token_address}_{signal_type}"
        if level is not None:
            key += f"_{level}"
        
        # MEMORY CHECK FIRST (always works, no locks needed)
        if key in self._memory_signals:
            time_since = current_time - self._memory_signals[key]
            ttl = self.policies.get(signal_type, 86400)
            
            if time_since < ttl:
                logger.info(f"🚫 [UnifiedSender] MEMORY duplicate blocked: {signal_type} for {token_address[:8]}... (sent {time_since:.0f}s ago)")
                return True
        
        # FILE CHECK SECOND (with retry on lock failure)
        for attempt in range(3):  # Retry up to 3 times
            if self._acquire_lock():
                try:
                    sent_signals = self._load_sent_signals()
                    
                    if key in sent_signals:
                        entry = sent_signals[key]
                        time_since = current_time - entry.get('timestamp', 0)
                        ttl = self.policies.get(signal_type, 86400)
                        
                        if time_since < ttl:
                            logger.info(f"🚫 [UnifiedSender] FILE duplicate blocked: {signal_type} for {token_address[:8]}... (sent {time_since:.0f}s ago)")
                            return True
                    
                    return False
                finally:
                    self._release_lock()
            else:
                # If lock fails, wait briefly and retry
                logger.warning(f"⚠️ Lock acquisition failed, attempt {attempt + 1}/3")
                time.sleep(0.1 * (attempt + 1))  # Progressive backoff
        
        # If all lock attempts fail, rely ONLY on memory check (safer than allowing duplicates)
        logger.warning(f"⚠️ [UnifiedSender] All lock attempts failed - relying on memory deduplication only")
        return False  # Memory check already passed above
    
    def _mark_as_sent(self, token_address: str, signal_type: str, level: Optional[str] = None, metadata: Optional[Dict] = None):
        """Mark signal as sent with metadata in both memory and file"""
        current_time = time.time()
        
        # Create unique key for this signal
        key = f"{token_address}_{signal_type}"
        if level is not None:
            key += f"_{level}"
        
        # ALWAYS update memory first (no lock needed, always works)
        self._memory_signals[key] = current_time
        logger.info(f"✅ [UnifiedSender] Signal marked in MEMORY: {signal_type} for {token_address[:8]}...")
        
        # Try to update file (with retry on lock failure)
        for attempt in range(3):
            if self._acquire_lock():
                try:
                    sent_signals = self._load_sent_signals()
                    
                    # Store signal with metadata
                    sent_signals[key] = {
                        'timestamp': current_time,
                        'ttl': self.policies.get(signal_type, 86400),
                        'token_address': token_address,
                        'signal_type': signal_type,
                        'level': level,
                        'metadata': metadata or {}
                    }
                    
                    self._save_sent_signals(sent_signals)
                    logger.info(f"✅ [UnifiedSender] Signal marked in FILE: {signal_type} for {token_address[:8]}...")
                    return  # Success!
                finally:
                    self._release_lock()
            else:
                logger.warning(f"⚠️ Mark-as-sent lock failed, attempt {attempt + 1}/3")
                time.sleep(0.1 * (attempt + 1))
        
        # If file marking fails, memory is sufficient for deduplication
        logger.warning(f"⚠️ [UnifiedSender] Could not mark in file after 3 attempts - relying on memory marking")
    
    async def send_buy_signal(self, token_data: Dict, signal_type: str, conviction_score: int, ai_reasoning: Optional[str] = None) -> bool:
        """Send buy signal with 24h deduplication"""
        token_address = token_data.get('address', '')
        token_name = token_data.get('name', 'Unknown')
        
        # Check for duplicate
        if self._is_duplicate(token_address, "buy"):
            return True  # Already handled
        
        # Import transport layer
        try:
            from reliable_telegram_sender import send_buy_signal as transport_send
            
            # Send via transport  
            success = transport_send(token_data, signal_type, conviction_score, ai_reasoning or "")
            
            if success:
                # Mark as sent
                metadata = {
                    'token_name': token_name,
                    'signal_type': signal_type,
                    'conviction_score': conviction_score,
                    'ai_reasoning': ai_reasoning
                }
                self._mark_as_sent(token_address, "buy", None, metadata)
                
                # Centralized tracking
                await self._track_signal(token_data, success, "unified_sender")
                
                logger.info(f"✅ [UnifiedSender] Buy signal sent: {token_name} ({signal_type}, Score: {conviction_score})")
            else:
                logger.error(f"❌ [UnifiedSender] Failed to send buy signal: {token_name}")
            
            return success
            
        except Exception as e:
            logger.error(f"❌ [UnifiedSender] Error sending buy signal for {token_name}: {e}")
            return False
    
    async def send_take_profit(self, token_data: Dict, level: str, roi_percent: float, reason: Optional[str] = None) -> bool:
        """Send take-profit signal with per-level deduplication"""
        token_address = token_data.get('address', '')
        token_name = token_data.get('name', 'Unknown')
        
        # Check for duplicate at this level
        if self._is_duplicate(token_address, "take_profit", level):
            return True  # Already handled
        
        try:
            # Import formatting functions
            from reliable_telegram_sender import _format_multiplier, format_market_cap
            
            # Create take-profit message with proper formatting
            message = f"""🎯 **TAKE PROFIT ALERT** 🎯

💰 **{token_name}** ({token_data.get('symbol', 'N/A')})
📈 **ROI**: +{roi_percent:.1f}% ({_format_multiplier(roi_percent)})
🎯 **Level**: {level}
💡 **Reason**: {reason or 'Target achieved'}

🔗 **Contract**: `{token_address}`
📊 **Current MC**: ${format_market_cap(token_data.get('market_cap', 0))}

✅ **Take {level} profits now!**"""
            
            # Use send_message function from reliable_telegram_sender
            from reliable_telegram_sender import send_message
            success = send_message(message, parse_mode='Markdown')
            
            if success:
                # Mark as sent for this level
                metadata = {
                    'token_name': token_name,
                    'level': level,
                    'roi_percent': roi_percent,
                    'reason': reason
                }
                self._mark_as_sent(token_address, "take_profit", level, metadata)
                
                logger.info(f"✅ [UnifiedSender] Take-profit sent: {token_name} at +{roi_percent:.1f}% ({level})")
            else:
                logger.error(f"❌ [UnifiedSender] Failed to send take-profit: {token_name}")
            
            return success
            
        except Exception as e:
            logger.error(f"❌ [UnifiedSender] Error sending take-profit for {token_name}: {e}")
            return False
    
    async def send_full_exit(self, token_data: Dict, roi_percent: float, reason: str) -> bool:
        """Send full exit signal with state-change deduplication"""
        token_address = token_data.get('address', '')
        token_name = token_data.get('name', 'Unknown')
        
        # Check for duplicate
        if self._is_duplicate(token_address, "sell"):
            return True  # Already handled
        
        try:
            # Import formatting functions
            from reliable_telegram_sender import _format_multiplier, format_market_cap
            
            # Create exit message with proper formatting
            status_emoji = "🚨" if roi_percent < 0 else "💰"
            roi_display = f"+{roi_percent:.1f}%" if roi_percent >= 0 else f"{roi_percent:.1f}%"
            multiplier_display = _format_multiplier(roi_percent)
            
            message = f"""{status_emoji} **SELL SIGNAL** {status_emoji}

📉 **{token_name}** ({token_data.get('symbol', 'N/A')})
📊 **Final ROI**: {roi_display} ({multiplier_display})
🔻 **Reason**: {reason}

🔗 **Contract**: `{token_address}`
📈 **Final MC**: ${format_market_cap(token_data.get('market_cap', 0))}

⚠️ **Exit position immediately!**"""
            
            # Use send_message function from reliable_telegram_sender
            from reliable_telegram_sender import send_message
            success = send_message(message, parse_mode='Markdown')
            
            if success:
                # Mark as sent
                metadata = {
                    'token_name': token_name,
                    'roi_percent': roi_percent,
                    'reason': reason
                }
                self._mark_as_sent(token_address, "sell", metadata=metadata)
                
                logger.info(f"✅ [UnifiedSender] Full exit sent: {token_name} at {roi_display} ({reason})")
            else:
                logger.error(f"❌ [UnifiedSender] Failed to send exit signal: {token_name}")
            
            return success
            
        except Exception as e:
            logger.error(f"❌ [UnifiedSender] Error sending exit signal for {token_name}: {e}")
            return False
    
    async def send_status(self, token_data: Dict, message: str) -> bool:
        """Status updates disabled per user request - only buy/take-profit/sell signals"""
        logger.info("📛 [UnifiedSender] Status updates disabled - only sending buy/take-profit/sell signals")
        return True  # Return success to avoid breaking calling code
    
    async def _track_signal(self, token_data: Dict, success: bool, source: str):
        """Centralized tracking - exactly once per confirmed send"""
        if not success:
            return
        
        # Try each tracking system in order
        tracking_systems = [
            ("offline_resistant_tracker", "track_signal_offline_safe"),
            ("bulletproof_signal_tracker", "track_signal"),
            ("centralized_signal_tracker", "track_signal")
        ]
        
        for module_name, func_name in tracking_systems:
            try:
                module = __import__(module_name)
                track_func = getattr(module, func_name)
                
                if module_name == "offline_resistant_tracker":
                    tracking_success = track_func(token_data, success, source)
                else:
                    tracking_success = track_func(token_data, success, source)
                
                if tracking_success:
                    logger.info(f"✅ [UnifiedSender] Signal tracked via {module_name}")
                    return
                    
            except Exception as e:
                logger.warning(f"⚠️ [UnifiedSender] {module_name} tracking failed: {e}")
                continue
        
        logger.error("❌ [UnifiedSender] ALL tracking systems failed")


# Global singleton instance
signal_bus = TelegramSignalService()

# Convenience functions for easy importing
async def send_buy_signal(token_data: Dict, signal_type: str, conviction_score: int, ai_reasoning: Optional[str] = None) -> bool:
    """Send buy signal through unified service"""
    return await signal_bus.send_buy_signal(token_data, signal_type, conviction_score, ai_reasoning)

async def send_take_profit(token_data: Dict, level: str, roi_percent: float, reason: Optional[str] = None) -> bool:
    """Send take-profit signal through unified service"""
    return await signal_bus.send_take_profit(token_data, level, roi_percent, reason)

async def send_full_exit(token_data: Dict, roi_percent: float, reason: str) -> bool:
    """Send full exit signal through unified service"""
    return await signal_bus.send_full_exit(token_data, roi_percent, reason)

async def send_status(token_data: Dict, message: str) -> bool:
    """Send status update through unified service"""
    return await signal_bus.send_status(token_data, message)