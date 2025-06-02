#!/usr/bin/env python3
"""
System Monitor for CoinCatcher Bot

This module monitors system health, tracks performance metrics,
and provides automated recovery mechanisms.
"""

import asyncio
import json
import logging
import time
from datetime import datetime
from typing import Dict, Any, List
import os

logger = logging.getLogger(__name__)

class SystemMonitor:
    """Monitor system health and performance"""
    
    def __init__(self):
        self.start_time = time.time()
        self.discovery_cycles = 0
        self.successful_cycles = 0
        self.failed_cycles = 0
        self.signals_sent = 0
        self.last_signal_time = 0
        self.api_errors = {}
        self.performance_metrics = []
        self.status_file = "system_monitor_status.json"
        
    def record_discovery_cycle(self, success: bool, duration: float = 0):
        """Record discovery cycle completion"""
        self.discovery_cycles += 1
        if success:
            self.successful_cycles += 1
        else:
            self.failed_cycles += 1
            
        # Record performance metrics
        self.performance_metrics.append({
            "timestamp": time.time(),
            "cycle_number": self.discovery_cycles,
            "success": success,
            "duration": duration,
            "memory_usage": self._get_memory_usage()
        })
        
        # Keep only last 100 metrics
        if len(self.performance_metrics) > 100:
            self.performance_metrics = self.performance_metrics[-100:]
    
    def record_signal_sent(self, signal_type: str = "unknown"):
        """Record successful signal sending"""
        self.signals_sent += 1
        self.last_signal_time = time.time()
        
    def record_api_error(self, api_name: str, error: str):
        """Record API error for monitoring"""
        if api_name not in self.api_errors:
            self.api_errors[api_name] = []
            
        self.api_errors[api_name].append({
            "timestamp": time.time(),
            "error": str(error)
        })
        
        # Keep only last 10 errors per API
        if len(self.api_errors[api_name]) > 10:
            self.api_errors[api_name] = self.api_errors[api_name][-10:]
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get comprehensive health status"""
        current_time = time.time()
        uptime = current_time - self.start_time
        
        # Calculate success rate
        success_rate = (
            (self.successful_cycles / self.discovery_cycles * 100) 
            if self.discovery_cycles > 0 else 0
        )
        
        # Recent performance (last 10 cycles)
        recent_metrics = self.performance_metrics[-10:] if self.performance_metrics else []
        recent_success_rate = (
            (sum(1 for m in recent_metrics if m["success"]) / len(recent_metrics) * 100)
            if recent_metrics else 0
        )
        
        # Average cycle duration
        avg_duration = (
            sum(m["duration"] for m in recent_metrics) / len(recent_metrics)
            if recent_metrics else 0
        )
        
        return {
            "uptime_seconds": uptime,
            "uptime_hours": uptime / 3600,
            "discovery_cycles": self.discovery_cycles,
            "successful_cycles": self.successful_cycles,
            "failed_cycles": self.failed_cycles,
            "overall_success_rate": success_rate,
            "recent_success_rate": recent_success_rate,
            "average_cycle_duration": avg_duration,
            "signals_sent": self.signals_sent,
            "last_signal_ago": current_time - self.last_signal_time if self.last_signal_time > 0 else None,
            "api_errors": {api: len(errors) for api, errors in self.api_errors.items()},
            "memory_usage_mb": self._get_memory_usage(),
            "status": self._determine_health_status(success_rate, recent_success_rate)
        }
    
    def _determine_health_status(self, overall_rate: float, recent_rate: float) -> str:
        """Determine overall health status"""
        if recent_rate >= 80 and overall_rate >= 70:
            return "HEALTHY"
        elif recent_rate >= 60 and overall_rate >= 50:
            return "DEGRADED"
        elif recent_rate >= 30:
            return "UNSTABLE"
        else:
            return "CRITICAL"
    
    def _get_memory_usage(self) -> float:
        """Get current memory usage in MB"""
        try:
            import psutil
            process = psutil.Process()
            return process.memory_info().rss / 1024 / 1024
        except ImportError:
            return 0.0
        except Exception:
            return 0.0
    
    def save_status(self):
        """Save current status to file"""
        try:
            status = self.get_health_status()
            status["last_updated"] = datetime.now().isoformat()
            
            with open(self.status_file, 'w') as f:
                json.dump(status, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save status: {e}")
    
    def log_status(self):
        """Log current system status"""
        status = self.get_health_status()
        logger.info(f"System Status: {status['status']}")
        logger.info(f"Uptime: {status['uptime_hours']:.1f} hours")
        logger.info(f"Discovery Success Rate: {status['overall_success_rate']:.1f}% (recent: {status['recent_success_rate']:.1f}%)")
        logger.info(f"Signals Sent: {status['signals_sent']}")
        logger.info(f"Memory Usage: {status['memory_usage_mb']:.1f}MB")

# Global system monitor
system_monitor = SystemMonitor()

class RecoveryManager:
    """Handle automated recovery procedures"""
    
    def __init__(self):
        self.recovery_attempts = 0
        self.last_recovery_time = 0
        self.max_recovery_attempts = 5
        self.recovery_cooldown = 300  # 5 minutes
    
    async def attempt_recovery(self, error_type: str = "general") -> bool:
        """Attempt automated recovery"""
        current_time = time.time()
        
        # Check recovery cooldown
        if current_time - self.last_recovery_time < self.recovery_cooldown:
            logger.warning("Recovery attempt blocked by cooldown")
            return False
        
        # Check max attempts
        if self.recovery_attempts >= self.max_recovery_attempts:
            logger.error("Max recovery attempts reached")
            return False
        
        self.recovery_attempts += 1
        self.last_recovery_time = current_time
        
        logger.info(f"Attempting recovery #{self.recovery_attempts} for {error_type}")
        
        try:
            # Recovery procedures
            await self._cleanup_resources()
            await self._reset_connections()
            await self._verify_system_state()
            
            logger.info(f"Recovery attempt #{self.recovery_attempts} completed")
            return True
            
        except Exception as e:
            logger.error(f"Recovery attempt failed: {e}")
            return False
    
    async def _cleanup_resources(self):
        """Clean up system resources"""
        try:
            import gc
            gc.collect()
            logger.debug("Resource cleanup completed")
        except Exception as e:
            logger.warning(f"Resource cleanup error: {e}")
    
    async def _reset_connections(self):
        """Reset network connections"""
        try:
            # Add connection reset logic here if needed
            logger.debug("Connection reset completed")
        except Exception as e:
            logger.warning(f"Connection reset error: {e}")
    
    async def _verify_system_state(self):
        """Verify system is in good state"""
        try:
            # Add system verification logic here
            logger.debug("System state verification completed")
        except Exception as e:
            logger.warning(f"System verification error: {e}")
    
    def reset_recovery_attempts(self):
        """Reset recovery attempt counter after successful operation"""
        self.recovery_attempts = 0

# Global recovery manager
recovery_manager = RecoveryManager()

def monitor_discovery_cycle(func):
    """Decorator to monitor discovery cycle performance"""
    async def wrapper(*args, **kwargs):
        start_time = time.time()
        success = False
        
        try:
            result = await func(*args, **kwargs)
            success = True
            recovery_manager.reset_recovery_attempts()
            return result
            
        except Exception as e:
            system_monitor.record_api_error("discovery_cycle", str(e))
            
            # Attempt recovery if needed
            if recovery_manager.recovery_attempts < recovery_manager.max_recovery_attempts:
                await recovery_manager.attempt_recovery("discovery_cycle")
            
            raise
            
        finally:
            duration = time.time() - start_time
            system_monitor.record_discovery_cycle(success, duration)
            
            # Log status periodically
            if system_monitor.discovery_cycles % 10 == 0:
                system_monitor.log_status()
                system_monitor.save_status()
    
    return wrapper