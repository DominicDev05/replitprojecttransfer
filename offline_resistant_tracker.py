#!/usr/bin/env python3
"""
Offline-Resistant Signal Tracker

Enhanced tracking system that works reliably even when user is offline.
Addresses Replit workspace limitations during background operation.
"""

import json
import logging
import os
import time
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, Any
import fcntl
import signal
import atexit

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class OfflineResistantTracker:
    """
    Signal tracker designed to work reliably during offline periods
    """
    
    def __init__(self):
        self.base_dir = Path("/tmp/signal_tracking")  # Use /tmp for persistence
        self.performance_dir = Path("signal_performance")
        self.backup_base = Path("/tmp/signal_backups") 
        
        # Create all directories with proper permissions
        for directory in [self.base_dir, self.performance_dir, self.backup_base]:
            directory.mkdir(exist_ok=True, mode=0o755)
        
        # Lock file for atomic operations
        self.lock_file = self.base_dir / "tracker.lock"
        
        # Initialize persistent storage
        self.persistent_log = self.base_dir / "persistent_signals.log"
        self.sync_flag = self.base_dir / "sync_required.flag"
        
        # Thread for background syncing
        self.sync_thread = None
        self.stop_sync = threading.Event()
        
        # Register cleanup
        atexit.register(self.cleanup)
        
        # Start background sync
        self._start_background_sync()
        
        logger.info("✅ Offline-resistant tracker initialized")
    
    def _start_background_sync(self):
        """Start background thread for syncing data"""
        if self.sync_thread is None or not self.sync_thread.is_alive():
            self.sync_thread = threading.Thread(target=self._background_sync_worker, daemon=True)
            self.sync_thread.start()
            logger.info("🔄 Background sync thread started")
    
    def _background_sync_worker(self):
        """Background worker that syncs data periodically"""
        while not self.stop_sync.wait(30):  # Check every 30 seconds
            try:
                if self.sync_flag.exists():
                    self._sync_to_permanent_storage()
                    self.sync_flag.unlink()
                    logger.debug("🔄 Background sync completed")
            except Exception as e:
                logger.error(f"Background sync error: {e}")
    
    def track_signal_offline_safe(self, token_data: Dict[str, Any], 
                                 telegram_success: bool = True,
                                 sender_type: str = "unknown") -> bool:
        """
        Track signal with offline-safe mechanisms
        """
        signal_id = f"{token_data.get('name', 'unknown')}_{int(time.time())}"
        
        logger.info(f"🔒 OFFLINE-SAFE TRACKING: {signal_id}")
        
        # Prepare signal data
        signal_data = self._prepare_signal_data(token_data, telegram_success, sender_type)
        
        success_methods = 0
        total_methods = 4
        
        # Method 1: Persistent append-only log (most reliable)
        if self._write_persistent_log(signal_data):
            success_methods += 1
            logger.info(f"✅ Persistent log tracking successful for {signal_id}")
        
        # Method 2: Temporary file with atomic rename
        if self._write_temp_atomic(signal_data, signal_id):
            success_methods += 1
            logger.info(f"✅ Atomic temp file tracking successful for {signal_id}")
        
        # Method 3: Multiple backup locations
        if self._write_multiple_backups(signal_data, signal_id):
            success_methods += 1
            logger.info(f"✅ Multiple backup tracking successful for {signal_id}")
        
        # Method 4: Immediate sync attempt
        if self._immediate_sync(signal_data):
            success_methods += 1
            logger.info(f"✅ Immediate sync successful for {signal_id}")
        
        # Mark for background sync
        try:
            self.sync_flag.touch()
        except:
            pass
        
        success_rate = (success_methods / total_methods) * 100
        logger.info(f"📊 Offline-safe tracking success: {success_rate:.1f}% ({success_methods}/{total_methods})")
        
        return success_methods >= 2  # At least 2 methods must succeed
    
    def _prepare_signal_data(self, token_data: Dict[str, Any], 
                           telegram_success: bool, sender_type: str) -> Dict:
        """Prepare comprehensive signal data"""
        return {
            'tracking_id': f"{token_data.get('name', 'unknown')}_{int(time.time())}",
            'timestamp': datetime.now().isoformat(),
            'unix_timestamp': int(time.time()),
            'token_name': token_data.get('name', 'Unknown'),
            'token_symbol': token_data.get('symbol', 'UNK'),
            'token_address': token_data.get('address', ''),
            'signal_type': token_data.get('signal_type', 'EARLY_ENTRY'),
            'conviction_score': token_data.get('conviction_score', 0),
            'confidence_percentage': token_data.get('confidence_score', 0),
            'market_cap_at_signal': token_data.get('market_cap', 0),
            'liquidity_at_signal': token_data.get('liquidity', 0),
            'volume_5min_at_signal': token_data.get('volume_5min', 0),
            'volume_24h_at_signal': token_data.get('volume_24h', 0),
            'price_at_signal': token_data.get('price', 0),
            'age_hours_at_signal': token_data.get('age_hours', 0),
            'social_score': token_data.get('social_score', 0),
            'telegram_sent': telegram_success,
            'sender_type': sender_type,
            'tracking_method': 'offline_resistant',
            'user_online_status': 'unknown',  # Could be enhanced with online detection
            'system_load': self._get_system_load(),
            'disk_space_mb': self._get_disk_space(),
            'tracking_version': '2.0'
        }
    
    def _write_persistent_log(self, signal_data: Dict) -> bool:
        """Write to persistent append-only log"""
        try:
            # Use file locking for atomic writes
            with open(self.persistent_log, 'a') as f:
                fcntl.flock(f.fileno(), fcntl.LOCK_EX)
                f.write(json.dumps(signal_data) + '\\n')
                f.flush()
                os.fsync(f.fileno())  # Force write to disk
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
            return True
        except Exception as e:
            logger.error(f"Persistent log write failed: {e}")
            return False
    
    def _write_temp_atomic(self, signal_data: Dict, signal_id: str) -> bool:
        """Write to temporary file with atomic rename"""
        try:
            temp_file = self.base_dir / f"{signal_id}.tmp"
            final_file = self.base_dir / f"{signal_id}.json"
            
            # Write to temp file first
            with open(temp_file, 'w') as f:
                json.dump(signal_data, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            
            # Atomic rename
            temp_file.rename(final_file)
            return True
            
        except Exception as e:
            logger.error(f"Atomic temp write failed: {e}")
            return False
    
    def _write_multiple_backups(self, signal_data: Dict, signal_id: str) -> bool:
        """Write to multiple backup locations"""
        backup_locations = [
            self.backup_base / "backup1",
            self.backup_base / "backup2", 
            self.backup_base / "backup3"
        ]
        
        success_count = 0
        for backup_dir in backup_locations:
            try:
                backup_dir.mkdir(exist_ok=True, mode=0o755)
                backup_file = backup_dir / f"{signal_id}.json"
                
                with open(backup_file, 'w') as f:
                    json.dump(signal_data, f, indent=2)
                    f.flush()
                    os.fsync(f.fileno())
                
                success_count += 1
            except Exception as e:
                logger.debug(f"Backup write to {backup_dir} failed: {e}")
                continue
        
        return success_count >= 2  # At least 2 backups must succeed
    
    def _immediate_sync(self, signal_data: Dict) -> bool:
        """Attempt immediate sync to permanent storage"""
        try:
            # Try to write directly to performance directory
            today = datetime.now().strftime('%Y-%m-%d')
            target_file = self.performance_dir / f"signals_{today}.json"
            
            # Load existing data
            if target_file.exists():
                with open(target_file, 'r') as f:
                    existing_signals = json.load(f)
            else:
                existing_signals = []
            
            # Add new signal
            existing_signals.append(signal_data)
            
            # Write with atomic replace
            temp_file = target_file.with_suffix('.tmp')
            with open(temp_file, 'w') as f:
                json.dump(existing_signals, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            
            temp_file.replace(target_file)
            return True
            
        except Exception as e:
            logger.debug(f"Immediate sync failed: {e}")
            return False
    
    def _sync_to_permanent_storage(self):
        """Sync all temporary data to permanent storage"""
        try:
            # Read all data from persistent log
            signals_to_sync = []
            
            if self.persistent_log.exists():
                with open(self.persistent_log, 'r') as f:
                    for line in f:
                        try:
                            signal_data = json.loads(line.strip())
                            signals_to_sync.append(signal_data)
                        except:
                            continue
            
            if not signals_to_sync:
                return
            
            # Group by date
            signals_by_date = {}
            for signal in signals_to_sync:
                try:
                    dt = datetime.fromisoformat(signal['timestamp'].replace('Z', '+00:00'))
                    date_key = dt.strftime('%Y-%m-%d')
                    
                    if date_key not in signals_by_date:
                        signals_by_date[date_key] = []
                    signals_by_date[date_key].append(signal)
                except:
                    continue
            
            # Sync to permanent files
            for date_key, signals in signals_by_date.items():
                target_file = self.performance_dir / f"signals_{date_key}.json"
                
                # Merge with existing data
                existing_signals = []
                if target_file.exists():
                    try:
                        with open(target_file, 'r') as f:
                            existing_signals = json.load(f)
                    except:
                        existing_signals = []
                
                # Add new signals (avoid duplicates)
                existing_ids = {s.get('tracking_id', '') for s in existing_signals}
                new_signals = [s for s in signals if s.get('tracking_id', '') not in existing_ids]
                
                if new_signals:
                    all_signals = existing_signals + new_signals
                    
                    # Write atomically
                    temp_file = target_file.with_suffix('.tmp')
                    with open(temp_file, 'w') as f:
                        json.dump(all_signals, f, indent=2)
                        f.flush()
                        os.fsync(f.fileno())
                    
                    temp_file.replace(target_file)
                    logger.info(f"✅ Synced {len(new_signals)} signals to {target_file}")
            
            # Clear persistent log after successful sync
            if self.persistent_log.exists():
                self.persistent_log.unlink()
                
        except Exception as e:
            logger.error(f"Sync to permanent storage failed: {e}")
    
    def _get_system_load(self) -> float:
        """Get system load average"""
        try:
            return os.getloadavg()[0]
        except:
            return 0.0
    
    def _get_disk_space(self) -> int:
        """Get available disk space in MB"""
        try:
            statvfs = os.statvfs('.')
            free_bytes = statvfs.f_frsize * statvfs.f_bavail
            return int(free_bytes / (1024 * 1024))
        except:
            return 0
    
    def cleanup(self):
        """Cleanup on exit"""
        try:
            self.stop_sync.set()
            if self.sync_thread and self.sync_thread.is_alive():
                self.sync_thread.join(timeout=5)
            
            # Final sync attempt
            self._sync_to_permanent_storage()
            
        except Exception as e:
            logger.error(f"Cleanup error: {e}")
    
    def force_sync_all(self):
        """Force immediate sync of all data"""
        logger.info("🔄 Forcing immediate sync of all tracking data...")
        self._sync_to_permanent_storage()
        logger.info("✅ Force sync completed")
    
    def get_tracking_stats(self) -> Dict:
        """Get comprehensive tracking statistics"""
        stats = {
            'persistent_log_size': 0,
            'temp_files_count': 0,
            'backup_files_count': 0,
            'sync_required': self.sync_flag.exists(),
            'background_sync_active': self.sync_thread.is_alive() if self.sync_thread else False
        }
        
        # Count persistent log entries
        if self.persistent_log.exists():
            try:
                with open(self.persistent_log, 'r') as f:
                    stats['persistent_log_size'] = sum(1 for _ in f)
            except:
                stats['persistent_log_size'] = 0
        
        # Count temp files
        stats['temp_files_count'] = len(list(self.base_dir.glob("*.json")))
        
        # Count backup files
        for backup_dir in self.backup_base.glob("backup*"):
            if backup_dir.is_dir():
                stats['backup_files_count'] += len(list(backup_dir.glob("*.json")))
        
        return stats


# Global tracker instance
_offline_tracker = None

def get_offline_resistant_tracker() -> OfflineResistantTracker:
    """Get singleton offline-resistant tracker"""
    global _offline_tracker
    if _offline_tracker is None:
        _offline_tracker = OfflineResistantTracker()
    return _offline_tracker

def track_signal_offline_safe(token_data: Dict[str, Any], 
                             telegram_success: bool = True,
                             sender_type: str = "unknown") -> bool:
    """Track signal with offline-safe mechanisms"""
    tracker = get_offline_resistant_tracker()
    return tracker.track_signal_offline_safe(token_data, telegram_success, sender_type)


if __name__ == "__main__":
    # Test offline-resistant tracking
    tracker = get_offline_resistant_tracker()
    
    test_token = {
        'name': 'Offline Test Token',
        'symbol': 'OTT',
        'address': 'OfflineTestAddress123',
        'market_cap': 180000,
        'conviction_score': 9
    }
    
    success = tracker.track_signal_offline_safe(test_token, True, "test_offline")
    print(f"Offline-safe tracking test: {'PASSED' if success else 'FAILED'}")
    
    stats = tracker.get_tracking_stats()
    print(f"Tracking stats: {stats}")
    
    # Force sync
    tracker.force_sync_all()
    print("Force sync completed")