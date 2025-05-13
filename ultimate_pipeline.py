#!/usr/bin/env python3
"""
Ultimate Pipeline for Solana Memecoin Discovery

This pipeline represents the culmination of all optimizations, fixes, and improvements
we've developed. It combines the event-driven architecture with enhanced API reliability,
optimized discovery, security verification with GoPlus integration, and advanced signal
generation capabilities.

Key Features:
1. Event-driven architecture with queue-based backpressure management
2. Comprehensive API reliability with circuit breaker pattern
3. Enhanced security verification with GoPlus integration
4. Alternative data sources with fallback mechanisms
5. Optimized memory usage and concurrency
6. Enhanced signal generation and delivery
7. Advanced process management and recovery
"""

import os
import sys
import time
import json
import asyncio
import logging
import traceback
import signal
from datetime import datetime
from typing import Dict, List, Any, Set, Optional, Tuple, Callable

# Set up consistent file paths
DATA_DIR = "data"
STATS_FILE = os.path.join(DATA_DIR, "pipeline_stats.json")
CONFIG_FILE = os.path.join(DATA_DIR, "pipeline_config.json")
REGISTRY_FILE = os.path.join(DATA_DIR, "token_registry.db")
KEEP_ALIVE_FILE = os.path.join(DATA_DIR, "pipeline_keepalive.txt")
SIGNALS_DIR = os.path.join(DATA_DIR, "signals")

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(SIGNALS_DIR, exist_ok=True)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("ultimate_pipeline.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("ultimate_pipeline")

# Import required components
try:
    # API Clients
    from optimized_dex_discovery import OptimizedDexDiscovery
    from enhanced_solscan import EnhancedSolscanClient
    from birdeye_api_v2 import BirdEyeClientV2
    from streaming_jupiter_processor import StreamingJupiterProcessor
    from alt_data_sources import AlternativeDataSources
    
    # Pipeline Components
    from enhanced_security_verification import EnhancedSecurityVerifier
    from social_verification import EnhancedSocialVerifier
    from token_filter import TokenFilter
    from signal_generator import SignalGenerator
    from signal_dispatcher import SignalDispatcher
    from token_registry import TokenRegistry
    from api_health_monitor import ApiHealthMonitor
except ImportError as e:
    logger.error(f"Error importing required modules: {e}")
    logger.error("Make sure all required modules are installed")
    sys.exit(1)

# Queue size constants for backpressure management
MAX_DISCOVERY_QUEUE = 20
MAX_FILTER_QUEUE = 10
MAX_SECURITY_QUEUE = 5
MAX_SOCIAL_QUEUE = 3

# Minimum discovery interval (seconds)
MIN_DISCOVERY_INTERVAL = 5

# Default token selection criteria
DEFAULT_TOKEN_CRITERIA = {
    "max_age_hours": 48,
    "min_liquidity": 50000,  # $50k
    "max_liquidity": 300000,  # $300k
    "min_market_cap": 50000,  # $50k
    "max_market_cap": 10000000,  # $10M
    "min_volume_24h": 500000,  # $500k
}

class UltimatePipeline:
    """
    Ultimate Pipeline that combines all the best components from previous pipelines.
    Uses an event-driven architecture with queue-based backpressure management,
    enhanced API reliability, and comprehensive token verification.
    """
    
    def __init__(self, config_file: str = CONFIG_FILE):
        """
        Initialize the Ultimate Pipeline with the given configuration.
        
        Args:
            config_file: Path to the configuration file
        """
        logger.info("Initializing Ultimate Pipeline")
        
        # Load configuration
        self.config = self._load_config(config_file)
        
        # Initialize API clients
        self.dex_discovery = OptimizedDexDiscovery()
        self.solscan_client = EnhancedSolscanClient()
        self.birdeye_client = BirdEyeClientV2()
        self.jupiter_processor = StreamingJupiterProcessor()
        self.alt_sources = AlternativeDataSources()
        
        # Initialize pipeline components
        self.token_registry = TokenRegistry(REGISTRY_FILE)
        self.token_filter = TokenFilter(
            min_liquidity=self.config["criteria"]["min_liquidity"],
            max_liquidity=self.config["criteria"]["max_liquidity"],
            min_market_cap=self.config["criteria"]["min_market_cap"],
            max_market_cap=self.config["criteria"]["max_market_cap"],
            min_volume_24h=self.config["criteria"]["min_volume_24h"]
        )
        self.security_verifier = EnhancedSecurityVerifier()
        self.social_verifier = EnhancedSocialVerifier()
        self.signal_generator = SignalGenerator()
        self.signal_dispatcher = SignalDispatcher()
        self.api_monitor = ApiHealthMonitor()
        
        # Initialize pipeline queues for event-driven processing
        self.discovery_queue = []  # Newly discovered tokens
        self.filter_queue = []     # Tokens that passed initial filtering
        self.security_queue = []   # Tokens that passed security verification
        self.social_queue = []     # Tokens that passed social verification
        
        # Initialize pipeline state
        self.running = False
        self.shutdown_requested = False
        self.processing_tasks = set()
        self.last_discovery_time = 0
        self.stage_active = {
            "discovery": False,
            "filtering": False,
            "security": False,
            "social": False,
            "signals": False
        }
        
        # Initialize pipeline stats
        self.stats = self._load_stats()
        
        # Register signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)
        
        logger.info("Ultimate Pipeline initialized successfully")
    
    def _load_config(self, config_file: str) -> Dict[str, Any]:
        """
        Load the pipeline configuration from the specified file.
        If the file doesn't exist, create it with default values.
        
        Args:
            config_file: Path to the configuration file
            
        Returns:
            Dict containing the configuration
        """
        default_config = {
            "discovery_interval": 300,  # 5 minutes
            "api_timeouts": {
                "dexscreener": 10,
                "solscan": 15,
                "birdeye": 15,
                "jupiter": 30,
                "goplus": 20
            },
            "max_concurrent_requests": 20,
            "criteria": DEFAULT_TOKEN_CRITERIA,
            "retry_delays": [0.5, 1, 2, 5, 10],
            "cache_ttl": {
                "token_data": 600,     # 10 minutes
                "price_data": 120,     # 2 minutes
                "metadata": 1800,      # 30 minutes
                "trends": 7200,        # 2 hours
                "recent_pairs": 300    # 5 minutes
            }
        }
        
        try:
            if os.path.exists(config_file):
                with open(config_file, "r") as f:
                    config = json.load(f)
                logger.info(f"Loaded configuration from {config_file}")
                
                # Update any missing fields with defaults
                for key, value in default_config.items():
                    if key not in config:
                        config[key] = value
                    elif isinstance(value, dict) and isinstance(config[key], dict):
                        # Recursively update nested dictionaries
                        for nested_key, nested_value in value.items():
                            if nested_key not in config[key]:
                                config[key][nested_key] = nested_value
            else:
                config = default_config
                # Save the default configuration
                with open(config_file, "w") as f:
                    json.dump(config, f, indent=4)
                logger.info(f"Created default configuration at {config_file}")
        except Exception as e:
            logger.error(f"Error loading configuration: {e}")
            logger.info("Using default configuration")
            config = default_config
        
        return config
    
    def _load_stats(self) -> Dict[str, Any]:
        """
        Load existing pipeline statistics.
        
        Returns:
            Dict containing pipeline statistics
        """
        default_stats = {
            "timestamp": int(time.time()),
            "discoveries": {
                "total": 0,
                "latest": 0
            },
            "filtered": {
                "total_passed": 0,
                "pass_rate": 0.0
            },
            "verified": {
                "total_passed": 0,
                "pass_rate": 0.0
            },
            "social_verified": {
                "total_passed": 0,
                "pass_rate": 0.0
            },
            "signals": {
                "buy": 0,
                "sell": 0,
                "take_profit": 0
            }
        }
        
        try:
            if os.path.exists(STATS_FILE):
                with open(STATS_FILE, "r") as f:
                    stats = json.load(f)
                logger.info(f"Loaded pipeline stats: {stats}")
                return stats
            else:
                return default_stats
        except Exception as e:
            logger.error(f"Error loading stats: {e}")
            return default_stats
    
    def _save_stats(self):
        """Save current pipeline statistics"""
        try:
            # Update timestamp
            self.stats["timestamp"] = int(time.time())
            
            with open(STATS_FILE, "w") as f:
                json.dump(self.stats, f)
            logger.info("Saved pipeline stats")
        except Exception as e:
            logger.error(f"Error saving stats: {e}")
    
    def _handle_signal(self, signum, frame):
        """
        Handle termination signals for graceful shutdown.
        
        Args:
            signum: Signal number
            frame: Current stack frame
        """
        logger.info(f"Received signal {signum}, initiating shutdown...")
        self.shutdown_requested = True
    
    def update_keepalive(self):
        """Update the keepalive file with the current timestamp"""
        try:
            with open(KEEP_ALIVE_FILE, "w") as f:
                f.write(str(int(time.time())))
        except Exception as e:
            logger.error(f"Error updating keepalive: {e}")
    
    async def _initialize_clients(self):
        """Initialize all API clients and ensure they're ready"""
        logger.info("Initializing API clients...")
        
        init_tasks = [
            self.dex_discovery.ensure_session(),
            self.solscan_client.ensure_session(),
            self.birdeye_client.ensure_session(),
            self.jupiter_processor.ensure_session(),
            self.alt_sources.ensure_session(),
            self.security_verifier.ensure_session(),
            self.social_verifier.ensure_session()
        ]
        
        # Run initialization tasks concurrently
        results = await asyncio.gather(*init_tasks, return_exceptions=True)
        
        # Check for any initialization errors
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                component_name = init_tasks[i].__self__.__class__.__name__
                logger.error(f"Error initializing {component_name}: {result}")
        
        logger.info("Client initialization complete")
        
        # Start the API health monitor
        self.api_monitor.start_monitoring()
    
    async def _shutdown(self):
        """Perform clean shutdown of all components"""
        logger.info("Shutting down Ultimate Pipeline...")
        
        # Cancel all processing tasks
        for task in self.processing_tasks:
            if not task.done():
                task.cancel()
        
        # Wait for tasks to complete cancellation
        if self.processing_tasks:
            await asyncio.gather(*self.processing_tasks, return_exceptions=True)
        
        # Clean up API clients
        cleanup_tasks = [
            self.dex_discovery.close(),
            self.solscan_client.close(),
            self.birdeye_client.close(),
            self.jupiter_processor.close(),
            self.alt_sources.close(),
            self.security_verifier.close(),
            self.social_verifier.close()
        ]
        
        # Run cleanup tasks concurrently
        await asyncio.gather(*cleanup_tasks, return_exceptions=True)
        
        # Stop the API health monitor
        self.api_monitor.stop_monitoring()
        
        # Save final stats
        self._save_stats()
        
        logger.info("Pipeline shutdown complete")
    
    async def _discover_tokens(self):
        """
        Discover new tokens and add them to the discovery queue.
        
        Returns:
            Number of tokens discovered
        """
        if len(self.discovery_queue) >= MAX_DISCOVERY_QUEUE:
            logger.debug("Discovery queue is full, skipping discovery")
            return 0
        
        # Check discovery interval
        current_time = time.time()
        if current_time - self.last_discovery_time < MIN_DISCOVERY_INTERVAL:
            logger.debug("Discovery interval not elapsed, skipping discovery")
            return 0
        
        self.last_discovery_time = current_time
        
        # Set stage active flag
        self.stage_active["discovery"] = True
        
        try:
            logger.info("Discovering new tokens...")
            
            # Select preferred token discovery API based on health
            preferred_apis = self.api_monitor.get_preferred_api_order()
            new_tokens = []
            
            # Get token discovery from preferred API
            max_age_hours = self.config["criteria"]["max_age_hours"]
            
            if "dexscreener" in preferred_apis:
                # Try DexScreener first
                logger.info("Using DexScreener for token discovery")
                dex_tokens = await self.dex_discovery.find_new_tokens(max_age_hours=max_age_hours)
                logger.info(f"Found {len(dex_tokens)} tokens via DexScreener")
                new_tokens.extend(dex_tokens)
            
            if not new_tokens and "jupiter" in preferred_apis:
                # Try Jupiter as fallback
                logger.info("Using Jupiter for token discovery")
                jupiter_tokens = await self.jupiter_processor.get_new_tokens(max_age_hours=max_age_hours)
                logger.info(f"Found {len(jupiter_tokens)} tokens via Jupiter")
                new_tokens.extend(jupiter_tokens)
            
            if not new_tokens:
                # Try alternative sources as last resort
                logger.info("Using alternative sources for token discovery")
                alt_tokens = await self.alt_sources.get_tokens_from_helius()
                logger.info(f"Found {len(alt_tokens)} tokens via alternative sources")
                new_tokens.extend(alt_tokens)
            
            # Filter out already processed tokens
            filtered_tokens = []
            for token in new_tokens:
                token_address = token.get("address")
                if not token_address:
                    continue
                
                # Check if token is already in the registry
                if not await self.token_registry.is_token_processed(token_address):
                    # Add to registry to prevent duplicate processing
                    await self.token_registry.add_token(token_address)
                    filtered_tokens.append(token)
            
            # Update discovery queue with new tokens
            new_count = len(filtered_tokens)
            if new_count > 0:
                self.discovery_queue.extend(filtered_tokens)
                logger.info(f"Added {new_count} new tokens to discovery queue")
                
                # Update stats
                self.stats["discoveries"]["total"] += new_count
                self.stats["discoveries"]["latest"] = new_count
            
            return new_count
            
        except Exception as e:
            logger.error(f"Error discovering tokens: {e}")
            logger.error(traceback.format_exc())
            return 0
        finally:
            # Reset stage active flag
            self.stage_active["discovery"] = False
    
    async def _filter_tokens(self):
        """
        Filter discovered tokens and add passing tokens to the filter queue.
        
        Returns:
            Tuple of (passed, rejected) token counts
        """
        if not self.discovery_queue:
            return 0, 0
        
        if len(self.filter_queue) >= MAX_FILTER_QUEUE:
            logger.debug("Filter queue is full, skipping filtering")
            return 0, 0
        
        # Set stage active flag
        self.stage_active["filtering"] = True
        
        try:
            logger.info(f"Filtering {len(self.discovery_queue)} tokens...")
            
            # Get tokens from discovery queue (up to MAX_FILTER_QUEUE)
            available_slots = MAX_FILTER_QUEUE - len(self.filter_queue)
            tokens_to_filter = self.discovery_queue[:available_slots]
            
            # Apply token filtering
            filtered_results = await self.token_filter.filter_tokens(tokens_to_filter)
            
            # Split results into passed and rejected
            passed_tokens = filtered_results["passed"]
            rejected_tokens = filtered_results["rejected"]
            
            # Update filter queue with passed tokens
            if passed_tokens:
                self.filter_queue.extend(passed_tokens)
                logger.info(f"Added {len(passed_tokens)} tokens to filter queue")
            
            # Remove processed tokens from discovery queue
            processed_count = len(tokens_to_filter)
            self.discovery_queue = self.discovery_queue[processed_count:]
            
            # Update stats
            if processed_count > 0:
                current_passed = self.stats["filtered"]["total_passed"]
                self.stats["filtered"]["total_passed"] += len(passed_tokens)
                
                # Calculate pass rate
                total_processed = current_passed + processed_count
                if total_processed > 0:
                    pass_rate = (current_passed + len(passed_tokens)) / total_processed * 100
                    self.stats["filtered"]["pass_rate"] = round(pass_rate, 1)
            
            return len(passed_tokens), len(rejected_tokens)
            
        except Exception as e:
            logger.error(f"Error filtering tokens: {e}")
            logger.error(traceback.format_exc())
            return 0, 0
        finally:
            # Reset stage active flag
            self.stage_active["filtering"] = False
    
    async def _verify_security(self):
        """
        Perform security verification on filtered tokens and add passing tokens
        to the security queue.
        
        Returns:
            Tuple of (passed, rejected) token counts
        """
        if not self.filter_queue:
            return 0, 0
        
        if len(self.security_queue) >= MAX_SECURITY_QUEUE:
            logger.debug("Security queue is full, skipping security verification")
            return 0, 0
        
        # Set stage active flag
        self.stage_active["security"] = True
        
        try:
            logger.info(f"Verifying security for {len(self.filter_queue)} tokens...")
            
            # Get tokens from filter queue (up to MAX_SECURITY_QUEUE)
            available_slots = MAX_SECURITY_QUEUE - len(self.security_queue)
            tokens_to_verify = self.filter_queue[:available_slots]
            
            # Perform security verification
            verification_results = await self.security_verifier.verify_tokens(tokens_to_verify)
            
            # Split results into passed and rejected
            passed_tokens = verification_results["passed"]
            rejected_tokens = verification_results["rejected"]
            
            # Update security queue with passed tokens
            if passed_tokens:
                self.security_queue.extend(passed_tokens)
                logger.info(f"Added {len(passed_tokens)} tokens to security queue")
            
            # Remove processed tokens from filter queue
            processed_count = len(tokens_to_verify)
            self.filter_queue = self.filter_queue[processed_count:]
            
            # Update stats
            if processed_count > 0:
                current_passed = self.stats["verified"]["total_passed"]
                self.stats["verified"]["total_passed"] += len(passed_tokens)
                
                # Calculate pass rate
                total_processed = current_passed + processed_count
                if total_processed > 0:
                    pass_rate = (current_passed + len(passed_tokens)) / total_processed * 100
                    self.stats["verified"]["pass_rate"] = round(pass_rate, 1)
            
            return len(passed_tokens), len(rejected_tokens)
            
        except Exception as e:
            logger.error(f"Error verifying token security: {e}")
            logger.error(traceback.format_exc())
            return 0, 0
        finally:
            # Reset stage active flag
            self.stage_active["security"] = False
    
    async def _verify_social(self):
        """
        Perform social verification on security-verified tokens and add passing
        tokens to the social queue.
        
        Returns:
            Tuple of (passed, rejected) token counts
        """
        if not self.security_queue:
            return 0, 0
        
        if len(self.social_queue) >= MAX_SOCIAL_QUEUE:
            logger.debug("Social queue is full, skipping social verification")
            return 0, 0
        
        # Set stage active flag
        self.stage_active["social"] = True
        
        try:
            logger.info(f"Verifying social metrics for {len(self.security_queue)} tokens...")
            
            # Get tokens from security queue (up to MAX_SOCIAL_QUEUE)
            available_slots = MAX_SOCIAL_QUEUE - len(self.social_queue)
            tokens_to_verify = self.security_queue[:available_slots]
            
            # Perform social verification
            verification_results = await self.social_verifier.verify_tokens(tokens_to_verify)
            
            # Split results into passed and rejected
            passed_tokens = verification_results["passed"]
            rejected_tokens = verification_results["rejected"]
            
            # Update social queue with passed tokens
            if passed_tokens:
                self.social_queue.extend(passed_tokens)
                logger.info(f"Added {len(passed_tokens)} tokens to social queue")
            
            # Remove processed tokens from security queue
            processed_count = len(tokens_to_verify)
            self.security_queue = self.security_queue[processed_count:]
            
            # Update stats
            if processed_count > 0:
                current_passed = self.stats["social_verified"]["total_passed"]
                self.stats["social_verified"]["total_passed"] += len(passed_tokens)
                
                # Calculate pass rate
                total_processed = current_passed + processed_count
                if total_processed > 0:
                    pass_rate = (current_passed + len(passed_tokens)) / total_processed * 100
                    self.stats["social_verified"]["pass_rate"] = round(pass_rate, 1)
            
            return len(passed_tokens), len(rejected_tokens)
            
        except Exception as e:
            logger.error(f"Error verifying token social metrics: {e}")
            logger.error(traceback.format_exc())
            return 0, 0
        finally:
            # Reset stage active flag
            self.stage_active["social"] = False
    
    async def _generate_signals(self):
        """
        Generate signals for socially verified tokens.
        
        Returns:
            Dictionary with signal counts by type
        """
        if not self.social_queue:
            return {"buy": 0, "sell": 0, "take_profit": 0}
        
        # Set stage active flag
        self.stage_active["signals"] = True
        
        try:
            logger.info(f"Generating signals for {len(self.social_queue)} tokens...")
            
            # Generate signals for all tokens in social queue
            signal_results = await self.signal_generator.generate_signals(self.social_queue)
            
            # Dispatch signals
            if signal_results:
                await self.signal_dispatcher.dispatch_signals(signal_results)
            
            # Group signals by type and count
            signal_counts = {
                "buy": len(signal_results.get("buy", [])),
                "sell": len(signal_results.get("sell", [])),
                "take_profit": len(signal_results.get("take_profit", []))
            }
            
            # Update stats
            self.stats["signals"]["buy"] += signal_counts["buy"]
            self.stats["signals"]["sell"] += signal_counts["sell"]
            self.stats["signals"]["take_profit"] += signal_counts["take_profit"]
            
            # Clear the social queue
            self.social_queue = []
            
            return signal_counts
            
        except Exception as e:
            logger.error(f"Error generating signals: {e}")
            logger.error(traceback.format_exc())
            return {"buy": 0, "sell": 0, "take_profit": 0}
        finally:
            # Reset stage active flag
            self.stage_active["signals"] = False
    
    async def _run_pipeline_loop(self):
        """Run the main pipeline loop with event-driven processing"""
        logger.info("Starting pipeline loop")
        
        # Task to periodically update keepalive file
        async def keepalive_task():
            while not self.shutdown_requested:
                self.update_keepalive()
                await asyncio.sleep(30)  # Update every 30 seconds
        
        # Start keepalive task
        self.processing_tasks.add(asyncio.create_task(keepalive_task()))
        
        # Main processing loop
        while not self.shutdown_requested:
            # Check if we need to discover new tokens
            if len(self.discovery_queue) < MAX_DISCOVERY_QUEUE and not self.stage_active["discovery"]:
                # Start discovery task
                discovery_task = asyncio.create_task(self._discover_tokens())
                self.processing_tasks.add(discovery_task)
                
                # Clean up task when done
                discovery_task.add_done_callback(self.processing_tasks.discard)
            
            # Check if we need to filter tokens
            if self.discovery_queue and len(self.filter_queue) < MAX_FILTER_QUEUE and not self.stage_active["filtering"]:
                # Start filtering task
                filter_task = asyncio.create_task(self._filter_tokens())
                self.processing_tasks.add(filter_task)
                
                # Clean up task when done
                filter_task.add_done_callback(self.processing_tasks.discard)
            
            # Check if we need to verify token security
            if self.filter_queue and len(self.security_queue) < MAX_SECURITY_QUEUE and not self.stage_active["security"]:
                # Start security verification task
                security_task = asyncio.create_task(self._verify_security())
                self.processing_tasks.add(security_task)
                
                # Clean up task when done
                security_task.add_done_callback(self.processing_tasks.discard)
            
            # Check if we need to verify token social metrics
            if self.security_queue and len(self.social_queue) < MAX_SOCIAL_QUEUE and not self.stage_active["social"]:
                # Start social verification task
                social_task = asyncio.create_task(self._verify_social())
                self.processing_tasks.add(social_task)
                
                # Clean up task when done
                social_task.add_done_callback(self.processing_tasks.discard)
            
            # Check if we need to generate signals
            if self.social_queue and not self.stage_active["signals"]:
                # Start signal generation task
                signal_task = asyncio.create_task(self._generate_signals())
                self.processing_tasks.add(signal_task)
                
                # Clean up task when done
                signal_task.add_done_callback(self.processing_tasks.discard)
            
            # Save stats periodically
            self._save_stats()
            
            # Brief pause to avoid CPU spinning
            await asyncio.sleep(0.1)
    
    async def start(self):
        """Start the Ultimate Pipeline"""
        if self.running:
            logger.warning("Pipeline is already running")
            return
        
        logger.info("Starting Ultimate Pipeline")
        self.running = True
        self.shutdown_requested = False
        
        try:
            # Initialize API clients
            await self._initialize_clients()
            
            # Run the main pipeline loop
            await self._run_pipeline_loop()
            
        except asyncio.CancelledError:
            logger.info("Pipeline task was cancelled")
        
        except Exception as e:
            logger.error(f"Pipeline error: {e}")
            logger.error(traceback.format_exc())
        
        finally:
            self.running = False
            await self._shutdown()
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get current pipeline statistics.
        
        Returns:
            Dict containing pipeline statistics
        """
        return self.stats
    
    def get_queue_sizes(self) -> Dict[str, int]:
        """
        Get current queue sizes.
        
        Returns:
            Dict containing queue sizes
        """
        return {
            "discovery": len(self.discovery_queue),
            "filter": len(self.filter_queue),
            "security": len(self.security_queue),
            "social": len(self.social_queue)
        }
    
    def get_pipeline_status(self) -> Dict[str, Any]:
        """
        Get comprehensive pipeline status.
        
        Returns:
            Dict containing pipeline status
        """
        return {
            "running": self.running,
            "queue_sizes": self.get_queue_sizes(),
            "stats": self.get_stats(),
            "api_health": self.api_monitor.get_all_health_statuses(),
            "active_stages": self.stage_active
        }

async def main():
    """Main entry point for the Ultimate Pipeline"""
    logger.info("Starting Ultimate Pipeline...")
    
    # Create the pipeline
    pipeline = UltimatePipeline()
    
    try:
        # Start the pipeline
        await pipeline.start()
    except KeyboardInterrupt:
        logger.info("Pipeline interrupted by user")
    except Exception as e:
        logger.error(f"Unhandled exception: {e}")
        logger.error(traceback.format_exc())
    
    logger.info("Ultimate Pipeline execution completed")

if __name__ == "__main__":
    # Run the main function
    asyncio.run(main())