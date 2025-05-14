#!/usr/bin/env python3
"""
Enhanced Unified Solana Memecoin Discovery Pipeline

This updated pipeline dramatically improves token discovery rate and quality by:
1. Adding Jupiter API integration for high-volume token discovery
2. Implementing intelligent pre-filtering for higher quality candidates
3. Using true parallel processing with asyncio for maximum throughput
4. Adding enhanced metadata enrichment and age detection
5. Implementing token relevance scoring for better quality control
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

# Import metrics tracking
try:
    from discovery_metrics import metrics
except ImportError:
    # Create a dummy metrics object if the module is not available
    class DummyMetrics:
        def record_tokens_discovered(self, count): pass
        def record_tokens_filtered(self, count): pass
        def record_tokens_security_verified(self, count): pass
        def record_tokens_social_verified(self, count): pass
        def record_api_call(self, api, success): pass
    metrics = DummyMetrics()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("enhanced_pipeline.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# Import required modules - note we use the new modules
try:
    # Use our original components
    from token_filter import TokenFilter
    from social_verification import SocialVerifier, verify_token_social
    from optimized_security_verification import OptimizedSecurityVerifier
    from api_cache import ApiHealthMonitor
    from pipeline_integration_fix import TokenRegistry
    
    # Import our NEW components
    from jupiter_discovery import JupiterTokenDiscovery
    from pipeline_integration_improved import PipelineIntegrator
    from quality_prefilter import TokenQualityFilter
except ImportError as e:
    logger.error(f"Error importing required modules: {e}")
    logger.error("Make sure all required modules are installed")
    sys.exit(1)

# Constants
DATA_DIR = "data"
TOKENS_FILE = os.path.join(DATA_DIR, "discovered_tokens.json")
LATEST_TOKENS_FILE = os.path.join(DATA_DIR, "latest_discovered.json")
FILTERED_TOKENS_FILE = os.path.join(DATA_DIR, "filtered_tokens.json")
LATEST_FILTERED_FILE = os.path.join(DATA_DIR, "latest_filtered.json")
VERIFIED_TOKENS_FILE = os.path.join(DATA_DIR, "verified_tokens.json")
LATEST_VERIFIED_FILE = os.path.join(DATA_DIR, "latest_verified.json")
SOCIAL_VERIFIED_FILE = os.path.join(DATA_DIR, "social_verified_tokens.json")
LATEST_SOCIAL_FILE = os.path.join(DATA_DIR, "latest_social_verified.json")
STATS_FILE = os.path.join(DATA_DIR, "pipeline_stats.json")
HEALTH_FILE = os.path.join(DATA_DIR, "api_health.json")
KEEP_ALIVE_FILE = os.path.join(DATA_DIR, "pipeline_heartbeat.txt")

# Make sure the data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

class EnhancedPipeline:
    """
    Enhanced token discovery pipeline with Jupiter integration
    and intelligent filtering for maximum discovery rate
    """
    
    def __init__(self):
        """Initialize enhanced pipeline"""
        logger.info("Initializing enhanced token discovery pipeline")
        
        # Initialize components
        self.jupiter_discovery = JupiterTokenDiscovery()
        self.pipeline_integrator = PipelineIntegrator()
        self.quality_filter = TokenQualityFilter()
        self.token_filter = TokenFilter()
        self.security_verifier = OptimizedSecurityVerifier()
        self.social_verifier = SocialVerifier()
        self.health_monitor = ApiHealthMonitor()
        
        # Registry for token deduplication
        # Important! Set RESET_TOKEN_REGISTRY=true to start fresh
        reset_registry = os.environ.get("RESET_TOKEN_REGISTRY", "").lower() == "true"
        self.token_registry = TokenRegistry(reset_cache=reset_registry)
        
        if reset_registry:
            logger.warning("Token registry reset requested via environment variable")
            # Reset the discovered tokens file as well
            if os.path.exists(TOKENS_FILE):
                try:
                    os.rename(TOKENS_FILE, f"{TOKENS_FILE}.bak")
                    logger.info(f"Backed up {TOKENS_FILE} to {TOKENS_FILE}.bak")
                except Exception as e:
                    logger.error(f"Error backing up {TOKENS_FILE}: {e}")
        
        # Interval settings (in seconds)
        self.discovery_interval = int(os.environ.get("DISCOVERY_INTERVAL", "900"))  # More frequent: 15 min
        self.verification_interval = int(os.environ.get("VERIFICATION_INTERVAL", "1200"))  # 20 min
        self.health_check_interval = int(os.environ.get("HEALTH_CHECK_INTERVAL", "300"))  # 5 min
        
        # Load or initialize stats
        self.stats = self._load_stats()
        
        # Shutdown flag
        self.should_exit = False
        
        # Register signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._handle_shutdown)
        signal.signal(signal.SIGTERM, self._handle_shutdown)
        atexit.register(self._shutdown)
    
    def _handle_shutdown(self, signum, frame):
        """Handle shutdown signal"""
        logger.info(f"Received signal {signum}, preparing for shutdown")
        self.should_exit = True
    
    def _shutdown(self):
        """Perform cleanup on shutdown"""
        logger.info("Shutting down pipeline...")
        
        # Save final stats
        if hasattr(self, 'stats'):
            self.save_stats()
        
        # Close sessions
        if hasattr(self, 'jupiter_discovery'):
            asyncio.run(self.jupiter_discovery.close())
    
    def _load_stats(self) -> Dict[str, Any]:
        """Load statistics from file or initialize new stats"""
        try:
            if os.path.exists(STATS_FILE):
                with open(STATS_FILE, 'r') as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Error loading stats: {e}")
        
        # Default stats
        return {
            "timestamp": int(time.time()),
            "run_count": 0,
            "start_time": time.time(),
            "last_updated": time.time(),
            "uptime_seconds": 0,
            "total_discovered": 0,
            "total_filtered": 0,
            "total_security_verified": 0,
            "total_social_verified": 0,
            "api_success_counts": {
                "birdeye": {"success": 0, "failure": 0},
                "dexscreener": {"success": 0, "failure": 0},
                "jupiter": {"success": 0, "failure": 0},
                "solscan": {"success": 0, "failure": 0}
            },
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
            # Update timestamp and uptime
            self.stats["timestamp"] = int(time.time())
            self.stats["last_updated"] = time.time()
            self.stats["uptime_seconds"] = time.time() - self.stats["start_time"]
            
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
    
    async def update_api_health(self):
        """Update API health status"""
        try:
            # Check Jupiter API health
            jupiter_healthy = await JupiterTokenDiscovery.test_jupiter_endpoint()
            self.stats["api_success_counts"]["jupiter"]["success"] += 1 if jupiter_healthy else 0
            self.stats["api_success_counts"]["jupiter"]["failure"] += 0 if jupiter_healthy else 1
            
            # Let the health monitor check other APIs
            self.health_monitor.start_monitoring()
            
            health_status = {
                "jupiter": "healthy" if jupiter_healthy else "degraded",
                "birdeye": self.health_monitor.get_health_status("birdeye"),
                "dexscreener": self.health_monitor.get_health_status("dexscreener"),
                "solscan": self.health_monitor.get_health_status("solscan"),
                "helius": "unknown"  # To be implemented
            }
            
            logger.info(f"Updated API health status: {health_status}")
            
            try:
                with open(HEALTH_FILE, 'w') as f:
                    json.dump(health_status, f, indent=2)
            except Exception as e:
                logger.error(f"Error saving health status: {e}")
                
            return health_status
        except Exception as e:
            logger.error(f"Error updating API health: {e}")
            return {}
    
    async def run_discovery(self) -> List[Dict[str, Any]]:
        """Run token discovery with enhanced components"""
        logger.info("Starting enhanced token discovery cycle...")
        start_time = time.time()
        
        try:
            # Use our new pipeline integrator with Jupiter
            discovered_tokens = await self.pipeline_integrator.run_discovery_parallel()
            
            # Apply quality pre-filtering to ensure high-quality candidates
            quality_filtered = self.quality_filter.filter_tokens(discovered_tokens)
            logger.info(f"Quality pre-filter: {len(quality_filtered)}/{len(discovered_tokens)} tokens passed")
            
            # Check quality score to ensure we're finding good tokens
            quality_scores = [t.get('quality_score', 0) for t in quality_filtered if 'quality_score' in t]
            avg_quality = sum(quality_scores) / len(quality_scores) if quality_scores else 0
            logger.info(f"Average quality score: {avg_quality:.1f}")
            
            # Update discovery count
            new_count = len(quality_filtered) if quality_filtered else 0
            
            # Make sure stats structure is correct
            if "discoveries" not in self.stats:
                self.stats["discoveries"] = {
                    "total": 0,
                    "latest": 0
                }
                
            # Update stats
            self.stats["total_discovered"] += new_count
            self.stats["discoveries"]["total"] += new_count
            self.stats["discoveries"]["latest"] = new_count
            self.stats["run_count"] += 1
            self.save_stats()
            
            # Save discovered tokens to file
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file = os.path.join(DATA_DIR, f"discovered_tokens_{timestamp}.json")
            
            try:
                # Save to main file
                with open(TOKENS_FILE, 'w') as f:
                    json.dump(quality_filtered, f, indent=2)
                    
                # Keep a timestamped copy for backup
                with open(backup_file, 'w') as f:
                    json.dump(quality_filtered, f, indent=2)
                    
                # Update latest tokens file
                with open(LATEST_TOKENS_FILE, 'w') as f:
                    json.dump(quality_filtered, f, indent=2)
                    
                logger.info(f"Saved {new_count} discovered tokens to {TOKENS_FILE}")
            except Exception as e:
                logger.error(f"Error saving tokens: {e}")
            
            # Log performance metrics
            duration = time.time() - start_time
            tokens_per_minute = (new_count / duration) * 60
            logger.info(f"Discovery completed in {duration:.2f}s ({tokens_per_minute:.1f} tokens/min)")
            
            return quality_filtered
        except Exception as e:
            logger.error(f"Error in discovery cycle: {e}")
            return []
    
    async def run_verification(self):
        """Run verification pipeline on discovered tokens"""
        logger.info("Starting verification pipeline...")
        
        try:
            # Step 1: Filtering
            logger.info("Starting token filtering...")
            
            try:
                # Load discovered tokens
                if not os.path.exists(TOKENS_FILE):
                    logger.warning(f"No discovered tokens file found at {TOKENS_FILE}")
                    return
                
                with open(TOKENS_FILE, 'r') as f:
                    discovered_tokens = json.load(f)
                
                # Filter tokens
                filtered_tokens = self.token_filter.filter_tokens(discovered_tokens)
                
                # Save filtered tokens
                with open(FILTERED_TOKENS_FILE, 'w') as f:
                    json.dump(filtered_tokens, f, indent=2)
                
                # Update latest filtered tokens
                with open(LATEST_FILTERED_FILE, 'w') as f:
                    json.dump(filtered_tokens, f, indent=2)
                
                # Update stats
                if "filtered" not in self.stats:
                    self.stats["filtered"] = {
                        "total_passed": 0,
                        "pass_rate": 0
                    }
                
                filter_pass_count = len(filtered_tokens)
                self.stats["total_filtered"] += filter_pass_count
                self.stats["filtered"]["total_passed"] += filter_pass_count
                
                # Calculate pass rate
                if len(discovered_tokens) > 0:
                    pass_rate = round((len(filtered_tokens) / len(discovered_tokens)) * 100)
                    self.stats["filtered"]["pass_rate"] = pass_rate
                
                self.save_stats()
                
                logger.info(f"Filtered {len(discovered_tokens)} tokens, {len(filtered_tokens)} passed")
                
                if not filtered_tokens:
                    logger.warning("No filtered tokens to verify")
                    return
            except Exception as e:
                logger.error(f"Error in token filtering: {e}")
                return
            
            # Step 2: Security verification
            logger.info("Starting security verification...")
            
            try:
                # Verify filtered tokens
                verified_tokens = []
                for token in filtered_tokens:
                    is_verified = await self.security_verifier.verify_token(token)
                    if is_verified:
                        verified_tokens.append(token)
                
                # Save verified tokens
                with open(VERIFIED_TOKENS_FILE, 'w') as f:
                    json.dump(verified_tokens, f, indent=2)
                
                # Update latest verified tokens
                with open(LATEST_VERIFIED_FILE, 'w') as f:
                    json.dump(verified_tokens, f, indent=2)
                
                # Update stats
                if "verified" not in self.stats:
                    self.stats["verified"] = {
                        "total_passed": 0,
                        "pass_rate": 0
                    }
                
                verify_pass_count = len(verified_tokens)
                self.stats["total_security_verified"] += verify_pass_count
                self.stats["verified"]["total_passed"] += verify_pass_count
                
                # Calculate pass rate
                if len(filtered_tokens) > 0:
                    pass_rate = round((len(verified_tokens) / len(filtered_tokens)) * 100)
                    self.stats["verified"]["pass_rate"] = pass_rate
                
                self.save_stats()
                
                logger.info(f"Security verified {len(filtered_tokens)} tokens, {len(verified_tokens)} passed")
                
                if not verified_tokens:
                    logger.warning("No security verified tokens for social verification")
                    return
            except Exception as e:
                logger.error(f"Error in security verification: {e}")
                return
            
            # Step 3: Social verification
            logger.info("Starting social verification...")
            
            try:
                # Verify tokens socially
                social_verified_tokens = []
                for token in verified_tokens:
                    # Call the standalone social verification function
                    result = await verify_token_social(token)
                    
                    # Check if token passed verification
                    if result and result.get("passed_social", False):
                        # If it passed, add the enriched token to our results
                        social_verified_tokens.append(token)
                
                # Save socially verified tokens
                with open(SOCIAL_VERIFIED_FILE, 'w') as f:
                    json.dump(social_verified_tokens, f, indent=2)
                
                # Update latest socially verified tokens
                with open(LATEST_SOCIAL_FILE, 'w') as f:
                    json.dump(social_verified_tokens, f, indent=2)
                
                # Update stats
                if "social_verified" not in self.stats:
                    self.stats["social_verified"] = {
                        "total_passed": 0,
                        "pass_rate": 0
                    }
                
                social_pass_count = len(social_verified_tokens)
                self.stats["total_social_verified"] += social_pass_count
                self.stats["social_verified"]["total_passed"] += social_pass_count
                
                # Calculate pass rate
                if len(verified_tokens) > 0:
                    pass_rate = round((len(social_verified_tokens) / len(verified_tokens)) * 100)
                    self.stats["social_verified"]["pass_rate"] = pass_rate
                
                self.save_stats()
                
                logger.info(f"Social verified {len(verified_tokens)} tokens, {len(social_verified_tokens)} passed")
            except Exception as e:
                logger.error(f"Error in social verification: {e}")
        except Exception as e:
            logger.error(f"Error in verification pipeline: {e}")
    
    async def run(self):
        """Run the enhanced pipeline"""
        logger.info("Starting enhanced pipeline")
        
        # First-time API health check
        await self.update_api_health()
        
        # Initialize last run times
        last_discovery_run = 0
        last_verification_run = 0
        last_health_check = 0
        
        # Main loop
        while not self.should_exit:
            # Update keep-alive heartbeat
            self.update_keep_alive()
            
            current_time = time.time()
            
            # Run discovery if interval elapsed
            if current_time - last_discovery_run >= self.discovery_interval:
                try:
                    await self.run_discovery()
                    last_discovery_run = current_time
                except Exception as e:
                    logger.error(f"Error running discovery: {e}")
            
            # Run verification if interval elapsed
            if current_time - last_verification_run >= self.verification_interval:
                try:
                    await self.run_verification()
                    last_verification_run = current_time
                except Exception as e:
                    logger.error(f"Error running verification: {e}")
            
            # Run API health check if interval elapsed
            if current_time - last_health_check >= self.health_check_interval:
                try:
                    await self.update_api_health()
                    last_health_check = current_time
                except Exception as e:
                    logger.error(f"Error updating API health: {e}")
            
            # Sleep briefly to avoid CPU spinning
            await asyncio.sleep(5)


async def main():
    """Main function to run the enhanced pipeline"""
    pipeline = EnhancedPipeline()
    
    try:
        # Run the pipeline
        await pipeline.run()
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as e:
        logger.error(f"Error in main: {e}")
    finally:
        # Ensure cleanup
        if hasattr(pipeline, '_shutdown'):
            pipeline._shutdown()


if __name__ == "__main__":
    # Run the main function
    asyncio.run(main())