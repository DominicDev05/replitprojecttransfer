#!/usr/bin/env python3
"""
Complete System Launcher

This script launches both the improved discovery bot and the pipeline
connector to create a fully functional end-to-end token discovery and
signal generation system.
"""

import os
import time
import json
import signal
import subprocess
import sys
import logging
from typing import Dict, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("system_launcher")

class SystemLauncher:
    """
    Launches and monitors the complete token discovery and signal generation system.
    """
    
    def __init__(self):
        """Initialize the system launcher"""
        # Create directories
        os.makedirs('logs', exist_ok=True)
        os.makedirs('data', exist_ok=True)
        
        # Process tracking
        self.discovery_process = None
        self.pipeline_process = None
        
        # Status tracking
        self.status = {
            "start_time": time.time(),
            "discovery_restarts": 0,
            "pipeline_restarts": 0,
            "last_status_check": 0
        }
    
    def start_discovery_bot(self) -> Optional[subprocess.Popen]:
        """
        Start the improved discovery bot.
        
        Returns:
            Process object
        """
        logger.info("Starting improved discovery bot")
        
        try:
            process = subprocess.Popen(
                [sys.executable, "improved_discovery_bot.py"],
                stdout=open("logs/discovery_bot.log", "a"),
                stderr=subprocess.STDOUT,
                text=True
            )
            
            logger.info(f"Started discovery bot with PID {process.pid}")
            return process
        except Exception as e:
            logger.error(f"Error starting discovery bot: {e}")
            return None
    
    def start_pipeline_connector(self) -> Optional[subprocess.Popen]:
        """
        Start the pipeline connector.
        
        Returns:
            Process object
        """
        logger.info("Starting pipeline connector")
        
        try:
            # Reset pipeline status to ensure fresh start
            status = {
                "last_run": time.time(),
                "tokens_discovered": 0,
                "tokens_processed": 0,
                "tokens_security_verified": 0,
                "tokens_social_verified": 0,
                "tokens_passed_decision": 0,
                "signals_generated": 0
            }
            
            with open('data/pipeline_connector_status.json', 'w') as f:
                json.dump(status, f, indent=2)
            
            process = subprocess.Popen(
                [sys.executable, "complete_pipeline_connector.py"],
                stdout=open("logs/pipeline_connector.log", "a"),
                stderr=subprocess.STDOUT,
                text=True
            )
            
            logger.info(f"Started pipeline connector with PID {process.pid}")
            return process
        except Exception as e:
            logger.error(f"Error starting pipeline connector: {e}")
            return None
    
    def check_process(self, process: Optional[subprocess.Popen], name: str) -> bool:
        """
        Check if a process is running.
        
        Args:
            process: Process to check
            name: Process name
            
        Returns:
            Whether the process is running
        """
        if process is None:
            logger.warning(f"{name} process is None")
            return False
        
        # Check if process is still running
        if process.poll() is not None:
            logger.warning(f"{name} process exited with code {process.returncode}")
            return False
        
        return True
    
    def monitor_system(self):
        """Monitor the system and restart processes if needed"""
        # Check discovery bot
        if not self.check_process(self.discovery_process, "Discovery bot"):
            self.discovery_process = self.start_discovery_bot()
            self.status["discovery_restarts"] += 1
        
        # Check pipeline connector
        if not self.check_process(self.pipeline_process, "Pipeline connector"):
            self.pipeline_process = self.start_pipeline_connector()
            self.status["pipeline_restarts"] += 1
        
        # Log status periodically
        current_time = time.time()
        if current_time - self.status["last_status_check"] > 300:  # Every 5 minutes
            uptime_minutes = (current_time - self.status["start_time"]) / 60
            logger.info(f"System uptime: {uptime_minutes:.1f} minutes")
            logger.info(f"Discovery bot restarts: {self.status['discovery_restarts']}")
            logger.info(f"Pipeline connector restarts: {self.status['pipeline_restarts']}")
            
            # Check pipeline status
            try:
                with open('data/pipeline_connector_status.json', 'r') as f:
                    pipeline_status = json.load(f)
                    
                logger.info("Pipeline status:")
                logger.info(f"  Tokens discovered: {pipeline_status.get('tokens_discovered', 0)}")
                logger.info(f"  Tokens processed: {pipeline_status.get('tokens_processed', 0)}")
                logger.info(f"  Security verified: {pipeline_status.get('tokens_security_verified', 0)}")
                logger.info(f"  Social verified: {pipeline_status.get('tokens_social_verified', 0)}")
                logger.info(f"  Passed decision: {pipeline_status.get('tokens_passed_decision', 0)}")
                logger.info(f"  Signals generated: {pipeline_status.get('signals_generated', 0)}")
            except (FileNotFoundError, json.JSONDecodeError):
                logger.warning("Could not read pipeline status")
            
            self.status["last_status_check"] = current_time
    
    def run(self):
        """Run the system launcher"""
        logger.info("Starting system launcher")
        
        try:
            # Start processes
            self.discovery_process = self.start_discovery_bot()
            
            # Wait a bit to let discovery initialize
            time.sleep(5)
            
            self.pipeline_process = self.start_pipeline_connector()
            
            # Monitor processes
            while True:
                self.monitor_system()
                time.sleep(10)  # Check every 10 seconds
                
        except KeyboardInterrupt:
            logger.info("System launcher stopped by user")
        finally:
            # Clean up
            for process_name, process in [
                ("Discovery bot", self.discovery_process),
                ("Pipeline connector", self.pipeline_process)
            ]:
                if process is not None:
                    logger.info(f"Terminating {process_name}")
                    try:
                        process.terminate()
                        process.wait(timeout=5)
                    except:
                        logger.warning(f"Could not gracefully terminate {process_name}, killing")
                        try:
                            process.kill()
                        except:
                            pass
            
            logger.info("System launcher shutdown complete")

def main():
    """Main entry point"""
    print("\n===== COMPLETE SYSTEM LAUNCHER =====")
    print("This launcher starts both the discovery bot and pipeline connector")
    print("to create a fully functional end-to-end token discovery and")
    print("signal generation system.")
    print("\nPress Ctrl+C to stop\n")
    
    launcher = SystemLauncher()
    launcher.run()

if __name__ == "__main__":
    main()