#!/usr/bin/env python3
"""
API Health Monitor Daemon

This script runs as a background process to periodically check and heal API endpoints.
It will automatically update configuration files with working endpoints.
"""

import os
import time
import asyncio
import logging
import signal
import sys
from typing import Dict, Any, Optional
from enhanced_api_healing import EnhancedApiHealing

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_health_monitor.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_health_monitor")

# Constants
CHECK_INTERVAL = 900  # 15 minutes between checks
PID_FILE = "api_monitor.pid"

class ApiHealthMonitorDaemon:
    """
    Daemon that periodically checks and heals API endpoints.
    """
    
    def __init__(self, check_interval: int = CHECK_INTERVAL):
        """
        Initialize the API health monitor daemon.
        
        Args:
            check_interval: Interval between checks in seconds
        """
        self.check_interval = check_interval
        self.running = False
        self.healer = EnhancedApiHealing()
        
    async def start(self):
        """Start the health monitor daemon"""
        logger.info("Starting API health monitor daemon")
        
        # Write PID file
        with open(PID_FILE, "w") as f:
            f.write(str(os.getpid()))
            
        self.running = True
        
        # Set up signal handlers
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, self._handle_signal)
            
        # Run the monitoring loop
        await self._run_monitor_loop()
            
    def _handle_signal(self, signum, frame):
        """Handle termination signals"""
        logger.info(f"Received signal {signum}, shutting down")
        self.running = False
        
    async def stop(self):
        """Stop the health monitor daemon"""
        logger.info("Stopping API health monitor daemon")
        self.running = False
        
        # Close API healer session
        await self.healer.close()
        
        # Remove PID file
        if os.path.exists(PID_FILE):
            os.remove(PID_FILE)
            
    async def _run_monitor_loop(self):
        """Run the monitoring loop"""
        while self.running:
            try:
                logger.info(f"Running API health check (next check in {self.check_interval} seconds)")
                
                # Run the API healing process
                results = await self.healer.heal_all_apis()
                
                # Log results
                self._log_healing_results(results)
                
                # Check if we need to restart trending token discovery service
                if self._should_restart_services(results):
                    logger.info("Restarting token discovery services")
                    await self._restart_services()
                    
            except Exception as e:
                logger.error(f"Error in API health check: {e}")
                
            # Sleep until next check
            if self.running:
                logger.info(f"Next check in {self.check_interval} seconds")
                await asyncio.sleep(self.check_interval)
                
    def _log_healing_results(self, results: Dict[str, Any]):
        """
        Log API healing results.
        
        Args:
            results: Healing results
        """
        logger.info("=== API Healing Results ===")
        
        # Jupiter summary
        jupiter_result = results.get("jupiter", {})
        if jupiter_result.get("status") == "skipped":
            logger.info(f"Jupiter API: Healing skipped ({jupiter_result.get('reason')})")
        else:
            working = jupiter_result.get("working_endpoints", 0)
            failed = jupiter_result.get("failed_endpoints", 0)
            logger.info(f"Jupiter API: {working} working endpoints, {failed} failed endpoints")
            
        # BirdEye summary
        birdeye_result = results.get("birdeye", {})
        if birdeye_result.get("status") == "skipped":
            logger.info(f"BirdEye API: Healing skipped ({birdeye_result.get('reason')})")
        else:
            working = birdeye_result.get("working_endpoints", 0)
            failed = birdeye_result.get("failed_endpoints", 0)
            logger.info(f"BirdEye API: {working} working endpoints, {failed} failed endpoints")
            
    def _should_restart_services(self, results: Dict[str, Any]) -> bool:
        """
        Check if services should be restarted based on healing results.
        
        Args:
            results: Healing results
            
        Returns:
            True if services should be restarted, False otherwise
        """
        # Restart if Jupiter endpoints changed
        jupiter_result = results.get("jupiter", {})
        if jupiter_result.get("status") == "completed" and jupiter_result.get("working_endpoints", 0) > 0:
            return True
            
        # Restart if BirdEye endpoints changed
        birdeye_result = results.get("birdeye", {})
        if birdeye_result.get("status") == "completed" and (
            birdeye_result.get("working_endpoints", 0) > 0 or 
            birdeye_result.get("working_endpoints", 0) == 0 and birdeye_result.get("failed_endpoints", 0) > 0
        ):
            return True
            
        return False
        
    async def _restart_services(self):
        """Restart token discovery services"""
        # In a production environment, this would send signals to restart services
        # For this demo, we'll just log the restart
        logger.info("Token discovery services would be restarted here")
        
async def main():
    """Main entry point"""
    daemon = ApiHealthMonitorDaemon()
    
    try:
        await daemon.start()
    except Exception as e:
        logger.error(f"Error starting API health monitor daemon: {e}")
    finally:
        await daemon.stop()

def run_daemon():
    """Run the daemon"""
    if os.path.exists(PID_FILE):
        with open(PID_FILE, "r") as f:
            try:
                pid = int(f.read().strip())
                try:
                    # Check if process is still running
                    os.kill(pid, 0)
                    print(f"Daemon already running with PID {pid}")
                    sys.exit(1)
                except OSError:
                    # Process not running, remove stale PID file
                    os.remove(PID_FILE)
            except ValueError:
                # Invalid PID, remove file
                os.remove(PID_FILE)
                
    asyncio.run(main())

if __name__ == "__main__":
    run_daemon()