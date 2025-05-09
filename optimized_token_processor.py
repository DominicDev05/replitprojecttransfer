#!/usr/bin/env python3
"""
Optimized Token Processor

This module implements parallel token processing with:
1. Batch processing of tokens
2. Deduplication of discovered tokens
3. Efficient memory usage with streaming processing
4. Optimized caching strategies
"""

import os
import sys
import time
import json
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Set, Tuple
from collections import deque, OrderedDict

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import optimized verification
try:
    from optimized_security_verification import OptimizedSecurityVerifier
except ImportError:
    logger.error("optimized_security_verification not found")
    sys.exit(1)

# Constants
BATCH_SIZE = 10  # Process tokens in batches of this size
MAX_QUEUE_SIZE = 1000  # Maximum size of token queue
CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "token_cache")

class TokenRegistry:
    """
    Registry of processed tokens to prevent duplicate processing
    """
    
    def __init__(self, cache_file="processed_tokens.json"):
        """
        Initialize token registry
        
        Args:
            cache_file: Path to cache file
        """
        self.cache_file = cache_file
        self.processed_tokens = set()
        self.processing_time = {}  # Maps token address to processing time
        self.token_metadata = {}   # Maps token address to minimal metadata
        self._load_registry()
    
    def _load_registry(self):
        """Load registry from cache file"""
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, 'r') as f:
                    data = json.load(f)
                    
                    # Load processed tokens
                    self.processed_tokens = set(data.get('tokens', []))
                    
                    # Load processing times
                    self.processing_time = data.get('timestamps', {})
                    
                    # Load metadata
                    self.token_metadata = data.get('metadata', {})
                    
                logger.info(f"Loaded {len(self.processed_tokens)} processed tokens from registry")
                
        except Exception as e:
            logger.warning(f"Error loading token registry: {e}")
    
    def save_registry(self):
        """Save registry to cache file"""
        try:
            # Cleanup old entries (older than 7 days)
            now = time.time()
            cutoff = now - (7 * 24 * 60 * 60)  # 7 days
            
            # Filter out old timestamps and corresponding tokens
            old_tokens = [token for token, timestamp in self.processing_time.items() 
                         if timestamp < cutoff]
                         
            for token in old_tokens:
                if token in self.processed_tokens:
                    self.processed_tokens.remove(token)
                    
                if token in self.processing_time:
                    del self.processing_time[token]
                    
                if token in self.token_metadata:
                    del self.token_metadata[token]
            
            # Prepare data for saving
            data = {
                'tokens': list(self.processed_tokens),
                'timestamps': self.processing_time,
                'metadata': self.token_metadata
            }
            
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(self.cache_file), exist_ok=True)
            
            # Save to file
            with open(self.cache_file, 'w') as f:
                json.dump(data, f)
                
            logger.info(f"Saved {len(self.processed_tokens)} tokens to registry")
            
        except Exception as e:
            logger.warning(f"Error saving token registry: {e}")
    
    def is_processed(self, token_address: str) -> bool:
        """
        Check if token has been processed
        
        Args:
            token_address: Token address
            
        Returns:
            True if token has been processed
        """
        return token_address in self.processed_tokens
    
    def mark_processed(self, token: Dict[str, Any]) -> None:
        """
        Mark token as processed
        
        Args:
            token: Token dictionary
        """
        token_address = token.get('address')
        if not token_address:
            return
            
        # Add to processed tokens
        self.processed_tokens.add(token_address)
        
        # Record processing time
        self.processing_time[token_address] = time.time()
        
        # Store minimal metadata
        self.token_metadata[token_address] = {
            'symbol': token.get('symbol', 'UNKNOWN'),
            'name': token.get('name', 'Unknown'),
            'age_hours': token.get('age_hours', 0),
            'price': token.get('price', 0)
        }
    
    def get_token_metadata(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token metadata if available
        
        Args:
            token_address: Token address
            
        Returns:
            Token metadata or None
        """
        return self.token_metadata.get(token_address)
    
    def get_processing_time(self, token_address: str) -> Optional[float]:
        """
        Get token processing time if available
        
        Args:
            token_address: Token address
            
        Returns:
            Processing timestamp or None
        """
        return self.processing_time.get(token_address)

class TokenProcessingResult:
    """Class to track and report token processing results"""
    
    def __init__(self):
        """Initialize token processing result"""
        self.total_discovered = 0
        self.total_filtered = 0
        self.total_verified = 0
        self.total_social_verified = 0
        
        self.duplicates_skipped = 0
        self.invalid_tokens_skipped = 0
        
        self.processing_times = {
            'discovery': 0,
            'filtering': 0,
            'verification': 0,
            'social': 0,
            'total': 0
        }
        
        self.start_time = time.time()
        
        # Store a sample of processed tokens
        self.discovered_samples = []
        self.filtered_samples = []
        self.verified_samples = []
        self.social_verified_samples = []
        self.max_samples = 5
    
    def add_discovered(self, token: Dict[str, Any]) -> None:
        """Add discovered token"""
        self.total_discovered += 1
        
        # Store sample
        if len(self.discovered_samples) < self.max_samples:
            self.discovered_samples.append(token)
    
    def add_filtered(self, token: Dict[str, Any]) -> None:
        """Add filtered token"""
        self.total_filtered += 1
        
        # Store sample
        if len(self.filtered_samples) < self.max_samples:
            self.filtered_samples.append(token)
    
    def add_verified(self, token: Dict[str, Any]) -> None:
        """Add verified token"""
        self.total_verified += 1
        
        # Store sample
        if len(self.verified_samples) < self.max_samples:
            self.verified_samples.append(token)
    
    def add_social_verified(self, token: Dict[str, Any]) -> None:
        """Add social verified token"""
        self.total_social_verified += 1
        
        # Store sample
        if len(self.social_verified_samples) < self.max_samples:
            self.social_verified_samples.append(token)
    
    def set_processing_time(self, stage: str, duration: float) -> None:
        """Set processing time for a stage"""
        if stage in self.processing_times:
            self.processing_times[stage] = duration
    
    def get_report(self) -> Dict[str, Any]:
        """Get processing report"""
        duration = time.time() - self.start_time
        self.processing_times['total'] = duration
        
        return {
            'stats': {
                'total_discovered': self.total_discovered,
                'total_filtered': self.total_filtered,
                'total_verified': self.total_verified,
                'total_social_verified': self.total_social_verified,
                'duplicates_skipped': self.duplicates_skipped,
                'invalid_skipped': self.invalid_tokens_skipped,
                'duration_seconds': duration
            },
            'processing_times': self.processing_times,
            'samples': {
                'discovered': self.discovered_samples,
                'filtered': self.filtered_samples,
                'verified': self.verified_samples,
                'social_verified': self.social_verified_samples
            },
            'pass_rates': {
                'filter_rate': (self.total_filtered / self.total_discovered * 100) if self.total_discovered > 0 else 0,
                'verification_rate': (self.total_verified / self.total_filtered * 100) if self.total_filtered > 0 else 0,
                'social_rate': (self.total_social_verified / self.total_verified * 100) if self.total_verified > 0 else 0
            }
        }

class OptimizedTokenProcessor:
    """
    Optimized token processor that handles the entire pipeline
    from discovery to social verification with parallel processing
    """
    
    def __init__(self):
        """Initialize the token processor"""
        # Create cache directory
        os.makedirs(CACHE_DIR, exist_ok=True)
        
        # Initialize token registry
        self.registry = TokenRegistry(os.path.join(CACHE_DIR, "processed_tokens.json"))
        
        # Initialize security verifier
        self.security_verifier = OptimizedSecurityVerifier()
        
        # Token queues for each stage
        self.discovery_queue = deque(maxlen=MAX_QUEUE_SIZE)
        self.filtered_queue = deque(maxlen=MAX_QUEUE_SIZE)
        self.verified_queue = deque(maxlen=MAX_QUEUE_SIZE)
        
        # Processing result
        self.result = TokenProcessingResult()
        
        # Processing flags
        self.is_processing = False
        self.stop_requested = False
    
    async def process_discovered_token(self, token: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Process a single discovered token through filtering
        
        Args:
            token: Token dictionary
            
        Returns:
            Filtered token or None if token doesn't pass filters
        """
        # Skip invalid tokens
        if not token.get('address'):
            self.result.invalid_tokens_skipped += 1
            return None
        
        # Skip already processed tokens
        if self.registry.is_processed(token.get('address')):
            self.result.duplicates_skipped += 1
            return None
        
        # Add to discovery queue and mark as processed
        self.discovery_queue.append(token)
        self.registry.mark_processed(token)
        self.result.add_discovered(token)
        
        # Apply filters
        if not self._apply_filters(token):
            return None
        
        # Add to filtered queue
        self.filtered_queue.append(token)
        self.result.add_filtered(token)
        
        return token
    
    def _apply_filters(self, token: Dict[str, Any]) -> bool:
        """
        Apply filtering criteria to token
        
        Args:
            token: Token dictionary
            
        Returns:
            True if token passes filters
        """
        # Check market cap (70k-11m USD)
        market_cap = token.get('market_cap', 0)
        if market_cap < 70000 or market_cap > 11000000:
            return False
        
        # Check volume (5-minute volume > 10k)
        volume_5m = token.get('volume_5m', 0)
        if volume_5m < 10000:
            return False
        
        # Check top holder percentage (< 35%)
        top_holder = token.get('top_holder_percentage', 0)
        if top_holder > 35:
            return False
        
        # Check liquidity (25k-300k)
        liquidity = token.get('liquidity', 0)
        if liquidity < 25000 or liquidity > 300000:
            return False
        
        # Check age (< 72 hours)
        age_hours = token.get('age_hours', 0)
        if age_hours > 72:
            return False
        
        return True
    
    async def batch_security_verification(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Verify batch of tokens with security verifier
        
        Args:
            tokens: List of token dictionaries
            
        Returns:
            List of verified tokens
        """
        if not tokens:
            return []
        
        # Verify tokens in parallel
        start_time = time.time()
        verification_results = await self.security_verifier.verify_tokens_batch(tokens)
        duration = time.time() - start_time
        
        # Update processing time
        self.result.set_processing_time('verification', duration)
        
        # Process verification results
        verified_tokens = []
        
        for token, verification in zip(tokens, verification_results):
            # Update token with verification results
            token.update({
                'security_score': verification.get('security_score', 0),
                'security_verified': verification.get('verified', False),
                'security_risks': verification.get('risks', []),
                'holder_count': verification.get('holder_count', 0),
                'top_holder_percentage': verification.get('top_holder_percentage', 0)
            })
            
            # Check if token passes security verification
            if verification.get('verified', False) and verification.get('security_score', 0) >= 50:
                verified_tokens.append(token)
                self.verified_queue.append(token)
                self.result.add_verified(token)
            
        return verified_tokens
    
    async def process_batch(self, tokens: List[Dict[str, Any]]) -> Tuple[int, int, int]:
        """
        Process a batch of tokens through the entire pipeline
        
        Args:
            tokens: List of token dictionaries
            
        Returns:
            Tuple of (filtered count, verified count, social verified count)
        """
        # Filter out invalid or already processed tokens
        filtered_tokens = []
        
        start_time = time.time()
        for token in tokens:
            filtered_token = await self.process_discovered_token(token)
            if filtered_token:
                filtered_tokens.append(filtered_token)
        
        # Update filtering time
        self.result.set_processing_time('filtering', time.time() - start_time)
        
        # Security verification
        verified_tokens = await self.batch_security_verification(filtered_tokens)
        
        # Social verification (placeholder - would be implemented in a real system)
        social_verified_tokens = []
        
        for token in verified_tokens:
            # For demonstration, we'll just mark 50% of tokens as social verified
            if hash(token.get('address', '')) % 2 == 0:
                token['social_verified'] = True
                token['social_score'] = 75
                social_verified_tokens.append(token)
                self.result.add_social_verified(token)
        
        return len(filtered_tokens), len(verified_tokens), len(social_verified_tokens)
    
    async def process_token_batch(self, tokens: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Process a batch of tokens and get results
        
        Args:
            tokens: List of token dictionaries
            
        Returns:
            Processing results
        """
        self.is_processing = True
        self.result = TokenProcessingResult()
        
        try:
            # Process in batch
            start_time = time.time()
            filtered, verified, social = await self.process_batch(tokens)
            total_time = time.time() - start_time
            
            # Save registry
            self.registry.save_registry()
            
            # Log results
            logger.info(f"Processed {len(tokens)} tokens in {total_time:.2f}s")
            logger.info(f"Results: {filtered} filtered, {verified} verified, {social} social verified")
            
            # Return results
            return self.result.get_report()
            
        finally:
            self.is_processing = False
    
    async def process_streaming(self, token_generator, batch_size=BATCH_SIZE) -> Dict[str, Any]:
        """
        Process tokens in streaming fashion to optimize memory usage
        
        Args:
            token_generator: Generator or async generator yielding tokens
            batch_size: Size of batches to process
            
        Returns:
            Processing results
        """
        self.is_processing = True
        self.result = TokenProcessingResult()
        
        try:
            batch = []
            total_processed = 0
            
            # Process tokens in batches
            async for token in token_generator:
                # Check if stop requested
                if self.stop_requested:
                    logger.info("Stop requested, finishing current batch")
                    break
                    
                # Add to batch
                batch.append(token)
                
                # Process batch if full
                if len(batch) >= batch_size:
                    await self.process_batch(batch)
                    total_processed += len(batch)
                    logger.debug(f"Processed batch of {len(batch)} tokens, total {total_processed}")
                    batch = []
            
            # Process remaining tokens
            if batch:
                await self.process_batch(batch)
                total_processed += len(batch)
            
            # Save registry
            self.registry.save_registry()
            
            logger.info(f"Processed {total_processed} tokens in streaming fashion")
            
            # Return results
            return self.result.get_report()
            
        finally:
            self.is_processing = False
            self.stop_requested = False
    
    def stop_processing(self) -> None:
        """Request processing to stop after current batch"""
        self.stop_requested = True
    
    async def close(self) -> None:
        """Close resources"""
        # Save registry
        self.registry.save_registry()
        
        # Close security verifier
        await self.security_verifier.close()

async def sample_token_generator():
    """Sample token generator for testing"""
    # Generate some sample tokens
    for i in range(20):
        # Create random token
        token_id = f"TOKEN{i}"
        token = {
            'address': f"Sol{token_id}111111111111111111111111111111",
            'symbol': f"TKN{i}",
            'name': f"Token {i}",
            'market_cap': 100000 + (i * 50000),
            'volume_5m': 15000 + (i * 1000),
            'top_holder_percentage': 25 + (i % 20),
            'liquidity': 50000 + (i * 10000),
            'age_hours': 24 + (i % 48),
            'price': 0.01 + (i * 0.005)
        }
        
        yield token
        
        # Add some delay to simulate real-time discovery
        await asyncio.sleep(0.1)

async def test_token_processor():
    """Test the optimized token processor"""
    logger.info("Testing Optimized Token Processor")
    
    processor = OptimizedTokenProcessor()
    
    try:
        # Test with sample tokens
        sample_tokens = [
            {
                'address': "So11111111111111111111111111111111111111112",
                'symbol': "SOL",
                'name': "Wrapped SOL",
                'market_cap': 5000000,
                'volume_5m': 100000,
                'top_holder_percentage': 20,
                'liquidity': 100000,
                'age_hours': 24,
                'price': 100.0
            },
            {
                'address': "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
                'symbol': "BONK",
                'name': "Bonk",
                'market_cap': 1000000,
                'volume_5m': 50000,
                'top_holder_percentage': 30,
                'liquidity': 75000,
                'age_hours': 48,
                'price': 0.001
            }
        ]
        
        logger.info(f"Testing batch processing with {len(sample_tokens)} tokens")
        
        # Process batch
        results = await processor.process_token_batch(sample_tokens)
        
        logger.info(f"Batch processing results: {json.dumps(results['stats'], indent=2)}")
        
        # Test streaming processing
        logger.info("Testing streaming processing")
        
        streaming_results = await processor.process_streaming(sample_token_generator())
        
        logger.info(f"Streaming processing results: {json.dumps(streaming_results['stats'], indent=2)}")
        
        return True
        
    finally:
        await processor.close()

if __name__ == "__main__":
    # Create token cache directory
    os.makedirs(CACHE_DIR, exist_ok=True)
    
    # Run test
    result = asyncio.run(test_token_processor())
    print(f"Test {'passed' if result else 'failed'}")
    sys.exit(0 if result else 1)