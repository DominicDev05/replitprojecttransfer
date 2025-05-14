#!/usr/bin/env python3
"""
Real Continuous Pipeline for Solana Memecoin Discovery

This script runs the token discovery pipeline continuously, using real data sources,
and processes tokens through all pipeline stages:
1. Discovery
2. Filtering
3. Security verification with Helius API
4. Social verification
5. Signal generation

It ensures 24/7 operation with appropriate error handling and recovery mechanisms.
"""

import os
import sys
import json
import time
import asyncio
import logging
import datetime
import signal
import atexit
import subprocess
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("real_continuous_pipeline.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# Constants
DATA_DIR = "data"
TOKENS_FILE = os.path.join(DATA_DIR, "discovered_tokens.json")
REPORTS_DIR = os.path.join(DATA_DIR, "reports")
PID_FILE = "real_continuous_pipeline.pid"
DISCOVERY_INTERVAL = 60 * 30  # 30 minutes between discovery runs
PROCESS_INTERVAL = 60 * 15    # 15 minutes between processing runs
MAX_TOKENS_PER_RUN = 100      # Maximum tokens to discover per run

# Ensure data directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)

class RealTokenPipeline:
    """
    Real token discovery and processing pipeline that integrates with actual API sources
    and performs full verification using all pipeline stages.
    """
    def __init__(self):
        """Initialize the real token pipeline"""
        # Initialize API clients and health checker
        self.initialize_health_checker()
        self.initialize_api_clients()
        
        # Load previous tokens if available
        self.latest_tokens = self.load_latest_tokens()
        self.last_discovery_time = time.time()
        self.last_process_time = time.time()
        
        # Pipeline stats
        self.total_discovery_runs = 0
        self.total_process_runs = 0
        self.total_tokens_discovered = 0
        self.successful_discoveries = 0
        
    def initialize_health_checker(self):
        """Initialize the API health checker"""
        try:
            from api_health_checker import ApiHealthChecker
            self.health_checker = ApiHealthChecker()
            logger.info("API health checker initialized")
        except ImportError:
            logger.warning("API health checker not available, will proceed without health monitoring")
            self.health_checker = None
    
    def initialize_api_clients(self):
        """Initialize API clients using the available modules"""
        # Discovery clients
        try:
            from birdeye_discovery import discover_birdeye_tokens
            self.discover_birdeye = discover_birdeye_tokens
            logger.info("BirdEye discovery module initialized")
        except ImportError:
            logger.warning("BirdEye discovery module not available")
            self.discover_birdeye = None
            
        try:
            from dexscreener_discovery import discover_dexscreener_tokens
            self.discover_dexscreener = discover_dexscreener_tokens
            logger.info("DexScreener discovery module initialized")
        except ImportError:
            logger.warning("DexScreener discovery module not available")
            self.discover_dexscreener = None
        
        # Processing modules
        try:
            from token_filter import filter_tokens
            self.filter_tokens = filter_tokens
            logger.info("Token filter module initialized")
        except ImportError:
            logger.warning("Token filter module not available")
            self.filter_tokens = None
            
        try:
            from security_verification import verify_batch_tokens
            self.verify_security = verify_batch_tokens
            logger.info("Security verification module initialized")
        except ImportError:
            logger.warning("Security verification module not available")
            self.verify_security = None
            
        try:
            from social_verification import verify_batch_social_signals
            self.verify_social = verify_batch_social_signals
            logger.info("Social verification module initialized")
        except ImportError:
            logger.warning("Social verification module not available")
            self.verify_social = None
    
    def load_latest_tokens(self) -> List[Dict[str, Any]]:
        """Load the latest discovered tokens"""
        try:
            # Try loading from data directory first
            if os.path.exists(os.path.join(DATA_DIR, "latest_discovered.json")):
                with open(os.path.join(DATA_DIR, "latest_discovered.json"), 'r') as f:
                    tokens = json.load(f)
                    logger.info(f"Loaded {len(tokens)} tokens from data/latest_discovered.json")
                    return tokens
            
            # Fall back to root discovered_tokens.json
            if os.path.exists("discovered_tokens.json"):
                with open("discovered_tokens.json", 'r') as f:
                    tokens = json.load(f)
                    logger.info(f"Loaded {len(tokens)} tokens from discovered_tokens.json")
                    return tokens
            
            logger.warning("No existing token files found")
            return []
        except Exception as e:
            logger.error(f"Error loading tokens: {e}")
            return []

    def save_tokens(self, tokens: List[Dict[str, Any]], use_timestamp: bool = True):
        """
        Save tokens to files
        
        Parameters:
        - tokens: List of token data
        - use_timestamp: Whether to create a timestamped file
        """
        try:
            # Save to standard location
            with open("discovered_tokens.json", 'w') as f:
                json.dump(tokens, f, indent=2)
            
            # Save to data directory
            with open(os.path.join(DATA_DIR, "latest_discovered.json"), 'w') as f:
                json.dump(tokens, f, indent=2)
            
            # Create timestamped version if requested
            if use_timestamp:
                timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"discovered_tokens_{timestamp}.json"
                with open(filename, 'w') as f:
                    json.dump(tokens, f, indent=2)
            
            logger.info(f"Saved {len(tokens)} tokens to files")
        except Exception as e:
            logger.error(f"Error saving tokens: {e}")
    
    def update_stats(self, discovered: int, filtered: int, security_verified: int, social_verified: int):
        """
        Update discovery stats
        
        Parameters:
        - discovered: Number of tokens discovered
        - filtered: Number of tokens that passed filtering
        - security_verified: Number of tokens that passed security verification
        - social_verified: Number of tokens that passed social verification
        """
        try:
            stats = {
                "timestamp": int(time.time()),
                "discoveries": {
                    "total": discovered,
                    "latest": discovered
                },
                "filtered": {
                    "total_passed": filtered,
                    "pass_rate": round(filtered / discovered * 100) if discovered else 0,
                },
                "verified": {
                    "total_passed": security_verified,
                    "pass_rate": round(security_verified / filtered * 100) if filtered else 0,
                },
                "social_verified": {
                    "total_passed": social_verified,
                    "pass_rate": round(social_verified / security_verified * 100) if security_verified else 0,
                }
            }
            
            with open(os.path.join(DATA_DIR, "discovery_stats.json"), 'w') as f:
                json.dump(stats, f, indent=2)
            
            logger.info(f"Updated discovery stats: {stats}")
        except Exception as e:
            logger.error(f"Error updating stats: {e}")
    
    async def check_api_health(self):
        """Check the health of all APIs"""
        if self.health_checker:
            try:
                await self.health_checker.check_all_apis()
                logger.info("API health check completed")
            except Exception as e:
                logger.error(f"Error in API health check: {e}")
    
    async def discover_tokens(self, max_tokens: int = MAX_TOKENS_PER_RUN) -> List[Dict[str, Any]]:
        """
        Discover tokens using real API sources
        
        Parameters:
        - max_tokens: Maximum number of tokens to discover
        
        Returns:
        - List of discovered tokens
        """
        all_tokens = []
        
        # Check API health first
        await self.check_api_health()
        
        # Get preferred API order if available
        preferred_apis = []
        if self.health_checker:
            try:
                preferred_apis = self.health_checker.get_preferred_api_order()
                logger.info(f"Preferred API order: {preferred_apis}")
            except Exception as e:
                logger.error(f"Error getting preferred API order: {e}")
        
        # Start with BirdEye if available and healthy
        if self.discover_birdeye and (not preferred_apis or "birdeye" in preferred_apis[:2]):
            try:
                logger.info("Running BirdEye token discovery...")
                birdeye_tokens = await self.discover_birdeye(max_tokens=max_tokens)
                if birdeye_tokens:
                    logger.info(f"Discovered {len(birdeye_tokens)} tokens from BirdEye")
                    all_tokens.extend(birdeye_tokens)
            except Exception as e:
                logger.error(f"Error in BirdEye discovery: {e}")
        
        # Try DexScreener if we need more tokens
        remaining = max_tokens - len(all_tokens)
        if remaining > 0 and self.discover_dexscreener and (not preferred_apis or "dexscreener" in preferred_apis[:3]):
            try:
                logger.info(f"Running DexScreener token discovery (remaining: {remaining})...")
                dexscreener_tokens = await self.discover_dexscreener(max_tokens=remaining)
                if dexscreener_tokens:
                    logger.info(f"Discovered {len(dexscreener_tokens)} tokens from DexScreener")
                    all_tokens.extend(dexscreener_tokens)
            except Exception as e:
                logger.error(f"Error in DexScreener discovery: {e}")
        
        # Get unique tokens (de-duplicate by address)
        unique_tokens = {}
        for token in all_tokens:
            if token.get("address") and token.get("address") not in unique_tokens:
                unique_tokens[token.get("address")] = token
        
        # Convert back to list
        discovered_tokens = list(unique_tokens.values())
        
        # Add timestamp for when token was discovered
        for token in discovered_tokens:
            token["discovery_time"] = int(time.time())
        
        logger.info(f"Total unique tokens discovered: {len(discovered_tokens)}")
        
        # Merge with existing tokens (de-duplicate by address)
        combined_tokens = self.merge_tokens(discovered_tokens, self.latest_tokens)
        self.latest_tokens = combined_tokens
        
        return discovered_tokens
    
    def merge_tokens(self, new_tokens: List[Dict[str, Any]], existing_tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Merge new tokens with existing tokens, avoiding duplicates
        
        Parameters:
        - new_tokens: List of newly discovered tokens
        - existing_tokens: List of existing tokens
        
        Returns:
        - Merged list of tokens
        """
        merged = {}
        
        # Add existing tokens
        for token in existing_tokens:
            if token.get("address"):
                merged[token.get("address")] = token
        
        # Add/update with new tokens
        for token in new_tokens:
            if token.get("address"):
                merged[token.get("address")] = token
        
        return list(merged.values())
    
    async def process_pipeline(self) -> Tuple[int, int, int, int]:
        """
        Process tokens through the full pipeline
        
        Returns:
        - Tuple of (discovered_count, filtered_count, security_verified_count, social_verified_count)
        """
        # Ensure we have tokens to process
        if not self.latest_tokens:
            logger.warning("No tokens to process")
            return (0, 0, 0, 0)
        
        discovered_count = len(self.latest_tokens)
        logger.info(f"Processing {discovered_count} tokens through pipeline")
        
        # Step 1: Apply filters
        filtered_tokens = []
        if self.filter_tokens:
            try:
                filtered_tokens = self.filter_tokens(self.latest_tokens)
                logger.info(f"Filtering completed: {len(filtered_tokens)}/{discovered_count} tokens passed")
                
                # Save filtered tokens
                with open(os.path.join(DATA_DIR, "latest_filtered.json"), 'w') as f:
                    json.dump(filtered_tokens, f, indent=2)
            except Exception as e:
                logger.error(f"Error in token filtering: {e}")
        else:
            logger.warning("Token filter not available, skipping filtering step")
            filtered_tokens = self.latest_tokens  # Use all tokens
        
        filtered_count = len(filtered_tokens)
        if filtered_count == 0:
            logger.warning("No tokens passed filtering")
            return (discovered_count, 0, 0, 0)
        
        # Step 2: Security verification
        security_verified = []
        if self.verify_security:
            try:
                # Extract addresses for verification
                token_addresses = [t["address"] for t in filtered_tokens if "address" in t]
                security_results = await self.verify_security(token_addresses)
                
                # Extract tokens that passed
                for token in filtered_tokens:
                    if token.get("address") in security_results and security_results[token.get("address")].get("passed", False):
                        # Add security data to token
                        security_data = security_results[token.get("address")]
                        token["security_score"] = security_data.get("security_score", 0)
                        token["risk_level"] = security_data.get("details", {}).get("risk_level", 5)
                        security_verified.append(token)
                
                logger.info(f"Security verification completed: {len(security_verified)}/{filtered_count} tokens passed")
                
                # Save security verified tokens
                with open(os.path.join(DATA_DIR, "latest_verified.json"), 'w') as f:
                    json.dump(security_verified, f, indent=2)
            except Exception as e:
                logger.error(f"Error in security verification: {e}")
        else:
            logger.warning("Security verification not available, skipping verification step")
            security_verified = filtered_tokens  # Use filtered tokens
        
        security_verified_count = len(security_verified)
        if security_verified_count == 0:
            logger.warning("No tokens passed security verification")
            return (discovered_count, filtered_count, 0, 0)
        
        # Step 3: Social verification
        social_verified = []
        if self.verify_social:
            try:
                social_results = await self.verify_social(security_verified)
                
                # Extract tokens that passed
                for token in security_verified:
                    if token.get("address") in social_results and social_results[token.get("address")].get("passed", False):
                        social_data = social_results[token.get("address")]
                        # Add social data to token
                        token["social_score"] = social_data.get("score", 0)
                        token["twitter_score"] = social_data.get("twitter_score", 0)
                        token["telegram_score"] = social_data.get("telegram_score", 0)
                        social_verified.append(token)
                
                logger.info(f"Social verification completed: {len(social_verified)}/{security_verified_count} tokens passed")
                
                # Save social verified tokens
                with open(os.path.join(DATA_DIR, "latest_social_verified.json"), 'w') as f:
                    json.dump(social_verified, f, indent=2)
            except Exception as e:
                logger.error(f"Error in social verification: {e}")
        else:
            logger.warning("Social verification not available, skipping social verification step")
            social_verified = security_verified  # Use security verified tokens
        
        social_verified_count = len(social_verified)
        
        # Log a summary of successful tokens
        if social_verified_count > 0:
            logger.info(f"\n=== {social_verified_count} Tokens Passed All Verification ===")
            for i, token in enumerate(social_verified):
                symbol = token.get("symbol", "Unknown")
                name = token.get("name", "Unknown Token")
                market_cap = token.get("fdv", 0)
                security_score = token.get("security_score", 0)
                social_score = token.get("social_score", 0)
                
                logger.info(f"{i+1}. {symbol} - {name}")
                logger.info(f"   Market Cap: ${float(market_cap):,.2f}")
                logger.info(f"   Security Score: {security_score}/100")
                logger.info(f"   Social Score: {social_score}/100")
                
            logger.info("=============================================")
        
        return (discovered_count, filtered_count, security_verified_count, social_verified_count)
    
    def should_run_discovery(self) -> bool:
        """
        Determine if we should run discovery
        
        Returns:
        - True if discovery should run, False otherwise
        """
        now = time.time()
        elapsed = now - self.last_discovery_time
        return elapsed >= DISCOVERY_INTERVAL
    
    def should_run_processing(self) -> bool:
        """
        Determine if we should run processing
        
        Returns:
        - True if processing should run, False otherwise
        """
        now = time.time()
        elapsed = now - self.last_process_time
        return elapsed >= PROCESS_INTERVAL

    async def run_pipeline(self):
        """Run the full pipeline continuously"""
        logger.info("Starting real continuous pipeline...")
        
        while True:
            try:
                # Run token discovery when interval has elapsed
                if self.should_run_discovery():
                    self.total_discovery_runs += 1
                    logger.info(f"Starting discovery run #{self.total_discovery_runs}")
                    
                    # Discover new tokens
                    new_tokens = await self.discover_tokens()
                    self.total_tokens_discovered += len(new_tokens)
                    
                    if new_tokens:
                        self.successful_discoveries += 1
                        # Save tokens
                        self.save_tokens(self.latest_tokens)
                    
                    self.last_discovery_time = time.time()
                    logger.info(f"Discovery run completed. Next run in {DISCOVERY_INTERVAL} seconds")
                
                # Run token processing when interval has elapsed
                if self.should_run_processing():
                    self.total_process_runs += 1
                    logger.info(f"Starting processing run #{self.total_process_runs}")
                    
                    # Process tokens through pipeline
                    discovered, filtered, security_verified, social_verified = await self.process_pipeline()
                    
                    # Update stats
                    self.update_stats(discovered, filtered, security_verified, social_verified)
                    
                    self.last_process_time = time.time()
                    logger.info(f"Processing run completed. Next run in {PROCESS_INTERVAL} seconds")
                
                # Sleep briefly before checking intervals again
                await asyncio.sleep(15)
                
            except Exception as e:
                logger.error(f"Error in pipeline run: {e}")
                logger.exception("Exception details:")
                
                # Sleep for a bit to avoid rapid retries on persistent errors
                await asyncio.sleep(60)

def save_pid():
    """Save the current process ID to a file"""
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

async def main():
    """Main function"""
    # Register signal handlers and cleanup
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    atexit.register(cleanup)
    
    # Save PID for monitoring
    save_pid()
    
    # Create the real token pipeline
    pipeline = RealTokenPipeline()
    
    # Run the pipeline continuously
    await pipeline.run_pipeline()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        logger.error(f"Fatal error in main loop: {e}")
        logger.exception("Exception details:")
        cleanup()
        sys.exit(1)