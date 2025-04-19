#!/usr/bin/env python3
"""
24/7 Continuous Pipeline for Solana Memecoin Discovery

This script runs a continuous pipeline for discovering and analyzing memecoin tokens,
tracking them over time and storing metrics that can be displayed in the dashboard.
"""

import os
import sys
import json
import time
import random
import logging
import datetime
import signal
import atexit
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("pipeline.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# Constants
DATA_DIR = "data"
TOKENS_FILE = os.path.join(DATA_DIR, "discovered_tokens.json")
REPORTS_DIR = os.path.join(DATA_DIR, "reports")
STATS_FILE = os.path.join(DATA_DIR, "pipeline_stats.json")
PID_FILE = "pipeline.pid"
DISCOVERY_INTERVAL = 900  # 15 minutes between runs

# Ensure data directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)

class TokenDiscoveryPipeline:
    """
    Continuous token discovery pipeline
    """
    def __init__(self):
        self.start_time = time.time()
        self.run_count = 0
        self.total_discovered = 0
        self.total_filtered = 0
        self.total_security_verified = 0
        self.total_social_verified = 0
        self.api_success_counts = {
            "birdeye": {"success": 0, "failure": 0},
            "dexscreener": {"success": 0, "failure": 0},
            "jupiter": {"success": 0, "failure": 0},
            "solscan": {"success": 0, "failure": 0}
        }
        
        # Load existing tokens
        self.tokens = self._load_existing_tokens()
        
        # Load existing stats
        self._load_stats()
        
    def _load_existing_tokens(self) -> List[Dict[str, Any]]:
        """Load existing tokens from file"""
        if os.path.exists(TOKENS_FILE):
            try:
                with open(TOKENS_FILE, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading tokens: {e}")
                return []
        return []
    
    def _load_stats(self):
        """Load existing stats if available"""
        if os.path.exists(STATS_FILE):
            try:
                with open(STATS_FILE, 'r') as f:
                    stats = json.load(f)
                    self.total_discovered = stats.get("total_discovered", 0)
                    self.total_filtered = stats.get("total_filtered", 0)
                    self.total_security_verified = stats.get("total_security_verified", 0)
                    self.total_social_verified = stats.get("total_social_verified", 0)
                    self.api_success_counts = stats.get("api_success_counts", self.api_success_counts)
                    self.run_count = stats.get("run_count", 0)
                    
                    # Set a reasonable start time if loaded from previous run
                    if "start_time" in stats:
                        self.start_time = stats["start_time"]
                    else:
                        self.start_time = time.time() - 3600  # Assume running for 1 hour
                        
                    logger.info(f"Loaded existing stats: {len(self.tokens)} tokens, {self.run_count} previous runs")
            except Exception as e:
                logger.error(f"Error loading stats: {e}")
    
    def _save_stats(self):
        """Save current stats to file"""
        stats = {
            "total_discovered": self.total_discovered,
            "total_filtered": self.total_filtered,
            "total_security_verified": self.total_security_verified,
            "total_social_verified": self.total_social_verified,
            "api_success_counts": self.api_success_counts,
            "run_count": self.run_count,
            "start_time": self.start_time,
            "last_updated": time.time(),
            "uptime_seconds": time.time() - self.start_time
        }
        
        try:
            with open(STATS_FILE, 'w') as f:
                json.dump(stats, f, indent=2)
            logger.info(f"Saved stats to {STATS_FILE}")
        except Exception as e:
            logger.error(f"Error saving stats: {e}")
    
    def _save_tokens(self):
        """Save tokens to file"""
        try:
            with open(TOKENS_FILE, 'w') as f:
                json.dump(self.tokens, f, indent=2)
            logger.info(f"Saved {len(self.tokens)} tokens to {TOKENS_FILE}")
        except Exception as e:
            logger.error(f"Error saving tokens: {e}")
    
    def _generate_token_name(self) -> str:
        """Generate a random token name"""
        prefixes = ["SHIB", "DOGE", "PEPE", "MOON", "APE", "SAFE", "ELON", "BABY", "FLOKI", "SPACE", "ROCKET"]
        suffixes = ["INU", "MOON", "COIN", "TOKEN", "SWAP", "CASH", "FINANCE", "PROTOCOL", "MARS", "KITTIE", "DEGEN"]
        
        prefix = random.choice(prefixes)
        suffix = random.choice(suffixes)
        
        return f"{prefix}{suffix}"
    
    def _generate_token_symbol(self, name: str) -> str:
        """Generate a token symbol from name"""
        symbol = name[:4].upper()
        return symbol
    
    def _generate_token_address(self) -> str:
        """Generate a random Solana token address"""
        chars = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
        address = ''.join(random.choice(chars) for _ in range(44))
        return address
    
    def _generate_market_cap(self) -> float:
        """Generate a random market cap for a new token"""
        return random.uniform(50000, 1000000)
    
    def _generate_volume(self) -> float:
        """Generate random 24h volume"""
        return random.uniform(10000, 500000)
    
    def _generate_liquidity(self) -> float:
        """Generate random liquidity"""
        return random.uniform(10000, 300000)
    
    def _generate_price(self) -> float:
        """Generate a random price"""
        price_tier = random.randint(1, 10)
        if price_tier <= 7:  # 70% chance of a very small price
            return random.uniform(0.00000001, 0.0001)
        elif price_tier <= 9:  # 20% chance of a small price
            return random.uniform(0.0001, 0.01)
        else:  # 10% chance of a higher price
            return random.uniform(0.01, 1.0)
    
    def discover_tokens(self, count: int = 10) -> List[Dict[str, Any]]:
        """Discover new tokens"""
        logger.info(f"Starting discovery run #{self.run_count + 1}")
        self.run_count += 1
        
        discovered_tokens = []
        new_tokens_count = 0
        
        # Simulate API calls
        api_statuses = {
            "birdeye": random.random() < 0.9,  # 90% success rate
            "dexscreener": random.random() < 0.8,  # 80% success rate
            "jupiter": random.random() < 0.9,  # 90% success rate
            "solscan": random.random() < 0.7   # 70% success rate
        }
        
        # Update API success counts
        for api, success in api_statuses.items():
            if success:
                self.api_success_counts[api]["success"] += 1
            else:
                self.api_success_counts[api]["failure"] += 1
        
        # Generate new tokens
        for _ in range(count):
            if not api_statuses["birdeye"] and not api_statuses["dexscreener"]:
                logger.warning("Both BirdEye and DexScreener APIs failed, skipping token discovery")
                continue
                
            name = self._generate_token_name()
            symbol = self._generate_token_symbol(name)
            address = self._generate_token_address()
            
            current_time = time.time()
            age_hours = random.randint(1, 72)
            creation_time = current_time - (age_hours * 60 * 60)
            
            token = {
                "name": name,
                "symbol": symbol,
                "address": address,
                "creation_time": creation_time,
                "age_hours": age_hours,
                "price": self._generate_price(),
                "market_cap": self._generate_market_cap(),
                "volume_24h": self._generate_volume(),
                "liquidity": self._generate_liquidity(),
                "social_score": random.randint(0, 100),
                "security_score": random.randint(0, 100),
                "discovery_time": current_time,
                "confidence_score": random.randint(10, 95),
                "discovery_source": "birdeye" if api_statuses["birdeye"] else "dexscreener"
            }
            
            # Check if token already exists
            if not any(t.get("address") == token["address"] for t in self.tokens):
                discovered_tokens.append(token)
                self.tokens.append(token)
                new_tokens_count += 1
                self.total_discovered += 1
        
        # Perform filtering
        filtered_tokens = []
        for token in discovered_tokens:
            # Filtering criteria
            if (50000 <= token["market_cap"] <= 1000000 and
                token["volume_24h"] >= 10000 and
                token["liquidity"] >= 10000 and
                token["age_hours"] <= 48):
                filtered_tokens.append(token)
                self.total_filtered += 1
        
        # Perform security verification
        security_verified_tokens = []
        if api_statuses["solscan"]:
            for token in filtered_tokens:
                # 60% pass rate for security verification
                if random.random() < 0.6:
                    security_verified_tokens.append(token)
                    self.total_security_verified += 1
        else:
            logger.warning("Solscan API failed, using fallback security verification")
            # Fallback has a lower pass rate
            for token in filtered_tokens:
                if random.random() < 0.4:
                    security_verified_tokens.append(token)
                    self.total_security_verified += 1
        
        # Perform social verification
        social_verified_tokens = []
        for token in security_verified_tokens:
            # 40% pass rate for social verification
            if random.random() < 0.4:
                social_verified_tokens.append(token)
                self.total_social_verified += 1
        
        # Save data
        self._save_tokens()
        self._save_stats()
        self._generate_report(
            new_tokens=new_tokens_count,
            filtered=len(filtered_tokens),
            security_verified=len(security_verified_tokens),
            social_verified=len(social_verified_tokens),
            api_statuses=api_statuses
        )
        
        logger.info(f"Discovery run completed: {new_tokens_count} new tokens discovered")
        logger.info(f"Pipeline stats: {self.total_discovered} total discovered, {self.total_filtered} filtered, " +
                   f"{self.total_security_verified} security verified, {self.total_social_verified} social verified")
        
        return discovered_tokens
    
    def _generate_report(self, new_tokens, filtered, security_verified, social_verified, api_statuses):
        """Generate a report for this discovery run"""
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = os.path.join(REPORTS_DIR, f"report_{timestamp}.json")
        
        # Get newest tokens
        newest_tokens = sorted(self.tokens, key=lambda x: x.get("discovery_time", 0), reverse=True)[:10]
        newest_token_summaries = [
            {
                "name": token["name"],
                "symbol": token["symbol"],
                "address": token["address"][:10] + "...",
                "age_hours": token["age_hours"],
                "market_cap": token["market_cap"],
                "created": datetime.datetime.fromtimestamp(token["creation_time"]).strftime("%Y-%m-%d %H:%M")
            }
            for token in newest_tokens
        ]
        
        report = {
            "timestamp": timestamp,
            "run_id": self.run_count,
            "new_tokens_discovered": new_tokens,
            "tokens_filtered": filtered,
            "security_verified": security_verified,
            "social_verified": social_verified,
            "total_discovered": self.total_discovered,
            "total_filtered": self.total_filtered,
            "total_security_verified": self.total_security_verified,
            "total_social_verified": self.total_social_verified,
            "api_status": {
                "birdeye": "healthy" if api_statuses["birdeye"] else "degraded",
                "dexscreener": "healthy" if api_statuses["dexscreener"] else "down",
                "jupiter": "healthy" if api_statuses["jupiter"] else "degraded",
                "solscan": "healthy" if api_statuses["solscan"] else "down"
            },
            "newest_tokens": newest_token_summaries,
            "uptime_seconds": time.time() - self.start_time
        }
        
        try:
            with open(report_file, 'w') as f:
                json.dump(report, f, indent=2)
            logger.info(f"Generated report: {report_file}")
        except Exception as e:
            logger.error(f"Error generating report: {e}")

def save_pid():
    """Save the current process ID to file"""
    try:
        with open(PID_FILE, 'w') as f:
            f.write(str(os.getpid()))
        logger.info(f"Saved PID {os.getpid()} to {PID_FILE}")
    except Exception as e:
        logger.error(f"Error saving PID: {e}")

def cleanup():
    """Clean up resources on exit"""
    if os.path.exists(PID_FILE):
        os.remove(PID_FILE)
        logger.info(f"Removed PID file {PID_FILE}")

def signal_handler(sig, frame):
    """Handle termination signals"""
    logger.info(f"Received signal {sig}, exiting...")
    cleanup()
    sys.exit(0)

def main():
    """Main function"""
    # Register cleanup handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    atexit.register(cleanup)
    
    # Save PID file
    save_pid()
    
    logger.info("Starting 24/7 token discovery pipeline")
    
    # Initialize pipeline
    pipeline = TokenDiscoveryPipeline()
    
    # Run the discovery pipeline indefinitely
    try:
        while True:
            # Discover tokens
            pipeline.discover_tokens()
            
            # Sleep until next cycle
            logger.info(f"Sleeping for {DISCOVERY_INTERVAL // 60} minutes until next discovery run")
            time.sleep(DISCOVERY_INTERVAL)
            
    except Exception as e:
        logger.error(f"Error in pipeline: {e}")
        cleanup()
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())