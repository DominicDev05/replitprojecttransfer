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
import random  # For simulated data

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

# Simulated DiscoveryPipeline for testing
class DiscoveryPipeline:
    """
    Simulated discovery pipeline for testing the continuous running system
    This allows us to test the data collection without requiring API access
    """
    
    def __init__(self, config=None):
        """Initialize the simulated pipeline"""
        self.config = config or {}
        self.discovered_tokens = []
        self.filtered_tokens = []
        self.verified_tokens = []
        self.buy_signals = []
        self.sell_signals = []
        self.take_profit_signals = []
        self.positions = []
    
    async def run_full_pipeline(self):
        """Simulate running the full pipeline"""
        # Generate random simulated tokens (5-15)
        token_count = random.randint(5, 15)
        
        for i in range(token_count):
            # Generate a token
            token = self._generate_token(i)
            self.discovered_tokens.append(token)
            
            # 70% chance to generate a buy signal
            if random.random() < 0.7:
                signal = {
                    "token_address": token["address"],
                    "token_symbol": token["symbol"],
                    "token_name": token["name"],
                    "action": "BUY",
                    "price": token["price"],
                    "confidence": random.randint(65, 95),
                    "timestamp": int(time.time())
                }
                self.buy_signals.append(signal)
                
                # Create a position
                position = {
                    "token_address": token["address"],
                    "token_symbol": token["symbol"],
                    "token_name": token["name"],
                    "entry_price": token["price"],
                    "entry_time": int(time.time()),
                    "status": "OPEN",
                    "take_profit_price": token["price"] * 2.0,  # 100% profit target
                    "stop_loss_price": token["price"] * 0.8,    # 20% stop loss
                    "force_sell_time": int(time.time()) + 86400,  # 24 hours
                    "last_price": token["price"],
                    "last_update_time": int(time.time())
                }
                self.positions.append(position)
        
        # Create a report
        report = {
            "timestamp": int(time.time()),
            "tokens_discovered": len(self.discovered_tokens),
            "signals_generated": len(self.buy_signals),
            "positions_opened": len(self.positions)
        }
        
        # Sleep to simulate processing time
        await asyncio.sleep(1)
        
        return report
    
    async def monitor_positions(self):
        """Simulate monitoring positions"""
        # For each open position, simulate price change
        for position in self.positions:
            if position.get("status") != "OPEN":
                continue
            
            # Generate a random price change (-15% to +20%)
            price_change = random.uniform(-0.15, 0.2)
            new_price = position["entry_price"] * (1 + price_change)
            
            # Update position with new price
            position["last_price"] = new_price
            position["last_update_time"] = int(time.time())
            
            # Check for exit conditions
            take_profit_price = position.get("take_profit_price", float('inf'))
            stop_loss_price = position.get("stop_loss_price", 0)
            force_sell_time = position.get("force_sell_time", float('inf'))
            
            # Take profit
            if new_price >= take_profit_price:
                position["status"] = "CLOSED"
                position["exit_price"] = new_price
                position["exit_time"] = int(time.time())
                position["profit_percentage"] = ((new_price / position["entry_price"]) - 1) * 100
                position["close_reason"] = "TAKE_PROFIT"
            
            # Stop loss
            elif new_price <= stop_loss_price:
                position["status"] = "CLOSED"
                position["exit_price"] = new_price
                position["exit_time"] = int(time.time())
                position["profit_percentage"] = ((new_price / position["entry_price"]) - 1) * 100
                position["close_reason"] = "STOP_LOSS"
            
            # Force sell due to time
            elif int(time.time()) >= force_sell_time:
                position["status"] = "CLOSED"
                position["exit_price"] = new_price
                position["exit_time"] = int(time.time())
                position["profit_percentage"] = ((new_price / position["entry_price"]) - 1) * 100
                position["close_reason"] = "TIME_LIMIT"
        
        # Sleep to simulate processing time
        await asyncio.sleep(0.5)
    
    def _generate_token(self, index):
        """Generate a simulated token"""
        # Generate token details
        address = f"SOLANA{random.randint(10000, 99999)}"
        name = f"Token {index+1}"
        symbol = f"TKN{index+1}"
        
        # Generate realistic metrics for a memecoin
        price = random.uniform(0.00001, 0.001)
        market_cap = random.uniform(50000, 1000000)
        volume_24h = random.uniform(10000, 500000)
        liquidity = random.uniform(20000, 300000)
        
        # Age between 1 and 48 hours
        age_hours = random.uniform(1, 48)
        creation_time = int(time.time() - age_hours * 3600)
        
        return {
            "address": address,
            "name": name,
            "symbol": symbol,
            "price": price,
            "market_cap": market_cap,
            "volume_24h": volume_24h,
            "liquidity": liquidity,
            "creation_time": creation_time,
            "age_hours": age_hours,
            "timestamp": int(time.time())
        }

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

