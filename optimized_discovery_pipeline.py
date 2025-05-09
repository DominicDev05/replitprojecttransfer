"""
Optimized Token Discovery Pipeline

This improved pipeline uses the enhanced token discovery system to discover high-quality tokens
while maintaining the same strict filtering criteria. It's designed to find more tokens that
will pass our filters by using more targeted discovery strategies.
"""

import os
import sys
import json
import time
import logging
import asyncio
import signal
import traceback
from datetime import datetime
from typing import List, Dict, Any, Tuple, Optional

# Import our components
from enhanced_discovery_adapter import EnhancedDiscoveryAdapter
from token_filter import TokenFilter, filter_tokens
from security_verification import SecurityVerifier
from social_verification import SocialVerifier
from api_cache import ApiHealthMonitor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("optimized_pipeline.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("optimized_pipeline")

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

class OptimizedDiscoveryPipeline:
    """
    Optimized token discovery pipeline that uses our enhanced discovery system
    """
    def __init__(self):
        # Initialize components
        self.discovery = EnhancedDiscoveryAdapter()
        self.token_filter = TokenFilter()
        self.security_verifier = SecurityVerifier()
        self.social_verifier = SocialVerifier()
        self.health_monitor = ApiHealthMonitor()
        
        # Load or initialize stats
        self.stats = self.load_stats()
        
        # Load configuration
        self.config = self.load_config()
        
        # Setup signal handlers
        signal.signal(signal.SIGTERM, self.handle_signal)
        signal.signal(signal.SIGINT, self.handle_signal)
        
        # Set run flag
        self.running = True
        self.write_pid()
        
    def load_config(self) -> Dict[str, Any]:
        """Load pipeline configuration"""
        default_config = {
            "discovery_interval": 900,  # 15 minutes
            "tokens_per_run": 30,
            "filter_criteria": {
                "min_market_cap": 70000,
                "max_market_cap": 11000000,
                "min_volume": 10000,
                "min_liquidity": 25000,
                "max_age_hours": 72
            },
            "security_thresholds": {
                "max_top_holder_pct": 35,
                "min_holders": 10
            },
            "api_fallback_chain": ["dexscreener", "jupiter", "helius", "birdeye"]
        }
        
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, 'r') as f:
                    loaded_config = json.load(f)
                    
                    # Merge configs, keeping defaults if keys are missing
                    for key, value in loaded_config.items():
                        if key in default_config and isinstance(value, dict) and isinstance(default_config[key], dict):
                            # For nested dicts, merge individually
                            default_config[key].update(value)
                        else:
                            default_config[key] = value
                            
                    logger.info(f"Loaded configuration from {CONFIG_FILE}")
            else:
                # Create default config file
                with open(CONFIG_FILE, 'w') as f:
                    json.dump(default_config, f, indent=2)
                    logger.info(f"Created default configuration at {CONFIG_FILE}")
        except Exception as e:
            logger.error(f"Error loading configuration: {e}")
        
        return default_config
    
    def load_stats(self) -> Dict[str, Any]:
        """Load pipeline statistics"""
        default_stats = {
            "timestamp": int(time.time()),
            "discoveries": {"total": 0, "latest": 0},
            "filtered": {"total_passed": 0, "pass_rate": 0},
            "verified": {"total_passed": 0, "pass_rate": 0},
            "social_verified": {"total_passed": 0, "pass_rate": 0}
        }
        
        try:
            if os.path.exists(STATS_FILE):
                with open(STATS_FILE, 'r') as f:
                    loaded_stats = json.load(f)
                    default_stats.update(loaded_stats)
                    logger.info(f"Loaded statistics from {STATS_FILE}")
        except Exception as e:
            logger.error(f"Error loading statistics: {e}")
        
        return default_stats
    
    def save_stats(self):
        """Save pipeline statistics"""
        try:
            with open(STATS_FILE, 'w') as f:
                json.dump(self.stats, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving statistics: {e}")
    
    def write_pid(self):
        """Write process ID to file"""
        try:
            with open(PID_FILE, 'w') as f:
                f.write(str(os.getpid()))
        except Exception as e:
            logger.error(f"Error writing PID file: {e}")
    
    def update_keepalive(self):
        """Update the keepalive timestamp file"""
        try:
            with open(KEEP_ALIVE_FILE, 'w') as f:
                f.write(datetime.now().isoformat())
        except Exception as e:
            logger.error(f"Error updating keepalive: {e}")
    
    def handle_signal(self, signum, frame):
        """Handle termination signals"""
        logger.info(f"Received signal {signum}, shutting down")
        self.running = False
    
    async def run_discovery(self) -> List[Dict[str, Any]]:
        """Run token discovery process"""
        logger.info("Starting discovery process")
        tokens_per_run = self.config.get("tokens_per_run", 30)
        
        try:
            # Use enhanced discovery to find high-quality tokens
            discovered_tokens = await self.discovery.discover_tokens(max_tokens=tokens_per_run)
            
            # Update stats
            self.stats["discoveries"]["latest"] = len(discovered_tokens)
            self.stats["discoveries"]["total"] += len(discovered_tokens)
            
            logger.info(f"Discovery complete: found {len(discovered_tokens)} new tokens")
            return discovered_tokens
        except Exception as e:
            logger.error(f"Error in discovery process: {e}")
            return []
    
    async def run_filter(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Run token filtering process"""
        if not tokens:
            logger.info("No tokens to filter")
            return []
            
        logger.info(f"Filtering {len(tokens)} tokens")
        
        try:
            # Apply filtering with our criteria
            filter_criteria = self.config.get("filter_criteria", {})
            filtered_tokens = filter_tokens(
                tokens,
                min_market_cap=filter_criteria.get("min_market_cap", 70000),
                max_market_cap=filter_criteria.get("max_market_cap", 11000000),
                min_volume=filter_criteria.get("min_volume", 10000),
                min_liquidity=filter_criteria.get("min_liquidity", 25000),
                max_age_hours=filter_criteria.get("max_age_hours", 72)
            )
            
            # Update stats
            if tokens:
                pass_rate = (len(filtered_tokens) / len(tokens)) * 100
            else:
                pass_rate = 0
                
            self.stats["filtered"]["total_passed"] += len(filtered_tokens)
            self.stats["filtered"]["pass_rate"] = pass_rate
            
            # Save filtered tokens
            self.save_tokens(filtered_tokens, FILTERED_FILE)
            
            logger.info(f"Filtering complete: {len(filtered_tokens)} passed ({pass_rate:.1f}% pass rate)")
            return filtered_tokens
        except Exception as e:
            logger.error(f"Error in filter process: {e}")
            return []
    
    async def run_security_verification(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Run security verification process"""
        if not tokens:
            logger.info("No tokens to security verify")
            return []
            
        logger.info(f"Security verifying {len(tokens)} tokens")
        
        try:
            # Apply security verification with our thresholds
            security_thresholds = self.config.get("security_thresholds", {})
            verified_tokens = await self.security_verifier.verify_tokens(tokens)
            
            # Update stats
            if tokens:
                pass_rate = (len(verified_tokens) / len(tokens)) * 100
            else:
                pass_rate = 0
                
            self.stats["verified"]["total_passed"] += len(verified_tokens)
            self.stats["verified"]["pass_rate"] = pass_rate
            
            # Save verified tokens
            self.save_tokens(verified_tokens, VERIFIED_FILE)
            
            logger.info(f"Security verification complete: {len(verified_tokens)} passed ({pass_rate:.1f}% pass rate)")
            return verified_tokens
        except Exception as e:
            logger.error(f"Error in security verification process: {e}")
            traceback.print_exc()
            return []
    
    async def run_social_verification(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Run social verification process"""
        if not tokens:
            logger.info("No tokens to social verify")
            return []
            
        logger.info(f"Social verifying {len(tokens)} tokens")
        
        try:
            # Apply social verification
            social_verified_tokens = await self.social_verifier.verify_tokens(tokens)
            
            # Update stats
            if tokens:
                pass_rate = (len(social_verified_tokens) / len(tokens)) * 100
            else:
                pass_rate = 0
                
            self.stats["social_verified"]["total_passed"] += len(social_verified_tokens)
            self.stats["social_verified"]["pass_rate"] = pass_rate
            
            # Save social verified tokens
            self.save_tokens(social_verified_tokens, SOCIAL_VERIFIED_FILE)
            
            logger.info(f"Social verification complete: {len(social_verified_tokens)} passed ({pass_rate:.1f}% pass rate)")
            return social_verified_tokens
        except Exception as e:
            logger.error(f"Error in social verification process: {e}")
            return []
    
    def save_tokens(self, tokens: List[Dict[str, Any]], filepath: str):
        """Save tokens to a file"""
        try:
            with open(filepath, 'w') as f:
                json.dump(tokens, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving tokens to {filepath}: {e}")
    
    async def run_full_pipeline(self):
        """Run the full pipeline once"""
        logger.info("Starting full pipeline run")
        self.update_keepalive()
        
        try:
            # Run discovery
            discovered_tokens = await self.run_discovery()
            
            # Run filter
            filtered_tokens = await self.run_filter(discovered_tokens)
            
            # Run security verification
            verified_tokens = await self.run_security_verification(filtered_tokens)
            
            # Run social verification
            social_verified_tokens = await self.run_social_verification(verified_tokens)
            
            # Update timestamp
            self.stats["timestamp"] = int(time.time())
            
            # Save stats
            self.save_stats()
            
            logger.info("Full pipeline run complete")
            logger.info(f"Results: {len(discovered_tokens)} discovered, {len(filtered_tokens)} filtered, " +
                       f"{len(verified_tokens)} security verified, {len(social_verified_tokens)} social verified")
            
            return social_verified_tokens
        except Exception as e:
            logger.error(f"Error in full pipeline run: {e}")
            return []
    
    async def run_continuous(self):
        """Run the pipeline continuously"""
        logger.info("Starting continuous pipeline")
        
        while self.running:
            try:
                # Run one full pipeline iteration
                await self.run_full_pipeline()
                
                # Wait for next run
                discovery_interval = self.config.get("discovery_interval", 900)  # Default: 15 minutes
                logger.info(f"Waiting {discovery_interval} seconds until next run")
                
                # Use a loop with short sleeps to check for termination
                for _ in range(discovery_interval // 10):
                    if not self.running:
                        break
                    await asyncio.sleep(10)
                    self.update_keepalive()
            except Exception as e:
                logger.error(f"Error in continuous pipeline: {e}")
                await asyncio.sleep(60)  # Wait a minute before retrying
    
    async def close(self):
        """Clean up resources"""
        try:
            await self.discovery.close()
            logger.info("Pipeline resources closed")
        except Exception as e:
            logger.error(f"Error closing resources: {e}")

async def main():
    """Main entry point"""
    pipeline = OptimizedDiscoveryPipeline()
    
    try:
        # Run the pipeline continuously
        await pipeline.run_continuous()
    except Exception as e:
        logger.error(f"Unhandled exception in main: {e}")
    finally:
        await pipeline.close()

if __name__ == "__main__":
    # Set up asyncio
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Pipeline stopped by keyboard interrupt")
    except Exception as e:
        logger.error(f"Unhandled exception: {e}")
        traceback.print_exc()