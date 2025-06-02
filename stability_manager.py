#!/usr/bin/env python3
"""
Stability Manager for CoinCatcher Bot

This module provides comprehensive error handling, recovery mechanisms,
and stability improvements for the token discovery pipeline.
"""

import asyncio
import logging
import traceback
import time
from typing import Any, Callable, Dict, List, Optional
from functools import wraps
import signal
import sys
import os

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class StabilityManager:
    """Manages application stability and error recovery"""
    
    def __init__(self):
        self.error_counts = {}
        self.last_error_times = {}
        self.circuit_breakers = {}
        self.graceful_shutdown = False
        self.setup_signal_handlers()
    
    def setup_signal_handlers(self):
        """Setup graceful shutdown handlers"""
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        self.graceful_shutdown = True
    
    def circuit_breaker(self, failure_threshold: int = 5, recovery_timeout: int = 300):
        """Circuit breaker decorator to prevent cascading failures"""
        def decorator(func):
            @wraps(func)
            async def wrapper(*args, **kwargs):
                func_name = func.__name__
                
                # Check if circuit is open
                if self._is_circuit_open(func_name):
                    logger.warning(f"Circuit breaker open for {func_name}, skipping execution")
                    return None
                
                try:
                    result = await func(*args, **kwargs)
                    self._reset_circuit(func_name)
                    return result
                except Exception as e:
                    self._record_failure(func_name, failure_threshold, recovery_timeout)
                    logger.error(f"Error in {func_name}: {e}")
                    raise
            
            return wrapper
        return decorator
    
    def _is_circuit_open(self, func_name: str) -> bool:
        """Check if circuit breaker is open for a function"""
        if func_name not in self.circuit_breakers:
            return False
        
        breaker = self.circuit_breakers[func_name]
        if time.time() - breaker['opened_at'] > breaker['recovery_timeout']:
            logger.info(f"Circuit breaker for {func_name} recovery timeout reached, closing circuit")
            del self.circuit_breakers[func_name]
            return False
        
        return True
    
    def _record_failure(self, func_name: str, threshold: int, timeout: int):
        """Record a failure and potentially open circuit breaker"""
        if func_name not in self.error_counts:
            self.error_counts[func_name] = 0
        
        self.error_counts[func_name] += 1
        self.last_error_times[func_name] = time.time()
        
        if self.error_counts[func_name] >= threshold:
            logger.warning(f"Opening circuit breaker for {func_name} after {threshold} failures")
            self.circuit_breakers[func_name] = {
                'opened_at': time.time(),
                'recovery_timeout': timeout
            }
    
    def _reset_circuit(self, func_name: str):
        """Reset circuit breaker after successful execution"""
        if func_name in self.error_counts:
            self.error_counts[func_name] = 0
        if func_name in self.circuit_breakers:
            del self.circuit_breakers[func_name]
    
    def retry_with_backoff(self, max_retries: int = 3, base_delay: float = 1.0, max_delay: float = 60.0):
        """Retry decorator with exponential backoff"""
        def decorator(func):
            @wraps(func)
            async def wrapper(*args, **kwargs):
                last_exception = None
                
                for attempt in range(max_retries + 1):
                    try:
                        return await func(*args, **kwargs)
                    except Exception as e:
                        last_exception = e
                        
                        if attempt == max_retries:
                            logger.error(f"Max retries ({max_retries}) exceeded for {func.__name__}")
                            break
                        
                        delay = min(base_delay * (2 ** attempt), max_delay)
                        logger.warning(f"Attempt {attempt + 1} failed for {func.__name__}, retrying in {delay}s: {e}")
                        await asyncio.sleep(delay)
                
                raise last_exception or Exception("All retry attempts failed")
            
            return wrapper
        return decorator
    
    async def safe_execute(self, coro, default_value=None, context: str = "operation"):
        """Safely execute a coroutine with error handling"""
        try:
            return await coro
        except asyncio.TimeoutError:
            logger.error(f"Timeout in {context}")
            return default_value
        except Exception as e:
            logger.error(f"Error in {context}: {e}")
            logger.debug(f"Traceback: {traceback.format_exc()}")
            return default_value
    
    def safe_sync_execute(self, func, *args, default_value=None, context: str = "operation", **kwargs):
        """Safely execute a synchronous function with error handling"""
        try:
            return func(*args, **kwargs)
        except Exception as e:
            logger.error(f"Error in {context}: {e}")
            logger.debug(f"Traceback: {traceback.format_exc()}")
            return default_value

