#!/usr/bin/env python3
"""
Optimized Continuous Pipeline for Solana Memecoin Discovery

This script runs the token discovery pipeline with optimized components:
1. Improved token discovery with streaming Jupiter processor
2. Fixed SolScan API client with robust error handling
3. Updated BirdEye API client with working endpoints
4. Efficient token registry for deduplication
5. Proper resource cleanup and error handling
"""

import os
import sys
import json
import time
import logging
import datetime
import signal
import atexit
import asyncio
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("optimized_pipeline.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# Import our optimized modules
try:
    from optimized_token_discovery import OptimizedTokenDiscovery
    from optimized_security_verification import OptimizedSecurityVerifier
    from token_filter import TokenFilter
    from social_verification import SocialVerifier
    from api_cache import ApiHealthMonitor
    from pipeline_integration_fix import TokenRegistry
except ImportError as e:
    logger.error(f"Error importing required modules: {e}")
    logger.error("Make sure all required modules are installed")
    sys.exit(1)

# Constants
DATA_DIR = "data"
TOKENS_FILE = os.path.join(DATA_DIR, "discovered_tokens.json")
FILTERED_FILE = os.path.join(DATA_DIR, "filtered_tokens.json")
VERIFIED_FILE = os.path.join(DATA_DIR, "verified_tokens.json")
SOCIAL_VERIFIED_FILE = os.path.join(DATA_DIR, "social_verified_tokens.json")
STATS_FILE = os.path.join(DATA_DIR, "pipeline_stats.json")
PID_FILE = "optimized_pipeline.pid"
CONFIG_FILE = os.path.join(DATA_DIR, "pipeline_config.json")
LATEST_TOKENS_FILE = os.path.join(DATA_DIR, "latest_tokens.json")
KEEP_ALIVE_FILE = "last_active.txt"

# Ensure data directories exist
os.makedirs(DATA_DIR, exist_ok=True)

class OptimizedTokenDiscoveryPipeline:
    """
    Optimized token discovery pipeline that uses our enhanced components
    """
    def __init__(self):
        # Initialize components
        self.discovery = OptimizedTokenDiscovery()
        self.token_filter = TokenFilter()
        self.security_verifier = OptimizedSecurityVerifier()
        self.social_verifier = SocialVerifier()
        self.health_monitor = ApiHealthMonitor()
        self.token_registry = TokenRegistry(os.path.join(DATA_DIR, "token_registry.db"))
        
        # Load or initialize stats
        self.stats = self.load_stats()
        
        # Load configuration
        self.config = self.load_config()
        
        # Configure intervals based on config
        self.discovery_interval = self.config.get("discovery_interval", 300)  # 5 minutes
        self.verification_interval = self.config.get("verification_interval", 180)  # 3 minutes
        self.keep_alive_interval = 120  # 2 minutes
        
        # Tracking last run time
        self.last_discovery_time = 0
        self.last_verification_time = 0
        self.last_keep_alive_time = 0
        
        # Running flag
        self.running = True
        
    def load_config(self) -> Dict[str, Any]:
        """Load configuration from file or use defaults"""
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading config: {e}")
                return self.default_config()
        else:
            # Create default config if it doesn't exist
            config = self.default_config()
            try:
                with open(CONFIG_FILE, 'w') as f:
                    json.dump(config, f, indent=2)
            except Exception as e:
                logger.error(f"Error saving default config: {e}")
            return config
            
    def default_config(self) -> Dict[str, Any]:
        """Return default configuration"""
        return {
            "discovery_interval": 300,
            "verification_interval": 180,
            "max_tokens_per_cycle": 50,
            "use_proxy": False,
            "streaming_batch_size": 200,
            "security_batch_size": 10,
            "security_max_concurrent": 3,
            "jupiter_cache_ttl": 3600,
            "token_registry_max_age": 30,
            "api_timeouts": {
                "solscan": 10,
                "birdeye": 15,
                "jupiter": 60
            }
        }
            
    def load_stats(self) -> Dict[str, Any]:
        """Load statistics from file if available"""
        if os.path.exists(STATS_FILE):
            try:
                with open(STATS_FILE, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading stats: {e}")
                return self.initialize_stats()
        return self.initialize_stats()
    
    def initialize_stats(self) -> Dict[str, Any]:
        """Initialize statistics"""
        return {
            "timestamp": int(time.time()),
            "discoveries": {
                "total": 0,
                "latest": 0
            },
            "filtered": {
                "total_passed": 0,
                "pass_rate": 0
            },
            "verified": {
                "total_passed": 0,
                "pass_rate": 0
            },
            "social_verified": {
                "total_passed": 0,
                "pass_rate": 0
            }
        }
    
    def save_stats(self):
        """Save statistics to file"""
        try:
            self.stats["timestamp"] = int(time.time())
            with open(STATS_FILE, 'w') as f:
                json.dump(self.stats, f, indent=2)
            logger.info(f"Saved pipeline stats to {STATS_FILE}")
        except Exception as e:
            logger.error(f"Error saving stats: {e}")
    
    def update_keep_alive(self):
        """Update the keep-alive file with current timestamp"""
        try:
            with open(KEEP_ALIVE_FILE, 'w') as f:
                f.write(str(time.time()))
        except Exception as e:
            logger.error(f"Error updating keep-alive: {e}")
    
    async def run_discovery(self) -> List[Dict[str, Any]]:
        """Run token discovery with optimized components"""
        logger.info("Starting optimized token discovery...")
        
        try:
            # Use our optimized discovery module
            async with self.discovery as discovery:
                discovered_tokens = await discovery.discover_new_tokens(force_refresh=True)
                
            new_count = len(discovered_tokens) if discovered_tokens else 0
            
            # Make sure stats structure is correct
            if "discoveries" not in self.stats:
                self.stats["discoveries"] = {
                    "total": 0,
                    "latest": 0
                }
                
            # Update stats
            self.stats["discoveries"]["total"] += new_count
            self.stats["discoveries"]["latest"] = new_count
            self.save_stats()
            
            # Save discovered tokens to file
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file = os.path.join(DATA_DIR, f"discovered_tokens_{timestamp}.json")
            
            try:
                with open(TOKENS_FILE, 'w') as f:
                    json.dump(discovered_tokens, f, indent=2)
                # Keep a timestamped copy for backup
                with open(backup_file, 'w') as f:
                    json.dump(discovered_tokens, f, indent=2)
                # Update latest tokens file
                with open(LATEST_TOKENS_FILE, 'w') as f:
                    json.dump(discovered_tokens, f, indent=2)
                logger.info(f"Saved {new_count} discovered tokens to {TOKENS_FILE}")
            except Exception as e:
                logger.error(f"Error saving discovered tokens: {e}")
            
            return discovered_tokens
            
        except Exception as e:
            logger.error(f"Error in token discovery: {e}")
            return []
    
    async def run_filtering(self) -> List[Dict[str, Any]]:
        """Run token filtering process"""
        logger.info("Starting token filtering...")
        
        try:
            # Load discovered tokens
            if not os.path.exists(TOKENS_FILE):
                logger.warning(f"No discovered tokens file found at {TOKENS_FILE}")
                return []
            
            with open(TOKENS_FILE, 'r') as f:
                discovered_tokens = json.load(f)
            
            # Apply filtering
            filtered_tokens = self.token_filter.filter_tokens(discovered_tokens)
            
            # Update stats
            if "filtered" not in self.stats:
                self.stats["filtered"] = {
                    "total_passed": 0,
                    "pass_rate": 0
                }
                
            if len(discovered_tokens) > 0:
                pass_rate = round((len(filtered_tokens) / len(discovered_tokens)) * 100)
            else:
                pass_rate = 0
            
            self.stats["filtered"]["total_passed"] = len(filtered_tokens)
            self.stats["filtered"]["pass_rate"] = pass_rate
            self.save_stats()
            
            # Save filtered tokens
            with open(FILTERED_FILE, 'w') as f:
                json.dump(filtered_tokens, f, indent=2)
            logger.info(f"Saved {len(filtered_tokens)} filtered tokens to {FILTERED_FILE}")
            
            return filtered_tokens
            
        except Exception as e:
            logger.error(f"Error in token filtering: {e}")
            return []
    
    async def run_security_verification(self) -> List[Dict[str, Any]]:
        """Run security verification with optimized verifier"""
        logger.info("Starting optimized security verification...")
        
        try:
            # Load filtered tokens
            if not os.path.exists(FILTERED_FILE):
                logger.warning(f"No filtered tokens file found at {FILTERED_FILE}")
                return []
            
            with open(FILTERED_FILE, 'r') as f:
                filtered_tokens = json.load(f)
                
            # Apply security verification with optimized verifier
            async with self.security_verifier as verifier:
                verified_tokens = await verifier.verify_tokens(filtered_tokens)
            
            # Update stats
            if "verified" not in self.stats:
                self.stats["verified"] = {
                    "total_passed": 0,
                    "pass_rate": 0
                }
                
            if len(filtered_tokens) > 0:
                pass_rate = round((len(verified_tokens) / len(filtered_tokens)) * 100)
            else:
                pass_rate = 0
            
            self.stats["verified"]["total_passed"] = len(verified_tokens)
            self.stats["verified"]["pass_rate"] = pass_rate
            self.save_stats()
            
            # Save verified tokens
            with open(VERIFIED_FILE, 'w') as f:
                json.dump(verified_tokens, f, indent=2)
            logger.info(f"Saved {len(verified_tokens)} security verified tokens to {VERIFIED_FILE}")
            
            return verified_tokens
            
        except Exception as e:
            logger.error(f"Error in security verification: {e}")
            return []
    
    async def run_social_verification(self) -> List[Dict[str, Any]]:
        """Run social verification process"""
        logger.info("Starting social verification...")
        
        try:
            # Load security verified tokens
            if not os.path.exists(VERIFIED_FILE):
                logger.warning(f"No verified tokens file found at {VERIFIED_FILE}")
                return []
            
            with open(VERIFIED_FILE, 'r') as f:
                verified_tokens = json.load(f)
                
            # Apply social verification
            social_verified_tokens = await self.social_verifier.verify_tokens(verified_tokens)
            
            # Update stats
            if "social_verified" not in self.stats:
                self.stats["social_verified"] = {
                    "total_passed": 0,
                    "pass_rate": 0
                }
                
            if len(verified_tokens) > 0:
                pass_rate = round((len(social_verified_tokens) / len(verified_tokens)) * 100)
            else:
                pass_rate = 0
            
            self.stats["social_verified"]["total_passed"] = len(social_verified_tokens)
            self.stats["social_verified"]["pass_rate"] = pass_rate
            self.save_stats()
            
            # Save social verified tokens
            with open(SOCIAL_VERIFIED_FILE, 'w') as f:
                json.dump(social_verified_tokens, f, indent=2)
            logger.info(f"Saved {len(social_verified_tokens)} social verified tokens to {SOCIAL_VERIFIED_FILE}")
            
            return social_verified_tokens
            
        except Exception as e:
            logger.error(f"Error in social verification: {e}")
            return []
    
    async def run_verification_pipeline(self):
        """Run the full verification pipeline"""
        logger.info("Starting verification pipeline...")
        
        # Step 1: Filter tokens
        filtered_tokens = await self.run_filtering()
        
        # Check if we have tokens to verify
        if not filtered_tokens:
            logger.warning("No filtered tokens to verify")
            return
            
        # Step 2: Security verification
        verified_tokens = await self.run_security_verification()
        
        # Check if we have tokens for social verification
        if not verified_tokens:
            logger.warning("No security verified tokens for social verification")
            return
            
        # Step 3: Social verification
        social_verified_tokens = await self.run_social_verification()
        
        # Log completion
        if social_verified_tokens:
            logger.info(f"Verification pipeline complete with {len(social_verified_tokens)} socially verified tokens")
        else:
            logger.info("Verification pipeline complete with no tokens passing all checks")
    
    async def main_loop(self):
        """Main pipeline loop"""
        logger.info("Starting optimized pipeline main loop")
        
        while self.running:
            try:
                current_time = time.time()
                
                # Update keep-alive
                if current_time - self.last_keep_alive_time >= self.keep_alive_interval:
                    self.update_keep_alive()
                    self.last_keep_alive_time = current_time
                
                # Check if it's time to run discovery
                if current_time - self.last_discovery_time >= self.discovery_interval:
                    logger.info("Running scheduled token discovery")
                    await self.run_discovery()
                    self.last_discovery_time = current_time
                
                # Check if it's time to run verification
                if current_time - self.last_verification_time >= self.verification_interval:
                    logger.info("Running scheduled verification pipeline")
                    await self.run_verification_pipeline()
                    self.last_verification_time = current_time
                
                # Sleep for a short time to avoid CPU hogging
                await asyncio.sleep(10)
                
            except Exception as e:
                logger.error(f"Error in main loop: {e}")
                await asyncio.sleep(30)  # Sleep longer on error
    
    def stop(self):
        """Stop the pipeline"""
        logger.info("Stopping optimized pipeline")
        self.running = False
    
    def cleanup(self):
        """Clean up resources"""
        logger.info("Cleaning up resources")
        try:
            if hasattr(self, 'token_registry') and hasattr(self.token_registry, 'close'):
                self.token_registry.close()
                
            # Remove PID file
            if os.path.exists(PID_FILE):
                os.remove(PID_FILE)
                
        except Exception as e:
            logger.error(f"Error in cleanup: {e}")

def signal_handler(sig, frame):
    """Handle termination signals"""
    logger.info(f"Received signal {sig}, exiting...")
    if hasattr(signal_handler, 'pipeline'):
        signal_handler.pipeline.stop()
    sys.exit(0)

async def main():
    """Main function"""
    # Save PID
    try:
        with open(PID_FILE, 'w') as f:
            f.write(str(os.getpid()))
        logger.info(f"Saved PID {os.getpid()} to {PID_FILE}")
    except Exception as e:
        logger.error(f"Error saving PID: {e}")
    
    # Create and run pipeline
    pipeline = OptimizedTokenDiscoveryPipeline()
    
    # Store pipeline in signal handler
    signal_handler.pipeline = pipeline
    
    # Register cleanup on exit
    atexit.register(pipeline.cleanup)
    
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Log startup
    logger.info("=" * 80)
    logger.info("Starting Optimized Continuous Pipeline")
    logger.info("This process runs the token discovery pipeline with optimized components")
    logger.info("=" * 80)
    
    # Run the main loop
    await pipeline.main_loop()

if __name__ == "__main__":
    asyncio.run(main())