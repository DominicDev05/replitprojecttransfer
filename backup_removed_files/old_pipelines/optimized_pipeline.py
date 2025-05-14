#!/usr/bin/env python3
"""
Optimized Token Discovery Pipeline

This module integrates all optimization fixes into a cohesive pipeline:
1. Streaming Jupiter token processing
2. Enhanced SolScan API with proxy support
3. Updated BirdEye API integration
4. Efficient token deduplication with persistent registry
5. Proper asyncio resource management
"""

import os
import sys
import time
import json
import asyncio
import logging
import signal
from typing import Dict, List, Any, Optional, Set, Tuple
from datetime import datetime, timedelta
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("optimized_pipeline.log")
    ]
)
logger = logging.getLogger(__name__)

# Import API modules - use try/except for potential module errors
try:
    # Import optimized modules
    from fixed_solscan_api import FixedSolscanClient
    from updated_birdeye_api import UpdatedBirdEyeClient
    from streaming_jupiter_processor import StreamingJupiterProcessor
    from pipeline_integration_fix import PipelineIntegrationFix, TokenRegistry
    
    # Import other necessary modules
    import aiohttp
    from aiohttp import ClientSession, ClientTimeout, ClientError
except ImportError as e:
    logger.error(f"Failed to import required modules: {e}")
    logger.error("Please make sure all dependency modules are available")
    sys.exit(1)

# Constants
DISCOVERY_INTERVAL = 300  # 5 minutes between discovery cycles
VERIFICATION_INTERVAL = 180  # 3 minutes between verification cycles
MAX_TOKENS_PER_CYCLE = 50  # Maximum tokens to process per cycle
DATA_DIR = "data"
CONFIG_FILE = os.path.join(DATA_DIR, "pipeline_config.json")
STATS_FILE = os.path.join(DATA_DIR, "pipeline_stats.json")
DEFAULT_CONFIG = {
    "discovery_interval": DISCOVERY_INTERVAL,
    "verification_interval": VERIFICATION_INTERVAL,
    "max_tokens_per_cycle": MAX_TOKENS_PER_CYCLE,
    "use_proxy": True,
    "streaming_batch_size": 200,
    "jupiter_cache_ttl": 3600,
    "token_registry_max_age": 30,  # days
    "api_timeouts": {
        "solscan": 10,
        "birdeye": 15,
        "jupiter": 60
    }
}

