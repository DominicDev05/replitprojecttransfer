"""
Pipeline Integration

This module integrates the enhanced token discovery system with the main pipeline.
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
from typing import List, Dict, Any, Set

# Import our enhanced discovery components
from enhanced_token_discovery import EnhancedTokenDiscovery
from enhanced_discovery_adapter import EnhancedDiscoveryAdapter
from token_filter import TokenFilter
from security_verification import SecurityVerifier
from social_verification import SocialVerifier
from api_cache import ApiHealthMonitor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("integrated_pipeline.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("pipeline_integration")

# Constants
DATA_DIR = "data"
TOKENS_FILE = os.path.join(DATA_DIR, "discovered_tokens.json")
FILTERED_FILE = os.path.join(DATA_DIR, "filtered_tokens.json")
VERIFIED_FILE = os.path.join(DATA_DIR, "verified_tokens.json")
SOCIAL_VERIFIED_FILE = os.path.join(DATA_DIR, "social_verified_tokens.json")
STATS_FILE = os.path.join(DATA_DIR, "pipeline_stats.json")
PID_FILE = "pipeline.pid"
KEEP_ALIVE_FILE = "last_active.txt"

# Ensure data directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs("token_cache", exist_ok=True)
os.makedirs("logs", exist_ok=True)

class IntegratedPipeline:
    """
    Integrated pipeline that combines our enhanced discovery with the existing verification system
    """
    def __init__(self):
        # Initialize components
        self.discovery_adapter = EnhancedDiscoveryAdapter()
        self.token_filter = TokenFilter()
        self.security_verifier = SecurityVerifier()
        self.social_verifier = SocialVerifier()
        self.health_monitor = ApiHealthMonitor()
        
        # Load or initialize stats
        self.stats = self.load_stats()
        
        # Setup signal handlers
        signal.signal(signal.SIGTERM, self.handle_signal)
        signal.signal(signal.SIGINT, self.handle_signal)
        
        # Set run flag
        self.running = True
        self.write_pid()
        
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
        logger.info("Starting enhanced discovery process")
        
        try:
            # Use enhanced discovery to find tokens - adjusted for more frequent runs
            max_tokens = 15  # Reduced from 30 to 15 since we're scanning more frequently
            
            # Get the current time
            current_time = int(time.time())
            
            # Check if it's time for a more extensive search (every 10 minutes)
            is_extensive_search = current_time % 600 < 60
            
            if is_extensive_search:
                logger.info("Running extensive search (every 10 minutes)")
                max_tokens = 25
            else:
                logger.info("Running regular quick search")
            
            discovered_tokens = await self.discovery_adapter.discover_tokens(max_tokens=max_tokens)
            
            # Update stats
            self.stats["discoveries"]["latest"] = len(discovered_tokens)
            self.stats["discoveries"]["total"] += len(discovered_tokens)
            
            logger.info(f"Enhanced discovery complete: found {len(discovered_tokens)} new tokens")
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
            filtered_tokens = self.token_filter.filter_tokens(tokens)
            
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
            # Apply security verification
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
        logger.info("Starting full pipeline run with enhanced discovery")
        self.update_keepalive()
        start_time = time.time()
        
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
            
            elapsed = time.time() - start_time
            logger.info(f"Full pipeline run complete in {elapsed:.2f}s")
            logger.info(f"Results: {len(discovered_tokens)} discovered, {len(filtered_tokens)} filtered, " +
                       f"{len(verified_tokens)} security verified, {len(social_verified_tokens)} social verified")
            
            return social_verified_tokens
        except Exception as e:
            logger.error(f"Error in full pipeline run: {e}")
            traceback.print_exc()
            return []
    
    async def run_continuous(self):
        """Run the pipeline continuously"""
        logger.info("Starting continuous pipeline with enhanced discovery")
        
        discovery_interval = 60  # 1 minute between discovery runs
        
        while self.running:
            try:
                # Run one full pipeline iteration
                await self.run_full_pipeline()
                
                # Wait for next run
                logger.info(f"Waiting {discovery_interval} seconds until next run")
                
                # Use a loop with short sleeps to check for termination
                for _ in range(discovery_interval // 5):
                    if not self.running:
                        break
                    await asyncio.sleep(5)
                    self.update_keepalive()
            except Exception as e:
                logger.error(f"Error in continuous pipeline: {e}")
                traceback.print_exc()
                await asyncio.sleep(30)  # Wait 30 seconds before retrying
    
    async def close(self):
        """Clean up resources"""
        try:
            await self.discovery_adapter.close()
            logger.info("Pipeline resources closed")
        except Exception as e:
            logger.error(f"Error closing resources: {e}")

async def main():
    """Main entry point"""
    logger.info("Starting integrated pipeline with enhanced discovery")
    
    pipeline = IntegratedPipeline()
    
    try:
        # Run the pipeline continuously
        await pipeline.run_continuous()
    except Exception as e:
        logger.error(f"Unhandled exception in main: {e}")
        traceback.print_exc()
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