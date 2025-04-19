#!/usr/bin/env python3
"""
Continuous Token Discovery Pipeline

This script runs the token discovery pipeline continuously 24/7,
storing all discovered tokens and signals for later analysis.
"""

import os
import sys
import asyncio
import logging
import json
import time
import datetime
from typing import Dict, List, Optional, Any
import signal
import traceback
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging to file and console
log_file = "continuous_pipeline.log"
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

try:
    # Import our modules
    from complete_pipeline import DiscoveryPipeline
except ImportError as e:
    logger.error(f"Error importing pipeline: {e}")
    sys.exit(1)

# Path constants
DATA_DIR = "data"
TOKENS_FILE = os.path.join(DATA_DIR, "discovered_tokens.json")
SIGNALS_FILE = os.path.join(DATA_DIR, "generated_signals.json")
REPORTS_DIR = os.path.join(DATA_DIR, "reports")
POSITIONS_FILE = os.path.join(DATA_DIR, "positions.json")
PID_FILE = "continuous_pipeline.pid"

# Create data directories if they don't exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)

# Exit flag for graceful shutdown
exit_flag = False

class ContinuousPipeline:
    """
    Continuous token discovery pipeline that runs 24/7
    """
    
    def __init__(self, config=None):
        """
        Initialize the continuous pipeline
        
        Parameters:
        - config: Optional pipeline configuration
        """
        # Default configuration
        self.default_config = {
            "max_tokens": 20,  # Maximum tokens to discover per run
            "max_age_hours": 48,  # Maximum age of tokens to discover
            "buy_confidence_threshold": 65,  # Minimum confidence for buy signal
            "min_market_cap": 30000,  # Minimum market cap in USD
            "max_market_cap": 1000000,  # Maximum market cap in USD
            "min_liquidity": 15000,  # Minimum liquidity in USD
            "max_liquidity": 500000,  # Maximum liquidity in USD
            "min_social_score": 50,  # Minimum social score
            "max_risk_level": 3,  # Maximum risk level (1-5)
            "min_volume_24h": 3000,  # Minimum 24h volume in USD
            "take_profit_percentage": 100,  # Sell when profit reaches 100%
            "stop_loss_percentage": 20,  # Sell when loss reaches 20%
            "force_sell_time_hours": 24,  # Force sell after 24 hours
            "discovery_interval_minutes": 15,  # Run discovery every X minutes
            "monitoring_interval_minutes": 5,  # Monitor positions every X minutes
            "rate_limit_backoff_seconds": 5,  # Backoff time after rate limit
            "max_pipeline_errors": 10  # Max consecutive errors before restarting
        }
        
        # Override with provided config
        self.config = self.default_config.copy()
        if config:
            self.config.update(config)
        
        # Data storage
        self.all_tokens = self.load_tokens()
        self.all_signals = self.load_signals()
        self.positions = self.load_positions()
        
        # Pipeline state
        self.last_discovery_time = 0
        self.last_monitoring_time = 0
        self.error_count = 0
        self.run_count = 0
    
    def load_tokens(self) -> List[Dict]:
        """Load previously discovered tokens"""
        if os.path.exists(TOKENS_FILE):
            try:
                with open(TOKENS_FILE, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading tokens file: {e}")
        return []
    
    def save_tokens(self):
        """Save all discovered tokens"""
        try:
            with open(TOKENS_FILE, 'w') as f:
                json.dump(self.all_tokens, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving tokens file: {e}")
    
    def load_signals(self) -> List[Dict]:
        """Load previously generated signals"""
        if os.path.exists(SIGNALS_FILE):
            try:
                with open(SIGNALS_FILE, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading signals file: {e}")
        return []
    
    def save_signals(self):
        """Save all generated signals"""
        try:
            with open(SIGNALS_FILE, 'w') as f:
                json.dump(self.all_signals, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving signals file: {e}")
    
    def load_positions(self) -> List[Dict]:
        """Load tracked positions"""
        if os.path.exists(POSITIONS_FILE):
            try:
                with open(POSITIONS_FILE, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading positions file: {e}")
        return []
    
    def save_positions(self):
        """Save tracked positions"""
        try:
            with open(POSITIONS_FILE, 'w') as f:
                json.dump(self.positions, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving positions file: {e}")
    
    def save_report(self, report: Dict):
        """Save pipeline run report"""
        timestamp = int(time.time())
        report_file = os.path.join(REPORTS_DIR, f"report_{timestamp}.json")
        try:
            with open(report_file, 'w') as f:
                json.dump(report, f, indent=2)
            logger.info(f"Report saved to {report_file}")
        except Exception as e:
            logger.error(f"Error saving report: {e}")
    
    def update_tokens(self, new_tokens: List[Dict]):
        """Update the list of all discovered tokens"""
        # Create a set of existing token addresses
        existing_addresses = {token.get("address") for token in self.all_tokens}
        
        # Add only new tokens not already in the list
        for token in new_tokens:
            address = token.get("address")
            if address and address not in existing_addresses:
                token["discovery_time"] = int(time.time())
                self.all_tokens.append(token)
                existing_addresses.add(address)
        
        # Save the updated list
        self.save_tokens()
    
    def update_signals(self, new_signals: List[Dict]):
        """Update the list of all generated signals"""
        # Add new signals to the list
        for signal in new_signals:
            signal["generation_time"] = int(time.time())
            self.all_signals.append(signal)
        
        # Save the updated list
        self.save_signals()
    
    def update_positions(self, positions: List[Dict]):
        """Update tracked positions"""
        self.positions = positions
        self.save_positions()
    
    async def run_discovery_cycle(self):
        """Run a complete discovery cycle"""
        logger.info(f"\n==== Starting Discovery Cycle #{self.run_count} ====")
        
        try:
            # Create a new pipeline instance
            pipeline = DiscoveryPipeline(self.config)
            
            # Run the full pipeline
            report = await pipeline.run_full_pipeline()
            
            # Update our data storage
            self.update_tokens(pipeline.discovered_tokens)
            self.update_signals(pipeline.buy_signals)
            self.update_positions(pipeline.positions)
            
            # Save the report
            self.save_report(report)
            
            # Print statistics
            logger.info(f"Cycle #{self.run_count} Statistics:")
            logger.info(f"  - Tokens Discovered: {len(pipeline.discovered_tokens)}")
            logger.info(f"  - Buy Signals Generated: {len(pipeline.buy_signals)}")
            logger.info(f"  - Total Tokens: {len(self.all_tokens)}")
            logger.info(f"  - Total Signals: {len(self.all_signals)}")
            logger.info(f"  - Open Positions: {len([p for p in self.positions if p.get('status') == 'OPEN'])}")
            
            # Reset error count on success
            self.error_count = 0
            
        except Exception as e:
            self.error_count += 1
            logger.error(f"Error in discovery cycle #{self.run_count}: {e}")
            logger.error(traceback.format_exc())
            
            # If too many consecutive errors, restart
            if self.error_count >= self.config["max_pipeline_errors"]:
                logger.error(f"Too many consecutive errors ({self.error_count}), restarting pipeline")
                self.error_count = 0
        
        self.run_count += 1
        self.last_discovery_time = time.time()
    
    async def monitor_positions(self):
        """Monitor and update positions"""
        logger.info("\n==== Monitoring Positions ====")
        
        try:
            # Only monitor if we have open positions
            open_positions = [p for p in self.positions if p.get("status") == "OPEN"]
            if not open_positions:
                logger.info("No open positions to monitor")
                return
            
            logger.info(f"Monitoring {len(open_positions)} open positions")
            
            # Create a pipeline instance for monitoring
            pipeline = DiscoveryPipeline(self.config)
            pipeline.positions = self.positions
            
            # Run monitoring
            await pipeline.monitor_positions()
            
            # Update our positions
            self.update_positions(pipeline.positions)
            
            # Check for closed positions in this round
            newly_closed = [p for p in pipeline.positions 
                           if p.get("status") == "CLOSED" and 
                           p.get("exit_time", 0) > self.last_monitoring_time]
            
            if newly_closed:
                logger.info(f"Newly closed positions: {len(newly_closed)}")
                for position in newly_closed:
                    symbol = position.get("token_symbol")
                    reason = position.get("close_reason", "UNKNOWN")
                    profit = position.get("profit_percentage", 0)
                    logger.info(f"  - {symbol}: {reason}, Profit: {profit:.2f}%")
        
        except Exception as e:
            logger.error(f"Error monitoring positions: {e}")
            logger.error(traceback.format_exc())
        
        self.last_monitoring_time = time.time()
    
    async def run_continuous(self):
        """Run the pipeline continuously"""
        logger.info("\n======================================")
        logger.info("==== Starting Continuous Pipeline ====")
        logger.info("======================================\n")
        
        # Log configuration
        logger.info("Pipeline Configuration:")
        for key, value in self.config.items():
            logger.info(f"  - {key}: {value}")
        
        # Initial data stats
        logger.info(f"\nInitial Data:")
        logger.info(f"  - Loaded Tokens: {len(self.all_tokens)}")
        logger.info(f"  - Loaded Signals: {len(self.all_signals)}")
        logger.info(f"  - Loaded Positions: {len(self.positions)}")
        
        # Convert intervals to seconds
        discovery_interval = self.config["discovery_interval_minutes"] * 60
        monitoring_interval = self.config["monitoring_interval_minutes"] * 60
        
        while not exit_flag:
            current_time = time.time()
            
            # Run discovery cycle if it's time
            if current_time - self.last_discovery_time >= discovery_interval:
                await self.run_discovery_cycle()
            
            # Monitor positions if it's time
            if current_time - self.last_monitoring_time >= monitoring_interval:
                await self.monitor_positions()
            
            # Sleep for a short time to prevent high CPU usage
            await asyncio.sleep(5)
        
        logger.info("\n====================================")
        logger.info("==== Continuous Pipeline Stopped ====")
        logger.info("====================================\n")

def handle_exit(sig, frame):
    """Handle exit signals"""
    global exit_flag
    logger.info(f"Received signal {sig}, shutting down gracefully...")
    exit_flag = True

async def main():
    """Main function"""
    # Register signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, handle_exit)
    signal.signal(signal.SIGTERM, handle_exit)
    
    # Save PID to file
    with open(PID_FILE, 'w') as f:
        f.write(str(os.getpid()))
    
    # Create and run continuous pipeline
    pipeline = ContinuousPipeline()
    await pipeline.run_continuous()
    
    # Remove PID file on exit
    if os.path.exists(PID_FILE):
        os.remove(PID_FILE)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Interrupted by user, shutting down...")
    except Exception as e:
        logger.error(f"Unhandled exception: {e}")
        logger.error(traceback.format_exc())
        sys.exit(1)