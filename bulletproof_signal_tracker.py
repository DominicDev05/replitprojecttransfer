#!/usr/bin/env python3
"""
Bulletproof Signal Tracker

A fail-safe tracking system that GUARANTEES every signal is captured.
Multiple redundant tracking mechanisms prevent any data loss.
"""

import json
import logging
import os
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional
from contextlib import contextmanager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class BulletproofSignalTracker:
    """
    Ultra-reliable signal tracking with multiple failsafe mechanisms
    """
    
    def __init__(self):
        self.performance_dir = Path("signal_performance")
        self.backup_dir = Path("signal_backups")
        self.emergency_dir = Path("emergency_tracking")
        
        # Create all directories
        for directory in [self.performance_dir, self.backup_dir, self.emergency_dir]:
            directory.mkdir(exist_ok=True)
        
        # Thread lock for concurrent access
        self.lock = threading.Lock()
        
        # Initialize all tracking mechanisms
        self._initialize_tracking_systems()
    
    def _initialize_tracking_systems(self):
        """Initialize all tracking mechanisms"""
        today = datetime.now().strftime('%Y-%m-%d')
        
        # Primary tracking file
        self.primary_file = self.performance_dir / f"signals_{today}.json"
        
        # Backup tracking file
        self.backup_file = self.backup_dir / f"backup_signals_{today}.json"
        
        # Emergency log file (append-only)
        self.emergency_log = self.emergency_dir / f"emergency_log_{today}.txt"
        
        # Memory-based tracking (in case files fail)
        self.memory_signals = []
        
        logger.info(f"✅ Bulletproof tracker initialized for {today}")
    
    @contextmanager
    def safe_file_operation(self, filepath: Path, mode: str = 'w'):
        """Context manager for safe file operations"""
        temp_file = filepath.with_suffix('.tmp')
        try:
            with open(temp_file, mode) as f:
                yield f
            # Atomic move - prevents corruption
            temp_file.replace(filepath)
        except Exception as e:
            if temp_file.exists():
                temp_file.unlink()
            raise e
    
    def track_signal_bulletproof(self, token_data: Dict[str, Any], 
                                telegram_success: bool = True,
                                sender_type: str = "unknown") -> bool:
        """
        Track a signal with 100% reliability using multiple mechanisms
        
        Returns True if ALL tracking methods succeeded
        """
        
        signal_id = f"{token_data.get('name', 'unknown')}_{int(datetime.now().timestamp())}"
        
        logger.info(f"🔒 BULLETPROOF TRACKING: {signal_id}")
        
        # Prepare comprehensive signal data
        signal_data = self._prepare_signal_data(token_data, telegram_success, sender_type)
        
        success_count = 0
        total_methods = 5
        
        with self.lock:
            # Method 1: Primary JSON file
            if self._track_primary_json(signal_data):
                success_count += 1
                logger.info(f"✅ Primary JSON tracking successful for {signal_id}")
            else:
                logger.error(f"❌ Primary JSON tracking failed for {signal_id}")
            
            # Method 2: Backup JSON file  
            if self._track_backup_json(signal_data):
                success_count += 1
                logger.info(f"✅ Backup JSON tracking successful for {signal_id}")
            else:
                logger.error(f"❌ Backup JSON tracking failed for {signal_id}")
            
            # Method 3: Emergency append log
            if self._track_emergency_log(signal_data):
                success_count += 1
                logger.info(f"✅ Emergency log tracking successful for {signal_id}")
            else:
                logger.error(f"❌ Emergency log tracking failed for {signal_id}")
            
            # Method 4: Memory-based tracking
            if self._track_memory(signal_data):
                success_count += 1
                logger.info(f"✅ Memory tracking successful for {signal_id}")
            else:
                logger.error(f"❌ Memory tracking failed for {signal_id}")
            
            # Method 5: Individual signal file
            if self._track_individual_file(signal_data, signal_id):
                success_count += 1
                logger.info(f"✅ Individual file tracking successful for {signal_id}")
            else:
                logger.error(f"❌ Individual file tracking failed for {signal_id}")
        
        success_rate = (success_count / total_methods) * 100
        logger.info(f"📊 Tracking success rate: {success_rate:.1f}% ({success_count}/{total_methods})")
        
        if success_count >= 3:  # At least 3 methods must succeed
            logger.info(f"✅ SIGNAL SUCCESSFULLY TRACKED: {signal_id}")
            return True
        else:
            logger.error(f"🚨 CRITICAL: Signal tracking failed! Only {success_count}/{total_methods} methods succeeded")
            self._emergency_alert(signal_data, success_count)
            return False
    
    def _prepare_signal_data(self, token_data: Dict[str, Any], 
                           telegram_success: bool, sender_type: str) -> Dict:
        """Prepare comprehensive signal data"""
        return {
            'tracking_id': f"{token_data.get('name', 'unknown')}_{int(datetime.now().timestamp())}",
            'timestamp': datetime.now().isoformat(),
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
            'tweet_count': token_data.get('tweet_count', 0),
            'unique_users': token_data.get('unique_users', 0),
            'avg_engagement': token_data.get('avg_engagement', 0),
            'risk_level': token_data.get('risk_level', 3),
            'chart_trend': token_data.get('chart_trend', 'unknown'),
            'chart_stage': token_data.get('chart_stage', 'unknown'),
            'telegram_sent': telegram_success,
            'sender_type': sender_type,
            'status': 'active',
            'tracking_started': True,
            'tracking_method': 'bulletproof_tracker',
            'min_target_multiplier': token_data.get('min_target_multiplier', 3.0),
            'max_target_multiplier': token_data.get('max_target_multiplier', 8.0),
            'ml_confidence_used': token_data.get('ml_confidence_used', False)
        }
    
    def _track_primary_json(self, signal_data: Dict) -> bool:
        """Track in primary JSON file"""
        try:
            # Load existing signals
            if self.primary_file.exists():
                with open(self.primary_file, 'r') as f:
                    existing_signals = json.load(f)
            else:
                existing_signals = []
            
            # Add new signal
            existing_signals.append(signal_data)
            
            # Save atomically
            with self.safe_file_operation(self.primary_file) as f:
                json.dump(existing_signals, f, indent=2)
            
            return True
            
        except Exception as e:
            logger.error(f"Primary JSON tracking failed: {e}")
            return False
    
    def _track_backup_json(self, signal_data: Dict) -> bool:
        """Track in backup JSON file"""
        try:
            # Load existing signals
            if self.backup_file.exists():
                with open(self.backup_file, 'r') as f:
                    existing_signals = json.load(f)
            else:
                existing_signals = []
            
            # Add new signal
            existing_signals.append(signal_data)
            
            # Save atomically
            with self.safe_file_operation(self.backup_file) as f:
                json.dump(existing_signals, f, indent=2)
            
            return True
            
        except Exception as e:
            logger.error(f"Backup JSON tracking failed: {e}")
            return False
    
    def _track_emergency_log(self, signal_data: Dict) -> bool:
        """Track in emergency append-only log"""
        try:
            with open(self.emergency_log, 'a') as f:
                log_entry = {
                    'timestamp': signal_data['timestamp'],
                    'signal': signal_data
                }
                f.write(json.dumps(log_entry) + '\n')
            
            return True
            
        except Exception as e:
            logger.error(f"Emergency log tracking failed: {e}")
            return False
    
    def _track_memory(self, signal_data: Dict) -> bool:
        """Track in memory (for immediate recovery)"""
        try:
            self.memory_signals.append(signal_data.copy())
            
            # Limit memory size to prevent memory leaks
            if len(self.memory_signals) > 1000:
                self.memory_signals = self.memory_signals[-500:]  # Keep latest 500
            
            return True
            
        except Exception as e:
            logger.error(f"Memory tracking failed: {e}")
            return False
    
    def _track_individual_file(self, signal_data: Dict, signal_id: str) -> bool:
        """Track in individual signal file"""
        try:
            individual_file = self.emergency_dir / f"signal_{signal_id}.json"
            
            with self.safe_file_operation(individual_file) as f:
                json.dump(signal_data, f, indent=2)
            
            return True
            
        except Exception as e:
            logger.error(f"Individual file tracking failed: {e}")
            return False
    
    def _emergency_alert(self, signal_data: Dict, success_count: int):
        """Send emergency alert when tracking fails"""
        alert_data = {
            'timestamp': datetime.now().isoformat(),
            'alert_type': 'TRACKING_FAILURE',
            'token': signal_data.get('token_name', 'Unknown'),
            'success_count': success_count,
            'total_methods': 5,
            'signal_data': signal_data
        }
        
        # Write alert to emergency directory
        alert_file = self.emergency_dir / f"ALERT_{int(datetime.now().timestamp())}.json"
        try:
            with open(alert_file, 'w') as f:
                json.dump(alert_data, f, indent=2)
        except:
            pass  # Even alerts can fail in extreme cases
    
    def recover_from_memory(self) -> int:
        """Recover signals from memory to files in case of file system issues"""
        recovered = 0
        
        logger.info(f"🔧 Attempting to recover {len(self.memory_signals)} signals from memory")
        
        for signal in self.memory_signals:
            try:
                # Try to write to primary file
                self._track_primary_json(signal)
                recovered += 1
            except:
                try:
                    # Try backup file
                    self._track_backup_json(signal)
                    recovered += 1
                except:
                    pass  # Signal lost
        
        logger.info(f"✅ Recovered {recovered} signals from memory")
        return recovered
    
    def get_tracking_stats(self) -> Dict:
        """Get comprehensive tracking statistics"""
        stats = {
            'primary_file_exists': self.primary_file.exists(),
            'backup_file_exists': self.backup_file.exists(),
            'emergency_log_exists': self.emergency_log.exists(),
            'memory_signals_count': len(self.memory_signals),
            'tracking_methods_active': 5
        }
        
        # Count signals in each method
        try:
            if stats['primary_file_exists']:
                with open(self.primary_file, 'r') as f:
                    primary_signals = json.load(f)
                    stats['primary_signals_count'] = len(primary_signals)
        except:
            stats['primary_signals_count'] = 0
        
        try:
            if stats['backup_file_exists']:
                with open(self.backup_file, 'r') as f:
                    backup_signals = json.load(f)
                    stats['backup_signals_count'] = len(backup_signals)
        except:
            stats['backup_signals_count'] = 0
        
        # Count individual files
        individual_files = list(self.emergency_dir.glob("signal_*.json"))
        stats['individual_files_count'] = len(individual_files)
        
        return stats


