"""
Perfect Hybrid Token Pipeline

This module implements an advanced token discovery pipeline that uses:
1. DexScreener as primary discovery source for maximum reliability
2. SolScan as secondary source for expanded token discovery
3. Enhanced API reliability with circuit breaker pattern
4. Advanced caching with LRU eviction
5. Comprehensive API health monitoring
6. Improved memecoin probability detection
7. Optimized parallel processing with backpressure

The pipeline uses multiple data sources for maximum discovery power but
maintains DexScreener as the primary source for reliability.
"""

import asyncio
import logging
import os
import time
import json
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple, Set, Deque
from collections import deque
import traceback
import signal_dispatcher

# Import enhanced components
from enhanced_dexscreener_api import EnhancedDexScreenerClient
from api_health_monitor import get_api_health_monitor, ApiStatus
from memecoin_analyzer import get_memecoin_analyzer
from optimized_dex_discovery import DexScreenerDiscovery
from solscan_discovery import SolscanDiscovery  # Add SolScan discovery
from token_filter import filter_tokens, TokenFilter
# Import the enhanced security verification module
from enhanced_security_verification import EnhancedSecurityVerifier
from social_verification import SocialVerifier, verify_tokens_social

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('perfect_pipeline.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('perfect_pipeline')

# Constants
CYCLE_INTERVAL = 180  # 3 minutes in seconds for much faster discovery
MAX_DISCOVERY_PARALLEL = 10
MAX_FILTER_PARALLEL = 8
MAX_SECURITY_PARALLEL = 5
MAX_SOCIAL_PARALLEL = 3

# Queue size limits for backpressure
MAX_DISCOVERY_QUEUE_SIZE = 100
MAX_FILTER_QUEUE_SIZE = 50
MAX_SECURITY_QUEUE_SIZE = 30
MAX_SOCIAL_QUEUE_SIZE = 20

# Result storage
RESULTS_DIR = 'data'
STATS_FILE = os.path.join(RESULTS_DIR, 'pipeline_stats.json')
SIGNALS_FILE = os.path.join(RESULTS_DIR, 'signals.json')

# Ensure directories exist
os.makedirs(RESULTS_DIR, exist_ok=True)

class PerfectHybridPipeline:
    """
    Advanced token discovery pipeline with enhanced reliability and efficiency
    """
    
    def __init__(self):
        """Initialize the pipeline components"""
        # Initialize API health monitor
        self.api_monitor = get_api_health_monitor()
        self.api_monitor.start_monitoring()
        
        # Initialize enhanced components
        self.dex_screener_client = EnhancedDexScreenerClient()
        self.dex_discovery = DexScreenerDiscovery()
        self.solscan_discovery = SolscanDiscovery()  # Add SolScan discovery
        self.memecoin_analyzer = get_memecoin_analyzer()
        
        # Initialize pipeline stages
        self.token_filter = TokenFilter()
        self.security_verifier = EnhancedSecurityVerifier()
        self.social_verifier = SocialVerifier()
        
        # Initialize queues for each stage
        self.discovery_queue = deque(maxlen=MAX_DISCOVERY_QUEUE_SIZE)
        self.filter_queue = deque(maxlen=MAX_FILTER_QUEUE_SIZE)
        self.security_queue = deque(maxlen=MAX_SECURITY_QUEUE_SIZE)
        self.social_queue = deque(maxlen=MAX_SOCIAL_QUEUE_SIZE)
        self.signals_queue = deque(maxlen=50)
        
        # Pipeline stats
        self.stats = self._load_stats()
        
        # Pipeline state
        self.running = False
        self.last_cycle_time = 0
        self.current_cycle_stats = {}
        
        # Set of processed token addresses to avoid duplicates
        self.processed_addresses = set()
        self.cycle_processed_addresses = set()
        
        # Start time for the pipeline
        self.start_time = time.time()
        
        logger.info("Perfect Hybrid Token Pipeline initialized")
    
    def _load_stats(self) -> Dict[str, Any]:
        """Load pipeline stats from file"""
        if os.path.exists(STATS_FILE):
            try:
                with open(STATS_FILE, 'r') as f:
                    stats = json.load(f)
                return stats
            except Exception as e:
                logger.error(f"Error loading stats: {e}")
        
        # Default stats
        return {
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
            }
        }
    
    def _save_stats(self):
        """Save pipeline stats to file"""
        self.stats["timestamp"] = int(time.time())
        try:
            with open(STATS_FILE, 'w') as f:
                json.dump(self.stats, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving stats: {e}")
    
    def _save_signals(self):
        """Save signals to file"""
        try:
            signals_data = {
                "timestamp": int(time.time()),
                "signals": list(self.signals_queue)
            }
            
            with open(SIGNALS_FILE, 'w') as f:
                json.dump(signals_data, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving signals: {e}")
    
    async def discover_tokens(self) -> List[Dict[str, Any]]:
        """Discover tokens from multiple sources"""
        logger.info("Starting token discovery from multiple sources")
        
        # Check API health to determine discovery strategy
        api_health = self.api_monitor.get_all_health()
        preferred_order = self.api_monitor.get_preferred_api_order(
            ["dexscreener", "helius", "jupiter"]
        )
        logger.info(f"API health status: {json.dumps(api_health)}")
        logger.info(f"Using preferred API order: {preferred_order}")
        
        all_discovered_tokens = []
        discovery_tasks = []
        
        # Use DexScreener as primary source
        discovery_tasks.append(self._discover_from_dexscreener())
        
        # Add SolScan as secondary source
        discovery_tasks.append(self._discover_from_solscan())
        
        # Run discovery tasks
        try:
            # Gather results (don't use wait_for to allow partial results even if some tasks fail)
            results = await asyncio.gather(*discovery_tasks, return_exceptions=True)
            
            for result in results:
                if isinstance(result, Exception):
                    logger.error(f"Discovery task failed: {result}")
                    continue
                
                if result and isinstance(result, list):
                    all_discovered_tokens.extend(result)
        except Exception as e:
            logger.error(f"Error gathering discovery results: {e}")
        
        # Prioritize and deduplicate tokens
        prioritized_tokens = self._prioritize_tokens(all_discovered_tokens)
        
        # Update stats
        self.stats["discoveries"]["latest"] = len(prioritized_tokens)
        self.stats["discoveries"]["total"] += len(prioritized_tokens)
        
        logger.info(f"Discovered {len(prioritized_tokens)} tokens from multiple sources")
        return prioritized_tokens
    
    async def _discover_from_dexscreener(self) -> List[Dict[str, Any]]:
        """Discover tokens using DexScreener"""
        try:
            logger.info("Starting DexScreener token discovery")
            tokens = await self.dex_discovery.discover_tokens()
            logger.info(f"DexScreener discovered {len(tokens)} tokens")
            return tokens
        except Exception as e:
            logger.error(f"Error in DexScreener discovery: {e}")
            logger.error(traceback.format_exc())
            return []
    
    async def _discover_from_solscan(self) -> List[Dict[str, Any]]:
        """Discover tokens using SolScan"""
        try:
            logger.info("Starting SolScan token discovery")
            tokens = await self.solscan_discovery.discover_tokens()
            logger.info(f"SolScan discovered {len(tokens)} tokens")
            return tokens
        except Exception as e:
            logger.error(f"Error in SolScan discovery: {e}")
            logger.error(traceback.format_exc())
            return []
    
    def _prioritize_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Prioritize tokens based on:
        1. Age (newer tokens have higher priority)
        2. Memecoin probability
        3. Market cap
        """
        # First, remove tokens we've already processed
        filtered_tokens = [
            token for token in tokens 
            if token.get("address") not in self.processed_addresses
            and token.get("address") not in self.cycle_processed_addresses
        ]
        
        # Mark these addresses as processed for this cycle
        for token in filtered_tokens:
            self.cycle_processed_addresses.add(token.get("address"))
        
        # Calculate memecoin probability for each token
        for token in filtered_tokens:
            # Use our enhanced memecoin analyzer
            analysis = self.memecoin_analyzer.estimate_memecoin_probability(
                token_address=token.get("address", ""),
                name=token.get("name", ""),
                symbol=token.get("symbol", ""),
                metrics={
                    "liquidity": token.get("liquidity", 0),
                    "market_cap": token.get("market_cap", 0),
                    "volume_24h": token.get("volume_24h", 0),
                    "price": token.get("price", 0)
                }
            )
            # Add probability to token data
            token["memecoin_probability"] = analysis["probability"]
            token["memecoin_classification"] = analysis["classification"]
        
        # Sort tokens by priority
        def priority_score(token):
            # Age-based score (newer is better)
            age_hours = token.get("age_hours", 48)  # Default to max age
            age_score = max(0, 1 - (age_hours / 48))  # 0-1 score, 0 for oldest, 1 for newest
            
            # Memecoin probability score
            memecoin_score = token.get("memecoin_probability", 0.5)
            
            # Market cap score (small to medium is better for new tokens)
            market_cap = token.get("market_cap", 0)
            if 70000 <= market_cap <= 11000000:
                mcap_score = 0.8
            elif market_cap > 0:
                mcap_score = 0.5
            else:
                mcap_score = 0.2
            
            # Combined score (age is most important)
            return (age_score * 0.6) + (memecoin_score * 0.3) + (mcap_score * 0.1)
        
        # Sort by priority score (highest first)
        prioritized_tokens = sorted(filtered_tokens, key=priority_score, reverse=True)
        
        # Limit total tokens to prevent overwhelming the pipeline
        return prioritized_tokens[:MAX_DISCOVERY_QUEUE_SIZE]
    
    async def process_discovery_queue(self):
        """Process the discovery queue to filter tokens"""
        logger.info(f"Processing discovery queue with {len(self.discovery_queue)} tokens")
        
        # Limit number of tokens processed per cycle for better rate limiting
        tokens_to_process = list(self.discovery_queue)[:MAX_FILTER_PARALLEL]
        
        if not tokens_to_process:
            logger.info("No tokens in discovery queue to filter")
            return
        
        try:
            # Process tokens in small batches to use market cap resolution efficiently
            batch_size = min(5, len(tokens_to_process))  # Small batches to avoid overwhelming APIs
            
            # Process tokens in batches for more efficient market cap resolution
            batched_tokens = []
            batch_results = []
            
            # Create batches
            for i in range(0, len(tokens_to_process), batch_size):
                batch = tokens_to_process[i:i+batch_size]
                batched_tokens.append(batch)
            
            # Process batches
            logger.info(f"Processing {len(batched_tokens)} batches with market cap resolution")
            
            for batch in batched_tokens:
                try:
                    # Process batch with market cap resolution
                    filtered_batch = await self._filter_token_async(batch)
                    batch_results.extend(filtered_batch)
                except Exception as batch_error:
                    logger.error(f"Error in batch filtering: {batch_error}")
                    # Fall back to individual token filtering
                    indiv_tasks = []
                    for token in batch:
                        indiv_tasks.append(asyncio.create_task(self._filter_token(token)))
                    if indiv_tasks:
                        await asyncio.gather(*indiv_tasks)
            
            # Add tokens that passed filtering to the filter queue
            for token in batch_results:
                if len(self.filter_queue) < MAX_FILTER_QUEUE_SIZE:
                    self.filter_queue.append(token)
                    logger.debug(f"Token {token.get('symbol')} passed batch filtering")
                else:
                    logger.warning("Filter queue full, dropping token")
            
        except Exception as e:
            logger.error(f"Error in batch filtering: {e}")
            
            # Fall back to traditional token-by-token filtering
            try:
                filter_tasks = []
                for token in tokens_to_process:
                    # Apply token filter (one by one)
                    filter_tasks.append(asyncio.create_task(self._filter_token(token)))
                
                # Wait for filter tasks to complete
                if filter_tasks:
                    await asyncio.gather(*filter_tasks)
            except Exception as fallback_error:
                logger.error(f"Error in fallback token filtering: {fallback_error}")
                
        # Remove processed tokens from the discovery queue
        for _ in range(min(len(tokens_to_process), len(self.discovery_queue))):
            self.discovery_queue.popleft()
        
        logger.info(f"Filtered {len(tokens_to_process)} tokens, {len(self.filter_queue)} passed filtering")
        
        # Update stats
        if len(tokens_to_process) > 0:
            pass_rate = (len(self.filter_queue) / len(tokens_to_process)) * 100
            self.stats["filtered"]["total_passed"] += len(self.filter_queue)
            self.stats["filtered"]["pass_rate"] = pass_rate
    
    async def _filter_token(self, token: Dict[str, Any]):
        """Apply filtering to a single token"""
        try:
            # Check if token passes filters
            # Use async version for better market cap resolution from alt sources
            passed = await self._filter_token_async([token])
            
            if passed and len(passed) > 0:
                # Token passed filtering, add to filter queue
                if len(self.filter_queue) < MAX_FILTER_QUEUE_SIZE:
                    self.filter_queue.append(passed[0])
                    logger.debug(f"Token {passed[0].get('symbol')} passed filtering")
                else:
                    logger.warning("Filter queue full, dropping token")
        except Exception as e:
            logger.error(f"Error filtering token: {e}")
            # Fall back to standard filtering if async fails
            try:
                passed = filter_tokens([token], resolve_missing_market_cap=False)
                if passed and len(passed) > 0:
                    if len(self.filter_queue) < MAX_FILTER_QUEUE_SIZE:
                        self.filter_queue.append(passed[0])
                        logger.debug(f"Token {passed[0].get('symbol')} passed filtering (fallback)")
                    else:
                        logger.warning("Filter queue full, dropping token")
            except Exception as inner_e:
                logger.error(f"Error in fallback filtering: {inner_e}")
                
    async def _filter_token_async(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Apply async filtering to tokens with market cap resolution
        
        This function uses the filter_tokens function with the resolve_missing_market_cap option
        which will attempt to fetch market cap data from alternative sources like BirdEye
        when it's missing from the primary source.
        """
        try:
            # Create an event loop for async filtering
            loop = asyncio.get_event_loop()
            
            # Use the filter_tokens function with async operation
            from token_filter import filter_tokens_async
            
            # Apply filtering with market cap resolution
            return await filter_tokens_async(
                tokens,
                resolve_missing_market_cap=True
            )
        except Exception as e:
            logger.error(f"Error in async token filtering: {e}")
            # Fall back to synchronous filtering
            return filter_tokens(tokens, resolve_missing_market_cap=False)
    
    async def process_filter_queue(self):
        """Process the filter queue to verify security"""
        logger.info(f"Processing filter queue with {len(self.filter_queue)} tokens")
        
        # Limit number of tokens processed per cycle
        tokens_to_process = list(self.filter_queue)[:MAX_SECURITY_PARALLEL]
        
        if not tokens_to_process:
            logger.info("No tokens in filter queue to verify")
            return
        
        # Process tokens in parallel
        verify_tasks = []
        for token in tokens_to_process:
            # Apply security verification
            verify_tasks.append(asyncio.create_task(self._verify_token_security(token)))
        
        # Wait for verify tasks to complete
        await asyncio.gather(*verify_tasks)
        
        # Remove processed tokens from the filter queue
        for _ in range(min(len(tokens_to_process), len(self.filter_queue))):
            self.filter_queue.popleft()
        
        logger.info(f"Verified {len(tokens_to_process)} tokens, {len(self.security_queue)} passed security")
        
        # Update stats
        if len(tokens_to_process) > 0:
            pass_rate = (len(self.security_queue) / len(tokens_to_process)) * 100
            self.stats["verified"]["total_passed"] += len(self.security_queue)
            self.stats["verified"]["pass_rate"] = pass_rate
    
    async def _verify_token_security(self, token: Dict[str, Any]):
        """Apply security verification to a single token with enhanced error handling"""
        try:
            # Verify token security using improved error handling
            try:
                # Type check all inputs that could cause string/int comparison issues
                if "holder_count" in token and not isinstance(token["holder_count"], int):
                    try:
                        token["holder_count"] = int(token["holder_count"])
                    except (ValueError, TypeError):
                        token["holder_count"] = 0
                
                # Renamed method call to match SecurityVerifier implementation
                verified = await self.security_verifier.verify_security([token])
                
                if verified and len(verified) > 0:
                    # Token passed security verification, add to security queue
                    if len(self.security_queue) < MAX_SECURITY_QUEUE_SIZE:
                        self.security_queue.append(verified[0])
                        logger.debug(f"Token {verified[0].get('symbol')} passed security verification")
                    else:
                        logger.warning("Security queue full, dropping token")
            except Exception as verify_error:
                logger.error(f"Error in security verification for token {token.get('address', 'unknown')}: {str(verify_error)}")
                logger.debug(f"Detailed security verification error: {traceback.format_exc()}")
        except Exception as e:
            # Catch-all for critical unexpected errors
            logger.error(f"Critical error in token security verification: {e}")
            logger.debug(f"Critical error traceback: {traceback.format_exc()}")
    
    async def process_security_queue(self):
        """Process the security queue to verify social metrics"""
        logger.info(f"Processing security queue with {len(self.security_queue)} tokens")
        
        # Limit number of tokens processed per cycle
        tokens_to_process = list(self.security_queue)[:MAX_SOCIAL_PARALLEL]
        
        if not tokens_to_process:
            logger.info("No tokens in security queue to verify social metrics")
            return
        
        # Process tokens in parallel
        social_tasks = []
        for token in tokens_to_process:
            # Apply social verification
            social_tasks.append(asyncio.create_task(self._verify_token_social(token)))
        
        # Wait for social tasks to complete
        await asyncio.gather(*social_tasks)
        
        # Remove processed tokens from the security queue
        for _ in range(min(len(tokens_to_process), len(self.security_queue))):
            self.security_queue.popleft()
        
        logger.info(f"Verified social metrics for {len(tokens_to_process)} tokens, {len(self.social_queue)} passed")
        
        # Update stats
        if len(tokens_to_process) > 0:
            pass_rate = (len(self.social_queue) / len(tokens_to_process)) * 100
            self.stats["social_verified"]["total_passed"] += len(self.social_queue)
            self.stats["social_verified"]["pass_rate"] = pass_rate
    
    async def _verify_token_social(self, token: Dict[str, Any]):
        """Apply social verification to a single token"""
        try:
            # Verify token social metrics
            verified = await verify_tokens_social([token])
            
            if verified and len(verified) > 0:
                # Token passed social verification, add to social queue
                if len(self.social_queue) < MAX_SOCIAL_QUEUE_SIZE:
                    self.social_queue.append(verified[0])
                    logger.debug(f"Token {verified[0].get('symbol')} passed social verification")
                else:
                    logger.warning("Social queue full, dropping token")
        except Exception as e:
            logger.error(f"Error verifying token social metrics: {e}")
    
    async def process_social_queue(self):
        """Process the social queue to generate signals"""
        logger.info(f"Processing social queue with {len(self.social_queue)} tokens")
        
        # Process all tokens in the social queue
        tokens_to_process = list(self.social_queue)
        
        if not tokens_to_process:
            logger.info("No tokens in social queue to generate signals")
            return
        
        # Generate signals for each token
        signals_sent = 0
        for token in tokens_to_process:
            try:
                # Generate signal
                signal = self._generate_signal(token)
                
                # Add to signals queue
                if signal:
                    self.signals_queue.append(signal)
                    logger.info(f"Generated signal for {token.get('symbol')}")
                    
                    # Send signal to Telegram via dispatcher
                    try:
                        # Format signal for channel
                        channel_signal = {
                            "symbol": token.get("symbol"),
                            "name": token.get("name"),
                            "address": token.get("address"),
                            "price": token.get("price", 0),
                            "market_cap": token.get("market_cap", 0),
                            "liquidity": token.get("liquidity", 0),
                            "volume_24h": token.get("volume_24h", 0),
                            "age_hours": token.get("age_hours", 0),
                            "confidence": signal.get("confidence", 70),
                            "bullish_factors": token.get("bullish_factors", []),
                            "risk_level": token.get("risk_level", 3),
                            "signal_type": "BUY",
                            "created_at": datetime.now().isoformat()
                        }
                        
                        # Queue signal for sending
                        await signal_dispatcher.queue_signal(channel_signal)
                        signals_sent += 1
                        logger.info(f"Queued signal for {token.get('symbol')} for sending to Telegram")
                    except Exception as e:
                        logger.error(f"Error queuing signal for Telegram: {e}")
                
                # Add to processed addresses
                self.processed_addresses.add(token.get("address"))
            except Exception as e:
                logger.error(f"Error generating signal for {token.get('symbol')}: {e}")
        
        # Clear social queue
        self.social_queue.clear()
        
        # Save signals
        self._save_signals()
        
        # Process queued signals
        try:
            sent_count = await signal_dispatcher.process_pending_signals()
            if sent_count > 0:
                logger.info(f"Sent {sent_count} signals to Telegram")
        except Exception as e:
            logger.error(f"Error processing pending signals: {e}")
        
        logger.info(f"Generated {len(tokens_to_process)} signals, queued {signals_sent} for Telegram")
    
    def _generate_signal(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """Generate a buy signal for a token"""
        now = datetime.now().isoformat()
        
        # Calculate confidence score based on all metrics
        confidence = self._calculate_confidence_score(token)
        
        # Generate signal
        signal = {
            "type": "buy",
            "token": token.get("symbol"),
            "name": token.get("name"),
            "address": token.get("address"),
            "price": token.get("price"),
            "market_cap": token.get("market_cap"),
            "liquidity": token.get("liquidity"),
            "confidence": confidence,
            "age_hours": token.get("age_hours"),
            "memecoin_probability": token.get("memecoin_probability", 0.5),
            "timestamp": now
        }
        
        return signal
    
    def _calculate_confidence_score(self, token: Dict[str, Any]) -> float:
        """Calculate confidence score for a token"""
        # Start with base confidence
        confidence = 70.0
        
        # Age factor (newer is better)
        age_hours = token.get("age_hours", 48)
        if age_hours < 6:
            confidence += 15.0
        elif age_hours < 12:
            confidence += 10.0
        elif age_hours < 24:
            confidence += 5.0
        
        # Memecoin probability factor
        memecoin_prob = token.get("memecoin_probability", 0.5)
        if memecoin_prob >= 0.8:
            confidence += 10.0
        elif memecoin_prob >= 0.6:
            confidence += 5.0
        
        # Market cap factor (ideal range is 70k-5M)
        market_cap = token.get("market_cap", 0)
        if 70000 <= market_cap <= 5000000:
            confidence += 8.0
        elif 5000000 < market_cap <= 11000000:
            confidence += 4.0
        
        # Social factor
        social_score = token.get("social_score", 0)
        if social_score >= 70:
            confidence += 12.0
        elif social_score >= 50:
            confidence += 8.0
        elif social_score >= 30:
            confidence += 4.0
        
        # Cap confidence at 100
        return min(100.0, confidence)
    
    async def run_cycle(self):
        """Run a complete discovery cycle"""
        cycle_start = time.time()
        logger.info(f"Starting new discovery cycle after {cycle_start - self.last_cycle_time:.1f} seconds")
        
        # Reset cycle-specific state
        self.cycle_processed_addresses = set()
        self.current_cycle_stats = {}
        
        try:
            # Step 1: Discover tokens
            discovered_tokens = await self.discover_tokens()
            
            # Add discovered tokens to discovery queue
            for token in discovered_tokens:
                # Respect queue size limit
                if len(self.discovery_queue) < MAX_DISCOVERY_QUEUE_SIZE:
                    self.discovery_queue.append(token)
                else:
                    break
            
            # Step 2: Process discovery queue (filter tokens)
            await self.process_discovery_queue()
            
            # Step 3: Process filter queue (security verification)
            await self.process_filter_queue()
            
            # Step 4: Process security queue (social verification)
            await self.process_security_queue()
            
            # Step 5: Process social queue (generate signals)
            await self.process_social_queue()
            
            # Save stats
            self._save_stats()
            
            # Update cycle time
            self.last_cycle_time = cycle_start
            
            # Calculate cycle duration
            cycle_duration = time.time() - cycle_start
            logger.info(f"Cycle completed in {cycle_duration:.2f} seconds")
            
            # Return cycle duration for adaptive sleep
            return cycle_duration
            
        except Exception as e:
            logger.error(f"Error in discovery cycle: {e}")
            logger.error(traceback.format_exc())
            return 0
    
    async def run(self):
        """Run the pipeline continuously"""
        logger.info("Starting perfect hybrid token pipeline")
        self.running = True
        self.last_cycle_time = time.time()
        
        try:
            while self.running:
                # Run a complete cycle
                cycle_duration = await self.run_cycle()
                
                # Sleep until next cycle (adjust for cycle duration)
                sleep_time = max(1, CYCLE_INTERVAL - cycle_duration)
                logger.info(f"Sleeping for {sleep_time:.2f} seconds until next cycle")
                await asyncio.sleep(sleep_time)
                
        except asyncio.CancelledError:
            logger.info("Pipeline task cancelled")
            self.running = False
        except Exception as e:
            logger.error(f"Unhandled error in pipeline: {e}")
            logger.error(traceback.format_exc())
            self.running = False
        finally:
            # Clean up resources
            await self.close()
    
    async def close(self):
        """Clean up resources"""
        logger.info("Closing pipeline resources")
        
        try:
            # Close discovery resources
            await self.dex_discovery.close()
            await self.solscan_discovery.close()
            
            # Save final stats
            self._save_stats()
            self._save_signals()
            
            logger.info("Pipeline resources closed")
        except Exception as e:
            logger.error(f"Error closing pipeline resources: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get pipeline stats"""
        stats = {
            "discovered_tokens": self.stats["discoveries"]["total"],
            "filtered_tokens": self.stats["filtered"]["total_passed"],
            "security_verified": self.stats["verified"]["total_passed"],
            "social_verified": self.stats["social_verified"]["total_passed"],
            "filtered_pass_rate": round(self.stats["filtered"]["pass_rate"]),
            "security_pass_rate": round(self.stats["verified"]["pass_rate"]),
            "social_pass_rate": round(self.stats["social_verified"]["pass_rate"]),
            "last_update": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "api_status": {
                name: status.get("status", "unknown") 
                for name, status in self.api_monitor.get_all_health().items()
            },
            "pipeline_status": "active" if self.running else "stopped",
            "uptime_hours": round((time.time() - self.start_time) / 3600, 1),
            "queue_sizes": {
                "discovery": len(self.discovery_queue),
                "filter": len(self.filter_queue),
                "security": len(self.security_queue),
                "social": len(self.social_queue),
                "signals": len(self.signals_queue)
            }
        }
        
        return stats

# Singleton instance
_pipeline_instance = None

def get_pipeline() -> PerfectHybridPipeline:
    """Get the singleton pipeline instance"""
    global _pipeline_instance
    if _pipeline_instance is None:
        _pipeline_instance = PerfectHybridPipeline()
    return _pipeline_instance

async def main():
    """Run the pipeline as a standalone script"""
    pipeline = get_pipeline()
    
    try:
        # Run the pipeline
        await pipeline.run()
    except KeyboardInterrupt:
        logger.info("Pipeline stopped by user")
    finally:
        # Clean up resources
        await pipeline.close()

if __name__ == "__main__":
    asyncio.run(main())