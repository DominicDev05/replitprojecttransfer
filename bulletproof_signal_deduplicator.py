#!/usr/bin/env python3
"""
Bulletproof Signal Deduplicator - Cross-Process Protection
Prevents duplicate signals even with multiple processes/instances running
"""

import os
import json
import time
import fcntl
import hashlib
import logging
from typing import Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger("bulletproof_dedup")

class BulletproofSignalDeduplicator:
    """
    OS-level cross-process signal deduplication system.
    
    Uses multiple layers of protection:
    1. Process-level file locking (fcntl)
    2. Atomic write operations
    3. Multiple backup tracking files
    4. Content-based deduplication (not just address)
    5. Global process coordination
    """
    
    def __init__(self):
        self.data_dir = Path("data/deduplication")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        # Multiple tracking files for redundancy
        self.global_signals_file = self.data_dir / "global_signals.json"
        self.process_signals_file = self.data_dir / f"process_{os.getpid()}.json"
        self.content_hash_file = self.data_dir / "content_hashes.json"
        
        # Lock files for atomic operations
        self.global_lock = self.data_dir / "global.lock"
        self.content_lock = self.data_dir / "content.lock"
        
        # TTL settings (24 hours in seconds)
        self.ttl = 24 * 60 * 60
        
        # Initialize tracking
        self._ensure_files_exist()
    
    def _ensure_files_exist(self):
        """Ensure all tracking files exist"""
        for file_path in [self.global_signals_file, self.process_signals_file, self.content_hash_file]:
            if not file_path.exists():
                with open(file_path, 'w') as f:
                    json.dump({}, f, indent=2)
    
    def _acquire_lock(self, lock_file: Path, timeout: int = 5) -> Optional[int]:
        """Acquire exclusive file lock with timeout"""
        try:
            fd = os.open(lock_file, os.O_CREAT | os.O_TRUNC | os.O_RDWR)
            # Use non-blocking lock with timeout
            start_time = time.time()
            
            while time.time() - start_time < timeout:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return fd
                except (IOError, OSError):
                    time.sleep(0.1)  # Wait 100ms and retry
            
            os.close(fd)
            return None
            
        except Exception as e:
            logger.error(f"❌ Lock acquisition failed: {e}")
            return None
    
    def _release_lock(self, fd: int, lock_file: Path):
        """Release file lock"""
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)
            if lock_file.exists():
                lock_file.unlink()
        except Exception as e:
            logger.warning(f"⚠️ Lock release warning: {e}")
    
    def _load_json_safely(self, file_path: Path) -> Dict:
        """Load JSON file with error handling"""
        try:
            if file_path.exists():
                with open(file_path, 'r') as f:
                    return json.load(f)
            return {}
        except Exception as e:
            logger.error(f"❌ Failed to load {file_path}: {e}")
            return {}
    
    def _save_json_safely(self, file_path: Path, data: Dict):
        """Save JSON file atomically"""
        try:
            # Write to temp file first, then atomic move
            temp_file = file_path.with_suffix('.tmp')
            with open(temp_file, 'w') as f:
                json.dump(data, f, indent=2)
            temp_file.replace(file_path)
        except Exception as e:
            logger.error(f"❌ Failed to save {file_path}: {e}")
    
    def _generate_content_hash(self, token_data: Dict) -> str:
        """Generate content-based hash for deduplication"""
        # Use token address + name + market cap range for content deduplication
        # This prevents sending the same token multiple times even with slight data variations
        
        address = token_data.get('address', '')
        name = token_data.get('name', '')
        market_cap = token_data.get('market_cap', 0)
        
        # Round market cap to nearest 10K to handle minor fluctuations
        mc_rounded = round(market_cap / 10000) * 10000
        
        content = f"{address}|{name}|{mc_rounded}"
        return hashlib.md5(content.encode()).hexdigest()[:16]
    
    def is_duplicate_signal(self, token_data: Dict, signal_type: str = "buy", cooldown_seconds: Optional[int] = None) -> bool:
        """
        Check if signal is a duplicate across ALL processes and content variations
        
        Args:
            token_data: Token information dictionary
            signal_type: Type of signal (buy, sell, take_profit, TP_1, TP_2, etc.)
            cooldown_seconds: Custom cooldown period (overrides default TTL for exit signals)
        
        Returns:
            True if duplicate (should not send)
            False if unique (safe to send)
        """
        address = token_data.get('address', '')
        name = token_data.get('name', 'Unknown')
        
        if not address:
            logger.error(f"❌ No address for {name} - cannot check duplicates")
            return True  # Block signals without addresses
        
        current_time = time.time()
        content_hash = self._generate_content_hash(token_data)
        
        # 🔒 EXTENDED SUPPORT: Different TTLs for different signal types
        # BUY signals: 24 hours (avoid duplicate entry signals)
        # SELL/TP signals: 30 seconds (prevent race condition duplicates)
        
        # Parse composite signal types correctly:
        # "take_profit_TP_1" → "take_profit" (base type)
        # "sell" → "sell"
        # "TP_1" → "TP" (TP signal)
        # "buy" → "buy"
        signal_lower = signal_type.lower()
        signal_upper = signal_type.upper()
        
        is_exit_signal = False
        if 'take_profit' in signal_lower or signal_lower.startswith('tp_'):
            is_exit_signal = True
            base_signal_type = 'take_profit'
        elif signal_lower == 'sell' or signal_lower.startswith('sell_'):
            is_exit_signal = True
            base_signal_type = 'sell'
        else:
            is_exit_signal = False
            base_signal_type = signal_lower.split('_')[0]  # "buy" or other
        
        if cooldown_seconds is not None:
            effective_ttl = cooldown_seconds
        elif is_exit_signal:
            effective_ttl = 30  # Short cooldown for SELL/TP exit signals
        else:
            effective_ttl = self.ttl  # Default 24h for buy signals
        
        logger.debug(f"🔍 Bulletproof dedup check: {name} - signal_type={signal_type}, base_type={base_signal_type}, is_exit={is_exit_signal}, TTL={effective_ttl}s")
        
        # LAYER 1: Global cross-process check with file locking
        global_lock_fd = self._acquire_lock(self.global_lock)
        if global_lock_fd is None:
            logger.warning(f"⚠️ Could not acquire global lock for {name} - assuming duplicate for safety")
            return True  # If can't get lock, assume duplicate for safety
        
        try:
            global_signals = self._load_json_safely(self.global_signals_file)
            
            # Check by address and signal type
            address_key = f"{address}_{signal_type}"
            if address_key in global_signals:
                timestamp = global_signals[address_key].get('timestamp', 0)
                if current_time - timestamp < effective_ttl:
                    time_since = current_time - timestamp
                    logger.info(f"🚫 BULLETPROOF DUPLICATE BLOCKED: {name} {signal_type} sent {time_since:.1f}s ago (TTL: {effective_ttl}s)")
                    return True
            
        finally:
            self._release_lock(global_lock_fd, self.global_lock)
        
        # LAYER 2: Content-based deduplication (prevents same token with minor data variations)
        # 🔒 FIX: Use effective_ttl (not self.ttl) for exit signals
        content_lock_fd = self._acquire_lock(self.content_lock)
        if content_lock_fd is None:
            logger.warning(f"⚠️ Could not acquire content lock for {name} - proceeding with caution")
        else:
            try:
                content_hashes = self._load_json_safely(self.content_hash_file)
                
                if content_hash in content_hashes:
                    timestamp = content_hashes[content_hash].get('timestamp', 0)
                    if current_time - timestamp < effective_ttl:
                        time_since = current_time - timestamp
                        logger.info(f"🚫 CONTENT DUPLICATE BLOCKED: {name} {signal_type} (similar content sent {time_since:.1f}s ago, TTL: {effective_ttl}s)")
                        return True
            finally:
                self._release_lock(content_lock_fd, self.content_lock)
        
        # LAYER 3: Process-level check (local memory)
        # 🔒 FIX: Use effective_ttl (not 3600s) for exit signals
        process_signals = self._load_json_safely(self.process_signals_file)
        if address_key in process_signals:
            timestamp = process_signals[address_key].get('timestamp', 0)
            if current_time - timestamp < effective_ttl:
                time_since = current_time - timestamp
                logger.info(f"🚫 PROCESS DUPLICATE BLOCKED: {name} {signal_type} sent by PID {os.getpid()} {time_since:.1f}s ago (TTL: {effective_ttl}s)")
                return True
        
        logger.info(f"✅ UNIQUE SIGNAL CONFIRMED: {name} passed all deduplication layers")
        return False
    
    def unmark_signal_sent(self, token_data: Dict, signal_type: str = "buy"):
        """
        Remove signal mark from tracking systems (for failed sends).
        Allows retry after send failure.
        """
        address = token_data.get('address', '')
        name = token_data.get('name', 'Unknown')
        
        if not address:
            logger.error(f"❌ Cannot unmark signal - no address for {name}")
            return False
        
        address_key = f"{address}_{signal_type}"
        
        # UNMARK FROM GLOBAL TRACKING
        global_lock_fd = self._acquire_lock(self.global_lock)
        if global_lock_fd:
            try:
                global_signals = self._load_json_safely(self.global_signals_file)
                if address_key in global_signals:
                    del global_signals[address_key]
                    self._save_json_safely(self.global_signals_file, global_signals)
                    logger.info(f"🔓 GLOBAL UNMARK: {name} {signal_type} removed from tracking")
            finally:
                self._release_lock(global_lock_fd, self.global_lock)
        
        # UNMARK FROM CONTENT TRACKING
        content_hash = self._generate_content_hash(token_data)
        content_lock_fd = self._acquire_lock(self.content_lock)
        if content_lock_fd:
            try:
                content_hashes = self._load_json_safely(self.content_hash_file)
                if content_hash in content_hashes:
                    del content_hashes[content_hash]
                    self._save_json_safely(self.content_hash_file, content_hashes)
                    logger.info(f"🔓 CONTENT UNMARK: {name} content hash removed from tracking")
            finally:
                self._release_lock(content_lock_fd, self.content_lock)
        
        # UNMARK FROM PROCESS TRACKING
        process_signals = self._load_json_safely(self.process_signals_file)
        if address_key in process_signals:
            del process_signals[address_key]
            self._save_json_safely(self.process_signals_file, process_signals)
            logger.info(f"🔓 PROCESS UNMARK: {name} removed from PID {os.getpid()} tracking")
        
        return True
    
    def mark_signal_sent(self, token_data: Dict, signal_type: str = "buy", metadata: Optional[Dict] = None):
        """
        Mark signal as sent across all tracking systems
        """
        address = token_data.get('address', '')
        name = token_data.get('name', 'Unknown')
        
        if not address:
            logger.error(f"❌ Cannot mark signal as sent - no address for {name}")
            return False
        
        current_time = time.time()
        content_hash = self._generate_content_hash(token_data)
        
        signal_record = {
            'timestamp': current_time,
            'token_address': address,
            'token_name': name,
            'signal_type': signal_type,
            'process_id': os.getpid(),
            'content_hash': content_hash,
            'metadata': metadata or {}
        }
        
        address_key = f"{address}_{signal_type}"
        
        # MARK IN GLOBAL TRACKING
        global_lock_fd = self._acquire_lock(self.global_lock)
        if global_lock_fd:
            try:
                global_signals = self._load_json_safely(self.global_signals_file)
                global_signals[address_key] = signal_record
                
                # Cleanup old entries
                cutoff_time = current_time - self.ttl
                global_signals = {
                    k: v for k, v in global_signals.items()
                    if v.get('timestamp', 0) > cutoff_time
                }
                
                self._save_json_safely(self.global_signals_file, global_signals)
                logger.info(f"✅ GLOBAL TRACKING: {name} marked as sent")
            finally:
                self._release_lock(global_lock_fd, self.global_lock)
        
        # MARK IN CONTENT TRACKING
        content_lock_fd = self._acquire_lock(self.content_lock)
        if content_lock_fd:
            try:
                content_hashes = self._load_json_safely(self.content_hash_file)
                content_hashes[content_hash] = signal_record
                
                # Cleanup old entries
                cutoff_time = current_time - self.ttl
                content_hashes = {
                    k: v for k, v in content_hashes.items()
                    if v.get('timestamp', 0) > cutoff_time
                }
                
                self._save_json_safely(self.content_hash_file, content_hashes)
                logger.info(f"✅ CONTENT TRACKING: {name} content hash marked as sent")
            finally:
                self._release_lock(content_lock_fd, self.content_lock)
        
        # MARK IN PROCESS TRACKING
        process_signals = self._load_json_safely(self.process_signals_file)
        process_signals[address_key] = signal_record
        self._save_json_safely(self.process_signals_file, process_signals)
        logger.info(f"✅ PROCESS TRACKING: {name} marked as sent by PID {os.getpid()}")
        
        return True
    
    def cleanup_expired_signals(self):
        """Clean up expired signals from all tracking files"""
        current_time = time.time()
        cutoff_time = current_time - self.ttl
        
        for file_path in [self.global_signals_file, self.process_signals_file, self.content_hash_file]:
            try:
                data = self._load_json_safely(file_path)
                original_count = len(data)
                
                cleaned_data = {
                    k: v for k, v in data.items()
                    if isinstance(v, dict) and v.get('timestamp', 0) > cutoff_time
                }
                
                if len(cleaned_data) < original_count:
                    self._save_json_safely(file_path, cleaned_data)
                    removed = original_count - len(cleaned_data)
                    logger.info(f"🧹 Cleaned {removed} expired signals from {file_path.name}")
                    
            except Exception as e:
                logger.error(f"❌ Error cleaning {file_path}: {e}")
    
    def get_deduplication_stats(self) -> Dict:
        """Get statistics about current deduplication state"""
        stats = {
            'global_signals': 0,
            'content_hashes': 0,
            'process_signals': 0,
            'process_id': os.getpid()
        }
        
        try:
            global_signals = self._load_json_safely(self.global_signals_file)
            stats['global_signals'] = len(global_signals)
            
            content_hashes = self._load_json_safely(self.content_hash_file)
            stats['content_hashes'] = len(content_hashes)
            
            process_signals = self._load_json_safely(self.process_signals_file)
            stats['process_signals'] = len(process_signals)
            
        except Exception as e:
            logger.error(f"❌ Error getting stats: {e}")
        
        return stats

# Global instance
bulletproof_dedup = BulletproofSignalDeduplicator()