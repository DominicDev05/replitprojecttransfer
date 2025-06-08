#!/usr/bin/env python3
"""
Scheduled Token Discovery

This script runs the improved token discovery system on a schedule
and saves the results for use by the main pipeline.
"""

import os
import time
import logging
import asyncio
import argparse
import json
import signal
import sys
from datetime import datetime

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("scheduled_discovery.log")
    ]
)
logger = logging.getLogger("scheduled_discovery")

# Try to import our improved token discovery
try:
    from improved_token_discovery import ImprovedTokenDiscovery
    HAVE_IMPROVED_DISCOVERY = True
except ImportError:
    HAVE_IMPROVED_DISCOVERY = False
    logger.error("Improved token discovery system not available")

# Constants
DEFAULT_INTERVAL = 900  # 15 minutes
DEFAULT_MAX_TOKENS = 20
PID_FILE = "discovery_process.pid"
STATUS_FILE = "discovery_status.json"
OUTPUT_FILE = "data/latest_discoveries.json"


class ScheduledDiscovery:
    """Run token discovery on a schedule"""
    
    def __init__(self, interval=DEFAULT_INTERVAL, max_tokens=DEFAULT_MAX_TOKENS):
        """Initialize the scheduled discovery"""
        self.interval = interval
        self.max_tokens = max_tokens
        self.running = False
        self.last_run_time = 0
        self.run_count = 0
        self.successful_runs = 0
        self.total_tokens = 0
        
        # Create discovery instance
        if HAVE_IMPROVED_DISCOVERY:
            self.discovery = ImprovedTokenDiscovery()
        else:
            self.discovery = None
            logger.error("Improved discovery not available, cannot run")
            sys.exit(1)
            
        # Load previous state
        self._load_state()
        
        # Write PID file
        with open(PID_FILE, 'w') as f:
            f.write(str(os.getpid()))
        logger.info(f"PID {os.getpid()} written to {PID_FILE}")
    
    def _load_state(self):
        """Load previous state if available"""
        if os.path.exists(STATUS_FILE):
            try:
                with open(STATUS_FILE, 'r') as f:
                    state = json.load(f)
                    self.last_run_time = state.get('last_run_time', 0)
                    self.run_count = state.get('run_count', 0)
                    self.successful_runs = state.get('successful_runs', 0)
                    self.total_tokens = state.get('total_tokens', 0)
                    
                    logger.info(f"Loaded state: last run at {datetime.fromtimestamp(self.last_run_time).strftime('%Y-%m-%d %H:%M:%S')}")
                    logger.info(f"Run count: {self.run_count} (successful: {self.successful_runs})")
                    logger.info(f"Total tokens discovered: {self.total_tokens}")
            except Exception as e:
                logger.error(f"Error loading state: {e}")
    
    def _save_state(self):
        """Save current state"""
        try:
            state = {
                'last_run_time': self.last_run_time,
                'run_count': self.run_count,
                'successful_runs': self.successful_runs,
                'total_tokens': self.total_tokens,
                'last_updated': time.time()
            }
            
            with open(STATUS_FILE, 'w') as f:
                json.dump(state, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving state: {e}")
    
    def _save_latest_discoveries(self, tokens):
        """Save latest discoveries to output file"""
        if not tokens:
            return
            
        try:
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
            
            with open(OUTPUT_FILE, 'w') as f:
                json.dump(tokens, f, indent=2)
                
            logger.info(f"Saved {len(tokens)} tokens to {OUTPUT_FILE}")
        except Exception as e:
            logger.error(f"Error saving latest discoveries: {e}")
    
    async def run_discovery(self):
        """Run a single discovery"""
        self.run_count += 1
        logger.info(f"Running discovery #{self.run_count}")
        
        try:
            tokens = await self.discovery.discover_tokens(max_tokens=self.max_tokens)
            
            self.last_run_time = time.time()
            if tokens and len(tokens) > 0:
                self.successful_runs += 1
                self.total_tokens += len(tokens)
                self._save_latest_discoveries(tokens)
                
                logger.info(f"Discovery successful, found {len(tokens)} new tokens")
                
                # Log a few example tokens
                if tokens:
                    for i, token in enumerate(tokens[:3]):
                        logger.info(f"Token {i+1}: {token.get('name')} ({token.get('symbol')})")
                        logger.info(f"  Price: ${float(token.get('price', 0)):.8f}")
                        logger.info(f"  Market Cap: ${int(token.get('fdv', 0)):,}")
                        
                        # Calculate age 
                        created_at = token.get('created_at', 0)
                        if created_at:
                            created_time = datetime.fromtimestamp(created_at / 1000)
                            age_hours = (datetime.now() - created_time).total_seconds() / 3600
                            logger.info(f"  Created: {created_time.strftime('%Y-%m-%d %H:%M:%S')} ({age_hours:.1f} hours ago)")
            else:
                logger.warning("No new tokens found")
                
            self._save_state()
            return len(tokens) if tokens else 0
        except Exception as e:
            logger.error(f"Error running discovery: {e}")
            logger.exception("Discovery exception details:")
            return 0
    
    async def run_scheduled(self):
        """Run discovery on a schedule"""
        logger.info(f"Starting scheduled discovery (interval: {self.interval}s)")
        self.running = True
        
        # Set up signal handlers for graceful shutdown
        def handle_signal(sig, frame):
            logger.info(f"Received signal {sig}, shutting down...")
            self.running = False
        
        signal.signal(signal.SIGINT, handle_signal)
        signal.signal(signal.SIGTERM, handle_signal)
        
        try:
            while self.running:
                # Check if it's time to run
                now = time.time()
                time_since_last_run = now - self.last_run_time
                
                if time_since_last_run >= self.interval:
                    # Time to run
                    logger.info(f"Starting discovery run #{self.run_count + 1}")
                    count = await self.run_discovery()
                    
                    logger.info(f"Discovery completed, found {count} tokens")
                    logger.info(f"Next run in {self.interval} seconds")
                else:
                    # Wait for next run
                    remaining = self.interval - time_since_last_run
                    logger.info(f"Waiting {int(remaining)} seconds for next discovery run")
                    
                    # Sleep in small increments to be responsive to signals
                    for _ in range(min(30, int(remaining / 10))):
                        if not self.running:
                            break
                        await asyncio.sleep(10)
                    
                    if self.running and remaining > 300:
                        await asyncio.sleep(remaining - 300)
                        
        finally:
            # Clean up
            logger.info("Shutting down scheduled discovery")
            self._save_state()
            
            # Remove PID file
            if os.path.exists(PID_FILE):
                os.unlink(PID_FILE)
                logger.info(f"Removed PID file {PID_FILE}")


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Scheduled Token Discovery")
    parser.add_argument("--once", action="store_true", help="Run once and exit")
    parser.add_argument("--interval", type=int, default=DEFAULT_INTERVAL, 
                      help=f"Interval between runs in seconds (default: {DEFAULT_INTERVAL})")
    parser.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS,
                      help=f"Maximum tokens to discover per run (default: {DEFAULT_MAX_TOKENS})")
    
    args = parser.parse_args()
    
    # Print startup info
    logger.info("=== Starting Scheduled Discovery ===")
    logger.info(f"Current time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    if args.once:
        logger.info("Running in one-time mode")
    else:
        logger.info(f"Running in scheduled mode (interval: {args.interval}s)")
    
    # Create and run the scheduled discovery
    discovery = ScheduledDiscovery(interval=args.interval, max_tokens=args.max_tokens)
    
    if args.once:
        # Run once and exit
        await discovery.run_discovery()
    else:
        # Run on a schedule
        await discovery.run_scheduled()


if __name__ == "__main__":
    # Run the async main function
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Scheduled discovery stopped by user")
    except Exception as e:
        logger.error(f"Unhandled exception: {e}")
        logger.exception("Exception details:")
        sys.exit(1)