#!/usr/bin/env python3
"""
Start Telegram Signals

This script integrates the optimized memecoin discovery pipeline with Telegram signal notifications.
It runs both the discovery pipeline and Telegram sender in a coordinated way.
"""

import os
import sys
import json
import time
import logging
import asyncio
import subprocess
from typing import Dict, Any, List, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/integrated_pipeline.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

class IntegratedPipeline:
    """
    Integrated Pipeline

    Coordinates the memecoin discovery pipeline with Telegram signals
    """
    
    def __init__(self):
        """Initialize the integrated pipeline"""
        self.telegram_process = None
        self.discovery_process = None
        self.running = False
    
    async def start_telegram_sender(self, target_chat: Optional[str] = None):
        """
        Start the Telegram signal sender process
        
        Args:
            target_chat: Optional target chat ID or username
        """
        cmd = ["python", "telegram_signal_sender.py"]
        if target_chat:
            cmd.append(target_chat)
        
        try:
            # Start process
            self.telegram_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            
            logger.info(f"Started Telegram signal sender process with PID {self.telegram_process.pid}")
            
            # Monitor process for a bit to ensure it starts correctly
            for _ in range(5):
                if self.telegram_process.poll() is not None:
                    logger.error(f"Telegram signal sender process exited with code {self.telegram_process.returncode}")
                    stderr = self.telegram_process.stderr.read().decode("utf-8")
                    logger.error(f"Error: {stderr}")
                    self.telegram_process = None
                    return False
                
                await asyncio.sleep(1)
            
            return True
        except Exception as e:
            logger.error(f"Error starting Telegram signal sender: {str(e)}")
            return False
    
    async def start_discovery_pipeline(self, interval_seconds: int = 3600):
        """
        Start the discovery pipeline process
        
        Args:
            interval_seconds: Interval between pipeline runs in seconds
        """
        cmd = ["python", "run_optimized_pipeline.py", "--continuous", "--interval", str(interval_seconds)]
        
        try:
            # Start process
            self.discovery_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            
            logger.info(f"Started discovery pipeline process with PID {self.discovery_process.pid}")
            
            # Monitor process for a bit to ensure it starts correctly
            for _ in range(5):
                if self.discovery_process.poll() is not None:
                    logger.error(f"Discovery pipeline process exited with code {self.discovery_process.returncode}")
                    stderr = self.discovery_process.stderr.read().decode("utf-8")
                    logger.error(f"Error: {stderr}")
                    self.discovery_process = None
                    return False
                
                await asyncio.sleep(1)
            
            return True
        except Exception as e:
            logger.error(f"Error starting discovery pipeline: {str(e)}")
            return False
    
    async def monitor_processes(self):
        """Monitor and restart processes if they fail"""
        while self.running:
            # Check telegram process
            if self.telegram_process and self.telegram_process.poll() is not None:
                logger.warning(f"Telegram signal sender process exited with code {self.telegram_process.returncode}")
                
                # Restart
                logger.info("Restarting Telegram signal sender")
                await self.start_telegram_sender()
            
            # Check discovery process
            if self.discovery_process and self.discovery_process.poll() is not None:
                logger.warning(f"Discovery pipeline process exited with code {self.discovery_process.returncode}")
                
                # Restart
                logger.info("Restarting discovery pipeline")
                await self.start_discovery_pipeline()
            
            # Wait before next check
            await asyncio.sleep(30)
    
    def create_test_signal(self):
        """Create a test signal to verify Telegram integration"""
        # Check if we have an existing MEME token signal
        if os.path.exists("signals/memecoin_signals.json"):
            try:
                with open("signals/memecoin_signals.json", "r") as f:
                    data = json.load(f)
                
                if "signals" in data and data["signals"]:
                    # Modify timestamp to make it appear new
                    for signal in data["signals"]:
                        signal["timestamp"] = time.time()
                    
                    # Save modified file
                    with open("signals/test_signal.json", "w") as f:
                        json.dump(data, f, indent=2)
                    
                    # Update signal sender to use test file
                    logger.info("Created test signal for Telegram verification")
                    return True
            except Exception as e:
                logger.error(f"Error creating test signal: {str(e)}")
        
        return False
    
    async def run(self, target_chat: Optional[str] = None, discovery_interval: int = 3600, create_test: bool = False):
        """
        Run the integrated pipeline
        
        Args:
            target_chat: Optional target chat ID or username for Telegram
            discovery_interval: Interval between discovery runs in seconds
            create_test: Whether to create a test signal
        """
        logger.info("Starting integrated pipeline")
        
        self.running = True
        
        # Create test signal if requested
        if create_test:
            self.create_test_signal()
        
        # Start Telegram signal sender
        telegram_started = await self.start_telegram_sender(target_chat)
        if not telegram_started:
            logger.warning("Failed to start Telegram signal sender, continuing without it")
        
        # Start discovery pipeline
        discovery_started = await self.start_discovery_pipeline(discovery_interval)
        if not discovery_started:
            logger.warning("Failed to start discovery pipeline")
        
        if not telegram_started and not discovery_started:
            logger.error("Both components failed to start, exiting")
            return
        
        # Monitor processes
        try:
            await self.monitor_processes()
        except KeyboardInterrupt:
            logger.info("Received interrupt, shutting down")
            self.running = False
        finally:
            # Clean up
            if self.telegram_process:
                logger.info("Terminating Telegram signal sender")
                self.telegram_process.terminate()
            
            if self.discovery_process:
                logger.info("Terminating discovery pipeline")
                self.discovery_process.terminate()

async def main():
    """Main function"""
    import argparse
    
    # Parse arguments
    parser = argparse.ArgumentParser(description="Run integrated pipeline with Telegram signals")
    parser.add_argument("--target", type=str, help="Target chat ID or username for Telegram")
    parser.add_argument("--interval", type=int, default=3600, help="Interval between discovery runs in seconds")
    parser.add_argument("--test", action="store_true", help="Create a test signal")
    args = parser.parse_args()
    
    # Create pipeline
    pipeline = IntegratedPipeline()
    
    # Run pipeline
    await pipeline.run(args.target, args.interval, args.test)

if __name__ == "__main__":
    asyncio.run(main())