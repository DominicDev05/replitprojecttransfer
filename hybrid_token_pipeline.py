"""
hybrid_token_pipeline.py

An improved token pipeline that combines batch processing with more frequent cycles,
token prioritization, and backpressure mechanisms for better efficiency.
"""
import asyncio
import logging
import os
import time
import json
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple, Set

# Import existing components
from optimized_dex_discovery import DexScreenerDiscovery
from helius_discovery import OptimizedHeliusDiscovery as HeliusDiscovery
from token_filter import filter_tokens, TokenFilter
from security_verification import SecurityVerifier
from social_verification import SocialVerifier, verify_tokens_social
from api_cache import ApiHealthMonitor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('hybrid_pipeline.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('hybrid_pipeline')

# Constants
CYCLE_INTERVAL = 600  # 10 minutes in seconds
MAX_DISCOVERY_PARALLEL = 10
MAX_FILTER_PARALLEL = 8
MAX_SECURITY_PARALLEL = 5
MAX_SOCIAL_PARALLEL = 3

# Queue size limits for backpressure
MAX_FILTER_QUEUE_SIZE = 50
MAX_SECURITY_QUEUE_SIZE = 30
MAX_SOCIAL_QUEUE_SIZE = 20

RESULTS_DIR = 'data'
STATS_FILE = os.path.join(RESULTS_DIR, 'pipeline_stats.json')

# Ensure results directory exists
os.makedirs(RESULTS_DIR, exist_ok=True)

class HybridPipeline:
    """
    Hybrid token pipeline that combines batch processing with prioritization,
    more frequent cycles, and backpressure mechanisms.
    """
    def __init__(self):
        self.api_health = ApiHealthMonitor()
        self.discovery_queue = asyncio.Queue()
        self.filter_queue = asyncio.Queue()
        self.security_queue = asyncio.Queue()
        self.social_queue = asyncio.Queue()
        self.processed_tokens = set()  # Track processed tokens to avoid duplicates
        self.in_process_tokens = set()  # Track tokens currently being processed
        self.stats = self._load_stats()
        self.last_cycle_time = 0
        self.pipeline_running = True
        
        # API rate limiting tracking
        self.api_call_counters = {
            'birdeye': {'count': 0, 'reset_time': time.time()},
            'dexscreener': {'count': 0, 'reset_time': time.time()},
            'jupiter': {'count': 0, 'reset_time': time.time()},
            'solscan': {'count': 0, 'reset_time': time.time()},
            'helius': {'count': 0, 'reset_time': time.time()}
        }
        
        # API rate limits (calls per minute)
        self.api_rate_limits = {
            'birdeye': 60,     # 1 call per second
            'dexscreener': 30, # 1 call per 2 seconds
            'jupiter': 60,     # 1 call per second
            'solscan': 20,     # 1 call per 3 seconds 
            'helius': 40       # 1 call per 1.5 seconds
        }
        
    def _load_stats(self) -> Dict[str, Any]:
        """Load pipeline statistics from file"""
        try:
            if os.path.exists(STATS_FILE):
                with open(STATS_FILE, 'r') as f:
                    return json.load(f)
            else:
                return {
                    'timestamp': int(time.time()),
                    'discoveries': {'total': 0, 'latest': 0},
                    'filtered': {'total_passed': 0, 'pass_rate': 0.0},
                    'verified': {'total_passed': 0, 'pass_rate': 0.0},
                    'social_verified': {'total_passed': 0, 'pass_rate': 0.0}
                }
        except Exception as e:
            logger.error(f"Error loading stats: {e}")
            # Return default stats if loading fails
            return {
                'timestamp': int(time.time()),
                'discoveries': {'total': 0, 'latest': 0},
                'filtered': {'total_passed': 0, 'pass_rate': 0.0},
                'verified': {'total_passed': 0, 'pass_rate': 0.0},
                'social_verified': {'total_passed': 0, 'pass_rate': 0.0}
            }
    
    def _save_stats(self):
        """Save pipeline statistics to file"""
        try:
            with open(STATS_FILE, 'w') as f:
                json.dump(self.stats, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving stats: {e}")
    
    async def run(self):
        """Run the hybrid pipeline continuously"""
        logger.info("Starting hybrid token pipeline")
        self.api_health.start_monitoring()
        
        try:
            while self.pipeline_running:
                # Check if it's time for a new discovery cycle
                current_time = time.time()
                time_since_last_cycle = current_time - self.last_cycle_time
                
                if time_since_last_cycle >= CYCLE_INTERVAL:
                    # Check if previous cycle is still processing
                    if (self.discovery_queue.empty() and 
                        self.filter_queue.empty() and 
                        self.security_queue.empty() and 
                        self.social_queue.empty()):
                        
                        logger.info(f"Starting new discovery cycle after {time_since_last_cycle:.1f} seconds")
                        self.last_cycle_time = current_time
                        
                        # Start discovery cycle
                        await self._run_discovery_cycle()
                    else:
                        logger.warning("Previous cycle still processing, skipping new discovery")
                        # Log queue sizes for debugging
                        logger.info(f"Queue sizes - Discovery: {self.discovery_queue.qsize()}, " +
                                    f"Filter: {self.filter_queue.qsize()}, " +
                                    f"Security: {self.security_queue.qsize()}, " +
                                    f"Social: {self.social_queue.qsize()}")
                
                # Process tokens in each stage
                discovery_task = asyncio.create_task(self._process_discovery_queue())
                filter_task = asyncio.create_task(self._process_filter_queue())
                security_task = asyncio.create_task(self._process_security_queue())
                social_task = asyncio.create_task(self._process_social_queue())
                
                # Wait for all processing tasks to complete
                await asyncio.gather(
                    discovery_task, 
                    filter_task, 
                    security_task, 
                    social_task
                )
                
                # Save stats
                self._save_stats()
                
                # Short sleep to prevent CPU spinning
                await asyncio.sleep(1)
                
        except Exception as e:
            logger.error(f"Pipeline error: {e}", exc_info=True)
        finally:
            self.api_health.stop_monitoring()
            logger.info("Hybrid token pipeline stopped")
    
    async def _run_discovery_cycle(self):
        """Run a full discovery cycle"""
        try:
            # Run discovery from multiple sources in parallel
            logger.info("Starting token discovery from multiple sources")
            
            # Initialize discovery modules
            dexscreener_discovery = DexScreenerDiscovery()
            helius_discovery = HeliusDiscovery()
            
            # Track API calls for rate limiting
            self._increment_api_counter('dexscreener')
            self._increment_api_counter('helius')
            
            try:
                # Run discovery tasks
                dexscreener_task = asyncio.create_task(dexscreener_discovery.discover_tokens())
                helius_task = asyncio.create_task(helius_discovery.discover_tokens())
                
                # Wait for all discovery tasks
                dexscreener_results, helius_results = await asyncio.gather(
                    dexscreener_task,
                    helius_task
                )
            finally:
                # Ensure sessions are closed
                await dexscreener_discovery.close()
                await helius_discovery.close()
            
            # Combine results and deduplicate
            all_tokens = []
            all_tokens.extend(dexscreener_results)
            all_tokens.extend(helius_results)
            
            # Update stats
            self.stats['discoveries']['latest'] = len(all_tokens)
            self.stats['discoveries']['total'] += len(all_tokens)
            
            logger.info(f"Discovered {len(all_tokens)} tokens in this cycle")
            
            # Add tokens to discovery queue for processing
            for token in all_tokens:
                if token['address'] not in self.processed_tokens:
                    # Calculate priority score (0-100)
                    priority_score = self._calculate_priority_score(token)
                    # Add to queue with priority
                    await self.discovery_queue.put((priority_score, token))
                    
        except Exception as e:
            logger.error(f"Discovery cycle error: {e}", exc_info=True)
    
    def _calculate_priority_score(self, token: Dict[str, Any]) -> int:
        """
        Calculate priority score for a token (0-100)
        Higher score = higher priority
        """
        score = 50  # Default middle score
        
        try:
            # Age factor (newer = higher priority)
            age_hours = token.get('age_hours', 48)
            if age_hours < 12:
                score += 30
            elif age_hours < 24:
                score += 20
            elif age_hours < 36:
                score += 10
            
            # Market cap factor (mid range = higher priority)
            market_cap = token.get('market_cap', 0)
            if 100000 <= market_cap <= 5000000:
                score += 10
            
            # Liquidity factor
            liquidity = token.get('liquidity', 0)
            if 50000 <= liquidity <= 200000:
                score += 10
            
            # Ensure score is within bounds
            score = max(0, min(100, score))
            
        except Exception:
            # If any error in calculation, use default score
            pass
            
        return score
    
    def _increment_api_counter(self, api_name: str):
        """Increment API call counter for rate limiting"""
        if api_name in self.api_call_counters:
            # Check if we need to reset the counter (1 minute window)
            current_time = time.time()
            if current_time - self.api_call_counters[api_name]['reset_time'] >= 60:
                # Reset counter
                self.api_call_counters[api_name]['count'] = 0
                self.api_call_counters[api_name]['reset_time'] = current_time
            
            # Increment counter
            self.api_call_counters[api_name]['count'] += 1
    
    async def _process_discovery_queue(self):
        """Process tokens in the discovery queue"""
        processed_count = 0
        
        # Check if downstream queue is nearing capacity
        if self.filter_queue.qsize() >= MAX_FILTER_QUEUE_SIZE * 0.8:
            logger.info(f"Filter queue at {self.filter_queue.qsize()}/{MAX_FILTER_QUEUE_SIZE}, slowing discovery")
            # Process fewer tokens when downstream is busy
            adaptive_limit = min(3, self._get_adaptive_limit(MAX_DISCOVERY_PARALLEL))
        else:
            adaptive_limit = self._get_adaptive_limit(MAX_DISCOVERY_PARALLEL)
        
        # Process up to the adaptive limit
        while not self.discovery_queue.empty() and processed_count < adaptive_limit:
            try:
                # Get highest priority token
                priority, token = await self.discovery_queue.get()
                
                # Mark as processed to avoid duplicates
                self.processed_tokens.add(token['address'])
                
                # Check if token is already in process
                if token['address'] in self.in_process_tokens:
                    # This token is already in process, give it highest priority
                    await self.filter_queue.put((-1, token))
                else:
                    # New token, use calculated priority
                    await self.filter_queue.put((priority, token))
                    # Mark as in process
                    self.in_process_tokens.add(token['address'])
                
                processed_count += 1
                self.discovery_queue.task_done()
                
            except Exception as e:
                logger.error(f"Error processing discovery queue: {e}")
                # If error, still mark task as done
                self.discovery_queue.task_done()
        
        return processed_count
    
    async def _process_filter_queue(self):
        """Process tokens in the filter queue"""
        filtered_tokens = []
        processing_tasks = []
        
        # Check if downstream queue is nearing capacity
        if self.security_queue.qsize() >= MAX_SECURITY_QUEUE_SIZE * 0.8:
            logger.info(f"Security queue at {self.security_queue.qsize()}/{MAX_SECURITY_QUEUE_SIZE}, slowing filtering")
            # Process fewer tokens when downstream is busy
            adaptive_limit = min(2, self._get_adaptive_limit(MAX_FILTER_PARALLEL, 'dexscreener'))
        else:
            adaptive_limit = self._get_adaptive_limit(MAX_FILTER_PARALLEL, 'dexscreener')
        
        # Collect tokens to process in this batch
        while not self.filter_queue.empty() and len(processing_tasks) < adaptive_limit:
            try:
                # Get highest priority token
                priority, token = await self.filter_queue.get()
                
                # Create filtering task
                task = asyncio.create_task(self._filter_token(priority, token))
                processing_tasks.append(task)
                
            except Exception as e:
                logger.error(f"Error setting up filter task: {e}")
                # If error, still mark task as done
                self.filter_queue.task_done()
        
        # Process all filtering tasks
        if processing_tasks:
            results = await asyncio.gather(*processing_tasks, return_exceptions=True)
            
            for result in results:
                if isinstance(result, Exception):
                    logger.error(f"Filter task error: {result}")
                elif result:
                    filtered_tokens.append(result)
        
        # Update stats if we processed any tokens
        if processing_tasks:
            filtered_count = len(filtered_tokens)
            total_count = len(processing_tasks)
            
            # Avoid division by zero
            pass_rate = (filtered_count / total_count * 100) if total_count > 0 else 0
            
            # Update stats
            self.stats['filtered']['total_passed'] += filtered_count
            self.stats['filtered']['pass_rate'] = pass_rate
            
            logger.info(f"Filtered {total_count} tokens, {filtered_count} passed ({pass_rate:.1f}%)")
        
        return len(processing_tasks)
    
    async def _filter_token(self, priority: int, token: Dict[str, Any]) -> Optional[Tuple[int, Dict[str, Any]]]:
        """Filter a single token"""
        try:
            # Track API call
            self._increment_api_counter('dexscreener')
            
            # Use the synchronous filter_tokens function
            filter_result = filter_tokens([token])
            
            # Mark filter queue task as done
            self.filter_queue.task_done()
            
            # If token passed filtering, add to security queue
            if filter_result and len(filter_result) > 0:
                filtered_token = filter_result[0]
                
                # Check if we have capacity in security queue
                if self.security_queue.qsize() < MAX_SECURITY_QUEUE_SIZE:
                    # Use highest priority if token is already in process
                    if token['address'] in self.in_process_tokens:
                        await self.security_queue.put((-1, filtered_token))
                    else:
                        await self.security_queue.put((priority, filtered_token))
                        self.in_process_tokens.add(token['address'])
                    
                    return priority, filtered_token
                else:
                    logger.warning(f"Security queue full ({MAX_SECURITY_QUEUE_SIZE}), dropping token {token.get('symbol')}")
            
            return None
            
        except Exception as e:
            logger.error(f"Error filtering token {token.get('symbol')}: {e}")
            # Mark task as done even if there was an error
            self.filter_queue.task_done()
            return None
    
    async def _process_security_queue(self):
        """Process tokens in the security queue"""
        verified_tokens = []
        processing_tasks = []
        
        # Check if downstream queue is nearing capacity
        if self.social_queue.qsize() >= MAX_SOCIAL_QUEUE_SIZE * 0.8:
            logger.info(f"Social queue at {self.social_queue.qsize()}/{MAX_SOCIAL_QUEUE_SIZE}, slowing security verification")
            # Process fewer tokens when downstream is busy
            adaptive_limit = min(2, self._get_adaptive_limit(MAX_SECURITY_PARALLEL, 'solscan'))
        else:
            adaptive_limit = self._get_adaptive_limit(MAX_SECURITY_PARALLEL, 'solscan')
        
        # Collect tokens to process in this batch
        while not self.security_queue.empty() and len(processing_tasks) < adaptive_limit:
            try:
                # Get highest priority token
                priority, token = await self.security_queue.get()
                
                # Create verification task
                task = asyncio.create_task(self._verify_token_security(priority, token))
                processing_tasks.append(task)
                
            except Exception as e:
                logger.error(f"Error setting up security task: {e}")
                # If error, still mark task as done
                self.security_queue.task_done()
        
        # Process all verification tasks
        if processing_tasks:
            results = await asyncio.gather(*processing_tasks, return_exceptions=True)
            
            for result in results:
                if isinstance(result, Exception):
                    logger.error(f"Security task error: {result}")
                elif result:
                    verified_tokens.append(result)
        
        # Update stats if we processed any tokens
        if processing_tasks:
            verified_count = len(verified_tokens)
            total_count = len(processing_tasks)
            
            # Avoid division by zero
            pass_rate = (verified_count / total_count * 100) if total_count > 0 else 0
            
            # Update stats
            self.stats['verified']['total_passed'] += verified_count
            self.stats['verified']['pass_rate'] = pass_rate
            
            logger.info(f"Security verified {total_count} tokens, {verified_count} passed ({pass_rate:.1f}%)")
        
        return len(processing_tasks)
    
    async def _verify_token_security(self, priority: int, token: Dict[str, Any]) -> Optional[Tuple[int, Dict[str, Any]]]:
        """Verify security for a single token"""
        try:
            # Track API call
            self._increment_api_counter('solscan')
            
            # Initialize security verifier
            security_verifier = SecurityVerifier()
            
            # Apply security verification
            verify_result = await security_verifier.verify_tokens([token])
            
            # Mark security queue task as done
            self.security_queue.task_done()
            
            # If token passed verification, add to social queue
            if verify_result and len(verify_result) > 0:
                verified_token = verify_result[0]
                
                # Check if we have capacity in social queue
                if self.social_queue.qsize() < MAX_SOCIAL_QUEUE_SIZE:
                    # Use highest priority if token is already in process  
                    if token['address'] in self.in_process_tokens:
                        await self.social_queue.put((-1, verified_token))
                    else:
                        await self.social_queue.put((priority, verified_token))
                        self.in_process_tokens.add(token['address'])
                    
                    return priority, verified_token
                else:
                    logger.warning(f"Social queue full ({MAX_SOCIAL_QUEUE_SIZE}), dropping token {token.get('symbol')}")
            
            return None
            
        except Exception as e:
            logger.error(f"Error verifying token {token.get('symbol')}: {e}")
            # Mark task as done even if there was an error
            self.security_queue.task_done()
            return None
    
    async def _process_social_queue(self):
        """Process tokens in the social queue"""
        social_verified_tokens = []
        processing_tasks = []
        
        # Get adaptive limit based on API health
        adaptive_limit = self._get_adaptive_limit(MAX_SOCIAL_PARALLEL, 'jupiter')
        
        # Collect tokens to process in this batch
        while not self.social_queue.empty() and len(processing_tasks) < adaptive_limit:
            try:
                # Get highest priority token
                priority, token = await self.social_queue.get()
                
                # Create social verification task
                task = asyncio.create_task(self._verify_social_metrics(priority, token))
                processing_tasks.append(task)
                
            except Exception as e:
                logger.error(f"Error setting up social task: {e}")
                # If error, still mark task as done
                self.social_queue.task_done()
        
        # Process all social verification tasks
        if processing_tasks:
            results = await asyncio.gather(*processing_tasks, return_exceptions=True)
            
            for result in results:
                if isinstance(result, Exception):
                    logger.error(f"Social task error: {result}")
                elif result:
                    social_verified_tokens.append(result)
                    
                    # Remove from in-process set since it's fully processed
                    token_address = result[1].get('address')
                    if token_address and token_address in self.in_process_tokens:
                        self.in_process_tokens.remove(token_address)
        
        # Update stats if we processed any tokens
        if processing_tasks:
            verified_count = len(social_verified_tokens)
            total_count = len(processing_tasks)
            
            # Avoid division by zero
            pass_rate = (verified_count / total_count * 100) if total_count > 0 else 0
            
            # Update stats
            self.stats['social_verified']['total_passed'] += verified_count
            self.stats['social_verified']['pass_rate'] = pass_rate
            
            logger.info(f"Social verified {total_count} tokens, {verified_count} passed ({pass_rate:.1f}%)")
        
        return len(processing_tasks)
    
    async def _verify_social_metrics(self, priority: int, token: Dict[str, Any]) -> Optional[Tuple[int, Dict[str, Any]]]:
        """Verify social metrics for a single token"""
        try:
            # Track API call
            self._increment_api_counter('jupiter')  # Assuming social verification uses Jupiter
            
            # Apply social verification
            verify_result = await verify_tokens_social([token])
            
            # Mark social queue task as done
            self.social_queue.task_done()
            
            # If token passed verification, it's fully verified
            if verify_result and len(verify_result) > 0:
                final_token = verify_result[0]
                
                # Token has completed the entire pipeline!
                logger.info(f"Token {final_token.get('symbol')} ({final_token.get('address')}) completed full pipeline")
                
                # Here you would add code to send signals or save to a final verified list
                
                return priority, final_token
            
            return None
            
        except Exception as e:
            logger.error(f"Error social verifying token {token.get('symbol')}: {e}")
            # Mark task as done even if there was an error
            self.social_queue.task_done()
            return None
    
    def _get_adaptive_limit(self, base_limit: int, api_name: str = None) -> int:
        """
        Get adaptive processing limit based on API health and rate limits
        """
        # If specific API is provided, check its rate limit
        if api_name and api_name in self.api_call_counters:
            # Check if we need to reset the counter (1 minute window)
            current_time = time.time()
            if current_time - self.api_call_counters[api_name]['reset_time'] >= 60:
                # Reset counter
                self.api_call_counters[api_name]['count'] = 0
                self.api_call_counters[api_name]['reset_time'] = current_time
            
            # Calculate remaining capacity as percentage
            rate_limit = self.api_rate_limits.get(api_name, 30)
            current_usage = self.api_call_counters[api_name]['count']
            remaining_capacity = 1.0 - (current_usage / rate_limit)
            
            # If we're near limit, reduce dramatically
            if remaining_capacity < 0.2:
                return 1  # Absolute minimum
            elif remaining_capacity < 0.5:
                return max(1, int(base_limit * 0.3))
        
        # Get API health statuses
        health_statuses = {
            'birdeye': self.api_health.get_health_status('birdeye'),
            'dexscreener': self.api_health.get_health_status('dexscreener'),
            'jupiter': self.api_health.get_health_status('jupiter'),
            'solscan': self.api_health.get_health_status('solscan'),
            'helius': self.api_health.get_health_status('helius')
        }
        
        # Count degraded or down APIs
        degraded_count = sum(1 for status in health_statuses.values() 
                           if status in ['degraded', 'down'])
        
        # Reduce limit based on degraded API count
        if degraded_count >= 3:
            # Multiple APIs are having issues, reduce to 25%
            return max(1, int(base_limit * 0.25))
        elif degraded_count >= 1:
            # At least one API is having issues, reduce to 50%
            return max(1, int(base_limit * 0.5))
        else:
            # All APIs healthy, use full limit
            return base_limit

    def stop(self):
        """Stop the pipeline safely"""
        logger.info("Stopping pipeline...")
        self.pipeline_running = False

async def main():
    """Run the hybrid token pipeline"""
    pipeline = HybridPipeline()
    try:
        await pipeline.run()
    except KeyboardInterrupt:
        pipeline.stop()
        logger.info("Pipeline stopped by user")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Pipeline stopped by user")
    except Exception as e:
        logger.error(f"Unhandled exception: {e}", exc_info=True)