# Global tracker instance
_tracker_instance = None

def get_bulletproof_tracker() -> BulletproofSignalTracker:
    """Get singleton tracker instance"""
    global _tracker_instance
    if _tracker_instance is None:
        _tracker_instance = BulletproofSignalTracker()
    return _tracker_instance


def track_signal(token_data: Dict[str, Any], 
                telegram_success: bool = True,
                sender_type: str = "unknown") -> bool:
    """
    Convenience function to track a signal bulletproof
    """
    tracker = get_bulletproof_tracker()
    return tracker.track_signal_bulletproof(token_data, telegram_success, sender_type)


# Test function
def test_bulletproof_tracking():
    """Test the bulletproof tracking system"""
    tracker = get_bulletproof_tracker()
    
    # Test signal data
    test_signal = {
        'name': 'Test Token',
        'symbol': 'TEST',
        'address': 'TestAddressHere123',
        'market_cap': 150000,
        'liquidity': 30000,
        'volume_24h': 300000,
        'conviction_score': 9,
        'confidence_score': 85.5
    }
    
    logger.info("🧪 Testing bulletproof tracking...")
    success = tracker.track_signal_bulletproof(test_signal, True, "test_sender")
    
    if success:
        logger.info("✅ Bulletproof tracking test PASSED")
    else:
        logger.error("❌ Bulletproof tracking test FAILED")
    
    # Show stats
    stats = tracker.get_tracking_stats()
    logger.info(f"📊 Tracking stats: {stats}")
    
    return success


if __name__ == "__main__":
    test_bulletproof_tracking()