# Global stability manager instance
stability_manager = StabilityManager()

def safe_async_wrapper(timeout: int = 30):
    """Wrapper to make async functions safer with timeout and error handling"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            try:
                return await asyncio.wait_for(func(*args, **kwargs), timeout=timeout)
            except asyncio.TimeoutError:
                logger.error(f"Function {func.__name__} timed out after {timeout}s")
                return None
            except Exception as e:
                logger.error(f"Error in {func.__name__}: {e}")
                logger.debug(f"Traceback: {traceback.format_exc()}")
                return None
        return wrapper
    return decorator

def handle_telegram_errors(func):
    """Decorator specifically for handling Telegram API errors"""
    @wraps(func)
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            error_msg = str(e).lower()
            
            if "botmethodinvaliderror" in error_msg:
                logger.warning(f"Telegram bot method restriction in {func.__name__}: {e}")
                return False
            elif "bad request" in error_msg:
                logger.warning(f"Telegram bad request in {func.__name__}: {e}")
                return False
            elif "unauthorized" in error_msg:
                logger.error(f"Telegram unauthorized in {func.__name__}: {e}")
                return False
            else:
                logger.error(f"Telegram error in {func.__name__}: {e}")
                return False
    
    return wrapper

def create_safe_task(coro, name: str = "task"):
    """Create an asyncio task with error handling"""
    async def safe_coro():
        try:
            return await coro
        except Exception as e:
            logger.error(f"Error in task {name}: {e}")
            logger.debug(f"Traceback: {traceback.format_exc()}")
    
    return asyncio.create_task(safe_coro())

def ensure_event_loop():
    """Ensure we have a valid event loop"""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_closed():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop

class HealthChecker:
    """Monitor system health and restart components if needed"""
    
    def __init__(self):
        self.last_successful_discovery = 0
        self.last_successful_signal = 0
        self.discovery_failures = 0
        self.signal_failures = 0
    
    def record_successful_discovery(self):
        """Record successful token discovery"""
        self.last_successful_discovery = time.time()
        self.discovery_failures = 0
    
    def record_failed_discovery(self):
        """Record failed token discovery"""
        self.discovery_failures += 1
    
    def record_successful_signal(self):
        """Record successful signal sending"""
        self.last_successful_signal = time.time()
        self.signal_failures = 0
    
    def record_failed_signal(self):
        """Record failed signal sending"""
        self.signal_failures += 1
    
    def is_healthy(self) -> bool:
        """Check if the system is healthy"""
        current_time = time.time()
        
        # Check if discovery has been working recently (within 30 minutes)
        discovery_healthy = (current_time - self.last_successful_discovery) < 1800
        
        # Check if we haven't had too many consecutive failures
        failures_ok = self.discovery_failures < 10 and self.signal_failures < 5
        
        return discovery_healthy and failures_ok
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get detailed health status"""
        current_time = time.time()
        
        return {
            "healthy": self.is_healthy(),
            "last_successful_discovery": self.last_successful_discovery,
            "last_successful_signal": self.last_successful_signal,
            "discovery_failures": self.discovery_failures,
            "signal_failures": self.signal_failures,
            "time_since_last_discovery": current_time - self.last_successful_discovery,
            "time_since_last_signal": current_time - self.last_successful_signal
        }

# Global health checker
health_checker = HealthChecker()

def log_system_status():
    """Log current system status"""
    status = health_checker.get_health_status()
    logger.info(f"System Health: {'HEALTHY' if status['healthy'] else 'UNHEALTHY'}")
    logger.info(f"Discovery failures: {status['discovery_failures']}")
    logger.info(f"Signal failures: {status['signal_failures']}")
    logger.info(f"Time since last discovery: {status['time_since_last_discovery']:.0f}s")