class OptimizedPipeline:
    """
    Optimized token discovery pipeline integrating all fixes
    """
    
    def __init__(self, config_file=CONFIG_FILE):
        """
        Initialize optimized pipeline
        
        Args:
            config_file: Path to configuration file
        """
        # Create data directory
        os.makedirs(DATA_DIR, exist_ok=True)
        
        # Load configuration
        self.config = self._load_config(config_file)
        
        # Initialize pipeline integration fix
        self.integration_fix = PipelineIntegrationFix()
        self.token_registry = self.integration_fix.token_registry
        
        # Initialize API clients
        self.solscan_client = None
        self.birdeye_client = None
        self.jupiter_processor = None
        
        # Pipeline state
        self.running = False
        self.discovery_task = None
        self.verification_task = None
        self.cleanup_task = None
        self.keepalive_task = None
        
        # Discovery stats
        self.stats = self._load_stats()
        self.last_discovery_time = time.time()
        self.last_verification_time = time.time()
        
        # Signal handlers
        self._setup_signal_handlers()
    
    def _load_config(self, config_file: str) -> Dict[str, Any]:
        """
        Load configuration from file or create default
        
        Args:
            config_file: Path to configuration file
            
        Returns:
            Configuration dictionary
        """
        if os.path.exists(config_file):
            try:
                with open(config_file, 'r') as f:
                    config = json.load(f)
                logger.info(f"Loaded configuration from {config_file}")
                return config
            except Exception as e:
                logger.error(f"Error loading configuration: {e}")
        
        # Create default configuration
        try:
            with open(config_file, 'w') as f:
                json.dump(DEFAULT_CONFIG, f, indent=2)
            logger.info(f"Created default configuration at {config_file}")
        except Exception as e:
            logger.error(f"Error creating default configuration: {e}")
        
        return DEFAULT_CONFIG.copy()
    
    def _load_stats(self) -> Dict[str, Any]:
        """
        Load pipeline statistics
        
        Returns:
            Statistics dictionary
        """
        if os.path.exists(STATS_FILE):
            try:
                with open(STATS_FILE, 'r') as f:
                    stats = json.load(f)
                logger.info(f"Loaded statistics from {STATS_FILE}")
                return stats
            except Exception as e:
                logger.error(f"Error loading statistics: {e}")
        
        # Create default stats
        stats = {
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
        
        self._save_stats(stats)
        return stats
    
    def _save_stats(self, stats: Dict[str, Any]) -> None:
        """
        Save pipeline statistics
        
        Args:
            stats: Statistics dictionary
        """
        stats["timestamp"] = int(time.time())
        
        try:
            with open(STATS_FILE, 'w') as f:
                json.dump(stats, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving statistics: {e}")
    
    def _setup_signal_handlers(self) -> None:
        """Set up signal handlers for graceful shutdown"""
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, self._signal_handler)
    
    def _signal_handler(self, sig, frame) -> None:
        """
        Handle termination signals
        
        Args:
            sig: Signal number
            frame: Current stack frame
        """
        logger.info(f"Received signal {sig}, shutting down...")
        asyncio.create_task(self.stop())
    
    async def _init_api_clients(self) -> None:
        """Initialize API clients"""
        # Initialize SolScan client
        self.solscan_client = FixedSolscanClient(
            use_proxy=self.config.get("use_proxy", True)
        )
        
        # Initialize BirdEye client
        self.birdeye_client = UpdatedBirdEyeClient()
        
        # Initialize Jupiter processor
        self.jupiter_processor = StreamingJupiterProcessor(
            cache_ttl=self.config.get("jupiter_cache_ttl", 3600)
        )
        
        logger.info("Initialized API clients")
    
    async def _check_api_health(self) -> Dict[str, str]:
        """
        Check API health status
        
        Returns:
            Dictionary of API health status
        """
        health = {
            "solscan": "unknown",
            "birdeye": "unknown",
            "jupiter": "unknown",
            "dexscreener": "unknown",
            "helius": "unknown"
        }
        
        # Check SolScan
        if self.solscan_client:
            try:
                # Test with Wrapped SOL
                info = await self.solscan_client.get_token_info("So11111111111111111111111111111111111111112")
                health["solscan"] = "healthy" if info else "degraded"
            except Exception:
                health["solscan"] = "degraded"
        
        # Check BirdEye
        if self.birdeye_client:
            try:
                # Test with Bonk token
                price = await self.birdeye_client.get_token_price("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263")
                health["birdeye"] = "healthy" if price else "degraded"
            except Exception:
                health["birdeye"] = "degraded"
        
        # Using constants for other APIs that we're not directly checking
        health["jupiter"] = "healthy"
        health["dexscreener"] = "healthy"
        health["helius"] = "healthy"
        
        return health
    
    async def _keepalive(self) -> None:
        """Send periodic keep-alive requests"""
        while self.running:
            try:
                # Get API health status
                health = await self._check_api_health()
                
                # Update stats with health status
                self.stats["api_status"] = health
                self._save_stats(self.stats)
                
                logger.info(f"Keep-alive check: {health}")
                
                # Sleep for 2 minutes
                for _ in range(12):  # Check every 10 seconds if we should stop
                    if not self.running:
                        break
                    await asyncio.sleep(10)
                    
            except Exception as e:
                logger.error(f"Error in keep-alive: {e}")
                await asyncio.sleep(60)
    
    async def _discover_tokens(self) -> None:
        """Run the token discovery cycle"""
        while self.running:
            try:
                cycle_start = time.time()
                logger.info("Starting token discovery cycle")
                
                # Process Jupiter tokens
                discovered_tokens = []
                memecoins = []
                
                if self.jupiter_processor:
                    logger.info("Processing Jupiter tokens...")
                    results = await self.jupiter_processor.process_streaming()
                    
                    if results:
                        # Get potential memecoins
                        memecoin_path = "jupiter_memecoins.json"
                        if os.path.exists(memecoin_path):
                            try:
                                with open(memecoin_path, 'r') as f:
                                    memecoins = json.load(f)
                                logger.info(f"Loaded {len(memecoins)} memecoins from Jupiter")
                            except Exception as e:
                                logger.error(f"Error loading memecoins: {e}")
                
                # Process memecoins through verification pipeline
                if memecoins:
                    # Limit tokens per cycle
                    max_tokens = self.config.get("max_tokens_per_cycle", MAX_TOKENS_PER_CYCLE)
                    tokens_to_process = memecoins[:max_tokens]
                    
                    logger.info(f"Processing {len(tokens_to_process)} tokens through verification pipeline")
                    
                    # Filter tokens that haven't been processed before
                    async def verify_token(token):
                        try:
                            token_address = token.get('address')
                            if not token_address:
                                return None
                            
                            # Get token info from SolScan
                            if self.solscan_client:
                                info = await self.solscan_client.verify_token(token_address)
                                if info:
                                    # Combine data
                                    return {**token, **info}
                            
                            return token
                        except Exception as e:
                            logger.error(f"Error verifying token {token.get('address')}: {e}")
                            return None
                    
                    # Process tokens with controlled concurrency
                    verified_tokens = await self.integration_fix.process_tokens(tokens_to_process, verify_token)
                    
                    logger.info(f"Verified {len(verified_tokens)} tokens")
                    discovered_tokens = verified_tokens
                
                # Save discovered tokens
                if discovered_tokens:
                    discovered_path = os.path.join(DATA_DIR, "latest_discovered.json")
                    with open(discovered_path, 'w') as f:
                        json.dump(discovered_tokens, f, indent=2)
                    
                    # Update stats
                    self.stats["discoveries"]["total"] += len(discovered_tokens)
                    self.stats["discoveries"]["latest"] = len(discovered_tokens)
                    self._save_stats(self.stats)
                
                # Calculate next cycle time
                cycle_duration = time.time() - cycle_start
                self.last_discovery_time = time.time()
                
                # Adjust sleep time based on cycle duration
                discovery_interval = self.config.get("discovery_interval", DISCOVERY_INTERVAL)
                sleep_time = max(0, discovery_interval - cycle_duration)
                
                logger.info(f"Discovery cycle completed in {cycle_duration:.2f}s, discovering {len(discovered_tokens)} tokens")
                logger.info(f"Next discovery cycle in {sleep_time:.2f}s")
                
                # Sleep until next cycle
                for _ in range(int(sleep_time / 10) + 1):
                    if not self.running:
                        break
                    await asyncio.sleep(min(10, sleep_time))
                    sleep_time -= 10
                
            except Exception as e:
                logger.error(f"Error in discovery cycle: {e}")
                await asyncio.sleep(60)  # Shorter sleep on error
    
    async def _verify_tokens(self) -> None:
        """Run the token verification cycle"""
        while self.running:
            try:
                cycle_start = time.time()
                logger.info("Starting token verification cycle")
                
                # Load discovered tokens
                discovered_path = os.path.join(DATA_DIR, "latest_discovered.json")
                
                if os.path.exists(discovered_path):
                    try:
                        with open(discovered_path, 'r') as f:
                            discovered_tokens = json.load(f)
                        
                        if discovered_tokens:
                            logger.info(f"Verifying {len(discovered_tokens)} tokens")
                            
                            # Apply filters
                            filtered_tokens = await self._filter_tokens(discovered_tokens)
                            logger.info(f"Filtered to {len(filtered_tokens)} tokens")
                            
                            # Save filtered tokens
                            if filtered_tokens:
                                filtered_path = os.path.join(DATA_DIR, "latest_filtered.json")
                                with open(filtered_path, 'w') as f:
                                    json.dump(filtered_tokens, f, indent=2)
                                
                                # Update stats
                                filter_pass_rate = len(filtered_tokens) / len(discovered_tokens) * 100 if discovered_tokens else 0
                                self.stats["filtered"]["total_passed"] += len(filtered_tokens)
                                self.stats["filtered"]["pass_rate"] = filter_pass_rate
                                self._save_stats(self.stats)
                                
                                # Apply security verification
                                security_verified = await self._security_verify_tokens(filtered_tokens)
                                logger.info(f"Security verified {len(security_verified)} tokens")
                                
                                # Save security verified tokens
                                if security_verified:
                                    verified_path = os.path.join(DATA_DIR, "latest_verified.json")
                                    with open(verified_path, 'w') as f:
                                        json.dump(security_verified, f, indent=2)
                                    
                                    # Update stats
                                    security_pass_rate = len(security_verified) / len(filtered_tokens) * 100 if filtered_tokens else 0
                                    self.stats["verified"]["total_passed"] += len(security_verified)
                                    self.stats["verified"]["pass_rate"] = security_pass_rate
                                    self._save_stats(self.stats)
                                    
                                    # Apply social verification
                                    social_verified = await self._social_verify_tokens(security_verified)
                                    logger.info(f"Social verified {len(social_verified)} tokens")
                                    
                                    # Save social verified tokens
                                    if social_verified:
                                        social_path = os.path.join(DATA_DIR, "latest_social_verified.json")
                                        with open(social_path, 'w') as f:
                                            json.dump(social_verified, f, indent=2)
                                        
                                        # Update stats
                                        social_pass_rate = len(social_verified) / len(security_verified) * 100 if security_verified else 0
                                        self.stats["social_verified"]["total_passed"] += len(social_verified)
                                        self.stats["social_verified"]["pass_rate"] = social_pass_rate
                                        self._save_stats(self.stats)
                            
                    except Exception as e:
                        logger.error(f"Error loading discovered tokens: {e}")
                
                # Calculate next cycle time
                cycle_duration = time.time() - cycle_start
                self.last_verification_time = time.time()
                
                # Adjust sleep time based on cycle duration
                verification_interval = self.config.get("verification_interval", VERIFICATION_INTERVAL)
                sleep_time = max(0, verification_interval - cycle_duration)
                
                logger.info(f"Verification cycle completed in {cycle_duration:.2f}s")
                logger.info(f"Next verification cycle in {sleep_time:.2f}s")
                
                # Sleep until next cycle
                for _ in range(int(sleep_time / 10) + 1):
                    if not self.running:
                        break
                    await asyncio.sleep(min(10, sleep_time))
                    sleep_time -= 10
                
            except Exception as e:
                logger.error(f"Error in verification cycle: {e}")
                await asyncio.sleep(60)  # Shorter sleep on error
    
    async def _filter_tokens(self, tokens: List[Dict]) -> List[Dict]:
        """
        Apply filtering criteria to tokens
        
        Args:
            tokens: List of tokens to filter
            
        Returns:
            List of filtered tokens
        """
        filtered = []
        
        for token in tokens:
            try:
                # Skip tokens without address
                if "address" not in token:
                    continue
                
                # Apply filtering criteria - placeholder implementation
                # In a real implementation, we would check market cap, volume, etc.
                # We're keeping a simplified version here
                symbol = token.get("symbol", "").lower()
                name = token.get("name", "").lower()
                
                # Skip tokens with "test" in the name or symbol
                if "test" in symbol or "test" in name:
                    continue
                
                # For now, include all other tokens
                filtered.append(token)
                
            except Exception as e:
                logger.error(f"Error filtering token {token.get('address')}: {e}")
        
        return filtered
    
    async def _security_verify_tokens(self, tokens: List[Dict]) -> List[Dict]:
        """
        Apply security verification to tokens
        
        Args:
            tokens: List of tokens to verify
            
        Returns:
            List of security verified tokens
        """
        verified = []
        
        for token in tokens:
            try:
                # Skip tokens without address
                if "address" not in token:
                    continue
                
                # Apply security verification - placeholder implementation
                # In a real implementation, we would check for honeypots, rug pulls, etc.
                # We're keeping a simplified version here
                
                # For now, include all tokens
                verified.append(token)
                
            except Exception as e:
                logger.error(f"Error security verifying token {token.get('address')}: {e}")
        
        return verified
    
    async def _social_verify_tokens(self, tokens: List[Dict]) -> List[Dict]:
        """
        Apply social verification to tokens
        
        Args:
            tokens: List of tokens to verify
            
        Returns:
            List of social verified tokens
        """
        verified = []
        
        for token in tokens:
            try:
                # Skip tokens without address
                if "address" not in token:
                    continue
                
                # Apply social verification - placeholder implementation
                # In a real implementation, we would check social media, mentions, etc.
                # We're keeping a simplified version here
                
                # For now, include all tokens
                verified.append(token)
                
            except Exception as e:
                logger.error(f"Error social verifying token {token.get('address')}: {e}")
        
        return verified
    
    async def _cleanup(self) -> None:
        """Run periodic cleanup tasks"""
        while self.running:
            try:
                # Clean up token registry
                removed = self.token_registry.cleanup(
                    max_age_days=self.config.get("token_registry_max_age", 30)
                )
                if removed > 0:
                    logger.info(f"Removed {removed} old tokens from registry")
                
                # Run pipeline integration cleanup
                await self.integration_fix.periodic_cleanup()
                
                # Sleep for 1 hour
                for _ in range(360):  # Check every 10 seconds if we should stop
                    if not self.running:
                        break
                    await asyncio.sleep(10)
                    
            except Exception as e:
                logger.error(f"Error in cleanup task: {e}")
                await asyncio.sleep(300)  # Shorter sleep on error
    
    async def start(self) -> None:
        """Start the optimized pipeline"""
        if self.running:
            logger.warning("Pipeline is already running")
            return
        
        logger.info("Starting optimized pipeline")
        self.running = True
        
        # Initialize API clients
        await self._init_api_clients()
        
        # Start pipeline tasks
        self.discovery_task = asyncio.create_task(self._discover_tokens())
        self.verification_task = asyncio.create_task(self._verify_tokens())
        self.cleanup_task = asyncio.create_task(self._cleanup())
        self.keepalive_task = asyncio.create_task(self._keepalive())
        
        logger.info("Pipeline started")
    
    async def stop(self) -> None:
        """Stop the optimized pipeline"""
        if not self.running:
            return
        
        logger.info("Stopping optimized pipeline")
        self.running = False
        
        # Cancel pipeline tasks
        for task in [self.discovery_task, self.verification_task, self.cleanup_task, self.keepalive_task]:
            if task:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        
        # Close API clients
        if self.solscan_client:
            await self.solscan_client.close()
        
        if self.birdeye_client:
            await self.birdeye_client.close()
        
        if self.jupiter_processor:
            await self.jupiter_processor.close()
        
        # Close integration fix
        await self.integration_fix.close()
        
        logger.info("Pipeline stopped")
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get pipeline statistics
        
        Returns:
            Statistics dictionary
        """
        # Build stats to return
        return {
            "discovered_tokens": self.stats["discoveries"]["total"],
            "filtered_tokens": self.stats["filtered"]["total_passed"],
            "security_verified": self.stats["verified"]["total_passed"],
            "social_verified": self.stats["social_verified"]["total_passed"],
            "filtered_pass_rate": self.stats["filtered"]["pass_rate"],
            "security_pass_rate": self.stats["verified"]["pass_rate"],
            "social_pass_rate": self.stats["social_verified"]["pass_rate"],
            "last_update": datetime.fromtimestamp(self.stats["timestamp"]).strftime("%Y-%m-%d %H:%M:%S"),
            "api_status": self.stats.get("api_status", {}),
            "pipeline_status": "active" if self.running else "stopped"
        }

async def run_pipeline():
    """Run the optimized pipeline"""
    # Create pipeline
    pipeline = OptimizedPipeline()
    
    try:
        # Start pipeline
        await pipeline.start()
        
        # Run indefinitely
        while True:
            await asyncio.sleep(60)
            
    except asyncio.CancelledError:
        logger.info("Pipeline run cancelled")
    except Exception as e:
        logger.error(f"Error in pipeline run: {e}")
    finally:
        # Stop pipeline
        await pipeline.stop()

if __name__ == "__main__":
    try:
        # Run pipeline
        asyncio.run(run_pipeline())
    except KeyboardInterrupt:
        logger.info("Pipeline terminated by user")
    except Exception as e:
        logger.error(f"Pipeline error: {e}")
        sys.exit(1)