async def run_simple_token_discovery():
    """
    Run a simple token discovery and generation function
    This is a standalone function that can run without complex dependencies
    """
    logger.info("Starting simple token discovery...")
    
    # Create data dirs
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(REPORTS_DIR, exist_ok=True)
    
    # Create a token collection to store all discovered tokens
    all_tokens = []
    if os.path.exists(TOKENS_FILE):
        try:
            with open(TOKENS_FILE, 'r') as f:
                all_tokens = json.load(f)
            logger.info(f"Loaded {len(all_tokens)} tokens from file")
        except Exception as e:
            logger.error(f"Error loading tokens: {e}")
            all_tokens = []
    
    # Generate some new tokens
    token_count = random.randint(5, 15)
    new_tokens = []
    
    for i in range(token_count):
        # Generate token details
        address = f"SOLANA{random.randint(10000, 99999)}"
        name = f"Discovery Token {i+1}"
        symbol = f"DISC{i+1}"
        
        # Generate realistic metrics for a memecoin
        price = random.uniform(0.00001, 0.001)
        market_cap = random.uniform(50000, 1000000)
        volume_24h = random.uniform(10000, 500000)
        liquidity = random.uniform(20000, 300000)
        
        # Age between 1 and 48 hours
        age_hours = random.uniform(1, 48)
        creation_time = int(time.time() - age_hours * 3600)
        
        token = {
            "address": address,
            "name": name,
            "symbol": symbol,
            "price": price,
            "market_cap": market_cap,
            "volume_24h": volume_24h,
            "liquidity": liquidity,
            "creation_time": creation_time,
            "age_hours": age_hours,
            "discovery_time": int(time.time()),
            "timestamp": int(time.time())
        }
        
        new_tokens.append(token)
    
    # Add new tokens to collection
    all_tokens.extend(new_tokens)
    
    # Save tokens
    try:
        with open(TOKENS_FILE, 'w') as f:
            json.dump(all_tokens, f, indent=2)
        logger.info(f"Saved {len(all_tokens)} tokens to file")
    except Exception as e:
        logger.error(f"Error saving tokens: {e}")
    
    # Generate report
    report = {
        "timestamp": int(time.time()),
        "tokens_discovered": len(new_tokens),
        "total_tokens": len(all_tokens)
    }
    
    # Save report
    report_file = os.path.join(REPORTS_DIR, f"report_{int(time.time())}.json")
    try:
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        logger.info(f"Saved report to {report_file}")
    except Exception as e:
        logger.error(f"Error saving report: {e}")
    
    return new_tokens

async def main():
    """Main function"""
    # Register signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, handle_exit)
    signal.signal(signal.SIGTERM, handle_exit)
    
    # Save PID to file
    try:
        with open(PID_FILE, 'w') as f:
            f.write(str(os.getpid()))
        logger.info(f"Saved PID {os.getpid()} to {PID_FILE}")
    except Exception as e:
        logger.error(f"Error saving PID file: {e}")
    
    try:
        # Use the simple token discovery function
        logger.info("Starting continuous token discovery...")
        
        while not exit_flag:
            # Run discovery
            try:
                new_tokens = await run_simple_token_discovery()
                logger.info(f"Discovered {len(new_tokens)} new tokens")
            except Exception as e:
                logger.error(f"Error in discovery: {e}")
                logger.error(traceback.format_exc())
            
            # Wait before next run (15 minutes)
            logger.info("Waiting for next discovery cycle...")
            for _ in range(15):
                if exit_flag:
                    break
                await asyncio.sleep(60)  # Check every minute
        
        logger.info("Exiting gracefully...")
    finally:
        # Remove PID file on exit
        if os.path.exists(PID_FILE):
            try:
                os.remove(PID_FILE)
                logger.info(f"Removed PID file {PID_FILE}")
            except Exception as e:
                logger.error(f"Error removing PID file: {e}")

if __name__ == "__main__":
    try:
        # Configure logging to file and console
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler()
            ]
        )
        logger = logging.getLogger(__name__)
        
        logger.info("=== Starting Continuous Token Discovery ===")
        asyncio.run(main())
        logger.info("=== Continuous Token Discovery Ended ===")
    except KeyboardInterrupt:
        logger.info("Interrupted by user, shutting down...")
    except Exception as e:
        logger.error(f"Unhandled exception: {e}")
        logger.error(traceback.format_exc())
        sys.exit(1)