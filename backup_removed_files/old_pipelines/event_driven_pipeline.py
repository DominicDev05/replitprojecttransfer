#!/usr/bin/env python3
"""
Event-Driven Token Pipeline

This is an improved token pipeline using an event-driven approach with back-pressure
management. Instead of running on fixed cycles, each stage processes tokens continuously
when there's work to be done, with queue size limits to prevent overloading later stages.

Key features:
1. Continuous token discovery without arbitrary waiting periods
2. Dynamic resource allocation based on pipeline needs
3. Back-pressure management using queue size limits
4. Higher efficiency and responsiveness
"""

import os
import time
import asyncio
import logging
import json
import signal
import traceback
from typing import Dict, List, Any, Set, Optional
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    filename="event_driven_pipeline.log"
)
logger = logging.getLogger("event_driven_pipeline")

# Add console handler for visibility
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
console_formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
console_handler.setFormatter(console_formatter)
logger.addHandler(console_handler)

# Import our modules
try:
    from optimized_dex_discovery import DexScreenerDiscovery
    from solscan_discovery import SolscanDiscovery
    from token_filter import TokenFilter
    from security_verification import SecurityVerifier
    from social_verification import SocialVerifier
    
    # Import our modules directly to avoid namespace conflicts
    
    # Signal generator - define fallback class first
    class FallbackSignalGenerator:
        """Minimal implementation of SignalGenerator as fallback"""
        async def generate_signals(self, tokens):
            logger.info(f"Fallback signal generator called with {len(tokens)} tokens")
            return []
        
        async def ensure_price_client(self):
            return True
    
    # Try importing real implementations, use fallbacks if needed
    try:
        from signal_generator import SignalGenerator 
    except ImportError:
        logger.warning("SignalGenerator not found, using fallback implementation")
        SignalGenerator = FallbackSignalGenerator
except ImportError as e:
    logger.error(f"Failed to import pipeline modules: {e}")
    logger.error("Make sure all required modules are in the same directory")
    raise

# Constants for pipeline operation
MAX_QUEUE_SIZE = 3  # Maximum queue size for each stage as requested
MIN_DISCOVERY_INTERVAL = 30  # Minimum seconds between discovery attempts
API_RATE_LIMIT_SLEEP = 2  # Seconds to sleep between API calls for rate limiting
PIPELINE_UPDATE_INTERVAL = 0.1  # Seconds between pipeline state updates (100ms)
STATS_SAVE_INTERVAL = 300  # Save stats every 5 minutes
PIPELINE_STATS_FILE = "pipeline_stats.json"

