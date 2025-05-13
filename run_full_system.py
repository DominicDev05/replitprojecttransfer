#!/usr/bin/env python3
"""
Run Full System

This script runs the complete Solana Memecoin Discovery System, including:
1. Token discovery
2. Token filtering
3. Security verification
4. Signal generation
5. Telegram notifications

Everything runs continuously with proper monitoring and error recovery.
"""

import os
import sys
import json
import time
import signal
import logging
import asyncio
import subprocess
from typing import Dict, Any, List, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/full_system.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# Global flag for graceful shutdown
shutdown_requested = False

def handle_signal(sig, frame):
    """Handle termination signals"""
    global shutdown_requested
    logger.info(f"Received signal {sig}, initiating graceful shutdown")
    shutdown_requested = True

class ProcessRunner:
    """Process runner for system components"""
    
    def __init__(self, name: str, cmd: List[str]):
        """
        Initialize process runner
        
        Args:
            name: Process name
            cmd: Command to run
        """
        self.name = name
        self.cmd = cmd
        self.process = None
        self.running = False
        self.start_time = 0
        self.restart_count = 0
    
    async def start(self) -> bool:
        """
        Start the process
        
        Returns:
            Whether process started successfully
        """
        try:
            # Start process
            self.process = subprocess.Popen(
                self.cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            
            self.start_time = time.time()
            self.running = True
            
            logger.info(f"Started {self.name} process with PID {self.process.pid}")
            
            # Monitor process for a bit to ensure it starts correctly
            for _ in range(5):
                if self.process.poll() is not None:
                    logger.error(f"{self.name} process exited with code {self.process.returncode}")
                    stderr = self.process.stderr.read().decode("utf-8")
                    logger.error(f"Error: {stderr}")
                    self.process = None
                    self.running = False
                    return False
                
                await asyncio.sleep(1)
            
            return True
        except Exception as e:
            logger.error(f"Error starting {self.name}: {str(e)}")
            self.running = False
            return False
    
    def stop(self):
        """Stop the process"""
        if self.process:
            try:
                logger.info(f"Stopping {self.name} process (PID {self.process.pid})")
                self.process.terminate()
                
                # Give it a chance to terminate gracefully
                for _ in range(5):
                    if self.process.poll() is not None:
                        break
                    time.sleep(1)
                
                # Force kill if still running
                if self.process.poll() is None:
                    logger.warning(f"{self.name} process did not terminate, killing")
                    self.process.kill()
            except Exception as e:
                logger.error(f"Error stopping {self.name}: {str(e)}")
            finally:
                self.process = None
                self.running = False

class FullSystem:
    """
    Full Solana Memecoin Discovery System
    
    Runs all components together with monitoring and coordination
    """
    
    def __init__(self):
        """Initialize the full system"""
        self.processes = {}
        self.running = False
    
    async def create_test_signal(self) -> bool:
        """
        Create a test signal file to verify Telegram integration
        
        Returns:
            Whether test signal was created
        """
        # Check if we have an existing signal
        signal_file = "signals/memecoin_signals.json"
        
        if os.path.exists(signal_file):
            try:
                # Load existing signal
                with open(signal_file, "r") as f:
                    data = json.load(f)
                
                if "signals" in data and data["signals"]:
                    # Modify timestamp to make it appear new
                    for signal in data["signals"]:
                        signal["timestamp"] = time.time()
                        signal["token_data"]["timestamp"] = time.time()
                    
                    # Update signal count and time
                    data["timestamp"] = time.time()
                    data["discovery_date"] = time.strftime("%Y-%m-%d %H:%M:%S")
                    
                    # Save modified file
                    with open("signals/test_signals.json", "w") as f:
                        json.dump(data, f, indent=2)
                    
                    logger.info("Created test signal for Telegram verification")
                    return True
            except Exception as e:
                logger.error(f"Error creating test signal: {str(e)}")
        
        logger.warning("No existing signal found to create test signal")
        return False
    
    async def setup_processes(self, discovery_interval: int = 3600, run_test: bool = False) -> bool:
        """
        Set up system processes
        
        Args:
            discovery_interval: Interval between discovery runs in seconds
            run_test: Whether to run a test signal
            
        Returns:
            Whether setup was successful
        """
        # Create test signal if requested
        if run_test:
            await self.create_test_signal()
        
        # Create discovery pipeline process
        self.processes["discovery"] = ProcessRunner(
            "Discovery Pipeline",
            ["python", "run_optimized_pipeline.py", "--continuous", "--interval", str(discovery_interval)]
        )
        
        # Create telegram sender process
        self.processes["telegram"] = ProcessRunner(
            "Telegram Signal Sender",
            ["python", "telegram_signal_sender.py"]
        )
        
        # Create channel signal sender process
        self.processes["channel_sender"] = ProcessRunner(
            "Channel Signal Sender",
            ["python", "channel_signal_sender.py", "--channel", "@coincatcheraibot"]
        )
        
        return True
    
    async def start_processes(self) -> Tuple[bool, List[str]]:
        """
        Start all processes
        
        Returns:
            Tuple of (success flag, list of failed processes)
        """
        failed = []
        success = False
        
        for name, runner in self.processes.items():
            logger.info(f"Starting {name} process")
            
            if await runner.start():
                logger.info(f"{name} process started successfully")
                success = True
            else:
                logger.error(f"Failed to start {name} process")
                failed.append(name)
        
        return success, failed
    
    async def monitor_processes(self):
        """Monitor processes and restart if needed"""
        while self.running and not shutdown_requested:
            for name, runner in self.processes.items():
                if runner.process and runner.process.poll() is not None:
                    logger.warning(f"{name} process exited with code {runner.process.returncode}")
                    
                    # Check if it's been running for a reasonable time
                    run_time = time.time() - runner.start_time
                    
                    if run_time < 30:  # Less than 30 seconds
                        runner.restart_count += 1
                        
                        # If it fails quickly multiple times, wait longer before restarting
                        if runner.restart_count > 3:
                            wait_time = min(60 * runner.restart_count, 3600)  # Max 1 hour
                            logger.warning(f"{name} is failing repeatedly, waiting {wait_time} seconds before restart")
                            await asyncio.sleep(wait_time)
                    else:
                        # Reset counter if it ran for a decent amount of time
                        runner.restart_count = 0
                    
                    # Restart the process
                    logger.info(f"Restarting {name} process")
                    await runner.start()
            
            # Wait before next check
            await asyncio.sleep(30)
    
    def stop_all(self):
        """Stop all processes"""
        for name, runner in self.processes.items():
            logger.info(f"Stopping {name} process")
            runner.stop()
    
    async def run(self, discovery_interval: int = 3600, run_test: bool = False):
        """
        Run the full system
        
        Args:
            discovery_interval: Interval between discovery runs in seconds
            run_test: Whether to run a test signal
        """
        # Register signal handlers
        signal.signal(signal.SIGINT, handle_signal)
        signal.signal(signal.SIGTERM, handle_signal)
        
        logger.info("Starting full Solana Memecoin Discovery System")
        
        self.running = True
        
        try:
            # Setup processes
            setup_ok = await self.setup_processes(discovery_interval, run_test)
            if not setup_ok:
                logger.error("Failed to set up processes")
                return
            
            # Start processes
            success, failed = await self.start_processes()
            
            if not success:
                logger.error("All processes failed to start")
                return
            
            if failed:
                logger.warning(f"Some processes failed to start: {', '.join(failed)}")
            
            # Monitor processes until shutdown requested
            await self.monitor_processes()
        finally:
            # Clean up on exit
            self.running = False
            self.stop_all()

async def main():
    """Main function"""
    import argparse
    
    # Parse arguments
    parser = argparse.ArgumentParser(description="Run the full Solana Memecoin Discovery System")
    parser.add_argument("--interval", type=int, default=3600, help="Interval between discovery runs in seconds")
    parser.add_argument("--test", action="store_true", help="Create a test signal")
    args = parser.parse_args()
    
    # Create and run system
    system = FullSystem()
    await system.run(args.interval, args.test)

if __name__ == "__main__":
    asyncio.run(main())