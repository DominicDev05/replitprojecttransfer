#!/usr/bin/env python3
"""
Integrated Token Discovery Pipeline

This module integrates the improved token discovery system with the monitored pipeline
to ensure continuous discovery of new, unique tokens for analysis.
"""

import os
import sys
import time
import json
import signal
import asyncio
import logging
import argparse
from datetime import datetime
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("integrated_pipeline.log")
    ]
)
logger = logging.getLogger("integrated_pipeline")

# Import our improved token discovery
try:
    from improved_token_discovery import ImprovedTokenDiscovery
    HAVE_IMPROVED_DISCOVERY = True
except ImportError:
    HAVE_IMPROVED_DISCOVERY = False
    logger.error("Improved token discovery system not available")
    logger.error("Please implement improved_token_discovery.py first")
    sys.exit(1)

# Constants
DEFAULT_DISCOVERY_INTERVAL = 900  # 15 minutes between discovery runs
MAX_TOKENS = 20
PIPELINE_STATUS_FILE = "pipeline_status.json"

class IntegratedPipelineRunner:
    """
    Pipeline runner with improved token discovery
    
    This class runs the token discovery pipeline using our improved token discovery system
    that properly tracks previously discovered tokens to avoid rediscovery.
    """
    
    def __init__(self):
        """Initialize the integrated pipeline runner"""
        # Initialize improved token discovery
        if not HAVE_IMPROVED_DISCOVERY:
            logger.error("Improved token discovery system not available, cannot initialize")
            return
            
        self.discovery = ImprovedTokenDiscovery()
        
        # Pipeline state
        self.running = False
        self.last_discovery_time = 0
        self.discovery_count = 0
        self.successful_discoveries = 0
        self.total_tokens_discovered = 0
        
        # Load previous state if available
        self._load_state()
    
    def _load_state(self):
        """Load pipeline state from file if available"""
        try:
            if os.path.exists(PIPELINE_STATUS_FILE):
                with open(PIPELINE_STATUS_FILE, "r") as f:
                    state_data = json.load(f)
                    
                    # Check for valid data
                    if isinstance(state_data, dict):
                        self.last_discovery_time = state_data.get("last_discovery_time", 0)
                        self.discovery_count = state_data.get("discovery_count", 0)
                        self.successful_discoveries = state_data.get("successful_discoveries", 0)
                        self.total_tokens_discovered = state_data.get("total_tokens_discovered", 0)
                        
                        logger.info("Loaded pipeline state from file")
                        logger.info(f"Last discovery: {datetime.fromtimestamp(self.last_discovery_time).strftime('%Y-%m-%d %H:%M:%S')}")
                        logger.info(f"Discovery count: {self.discovery_count} (successful: {self.successful_discoveries})")
                        logger.info(f"Total tokens discovered: {self.total_tokens_discovered}")
        except Exception as e:
            logger.error(f"Error loading pipeline state: {e}")
    
    def _save_state(self):
        """Save current pipeline state to file"""
        try:
            state_data = {
                "last_discovery_time": self.last_discovery_time,
                "discovery_count": self.discovery_count,
                "successful_discoveries": self.successful_discoveries,
                "total_tokens_discovered": self.total_tokens_discovered,
                "last_updated": int(time.time())
            }
            
            with open(PIPELINE_STATUS_FILE, "w") as f:
                json.dump(state_data, f, indent=2)
                
            logger.debug("Saved pipeline state to file")
        except Exception as e:
            logger.error(f"Error saving pipeline state: {e}")
    
    async def discover_tokens(self):
        """
        Discover new tokens using improved discovery system
        
        Returns:
        - List of discovered tokens
        """
        # Increment discovery count
        self.discovery_count += 1
        
        logger.info(f"Starting discovery run #{self.discovery_count}")
        
        try:
            # Discover new tokens
            tokens = await self.discovery.discover_tokens(max_tokens=MAX_TOKENS)
            
            # Update state
            self.last_discovery_time = int(time.time())
            if tokens and len(tokens) > 0:
                self.successful_discoveries += 1
                self.total_tokens_discovered += len(tokens)
                
                logger.info(f"Successfully discovered {len(tokens)} new tokens")
                
                # Print a few examples
                if tokens:
                    logger.info(f"Example tokens from this run:")
                    for i, token in enumerate(tokens[:3]):
                        logger.info(f"[{i+1}] {token.get('name')} ({token.get('symbol')})")
                        logger.info(f"    Price: ${float(token.get('price', 0)):.8f}")
                        logger.info(f"    Market Cap: ${int(token.get('fdv', 0)):,}")
                        logger.info(f"    Liquidity: ${int(token.get('liquidity', 0)):,}")
                        
                        # Calculate age in hours
                        created_at = token.get('created_at', 0)
                        if created_at:
                            created_time = datetime.fromtimestamp(created_at / 1000)
                            age_hours = (datetime.now() - created_time).total_seconds() / 3600
                            logger.info(f"    Created: {created_time.strftime('%Y-%m-%d %H:%M:%S')} ({age_hours:.1f} hours ago)")
                        
                        logger.info(f"    Memecoin Score: {token.get('memecoin_score', 0)}/10")
            else:
                logger.warning("No tokens discovered in this run")
            
            self._save_state()
            
            return tokens
        except Exception as e:
            logger.error(f"Error in token discovery: {e}")
            logger.exception("Discovery exception details:")
            return []
    
    async def run_pipeline(self, interval=DEFAULT_DISCOVERY_INTERVAL):
        """
        Run the discovery pipeline continuously
        
        Parameters:
        - interval: Time between discovery runs in seconds
        """
        logger.info(f"Starting integrated pipeline (interval: {interval}s)")
        self.running = True
        
        # Set up signal handlers
        def handle_stop_signal(sig, frame):
            """Handle signals to gracefully stop the pipeline"""
            logger.info(f"Received signal {sig}, stopping pipeline...")
            self.running = False
            self._save_state()
        
        # Register signal handlers
        signal.signal(signal.SIGINT, handle_stop_signal)
        signal.signal(signal.SIGTERM, handle_stop_signal)
        
        # Run the pipeline
        while self.running:
            try:
                # Check if it's time for a discovery run
                current_time = time.time()
                time_since_last_discovery = current_time - self.last_discovery_time
                
                if time_since_last_discovery >= interval:
                    logger.info(f"Starting discovery run #{self.discovery_count + 1}")
                    tokens = await self.discover_tokens()
                    
                    logger.info(f"Discovery run completed, found {len(tokens) if tokens else 0} tokens")
                    logger.info(f"Total tokens discovered to date: {self.total_tokens_discovered}")
                    logger.info(f"Next discovery run in {interval} seconds")
                else:
                    remaining_time = interval - time_since_last_discovery
                    logger.info(f"Waiting for next discovery run (in {int(remaining_time)} seconds)")
                
                # Wait a bit to avoid tight loop
                await asyncio.sleep(min(60, interval / 6))
            except Exception as e:
                logger.error(f"Error in pipeline run: {e}")
                await asyncio.sleep(60)  # Wait before retrying


async def run_pipeline(interval=DEFAULT_DISCOVERY_INTERVAL, one_time=False):
    """
    Run the pipeline
    
    Parameters:
    - interval: Time between discovery runs in seconds
    - one_time: Whether to run once or continuously
    """
    runner = IntegratedPipelineRunner()
    
    if one_time:
        logger.info("Running one-time discovery")
        await runner.discover_tokens()
    else:
        logger.info("Starting continuous pipeline")
        await runner.run_pipeline(interval=interval)


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Integrated Pipeline Runner")
    parser.add_argument("--once", action="store_true", help="Run a single discovery and exit")
    parser.add_argument("--interval", type=int, default=DEFAULT_DISCOVERY_INTERVAL, 
                      help=f"Interval between discovery runs in seconds (default: {DEFAULT_DISCOVERY_INTERVAL})")
    args = parser.parse_args()
    
    asyncio.run(run_pipeline(interval=args.interval, one_time=args.once))


if __name__ == "__main__":
    main()