#!/usr/bin/env python3
"""
Ultimate Pipeline Starter

This script starts the Ultimate Pipeline for Solana token discovery,
verification, and signal generation with proper error handling and logging.

Key features:
1. Graceful shutdown on signals (SIGINT, SIGTERM)
2. Pipeline status reporting
3. Automatic restart on errors
4. Comprehensive logging
"""

import os
import sys
import time
import signal
import asyncio
import logging
import traceback
import subprocess
import random
from datetime import datetime
from typing import Optional

from ultimate_pipeline import UltimatePipeline
from dynamic_keyword_generator import DynamicKeywordGenerator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("pipeline_starter.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("pipeline_starter")

# Constants
MAX_TOKEN_AGE_HOURS = 48  # Maximum age of tokens to discover (in hours)
MAX_RESTART_ATTEMPTS = 3  # Maximum number of restart attempts
RESTART_COOLDOWN = 60  # Cooldown period between restarts (in seconds)

class PipelineStarter:
    """
    Starts and manages the Ultimate Pipeline with proper error handling and logging.
    
    Features:
    - Graceful shutdown on signals
    - Pipeline status reporting
    - Automatic restart on errors
    """
    
    def __init__(self, max_token_age_hours: int = MAX_TOKEN_AGE_HOURS):
        """
        Initialize the pipeline starter.
        
        Args:
            max_token_age_hours: Maximum age of tokens to discover (in hours)
        """
        self.max_token_age_hours = max_token_age_hours
        self.pipeline = None
        self.keyword_generator = None
        self.restart_count = 0
        self.running = False
        self.shutting_down = False
        
        logger.info(f"Pipeline starter initialized with max token age: {max_token_age_hours} hours")
    
    def register_signal_handlers(self):
        """Register signal handlers for graceful shutdown"""
        # Register SIGINT (Ctrl+C) and SIGTERM handlers
        signal.signal(signal.SIGINT, self.handle_signal)
        signal.signal(signal.SIGTERM, self.handle_signal)
        
        logger.info("Registered signal handlers")
    
    def handle_signal(self, sig, frame):
        """
        Handle signals for graceful shutdown.
        
        Args:
            sig: Signal number
            frame: Current stack frame
        """
        if self.shutting_down:
            # Already shutting down, exit immediately
            logger.warning(f"Received signal {sig} while shutting down, exiting immediately")
            sys.exit(1)
        
        logger.info(f"Received signal {sig}, initiating graceful shutdown")
        self.shutting_down = True
        
        if self.pipeline:
            # Stop pipeline
            self.pipeline.stop()
        
        # Set running flag
        self.running = False
    
    async def start_pipeline(self):
        """Start the Ultimate Pipeline with error handling and automatic restart"""
        self.running = True
        self.shutting_down = False
        
        # Register signal handlers
        self.register_signal_handlers()
        
        # Start the keyword generator - initialize immediately so it can generate keywords
        # even if the pipeline needs to restart
        logger.info("Starting Dynamic Keyword Generator")
        self.keyword_generator = DynamicKeywordGenerator()
        
        # Create a task for the keyword generator
        keyword_task = asyncio.create_task(self.run_keyword_generator())
        
        while self.running and self.restart_count < MAX_RESTART_ATTEMPTS:
            try:
                # Record start time
                start_time = time.time()
                
                # Create pipeline
                self.pipeline = UltimatePipeline(max_token_age_hours=self.max_token_age_hours)
                
                logger.info("Starting Ultimate Pipeline")
                
                # Run pipeline
                await self.pipeline.run()
                
                # If we get here, pipeline has stopped
                if self.shutting_down:
                    logger.info("Pipeline stopped due to shutdown request")
                    # Cancel keyword generator task
                    keyword_task.cancel()
                    break
                else:
                    logger.warning("Pipeline stopped unexpectedly")
                    
                    # Increment restart count
                    self.restart_count += 1
                    
                    # Calculate runtime
                    runtime = time.time() - start_time
                    
                    if runtime < 60:  # If it ran for less than a minute
                        # Wait before restart to avoid rapid restarts
                        logger.info(f"Pipeline ran for only {runtime:.1f} seconds, waiting {RESTART_COOLDOWN}s before restart")
                        await asyncio.sleep(RESTART_COOLDOWN)
                    
                    if self.restart_count < MAX_RESTART_ATTEMPTS:
                        logger.info(f"Restarting pipeline (attempt {self.restart_count+1}/{MAX_RESTART_ATTEMPTS})")
                    else:
                        logger.error(f"Maximum restart attempts ({MAX_RESTART_ATTEMPTS}) reached, exiting")
                        break
            
            except asyncio.CancelledError:
                # Handle cancellation
                logger.info("Pipeline starter task cancelled")
                break
            
            except Exception as e:
                # Handle unexpected exceptions
                logger.error(f"Error in pipeline starter: {e}")
                logger.error(traceback.format_exc())
                
                # Increment restart count
                self.restart_count += 1
                
                if self.restart_count < MAX_RESTART_ATTEMPTS:
                    # Wait before restart
                    logger.info(f"Waiting {RESTART_COOLDOWN}s before restart")
                    await asyncio.sleep(RESTART_COOLDOWN)
                    logger.info(f"Restarting pipeline (attempt {self.restart_count+1}/{MAX_RESTART_ATTEMPTS})")
                else:
                    logger.error(f"Maximum restart attempts ({MAX_RESTART_ATTEMPTS}) reached, exiting")
                    # Cancel keyword generator task
                    keyword_task.cancel()
                    break
        
        try:
            # Clean up the keyword generator task
            if not keyword_task.done():
                keyword_task.cancel()
                await asyncio.wait_for(keyword_task, timeout=5.0)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            pass
        except Exception as e:
            logger.error(f"Error cleaning up keyword generator task: {e}")
            logger.error(traceback.format_exc())
        
        logger.info("Pipeline starter exiting")
    
    async def run_keyword_generator(self):
        """Run the keyword generator continuously"""
        logger.info("Running keyword generator task")
        
        # Generate 10 initial keywords
        for i in range(10):
            keyword = self.keyword_generator.generate_new_keyword()
            if keyword:
                logger.info(f"Generated initial keyword {i+1}/10: {keyword}")
        
        # Run the generator continuously
        try:
            while self.running and not self.shutting_down:
                # Generate a new keyword every minute
                keyword = self.keyword_generator.generate_new_keyword()
                if keyword:
                    logger.info(f"Generated new keyword: {keyword}")
                
                # Clean up used keywords periodically
                if random.random() < 0.1:  # 10% chance each cycle
                    self.keyword_generator.clean_used_keywords()
                
                # Update trending topics occasionally
                if random.random() < 0.05:  # 5% chance each cycle
                    self.keyword_generator.update_trending_topics()
                
                # Wait before generating next keyword
                await asyncio.sleep(60)  # Generate a new keyword every 60 seconds
                
        except asyncio.CancelledError:
            logger.info("Keyword generator task cancelled")
        except Exception as e:
            logger.error(f"Error in keyword generator task: {e}")
            logger.error(traceback.format_exc())
    
    def report_status(self):
        """Report current pipeline status"""
        if not self.pipeline:
            logger.info("Pipeline not started")
            return
        
        # Get pipeline statistics
        stats = self.pipeline.stats
        
        # Report status
        logger.info("Pipeline Status Report:")
        logger.info(f"- Tokens discovered: {stats.get('tokens_discovered', 0)}")
        logger.info(f"- Keywords generated: {stats.get('keywords_generated', 0)}")
        logger.info(f"- Security checks: {stats.get('security_checks_passed', 0)} passed, {stats.get('security_checks_failed', 0)} failed")
        logger.info(f"- Social checks: {stats.get('social_checks_passed', 0)} passed, {stats.get('social_checks_failed', 0)} failed")
        logger.info(f"- Signals generated: {stats.get('buy_signals_generated', 0)} buy, {stats.get('sell_signals_generated', 0)} sell, {stats.get('take_profit_signals_generated', 0)} take profit")
        logger.info(f"- Signals dispatched: {stats.get('signals_dispatched', 0)}")
        logger.info(f"- Errors: {stats.get('errors', 0)}")

def main():
    """Main function"""
    # Parse command line arguments
    max_token_age_hours = MAX_TOKEN_AGE_HOURS
    if len(sys.argv) > 1:
        try:
            max_token_age_hours = int(sys.argv[1])
        except ValueError:
            logger.error(f"Invalid max token age: {sys.argv[1]}")
            sys.exit(1)
    
    # Create starter
    starter = PipelineStarter(max_token_age_hours=max_token_age_hours)
    
    # Create event loop
    loop = asyncio.get_event_loop()
    
    try:
        # Start pipeline
        loop.run_until_complete(starter.start_pipeline())
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received, exiting")
    finally:
        # Close event loop
        loop.close()

if __name__ == "__main__":
    # Record start time in a file (for monitoring)
    with open("app_start_time.txt", "w") as f:
        f.write(datetime.now().isoformat())
    
    # Start the pipeline
    main()