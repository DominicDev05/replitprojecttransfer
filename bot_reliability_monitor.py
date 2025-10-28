#!/usr/bin/env python3
"""
Bot Reliability Monitor - Keeps the trading bot running 24/7
Implements auto-restart, error recovery, and uptime monitoring
"""

import time
import logging
import subprocess
import os
import sys
from datetime import datetime, timedelta
import threading

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class BotReliabilityMonitor:
    def __init__(self):
        self.heartbeat_file = "/tmp/bot_heartbeat.txt"
        self.max_no_heartbeat_minutes = 5  # Restart if no heartbeat for 5 minutes
        self.restart_count = 0
        self.max_restarts_per_hour = 10
        self.restart_times = []
        self.startup_time = None  # Track when monitoring started
        self.startup_grace_period = 120  # 2 minutes grace period for bot initialization
        
    def write_heartbeat(self):
        """Write heartbeat to file - called by main bot"""
        try:
            with open(self.heartbeat_file, 'w') as f:
                f.write(str(time.time()))
        except Exception as e:
            logger.error(f"Failed to write heartbeat: {e}")
    
    def check_heartbeat(self):
        """Check if bot is alive based on heartbeat"""
        try:
            if not os.path.exists(self.heartbeat_file):
                return False
                
            with open(self.heartbeat_file, 'r') as f:
                last_heartbeat = float(f.read().strip())
                
            time_since_heartbeat = time.time() - last_heartbeat
            max_seconds = self.max_no_heartbeat_minutes * 60
            
            return time_since_heartbeat < max_seconds
            
        except Exception as e:
            logger.error(f"Failed to check heartbeat: {e}")
            return False
    
    def should_restart(self):
        """Check if we should restart based on rate limiting"""
        now = datetime.now()
        hour_ago = now - timedelta(hours=1)
        
        # Remove old restart times
        self.restart_times = [t for t in self.restart_times if t > hour_ago]
        
        return len(self.restart_times) < self.max_restarts_per_hour
    
    def restart_bot(self):
        """Restart the bot process"""
        if not self.should_restart():
            logger.error(f"🚨 Too many restarts ({len(self.restart_times)}) in last hour - not restarting")
            return False
            
        try:
            logger.info("🔄 Restarting bot due to heartbeat failure...")
            
            # Kill any existing bot processes
            subprocess.run(['pkill', '-f', 'start_bot.py'], capture_output=True)
            time.sleep(2)
            
            # Start new bot process
            subprocess.Popen([sys.executable, 'start_bot.py'], 
                           stdout=subprocess.DEVNULL, 
                           stderr=subprocess.DEVNULL)
            
            self.restart_count += 1
            self.restart_times.append(datetime.now())
            
            logger.info(f"✅ Bot restarted (restart #{self.restart_count})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to restart bot: {e}")
            return False
    
    def monitor_loop(self):
        """Main monitoring loop"""
        self.startup_time = time.time()
        logger.info("🔍 Bot reliability monitor started")
        logger.info(f"⏳ Startup grace period: {self.startup_grace_period}s (heartbeat checks disabled)")
        
        while True:
            try:
                # During startup grace period, skip heartbeat checks
                elapsed = time.time() - self.startup_time
                if elapsed < self.startup_grace_period:
                    remaining = int(self.startup_grace_period - elapsed)
                    if remaining % 30 == 0 or remaining < 10:  # Log every 30s or in last 10s
                        logger.info(f"⏳ Startup grace period: {remaining}s remaining...")
                    time.sleep(10)  # Check more frequently during startup
                    continue
                
                # Grace period over - start normal monitoring
                if not self.check_heartbeat():
                    logger.warning("💀 Bot heartbeat lost - attempting restart...")
                    self.restart_bot()
                else:
                    logger.debug("💓 Bot heartbeat OK")
                
                time.sleep(60)  # Check every minute
                
            except KeyboardInterrupt:
                logger.info("👋 Monitor stopped by user")
                break
            except Exception as e:
                logger.error(f"Monitor error: {e}")
                time.sleep(60)

# Global monitor instance
monitor = BotReliabilityMonitor()

def heartbeat():
    """Call this from main bot to signal it's alive"""
    monitor.write_heartbeat()

def start_monitoring():
    """Start monitoring in background thread"""
    monitor_thread = threading.Thread(target=monitor.monitor_loop, daemon=True)
    monitor_thread.start()
    logger.info("✅ Reliability monitoring enabled")

if __name__ == "__main__":
    # Run standalone monitor
    monitor.monitor_loop()