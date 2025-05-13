#!/usr/bin/env python3
"""
Pipeline Supervisor

This script monitors and supervises the token discovery pipeline,
restarting it if it crashes or stops responding.
"""

import os
import sys
import time
import signal
import logging
import subprocess
import json
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("supervisor.log")
    ]
)
logger = logging.getLogger(__name__)

# Constants
PIPELINE_SCRIPT = "run_optimized_pipeline.py"
PID_FILE = "pipeline.pid"
STATS_FILE = os.path.join("data", "pipeline_stats.json")
MAX_RESTART_COUNT = 5
RESTART_COOLDOWN = 60  # seconds
HEALTH_CHECK_INTERVAL = 30  # seconds
MAX_INACTIVITY = 300  # 5 minutes max inactivity before restart

class PipelineSupervisor:
    """Supervisor for the token discovery pipeline"""
    
    def __init__(self):
        """Initialize the supervisor"""
        self.process = None
        self.pid = None
        self.restart_count = 0
        self.last_restart_time = 0
        self.last_activity_time = time.time()
        self.running = False
    
    def start_pipeline(self) -> bool:
        """
        Start the pipeline process
        
        Returns:
            True if started successfully, False otherwise
        """
        if self.process and self.process.poll() is None:
            logger.warning("Pipeline is already running")
            return True
        
        if time.time() - self.last_restart_time < RESTART_COOLDOWN:
            logger.warning(f"Respecting restart cooldown ({RESTART_COOLDOWN}s)")
            return False
        
        if self.restart_count >= MAX_RESTART_COUNT:
            logger.error(f"Reached maximum restart count ({MAX_RESTART_COUNT})")
            return False
        
        try:
            # Clear PID file if it exists
            if os.path.exists(PID_FILE):
                os.remove(PID_FILE)
            
            # Start process
            logger.info(f"Starting pipeline: python {PIPELINE_SCRIPT}")
            self.process = subprocess.Popen([sys.executable, PIPELINE_SCRIPT])
            
            # Update state
            self.restart_count += 1
            self.last_restart_time = time.time()
            self.last_activity_time = time.time()
            
            # Wait for PID file
            pid_wait_start = time.time()
            while not os.path.exists(PID_FILE) and time.time() - pid_wait_start < 10:
                time.sleep(0.5)
            
            # Read PID
            if os.path.exists(PID_FILE):
                with open(PID_FILE, "r") as f:
                    self.pid = int(f.read().strip())
                    logger.info(f"Pipeline started with PID {self.pid}")
            else:
                logger.warning("PID file not created, using subprocess PID")
                self.pid = self.process.pid
            
            logger.info(f"Pipeline started (restart count: {self.restart_count})")
            return True
            
        except Exception as e:
            logger.error(f"Error starting pipeline: {e}")
            return False
    
    def check_pipeline_health(self) -> bool:
        """
        Check if pipeline is healthy
        
        Returns:
            True if healthy, False otherwise
        """
        # Check if process is running
        if self.process and self.process.poll() is not None:
            logger.warning(f"Pipeline process exited with code {self.process.returncode}")
            return False
        
        # Check if PID file exists
        if not os.path.exists(PID_FILE) and self.pid:
            logger.warning("PID file missing")
            
            # Try to check if process is still running
            try:
                os.kill(self.pid, 0)  # Signal 0 is a no-op, just checks if process exists
                logger.info(f"Process {self.pid} is still running despite missing PID file")
                return True
            except OSError:
                logger.warning(f"Process {self.pid} is not running")
                return False
        
        # Check stats file timestamp
        stats = self._get_stats()
        if stats:
            # Update last activity time
            self.last_activity_time = time.time()
            return True
        
        # Check for inactivity
        if time.time() - self.last_activity_time > MAX_INACTIVITY:
            logger.warning(f"Pipeline inactive for {MAX_INACTIVITY}s")
            return False
        
        return True
    
    def _get_stats(self) -> Optional[Dict[str, Any]]:
        """
        Get pipeline stats
        
        Returns:
            Stats dictionary or None if not available
        """
        if not os.path.exists(STATS_FILE):
            return None
        
        try:
            # Check if stats file was updated recently
            stats_mtime = os.path.getmtime(STATS_FILE)
            if time.time() - stats_mtime > MAX_INACTIVITY:
                logger.warning(f"Stats file not updated for {MAX_INACTIVITY}s")
                return None
            
            # Load stats
            with open(STATS_FILE, "r") as f:
                stats = json.load(f)
                return stats
                
        except Exception as e:
            logger.warning(f"Error loading stats: {e}")
            return None
    
    def stop_pipeline(self):
        """Stop the pipeline process"""
        if self.process and self.process.poll() is None:
            logger.info(f"Stopping pipeline process {self.pid}")
            
            # Try sending SIGTERM first
            try:
                if self.pid:
                    os.kill(self.pid, signal.SIGTERM)
                else:
                    self.process.terminate()
                
                # Wait for process to exit
                wait_start = time.time()
                while self.process.poll() is None and time.time() - wait_start < 10:
                    time.sleep(0.5)
                
                # Force kill if still running
                if self.process.poll() is None:
                    logger.warning(f"Process {self.pid} did not exit gracefully, forcing kill")
                    if self.pid:
                        os.kill(self.pid, signal.SIGKILL)
                    else:
                        self.process.kill()
                
                logger.info(f"Pipeline process stopped")
                
            except Exception as e:
                logger.error(f"Error stopping pipeline: {e}")
        else:
            logger.warning("No running pipeline process to stop")
    
    def run(self):
        """Run the supervisor loop"""
        logger.info("Starting pipeline supervisor")
        self.running = True
        
        try:
            # Start pipeline
            if not self.start_pipeline():
                logger.error("Failed to start pipeline")
                return
            
            # Supervision loop
            while self.running:
                # Check health
                if not self.check_pipeline_health():
                    logger.warning("Pipeline unhealthy, restarting")
                    self.stop_pipeline()
                    time.sleep(1)  # Short delay before restart
                    if not self.start_pipeline():
                        logger.error("Failed to restart pipeline")
                        time.sleep(RESTART_COOLDOWN)  # Wait before retry
                
                # Wait before next check
                time.sleep(HEALTH_CHECK_INTERVAL)
                
        except KeyboardInterrupt:
            logger.info("Supervisor interrupted by user")
        finally:
            # Clean up
            self.running = False
            self.stop_pipeline()
            logger.info("Supervisor shutting down")
    
    def stop(self):
        """Stop the supervisor"""
        logger.info("Stopping supervisor")
        self.running = False
        self.stop_pipeline()

def main():
    """Main function"""
    supervisor = PipelineSupervisor()
    
    # Register signal handlers
    def signal_handler(sig, frame):
        logger.info(f"Received signal {sig}")
        supervisor.stop()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Run supervisor
    supervisor.run()

if __name__ == "__main__":
    main()