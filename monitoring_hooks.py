#!/usr/bin/env python3
"""
Monitoring Hooks System

ENHANCEMENT: Add counters/logging for operational metrics:
- rugs_blocked_count
- false_rejects  
- avg_time_to_discovery_sec
- signals_sent_per_hour

Ensures no signal with security_passed=False can ever be sent.
"""

import json
import time
import logging
from typing import Dict, Any, Optional
from pathlib import Path
from collections import defaultdict, deque

logger = logging.getLogger(__name__)

class MonitoringHooks:
    """
    Operational monitoring and metrics collection system
    """
    
    def __init__(self):
        """Initialize monitoring system"""
        self.metrics = {
            'rugs_blocked_count': 0,
            'false_rejects': 0,
            'total_discoveries': 0,
            'signals_sent_count': 0,
            'security_violations': 0
        }
        
        # Time-based tracking
        self.discovery_times = deque(maxlen=100)  # Last 100 discoveries
        self.signal_timestamps = deque(maxlen=100)  # Last 100 signals
        
        # Metrics file
        self.metrics_file = Path("data/operational_metrics.json")
        self.metrics_file.parent.mkdir(exist_ok=True)
        
        # Load existing metrics
        self._load_metrics()
        
        logger.info("✅ Monitoring hooks system initialized")
    
    def _load_metrics(self):
        """Load existing metrics from file"""
        try:
            if self.metrics_file.exists():
                with open(self.metrics_file, "r") as f:
                    saved_metrics = json.load(f)
                    self.metrics.update(saved_metrics)
                logger.info("✅ Loaded existing operational metrics")
        except Exception as e:
            logger.warning(f"⚠️ Could not load existing metrics: {e}")
    
    def _save_metrics(self):
        """Save metrics to file"""
        try:
            metrics_with_timestamp = {
                **self.metrics,
                'last_updated': time.time(),
                'avg_time_to_discovery_sec': self.get_avg_discovery_time(),
                'signals_sent_per_hour': self.get_signals_per_hour()
            }
            
            with open(self.metrics_file, "w") as f:
                json.dump(metrics_with_timestamp, f, indent=2)
        except Exception as e:
            logger.error(f"❌ Failed to save metrics: {e}")
    
    def increment_rugs_blocked(self, token_data: Dict[str, Any], reason: str):
        """
        ENHANCEMENT: Track rugs blocked for monitoring
        
        Args:
            token_data: Token data that was blocked
            reason: Reason for blocking
        """
        self.metrics['rugs_blocked_count'] += 1
        
        token_symbol = token_data.get('symbol', 'UNK')
        token_address = token_data.get('address', 'Unknown')
        
        logger.info(f"🛡️ RUG_BLOCKED_METRIC: {token_symbol} ({token_address[:8]}...) - {reason}")
        logger.info(f"📊 Total rugs blocked: {self.metrics['rugs_blocked_count']}")
        
        self._save_metrics()
    
    def increment_false_rejects(self, token_data: Dict[str, Any], reason: str):
        """
        Track potential false rejections for analysis
        
        Args:
            token_data: Token data that may have been falsely rejected
            reason: Reason for potential false rejection
        """
        self.metrics['false_rejects'] += 1
        
        token_symbol = token_data.get('symbol', 'UNK')
        logger.warning(f"⚠️ FALSE_REJECT_METRIC: {token_symbol} - {reason}")
        logger.warning(f"📊 Total false rejects: {self.metrics['false_rejects']}")
        
        self._save_metrics()
    
    def track_discovery_time(self, discovery_duration_sec: float):
        """
        ENHANCEMENT: Track time to discovery for monitoring
        
        Args:
            discovery_duration_sec: Time taken for discovery in seconds
        """
        self.discovery_times.append(discovery_duration_sec)
        self.metrics['total_discoveries'] += 1
        
        logger.info(f"⏱️ DISCOVERY_TIME_METRIC: {discovery_duration_sec:.3f}s")
        logger.info(f"📊 Avg discovery time: {self.get_avg_discovery_time():.3f}s")
        
        self._save_metrics()
    
    def track_signal_sent(self, token_data: Dict[str, Any], security_passed: bool):
        """
        ENHANCEMENT: Track signals sent with security validation
        
        Args:
            token_data: Token data for sent signal
            security_passed: Whether security checks passed
        """
        # CRITICAL SECURITY ENFORCEMENT: Block signals with security_passed=False
        if not security_passed:
            self.metrics['security_violations'] += 1
            token_symbol = token_data.get('symbol', 'UNK')
            token_address = token_data.get('address', 'Unknown')
            
            logger.error(f"🚨 SECURITY_VIOLATION: Attempted to send signal with security_passed=False")
            logger.error(f"🚨 BLOCKED_SIGNAL: {token_symbol} ({token_address[:8]}...)")
            logger.error(f"📊 Total security violations: {self.metrics['security_violations']}")
            
            self._save_metrics()
            return False
        
        # Track valid signal
        self.signal_timestamps.append(time.time())
        self.metrics['signals_sent_count'] += 1
        
        token_symbol = token_data.get('symbol', 'UNK')
        logger.info(f"📤 SIGNAL_SENT_METRIC: {token_symbol}")
        logger.info(f"📊 Signals per hour: {self.get_signals_per_hour():.1f}")
        
        self._save_metrics()
        return True
    
    def get_avg_discovery_time(self) -> float:
        """
        Calculate average discovery time
        
        Returns:
            Average discovery time in seconds
        """
        if not self.discovery_times:
            return 0.0
        return sum(self.discovery_times) / len(self.discovery_times)
    
    def get_signals_per_hour(self) -> float:
        """
        ENHANCEMENT: Calculate signals sent per hour
        
        Returns:
            Number of signals sent per hour (last hour)
        """
        if not self.signal_timestamps:
            return 0.0
        
        current_time = time.time()
        one_hour_ago = current_time - 3600
        
        # Count signals in last hour
        recent_signals = [ts for ts in self.signal_timestamps if ts >= one_hour_ago]
        return len(recent_signals)
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """
        Get comprehensive metrics summary
        
        Returns:
            Dictionary with all operational metrics
        """
        return {
            'rugs_blocked_count': self.metrics['rugs_blocked_count'],
            'false_rejects': self.metrics['false_rejects'],
            'avg_time_to_discovery_sec': self.get_avg_discovery_time(),
            'signals_sent_per_hour': self.get_signals_per_hour(),
            'total_discoveries': self.metrics['total_discoveries'],
            'signals_sent_count': self.metrics['signals_sent_count'],
            'security_violations': self.metrics['security_violations'],
            'last_updated': time.time()
        }
    
    def log_metrics_summary(self):
        """Log current metrics summary"""
        summary = self.get_metrics_summary()
        
        logger.info("📊 OPERATIONAL_METRICS_SUMMARY:")
        logger.info(f"   🛡️ Rugs blocked: {summary['rugs_blocked_count']}")
        logger.info(f"   ⚠️ False rejects: {summary['false_rejects']}")
        logger.info(f"   ⏱️ Avg discovery time: {summary['avg_time_to_discovery_sec']:.3f}s")
        logger.info(f"   📤 Signals per hour: {summary['signals_sent_per_hour']:.1f}")
        logger.info(f"   🔍 Total discoveries: {summary['total_discoveries']}")
        logger.info(f"   📊 Total signals sent: {summary['signals_sent_count']}")
        logger.info(f"   🚨 Security violations: {summary['security_violations']}")

# Global singleton instance
monitoring = MonitoringHooks()

def increment_rugs_blocked(token_data: Dict[str, Any], reason: str):
    """Track rugs blocked"""
    monitoring.increment_rugs_blocked(token_data, reason)

def increment_false_rejects(token_data: Dict[str, Any], reason: str):
    """Track false rejections"""
    monitoring.increment_false_rejects(token_data, reason)

def track_discovery_time(discovery_duration_sec: float):
    """Track discovery time"""
    monitoring.track_discovery_time(discovery_duration_sec)

def track_signal_sent(token_data: Dict[str, Any], security_passed: bool) -> bool:
    """Track signal sent with security validation"""
    return monitoring.track_signal_sent(token_data, security_passed)

def get_metrics_summary() -> Dict[str, Any]:
    """Get metrics summary"""
    return monitoring.get_metrics_summary()

def log_metrics_summary():
    """Log metrics summary"""
    monitoring.log_metrics_summary()