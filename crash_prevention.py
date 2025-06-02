#!/usr/bin/env python3
"""
Crash Prevention System

This module provides comprehensive crash prevention and recovery mechanisms
for the CoinCatcher bot to ensure maximum uptime and stability.
"""

import asyncio
import logging
import sys
import traceback
import time
import threading
from typing import Any, Callable, Optional
import signal
import os

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class CrashPreventionManager:
    """Comprehensive crash prevention and recovery system"""
    
    def __init__(self):
        self.is_shutting_down = False
        self.restart_requested = False
        self.main_loop_running = False
        self.setup_signal_handlers()
        self.last_heartbeat = time.time()
        self.start_watchdog()
    
    def setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown"""
        def signal_handler(signum, frame):
            logger.info(f"Received signal {signum}, initiating graceful shutdown...")
            self.is_shutting_down = True
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    
    def start_watchdog(self):
        """Start watchdog thread to monitor system health"""
        def watchdog():
            while not self.is_shutting_down:
                try:
                    current_time = time.time()
                    if current_time - self.last_heartbeat > 600:  # 10 minutes
                        logger.error("Main loop appears to be frozen, requesting restart")
                        self.restart_requested = True
                    time.sleep(60)  # Check every minute
                except Exception as e:
                    logger.error(f"Watchdog error: {e}")
        
        watchdog_thread = threading.Thread(target=watchdog, daemon=True)
        watchdog_thread.start()
        logger.info("Watchdog thread started")
    
    def heartbeat(self):
        """Update heartbeat timestamp"""
        self.last_heartbeat = time.time()
    
    def should_continue(self) -> bool:
        """Check if the main loop should continue running"""
        return not self.is_shutting_down and not self.restart_requested
    
    async def safe_execute_with_recovery(self, coro_func, *args, **kwargs):
        """Execute a coroutine with comprehensive error handling and recovery"""
        max_retries = 5
        base_delay = 1.0
        
        for attempt in range(max_retries):
            if not self.should_continue():
                logger.info("Shutdown or restart requested, stopping execution")
                return None
            
            try:
                self.heartbeat()
                result = await asyncio.wait_for(coro_func(*args, **kwargs), timeout=300)
                return result
            
            except asyncio.TimeoutError:
                logger.error(f"Function {coro_func.__name__} timed out on attempt {attempt + 1}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(base_delay * (2 ** attempt))
                    continue
                else:
                    logger.error(f"Max retries exceeded for {coro_func.__name__}")
                    return None
            
            except Exception as e:
                logger.error(f"Error in {coro_func.__name__} (attempt {attempt + 1}): {e}")
                logger.debug(traceback.format_exc())
                
                if attempt < max_retries - 1:
                    delay = min(base_delay * (2 ** attempt), 60)
                    logger.info(f"Retrying in {delay} seconds...")
                    await asyncio.sleep(delay)
                    continue
                else:
                    logger.error(f"Max retries exceeded for {coro_func.__name__}")
                    return None
        
        return None
    
    def wrap_main_loop(self, main_func):
        """Wrap the main discovery loop with crash prevention"""
        async def wrapped_main():
            restart_count = 0
            max_restarts = 10
            
            while restart_count < max_restarts and not self.is_shutting_down:
                try:
                    self.main_loop_running = True
                    self.restart_requested = False
                    logger.info(f"Starting main loop (restart #{restart_count})")
                    
                    await main_func()
                    
                except KeyboardInterrupt:
                    logger.info("Keyboard interrupt received, shutting down")
                    break
                
                except Exception as e:
                    restart_count += 1
                    logger.error(f"Main loop crashed (restart #{restart_count}): {e}")
                    logger.error(traceback.format_exc())
                    
                    if restart_count < max_restarts:
                        wait_time = min(30 * restart_count, 300)  # Max 5 minutes
                        logger.info(f"Restarting main loop in {wait_time} seconds...")
                        await asyncio.sleep(wait_time)
                    else:
                        logger.critical("Max restart attempts reached, shutting down")
                        break
                
                finally:
                    self.main_loop_running = False
            
            logger.info("Main loop wrapper shutting down")
        
        return wrapped_main
    
    async def safe_discovery_cycle(self, discovery_func, *args, **kwargs):
        """Execute one discovery cycle with error handling"""
        try:
            self.heartbeat()
            return await asyncio.wait_for(discovery_func(*args, **kwargs), timeout=600)
        
        except asyncio.TimeoutError:
            logger.error("Discovery cycle timed out after 10 minutes")
            return False
        
        except Exception as e:
            logger.error(f"Error in discovery cycle: {e}")
            logger.debug(traceback.format_exc())
            return False
    
    async def safe_sleep(self, duration: float):
        """Safe sleep that can be interrupted for shutdown"""
        end_time = time.time() + duration
        
        while time.time() < end_time and self.should_continue():
            sleep_chunk = min(1.0, end_time - time.time())
            if sleep_chunk > 0:
                await asyncio.sleep(sleep_chunk)
            self.heartbeat()

# Global crash prevention manager
crash_prevention = CrashPreventionManager()

def protect_main_loop(func):
    """Decorator to protect the main discovery loop"""
    return crash_prevention.wrap_main_loop(func)

async def safe_telegram_send(send_func, *args, **kwargs):
    """Safely send Telegram messages with error handling"""
    try:
        return await asyncio.wait_for(send_func(*args, **kwargs), timeout=30)
    except asyncio.TimeoutError:
        logger.warning("Telegram send timed out")
        return False
    except Exception as e:
        logger.error(f"Telegram send error: {e}")
        return False

def log_system_info():
    """Log important system information for debugging"""
    try:
        import psutil
        
        # Memory usage
        memory = psutil.virtual_memory()
        logger.info(f"Memory usage: {memory.percent}% ({memory.used / 1024**3:.1f}GB / {memory.total / 1024**3:.1f}GB)")
        
        # CPU usage
        cpu_percent = psutil.cpu_percent(interval=1)
        logger.info(f"CPU usage: {cpu_percent}%")
        
        # Process info
        process = psutil.Process()
        logger.info(f"Process memory: {process.memory_info().rss / 1024**2:.1f}MB")
        
    except ImportError:
        logger.debug("psutil not available, skipping system info")
    except Exception as e:
        logger.debug(f"Error getting system info: {e}")

def emergency_cleanup():
    """Emergency cleanup procedure"""
    try:
        logger.info("Performing emergency cleanup...")
        
        # Close any open files
        import gc
        gc.collect()
        
        # Save any important state
        logger.info("Emergency cleanup completed")
        
    except Exception as e:
        logger.error(f"Error during emergency cleanup: {e}")