class EventDrivenPipeline:
    """
    Event-driven token pipeline with continuous processing and back-pressure management
    """
    
    def __init__(self):
        """Initialize the event-driven pipeline"""
        logger.info("Initializing event-driven pipeline...")
        
        # Initialize all pipeline components
        self.dex_discovery = DexScreenerDiscovery()
        self.solscan_discovery = SolscanDiscovery()
        self.token_filter = TokenFilter()
        self.security_verifier = SecurityVerifier()
        self.social_verifier = SocialVerifier()
        self.signal_generator = SignalGenerator()
        
        # Pipeline queues (stage buffers)
        self.discovery_queue = []  # Newly discovered tokens waiting for filtering
        self.filter_queue = []     # Tokens waiting for security verification
        self.security_queue = []   # Tokens waiting for social verification
        self.social_queue = []     # Tokens waiting for signal generation
        
        # Pipeline statistics
        self.stats = {
            "timestamp": int(time.time()),
            "discoveries": {"total": 0, "latest": 0},
            "filtered": {"total_passed": 0, "pass_rate": 0.0},
            "verified": {"total_passed": 0, "pass_rate": 0.0},
            "social_verified": {"total_passed": 0, "pass_rate": 0.0}
        }
        
        # Stage running status
        self.stages_running = {
            "discovery": False,
            "filtering": False,
            "security": False,
            "social": False,
            "signals": False
        }
        
        # Addresses we've already processed to avoid duplicates
        self.processed_addresses = set()
        
        # Load existing stats if available
        self._load_stats()
        
        # Track last discovery time to respect minimum interval
        self.last_discovery_time = 0
        
        # Track pipeline start time
        self.start_time = time.time()
        
        # Shutdown flag for clean termination
        self.shutdown_requested = False
        
        # Register signal handlers for clean shutdown
        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)
        
        logger.info("Event-driven pipeline initialized")
    
    def _handle_signal(self, signum, frame):
        """Handle shutdown signals"""
        logger.info(f"Received signal {signum}, initiating shutdown...")
        self.shutdown_requested = True
    
    def _load_stats(self):
        """Load existing pipeline statistics"""
        try:
            if os.path.exists(PIPELINE_STATS_FILE):
                with open(PIPELINE_STATS_FILE, "r") as f:
                    loaded_stats = json.load(f)
                    self.stats = loaded_stats
                    self.processed_addresses = set()  # Reset processed addresses
                    logger.info(f"Loaded pipeline stats: {self.stats}")
        except Exception as e:
            logger.error(f"Error loading pipeline stats: {e}")
    
    def _save_stats(self):
        """Save current pipeline statistics"""
        try:
            with open(PIPELINE_STATS_FILE, "w") as f:
                json.dump(self.stats, f)
            logger.info(f"Saved pipeline stats: {self.stats}")
        except Exception as e:
            logger.error(f"Error saving pipeline stats: {e}")
    
    async def start(self):
        """Start the event-driven pipeline"""
        logger.info("Starting event-driven pipeline...")
        
        # Initialize and ensure all API clients are ready
        await self._initialize_clients()
        
        try:
            # Start the main event loop for continuous processing
            await self._run_pipeline_loop()
        except Exception as e:
            logger.error(f"Pipeline error: {e}")
            logger.error(traceback.format_exc())
        finally:
            # Clean shutdown of all components
            await self._shutdown()
    
    async def _initialize_clients(self):
        """Initialize all API clients and ensure they're ready"""
        try:
            await self.dex_discovery.ensure_session()
            logger.info("DexScreener client initialized")
        except Exception as e:
            logger.error(f"Error initializing DexScreener client: {e}")
        
        try:
            await self.solscan_discovery.ensure_session()
            logger.info("SolScan client initialized")
        except Exception as e:
            logger.error(f"Error initializing SolScan client: {e}")
    
    async def _shutdown(self):
        """Perform clean shutdown of all components"""
        logger.info("Shutting down pipeline components...")
        
        try:
            await self.dex_discovery.close()
        except Exception as e:
            logger.error(f"Error closing DexScreener client: {e}")
        
        try:
            await self.solscan_discovery.close()
        except Exception as e:
            logger.error(f"Error closing SolScan client: {e}")
        
        # Save final statistics
        self._save_stats()
        
        logger.info("Pipeline shutdown complete")
    
    async def _run_pipeline_loop(self):
        """Main event loop for continuous pipeline processing"""
        last_stats_save = time.time()
        heartbeat_count = 0
        error_count = 0
        
        try:
            while not self.shutdown_requested:
                # Output heartbeat every 30 seconds to show pipeline is alive
                heartbeat_count += 1
                if heartbeat_count >= 300:  # 300 * 0.1s = 30 seconds
                    logger.info(f"Pipeline heartbeat - Active stages: {[s for s, running in self.stages_running.items() if running]}")
                    heartbeat_count = 0
                
                try:
                    # Check if we can/should run discovery
                    can_run_discovery = (
                        len(self.filter_queue) < MAX_QUEUE_SIZE and
                        not self.stages_running["discovery"] and
                        (time.time() - self.last_discovery_time) >= MIN_DISCOVERY_INTERVAL
                    )
                    
                    if can_run_discovery:
                        # Start discovery in background task
                        discovery_task = asyncio.create_task(self._run_discovery())
                        
                    # Check if we should run filtering
                    can_run_filtering = (
                        self.discovery_queue and
                        len(self.security_queue) < MAX_QUEUE_SIZE and
                        not self.stages_running["filtering"]
                    )
                    
                    if can_run_filtering:
                        # Start filtering in background task
                        filtering_task = asyncio.create_task(self._run_filtering())
                    
                    # Check if we should run security verification
                    can_run_security = (
                        self.filter_queue and
                        len(self.social_queue) < MAX_QUEUE_SIZE and
                        not self.stages_running["security"]
                    )
                    
                    if can_run_security:
                        # Start security verification in background task
                        security_task = asyncio.create_task(self._run_security())
                    
                    # Check if we should run social verification
                    can_run_social = (
                        self.security_queue and
                        not self.stages_running["social"]
                    )
                    
                    if can_run_social:
                        # Start social verification in background task
                        social_task = asyncio.create_task(self._run_social())
                    
                    # Save stats periodically
                    if time.time() - last_stats_save >= STATS_SAVE_INTERVAL:
                        self._save_stats()
                        last_stats_save = time.time()
                    
                    # Log current pipeline state
                    self._log_pipeline_state()
                    
                    # Reset error count on successful iterations
                    error_count = 0
                    
                except Exception as e:
                    error_count += 1
                    logger.error(f"Error in pipeline loop: {e}")
                    logger.error(traceback.format_exc())
                    
                    # After 5 consecutive errors, reset stage running flags
                    if error_count >= 5:
                        logger.warning("Multiple errors detected, resetting stage running flags")
                        for stage in self.stages_running:
                            self.stages_running[stage] = False
                        error_count = 0
                
                # Short sleep to prevent CPU spinning
                await asyncio.sleep(PIPELINE_UPDATE_INTERVAL)
        except Exception as e:
            logger.critical(f"Fatal error in pipeline main loop: {e}")
            logger.critical(traceback.format_exc())
        finally:
            logger.info("Pipeline main loop exiting, saving final state")
            self._save_stats()
    
    def _log_pipeline_state(self):
        """Log current pipeline state and queue sizes"""
        logger.debug(f"Pipeline state - Queue sizes: discovery={len(self.discovery_queue)}, "
                    f"filter={len(self.filter_queue)}, security={len(self.security_queue)}, "
                    f"social={len(self.social_queue)}")
        
        # Only log stage activity changes to keep logs cleaner
        stages_running_str = ", ".join([s for s, running in self.stages_running.items() if running])
        if stages_running_str:
            logger.debug(f"Stages running: {stages_running_str}")
    
    async def _run_discovery(self):
        """Run the token discovery process"""
        if self.stages_running["discovery"]:
            return  # Already running
        
        self.stages_running["discovery"] = True
        logger.info("Starting token discovery...")
        self.last_discovery_time = time.time()
        
        try:
            # Run both discovery sources in parallel with individual error handling
            async def safe_discover(discovery_client, source_name):
                try:
                    results = await discovery_client.discover_tokens()
                    logger.info(f"Successfully retrieved {len(results)} tokens from {source_name}")
                    return results
                except Exception as e:
                    logger.error(f"Error in {source_name} discovery: {str(e)}")
                    logger.debug(f"Detailed error in {source_name}: {traceback.format_exc()}")
                    return []
            
            # Execute discovery tasks with individual error handling
            dex_results = await safe_discover(self.dex_discovery, "DexScreener")
            solscan_results = await safe_discover(self.solscan_discovery, "SolScan")
            
            # Combine results, removing duplicates
            all_tokens = []
            seen_addresses = set()
            
            # Process DexScreener results
            for token in dex_results:
                address = token.get("address")
                if address and address not in seen_addresses and address not in self.processed_addresses:
                    seen_addresses.add(address)
                    all_tokens.append(token)
            
            # Process SolScan results
            for token in solscan_results:
                address = token.get("address")
                if address and address not in seen_addresses and address not in self.processed_addresses:
                    seen_addresses.add(address)
                    all_tokens.append(token)
            
            # Add to discovery queue and update stats
            new_tokens_count = len(all_tokens)
            if new_tokens_count > 0:
                self.discovery_queue.extend(all_tokens)
                self.stats["discoveries"]["total"] += new_tokens_count
                self.stats["discoveries"]["latest"] = new_tokens_count
                logger.info(f"Discovered {new_tokens_count} new tokens")
            else:
                logger.info("No new tokens found in this discovery run")
            
        except Exception as e:
            logger.error(f"Error in discovery process: {e}")
            logger.error(traceback.format_exc())
        finally:
            self.stages_running["discovery"] = False
    
    async def _run_filtering(self):
        """Run token filtering process"""
        if self.stages_running["filtering"]:
            return  # Already running
        
        if not self.discovery_queue:
            return  # No tokens to filter
        
        self.stages_running["filtering"] = True
        logger.info(f"Starting token filtering for {len(self.discovery_queue)} tokens...")
        
        try:
            # Get tokens to filter (limited by max queue size)
            tokens_to_filter = []
            while self.discovery_queue and len(tokens_to_filter) < MAX_QUEUE_SIZE:
                tokens_to_filter.append(self.discovery_queue.pop(0))
            
            # Apply filtering - token_filter.filter_tokens is not async, don't use await
            filtered_tokens = self.token_filter.filter_tokens(tokens_to_filter)
            
            # Update statistics
            tokens_filtered = len(tokens_to_filter)
            tokens_passed = len(filtered_tokens)
            pass_rate = (tokens_passed / tokens_filtered * 100) if tokens_filtered > 0 else 0
            
            self.stats["filtered"]["total_passed"] += tokens_passed
            self.stats["filtered"]["pass_rate"] = pass_rate
            
            # Add filtered tokens to next queue
            if filtered_tokens:
                self.filter_queue.extend(filtered_tokens)
                logger.info(f"Filtered {tokens_filtered} tokens, {tokens_passed} passed ({pass_rate:.1f}%)")
            else:
                logger.info(f"Filtered {tokens_filtered} tokens, none passed filtering")
            
            # Add processed addresses to tracking
            for token in tokens_to_filter:
                address = token.get("address")
                if address:
                    self.processed_addresses.add(address)
            
        except Exception as e:
            logger.error(f"Error in filtering process: {e}")
            logger.error(traceback.format_exc())
        finally:
            self.stages_running["filtering"] = False
    
    async def _run_security(self):
        """Run security verification process with enhanced error handling"""
        if self.stages_running["security"]:
            return  # Already running
        
        if not self.filter_queue:
            return  # No tokens to verify
        
        self.stages_running["security"] = True
        logger.info(f"Starting security verification for {len(self.filter_queue)} tokens...")
        
        try:
            # Get tokens to verify (limited by max queue size)
            tokens_to_verify = []
            while self.filter_queue and len(tokens_to_verify) < MAX_QUEUE_SIZE:
                tokens_to_verify.append(self.filter_queue.pop(0))
            
            # Initialize processing track if not exists
            if not hasattr(self, 'processed_security_addresses'):
                self.processed_security_addresses = set()
                
            # Apply security verification with individual token error handling
            verified_tokens = []
            
            # Process tokens individually for better error isolation
            for token in tokens_to_verify:
                try:
                    # Type check for known issue points
                    if "holder_count" in token and not isinstance(token["holder_count"], int):
                        try:
                            token["holder_count"] = int(token["holder_count"])
                        except (ValueError, TypeError):
                            token["holder_count"] = 0
                            
                    token_address = token.get("address", "unknown")
                    
                    # Only process tokens we haven't seen before
                    if token_address not in self.processed_security_addresses:
                        # Process single token wrapped in a list for API compatibility
                        single_result = await self.security_verifier.verify_tokens([token])
                        
                        if single_result and len(single_result) > 0:
                            verified_tokens.append(single_result[0])
                            # Add to processed set to avoid duplicate processing
                            self.processed_security_addresses.add(token_address)
                    else:
                        logger.debug(f"Token {token_address} already processed by security, skipping")
                        
                except Exception as token_error:
                    logger.error(f"Error verifying token {token.get('address', 'unknown')}: {token_error}")
                    logger.debug(f"Token verification error details: {traceback.format_exc()}")
            
            # Update statistics
            tokens_verified = len(tokens_to_verify)
            tokens_passed = len(verified_tokens)
            pass_rate = (tokens_passed / tokens_verified * 100) if tokens_verified > 0 else 0
            
            self.stats["verified"]["total_passed"] += tokens_passed
            self.stats["verified"]["pass_rate"] = pass_rate
            
            # Add verified tokens to next queue
            if verified_tokens:
                self.security_queue.extend(verified_tokens)
                logger.info(f"Verified {tokens_verified} tokens, {tokens_passed} passed security ({pass_rate:.1f}%)")
            else:
                logger.info(f"Verified {tokens_verified} tokens, none passed security verification")
            
        except Exception as e:
            logger.error(f"Critical error in security verification process: {e}")
            logger.error(traceback.format_exc())
        finally:
            self.stages_running["security"] = False
    
    async def _run_social(self):
        """Run social verification process"""
        if self.stages_running["social"]:
            return  # Already running
        
        if not self.security_queue:
            return  # No tokens to verify
        
        self.stages_running["social"] = True
        logger.info(f"Starting social verification for {len(self.security_queue)} tokens...")
        
        try:
            # Get tokens to verify (limited by max queue size)
            tokens_to_verify = []
            while self.security_queue and len(tokens_to_verify) < MAX_QUEUE_SIZE:
                tokens_to_verify.append(self.security_queue.pop(0))
            
            # Apply social verification
            verified_tokens = await self.social_verifier.verify_tokens(tokens_to_verify)
            
            # Update statistics
            tokens_verified = len(tokens_to_verify)
            tokens_passed = len(verified_tokens)
            pass_rate = (tokens_passed / tokens_verified * 100) if tokens_verified > 0 else 0
            
            self.stats["social_verified"]["total_passed"] += tokens_passed
            self.stats["social_verified"]["pass_rate"] = pass_rate
            
            # Add verified tokens to next queue
            if verified_tokens:
                self.social_queue.extend(verified_tokens)
                logger.info(f"Verified {tokens_verified} tokens, {tokens_passed} passed social ({pass_rate:.1f}%)")
                
                # Generate signals immediately for tokens that passed social
                await self._generate_signals(verified_tokens)
            else:
                logger.info(f"Verified {tokens_verified} tokens, none passed social verification")
            
        except Exception as e:
            logger.error(f"Error in social verification process: {e}")
            logger.error(traceback.format_exc())
        finally:
            self.stages_running["social"] = False
    
    async def _generate_signals(self, tokens):
        """Generate signals for verified tokens"""
        if not tokens:
            return
        
        self.stages_running["signals"] = True
        logger.info(f"Generating signals for {len(tokens)} tokens...")
        
        try:
            # Generate signals
            signals = await self.signal_generator.generate_signals(tokens)
            
            # Log generated signals
            if signals:
                logger.info(f"Generated {len(signals)} signals")
                for signal in signals:
                    token_address = signal.get("token_address", "unknown")
                    signal_type = signal.get("type", "unknown")
                    confidence = signal.get("confidence", 0)
                    logger.info(f"Signal: {signal_type.upper()} for {token_address} (confidence: {confidence}%)")
            else:
                logger.info("No signals generated")
            
        except Exception as e:
            logger.error(f"Error in signal generation: {e}")
            logger.error(traceback.format_exc())
        finally:
            self.stages_running["signals"] = False
            # Clear social queue after signal generation
            self.social_queue = []

async def main():
    """Main entry point"""
    logger.info("Starting event-driven token pipeline...")
    
    # Create and start the pipeline
    pipeline = EventDrivenPipeline()
    await pipeline.start()
    
    logger.info("Pipeline execution completed")

if __name__ == "__main__":
    # Use asyncio to run the main coroutine
    asyncio.run(main())