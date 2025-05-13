#!/usr/bin/env python3
"""
Monitored Pipeline Runner

This script runs the token discovery pipeline with API health monitoring to ensure 24/7 operation.
It automatically handles API failures and uses the most reliable APIs at any given time.
"""

import os
import sys
import time
import json
import signal
import asyncio
import logging
import argparse
import subprocess
from datetime import datetime
from typing import Dict, List, Optional, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("monitored_pipeline.log")
    ]
)
logger = logging.getLogger(__name__)

# Import our API health checker
try:
    from api_health_checker import ApiHealthChecker, ApiStatus
    HAVE_HEALTH_CHECKER = True
except ImportError:
    HAVE_HEALTH_CHECKER = False
    logger.warning("API health checker not available, will run without monitoring")

# Import enhanced clients
try:
    from enhanced_birdeye_fixed import EnhancedBirdEyeClient
    HAVE_ENHANCED_BIRDEYE = True
except ImportError:
    HAVE_ENHANCED_BIRDEYE = False
    logger.warning("Enhanced BirdEye client not available")

try:
    from enhanced_dexscreener_api import EnhancedDexScreenerClient
    HAVE_ENHANCED_DEXSCREENER = True
except ImportError:
    HAVE_ENHANCED_DEXSCREENER = False
    logger.warning("Enhanced DexScreener client not available")

# Constants
DEFAULT_DISCOVERY_INTERVAL = 0  # Run immediately after previous cycle completes
MAX_TOKENS = 500  # Increase maximum tokens to discover
API_CHECK_INTERVAL = 300  # 5 minutes between API health checks
PIPELINE_STATUS_FILE = "pipeline_status.json"
DISCOVERY_RESULTS_FILE = "discovered_tokens.json"

class MonitoredPipelineRunner:
    """
    Pipeline runner with API health monitoring
    
    This class runs the token discovery pipeline with health monitoring to ensure
    continuous operation even when some APIs are experiencing issues.
    """
    
    def __init__(self):
        """Initialize the monitored pipeline runner"""
        # Set up health checker if available
        self.health_checker = ApiHealthChecker() if HAVE_HEALTH_CHECKER else None
        
        # Initialize clients
        birdeye_api_key = os.environ.get("BIRDEYE_API_KEY")
        self.birdeye_client = EnhancedBirdEyeClient(api_key=birdeye_api_key) if HAVE_ENHANCED_BIRDEYE else None
        self.dexscreener_client = EnhancedDexScreenerClient() if HAVE_ENHANCED_DEXSCREENER else None
        
        # Pipeline state
        self.running = False
        self.last_discovery_time = 0
        self.last_api_check_time = 0
        self.discovery_count = 0
        self.successful_discoveries = 0
        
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
                        self.last_api_check_time = state_data.get("last_api_check_time", 0)
                        self.discovery_count = state_data.get("discovery_count", 0)
                        self.successful_discoveries = state_data.get("successful_discoveries", 0)
                        
                        logger.info("Loaded pipeline state from file")
                        logger.info(f"Last discovery: {datetime.fromtimestamp(self.last_discovery_time).strftime('%Y-%m-%d %H:%M:%S')}")
                        logger.info(f"Discovery count: {self.discovery_count} (successful: {self.successful_discoveries})")
        except Exception as e:
            logger.error(f"Error loading pipeline state: {e}")
    
    def _save_state(self):
        """Save current pipeline state to file"""
        try:
            state_data = {
                "last_discovery_time": self.last_discovery_time,
                "last_api_check_time": self.last_api_check_time,
                "discovery_count": self.discovery_count,
                "successful_discoveries": self.successful_discoveries,
                "last_updated": int(time.time())
            }
            
            with open(PIPELINE_STATUS_FILE, "w") as f:
                json.dump(state_data, f, indent=2)
                
            logger.debug("Saved pipeline state to file")
        except Exception as e:
            logger.error(f"Error saving pipeline state: {e}")
    
    def _save_discovery_results(self, tokens):
        """
        Save discovery results to file
        
        Parameters:
        - tokens: List of discovered tokens
        """
        try:
            # Generate a timestamped filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"discovered_tokens_{timestamp}.json"
            
            # Save to timestamped file
            with open(filename, "w") as f:
                json.dump(tokens, f, indent=2)
                
            logger.info(f"Saved {len(tokens)} discovered tokens to {filename}")
            
            # Also save to standard output file
            with open(DISCOVERY_RESULTS_FILE, "w") as f:
                json.dump(tokens, f, indent=2)
            
            # Save to dashboard data files
            os.makedirs("data", exist_ok=True)
            
            # Save latest discovered tokens for dashboard
            with open("data/latest_discovered.json", "w") as f:
                json.dump(tokens, f, indent=2)
            
            # Process the tokens through the simplified pipeline
            # Simple filtering based on market cap
            filtered_tokens = [t for t in tokens if float(t.get("fdv", 0)) >= 100000 and float(t.get("fdv", 0)) <= 11000000]
            logger.info(f"Filter passed: {len(filtered_tokens)}/{len(tokens)} tokens (basic filter)")
            with open("data/latest_filtered.json", "w") as f:
                json.dump(filtered_tokens, f, indent=2)
            
            # Schedule the full pipeline processing as a separate task
            logger.info("Scheduling full pipeline processing for discovered tokens")
            
            # Create a script to run the pipeline asynchronously
            pipeline_script = """
import asyncio
import json
import logging
import sys
import time
from typing import List, Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("pipeline_processing.log")
    ]
)
logger = logging.getLogger("pipeline_processing")

async def process_pipeline():
    try:
        logger.info("Starting full pipeline processing")
        
        # Load discovered tokens
        with open("data/latest_discovered.json", "r") as f:
            tokens = json.load(f)
        
        if not tokens:
            logger.warning("No tokens to process")
            return
            
        # Import pipeline components
        from token_filter import filter_tokens
        from social_verification import verify_batch_social_signals
        
        # Define custom security verification function
        async def verify_batch_tokens_custom(token_addresses):
            # Custom batch security verification using the available verify_token function
            try:
                from security_verification import SecurityVerifier
                
                # Initialize the verifier
                verifier = SecurityVerifier()
                
                results = {}
                for address in token_addresses:
                    try:
                        # Verify each token individually
                        token_result = await verifier.verify_token(address)
                        
                        # Determine if passed based on security score
                        security_score = token_result.get("security_score", 0)
                        passed = security_score >= 70  # Assume pass threshold is 70
                        
                        # Store the result in expected format
                        results[address] = {
                            "passed": passed,
                            "security_score": security_score,
                            "details": token_result
                        }
                    except Exception as e:
                        logger.warning(f"Error verifying token {address}: {e}")
                        results[address] = {"passed": False, "security_score": 0, "error": str(e)}
                
                return results
            except Exception as e:
                logger.error(f"Error in batch security verification: {e}")
                return {}
        
        # Step 1: Apply filters
        logger.info(f"Applying filters to {len(tokens)} discovered tokens")
        # Note: filter_tokens is not an async function, so we don't use await here
        filtered_tokens = filter_tokens(tokens)
        logger.info(f"Filter passed: {len(filtered_tokens)}/{len(tokens)} tokens")
        with open("data/latest_filtered.json", "w") as f:
            json.dump(filtered_tokens, f, indent=2)
        
        if not filtered_tokens:
            logger.warning("No tokens passed filtering")
            with open("data/latest_verified.json", "w") as f:
                json.dump([], f, indent=2)
            with open("data/latest_social_verified.json", "w") as f:
                json.dump([], f, indent=2)
            return
        
        # Step 2: Security verification
        logger.info(f"Performing security verification on {len(filtered_tokens)} tokens")
        token_addresses = [t["address"] for t in filtered_tokens if "address" in t]
        security_results = await verify_batch_tokens_custom(token_addresses)
        
        # Extract tokens that passed security verification
        security_verified = []
        for token in filtered_tokens:
            if token.get("address") in security_results and security_results[token.get("address")].get("passed", False):
                security_verified.append(token)
        
        logger.info(f"Security verification passed: {len(security_verified)}/{len(filtered_tokens)} tokens")
        with open("data/latest_verified.json", "w") as f:
            json.dump(security_verified, f, indent=2)
        
        if not security_verified:
            logger.warning("No tokens passed security verification")
            with open("data/latest_social_verified.json", "w") as f:
                json.dump([], f, indent=2)
            return
        
        # Step 3: Social verification
        logger.info(f"Performing social verification on {len(security_verified)} tokens")
        social_results = await verify_batch_social_signals(security_verified)
        
        # Extract tokens that passed social verification
        social_verified = []
        for token in security_verified:
            if token.get("address") in social_results and social_results[token.get("address")].get("passed", False):
                social_data = social_results[token.get("address")]
                # Add social data to token
                token["social_score"] = social_data.get("score", 0)
                token["twitter_score"] = social_data.get("twitter_score", 0)
                token["telegram_score"] = social_data.get("telegram_score", 0)
                social_verified.append(token)
        
        logger.info(f"Social verification passed: {len(social_verified)}/{len(security_verified)} tokens")
        with open("data/latest_social_verified.json", "w") as f:
            json.dump(social_verified, f, indent=2)
        
        # Update discovery stats
        stats = {
            "timestamp": int(time.time()),
            "discoveries": {
                "total": len(tokens),
                "latest": len(tokens)
            },
            "filtered": {
                "total_passed": len(filtered_tokens),
                "pass_rate": round(len(filtered_tokens) / len(tokens) * 100) if tokens else 0,
            },
            "verified": {
                "total_passed": len(security_verified),
                "pass_rate": round(len(security_verified) / len(filtered_tokens) * 100) if filtered_tokens else 0,
            },
            "social_verified": {
                "total_passed": len(social_verified),
                "pass_rate": round(len(social_verified) / len(security_verified) * 100) if security_verified else 0,
            }
        }
        with open("data/discovery_stats.json", "w") as f:
            json.dump(stats, f, indent=2)
            
        logger.info("Full pipeline processing completed successfully")
    except Exception as e:
        logger.error(f"Error during pipeline processing: {e}")
        logger.exception("Details:")

if __name__ == "__main__":
    asyncio.run(process_pipeline())
"""
            
            # Write script to file
            with open("run_pipeline_processing.py", "w") as f:
                f.write(pipeline_script)
            
            # Execute the script in a separate process
            import subprocess
            subprocess.Popen(["python", "run_pipeline_processing.py"])
            
            # Create placeholder results for now
            security_verified = []
            social_verified = []
            
            # For dashboard display, directly count the tokens in the latest files
            discovered_count = 0
            filtered_count = 0
            security_verified_count = 0
            social_verified_count = 0
            
            # Count tokens from latest discovery files
            try:
                if os.path.exists("data/latest_discovered.json"):
                    with open("data/latest_discovered.json", "r") as f:
                        discovered_data = json.load(f)
                        discovered_count = len(discovered_data)
                
                if os.path.exists("data/latest_filtered.json"):
                    with open("data/latest_filtered.json", "r") as f:
                        filtered_data = json.load(f)
                        filtered_count = len(filtered_data)
                
                if os.path.exists("data/latest_verified.json"):
                    with open("data/latest_verified.json", "r") as f:
                        verified_data = json.load(f)
                        security_verified_count = len(verified_data)
                
                if os.path.exists("data/latest_social_verified.json"):
                    with open("data/latest_social_verified.json", "r") as f:
                        social_data = json.load(f)
                        social_verified_count = len(social_data)
            except Exception as e:
                logger.error(f"Error counting tokens from files: {e}")
            
            # Update discovery stats with real data from files
            stats = {
                "timestamp": int(time.time()),
                "discoveries": {
                    "total": discovered_count,
                    "latest": discovered_count
                },
                "filtered": {
                    "total_passed": filtered_count,
                    "pass_rate": round(filtered_count / discovered_count * 100) if discovered_count else 0,
                },
                "verified": {
                    "total_passed": security_verified_count,
                    "pass_rate": round(security_verified_count / filtered_count * 100) if filtered_count else 0,
                },
                "social_verified": {
                    "total_passed": social_verified_count,
                    "pass_rate": round(social_verified_count / security_verified_count * 100) if security_verified_count else 0,
                }
            }
            with open("data/discovery_stats.json", "w") as f:
                json.dump(stats, f, indent=2)
            logger.info(f"Updated discovery stats with file-based counts: {stats}")
                
            logger.info(f"Updated dashboard data files with {len(tokens)} tokens")
            logger.info(f"Also saved to {DISCOVERY_RESULTS_FILE}")
        except Exception as e:
            logger.error(f"Error saving discovery results: {e}")
    
    def _get_preferred_discovery_source(self):
        """
        Get the preferred source for token discovery based on API health
        
        Returns:
        - Name of the preferred discovery source
        """
        if not self.health_checker:
            # Default to DexScreener if available (more reliable for discovery)
            return "dexscreener" if HAVE_ENHANCED_DEXSCREENER else "birdeye"
        
        # Check API health status
        birdeye_status = self.health_checker.get_status("birdeye")
        dexscreener_status = self.health_checker.get_status("dexscreener")
        
        # UPDATED: Changed priority to prefer DexScreener for discovery
        # New priority order: DexScreener > BirdEye
        # This is based on our testing where DexScreener proved more reliable for token discovery
        
        # Prefer healthy APIs
        if dexscreener_status == ApiStatus.HEALTHY and HAVE_ENHANCED_DEXSCREENER:
            return "dexscreener"
        elif birdeye_status == ApiStatus.HEALTHY and HAVE_ENHANCED_BIRDEYE:
            return "birdeye"
        
        # If no API is healthy, try degraded ones
        if dexscreener_status == ApiStatus.DEGRADED and HAVE_ENHANCED_DEXSCREENER:
            return "dexscreener"
        elif birdeye_status == ApiStatus.DEGRADED and HAVE_ENHANCED_BIRDEYE:
            return "birdeye"
        
        # Default to DexScreener if available, otherwise BirdEye
        return "dexscreener" if HAVE_ENHANCED_DEXSCREENER else "birdeye"
    
    async def check_apis(self):
        """Check API health"""
        if not self.health_checker:
            logger.warning("Health checker not available, skipping API health check")
            return
        
        # Check if it's time for an API health check
        current_time = time.time()
        if current_time - self.last_api_check_time < API_CHECK_INTERVAL:
            logger.debug("Skipping API health check, not due yet")
            return
        
        logger.info("Running API health check...")
        
        # Check all APIs
        await self.health_checker.check_all_apis()
        
        # Update last check time
        self.last_api_check_time = current_time
        self._save_state()
    
    async def discover_tokens_with_birdeye(self):
        """
        Discover tokens using the BirdEye API
        
        Returns:
        - List of discovered tokens
        """
        if not self.birdeye_client:
            logger.error("BirdEye client not initialized")
            return []
        
        logger.info("Discovering tokens with BirdEye API...")
        
        try:
            # Get recent tokens
            tokens = await self.birdeye_client.get_recent_tokens(max_age_hours=48, max_tokens=MAX_TOKENS)
            
            if tokens and len(tokens) > 0:
                logger.info(f"Successfully discovered {len(tokens)} tokens with BirdEye")
                
                # Update API health if checker is available
                if self.health_checker:
                    self.health_checker.update_status("birdeye", True)
                
                return tokens
            else:
                logger.warning("BirdEye API returned no tokens")
                
                # Update API health if checker is available
                if self.health_checker:
                    self.health_checker.update_status("birdeye", False)
                
                return []
        except Exception as e:
            logger.error(f"Error discovering tokens with BirdEye: {e}")
            
            # Update API health if checker is available
            if self.health_checker:
                self.health_checker.update_status("birdeye", False)
            
            return []
    
    async def discover_tokens_with_dexscreener(self):
        """
        Discover tokens using the DexScreener API
        
        Returns:
        - List of discovered tokens
        """
        if not self.dexscreener_client:
            logger.error("DexScreener client not initialized")
            return []
        
        logger.info("Discovering tokens with DexScreener API...")
        
        try:
            # Discover new tokens
            tokens = await self.dexscreener_client.discover_new_tokens(max_tokens=MAX_TOKENS)
            
            if tokens and len(tokens) > 0:
                logger.info(f"Successfully discovered {len(tokens)} tokens with DexScreener")
                
                # Update API health if checker is available
                if self.health_checker:
                    self.health_checker.update_status("dexscreener", True)
                
                return tokens
            else:
                logger.warning("DexScreener API returned no tokens")
                
                # Update API health if checker is available
                if self.health_checker:
                    self.health_checker.update_status("dexscreener", False)
                
                return []
        except Exception as e:
            logger.error(f"Error discovering tokens with DexScreener: {e}")
            
            # Update API health if checker is available
            if self.health_checker:
                self.health_checker.update_status("dexscreener", False)
            
            return []
    
    async def discover_tokens(self):
        """
        Discover tokens using the best available source
        
        Returns:
        - List of discovered tokens
        """
        # Increment discovery count
        self.discovery_count += 1
        
        # Determine the best source for discovery
        preferred_source = self._get_preferred_discovery_source()
        logger.info(f"Using {preferred_source} as preferred discovery source")
        
        # Try preferred source first
        tokens = []
        if preferred_source == "birdeye":
            tokens = await self.discover_tokens_with_birdeye()
            
            # If birdeye fails, try dexscreener as fallback
            if (not tokens or len(tokens) == 0) and HAVE_ENHANCED_DEXSCREENER:
                logger.warning("BirdEye discovery failed, trying DexScreener fallback")
                tokens = await self.discover_tokens_with_dexscreener()
        else:
            tokens = await self.discover_tokens_with_dexscreener()
            
            # If dexscreener fails, try birdeye as fallback
            if (not tokens or len(tokens) == 0) and HAVE_ENHANCED_BIRDEYE:
                logger.warning("DexScreener discovery failed, trying BirdEye fallback")
                tokens = await self.discover_tokens_with_birdeye()
        
        # Update state
        self.last_discovery_time = int(time.time())
        if tokens and len(tokens) > 0:
            self.successful_discoveries += 1
            self._save_discovery_results(tokens)
        
        self._save_state()
        
        return tokens
    
    async def run_pipeline(self, interval=DEFAULT_DISCOVERY_INTERVAL):
        """
        Run the discovery pipeline continuously
        
        Parameters:
        - interval: Time between discovery runs in seconds
        """
        logger.info(f"Starting monitored pipeline (interval: {interval}s)")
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
                # Check API health
                await self.check_apis()
                
                # Get current time
                current_time = time.time()
                
                # Check if manual trigger file exists
                trigger_file = "trigger_discovery.flag"
                manual_trigger = False
                
                if os.path.exists(trigger_file):
                    try:
                        # Check how old the trigger file is
                        trigger_time = os.path.getmtime(trigger_file)
                        trigger_age = current_time - trigger_time
                        
                        # Only consider triggers less than 5 minutes old
                        if trigger_age < 300:
                            logger.info(f"Manual discovery trigger detected (created {trigger_age:.1f}s ago)")
                            manual_trigger = True
                        else:
                            logger.warning(f"Ignoring stale trigger file (created {trigger_age:.1f}s ago)")
                        
                        # Remove the trigger file
                        os.remove(trigger_file)
                        logger.info(f"Removed trigger file: {trigger_file}")
                    except Exception as e:
                        logger.error(f"Error processing trigger file: {e}")
                
                # Check if it's time for a discovery run or manual trigger
                time_since_last_discovery = current_time - self.last_discovery_time
                
                if manual_trigger or time_since_last_discovery >= interval:
                    if manual_trigger:
                        logger.info(f"Starting manually triggered discovery run #{self.discovery_count + 1}")
                    else:
                        logger.info(f"Starting scheduled discovery run #{self.discovery_count + 1}")
                    tokens = await self.discover_tokens()
                    
                    logger.info(f"Discovery run completed, found {len(tokens) if tokens else 0} tokens")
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
    runner = MonitoredPipelineRunner()
    
    if one_time:
        logger.info("Running one-time discovery")
        await runner.discover_tokens()
    else:
        logger.info("Starting continuous pipeline")
        await runner.run_pipeline(interval=interval)


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Monitored Pipeline Runner")
    parser.add_argument("--once", action="store_true", help="Run a single discovery and exit")
    parser.add_argument("--interval", type=int, default=DEFAULT_DISCOVERY_INTERVAL, 
                      help=f"Interval between discovery runs in seconds (default: {DEFAULT_DISCOVERY_INTERVAL})")
    args = parser.parse_args()
    
    asyncio.run(run_pipeline(interval=args.interval, one_time=args.once))


if __name__ == "__main__":
    main()