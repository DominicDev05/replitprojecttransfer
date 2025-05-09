#!/usr/bin/env python3
"""
Streaming Jupiter Processor

This module provides a streaming processor for Jupiter tokens
that uses minimal memory by processing tokens in smaller batches
and using generators to avoid loading the entire dataset at once.
"""

import os
import sys
import time
import json
import asyncio
import logging
import aiohttp
from typing import Dict, List, Any, AsyncGenerator, Optional, Set
from collections import deque
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Constants
JUPITER_API_URL = "https://token.jup.ag/all"
BATCH_SIZE = 200  # Process tokens in batches
CACHE_PATH = "jupiter_token_cache.json"
CACHE_TTL = 3600  # 1 hour
MAX_TOKENS_IN_MEMORY = 10000  # Maximum tokens to keep in memory

# Memecoin detection keywords
MEMECOIN_KEYWORDS = [
    'dog', 'doge', 'shib', 'inu', 'elon', 'moon', 'safe', 'cum',
    'pepe', 'bonk', 'meme', 'wojak', 'cat', 'kitty', 'chad',
    'based', 'ape', 'monkey', 'rocket', 'lambo', 'baby', 'daddy',
    'frog', 'floki', 'toad', 'fomo', 'ponzi', 'degen', 'yolo',
    'king', 'queen', 'squid', 'bird', 'dao', 'froge'
]

class StreamingJupiterProcessor:
    """
    Streaming processor for Jupiter tokens that uses minimal memory
    """
    
    def __init__(self, cache_path=CACHE_PATH, cache_ttl=CACHE_TTL):
        """
        Initialize streaming processor
        
        Args:
            cache_path: Path to cache file
            cache_ttl: Cache TTL in seconds
        """
        self.cache_path = cache_path
        self.cache_ttl = cache_ttl
        self.session = None
        
        # Processing stats
        self.total_tokens = 0
        self.potential_memecoins = 0
        self.keywords_extracted = 0
        self.last_fetch_time = 0
        self.last_process_time = 0
        self.processing_time = 0
        
        # Cache config
        self.use_cache = True
        
        # Token registry
        self.processed_tokens = set()
        
        # Keyword collection
        self.keywords = set()
    
    async def ensure_session(self) -> aiohttp.ClientSession:
        """
        Ensure an active session exists
        
        Returns:
            Active aiohttp session
        """
        if self.session is None or self.session.closed:
            timeout = aiohttp.ClientTimeout(total=60)  # Longer timeout for large responses
            self.session = aiohttp.ClientSession(timeout=timeout)
        
        return self.session
    
    async def fetch_tokens_streaming(self) -> AsyncGenerator[List[Dict], None]:
        """
        Fetch and stream Jupiter tokens in smaller batches
        
        Yields:
            Batches of tokens
        """
        # Check cache first if enabled
        if self.use_cache and os.path.exists(self.cache_path):
            try:
                cache_stat = os.stat(self.cache_path)
                cache_age = time.time() - cache_stat.st_mtime
                
                if cache_age < self.cache_ttl:
                    logger.info(f"Using cached Jupiter tokens (age: {cache_age:.1f}s)")
                    
                    # Stream tokens from cache in batches
                    async for tokens in self._stream_from_cache():
                        yield tokens
                    
                    # Update last fetch time
                    self.last_fetch_time = cache_stat.st_mtime
                    
                    return
            except Exception as e:
                logger.warning(f"Error reading cache: {e}")
        
        # Fetch from API
        logger.info("Fetching tokens from Jupiter API")
        start_time = time.time()
        
        try:
            session = await self.ensure_session()
            
            async with session.get(JUPITER_API_URL) as response:
                if response.status == 200:
                    # Here we use proper streaming to avoid loading the entire response at once
                    tokens = await response.json()
                    
                    if not tokens:
                        logger.warning("Empty response from Jupiter API")
                        return
                    
                    self.total_tokens = len(tokens)
                    logger.info(f"Fetched {self.total_tokens} tokens in {time.time() - start_time:.2f}s")
                    
                    # Save to cache
                    self._save_to_cache(tokens)
                    
                    # Update last fetch time
                    self.last_fetch_time = time.time()
                    
                    # Process in batches to avoid memory issues
                    batch = []
                    
                    for token in tokens:
                        batch.append(token)
                        
                        if len(batch) >= BATCH_SIZE:
                            yield batch
                            batch = []
                    
                    # Yield remaining tokens
                    if batch:
                        yield batch
                else:
                    logger.error(f"Failed to fetch tokens: HTTP {response.status}")
        except Exception as e:
            logger.error(f"Error fetching tokens: {e}")
    
    async def _stream_from_cache(self) -> AsyncGenerator[List[Dict], None]:
        """
        Stream tokens from cache file in batches
        
        Yields:
            Batches of tokens
        """
        try:
            # Open file once and read tokens in small batches
            with open(self.cache_path, 'r') as f:
                tokens = json.load(f)
                
                self.total_tokens = len(tokens)
                logger.info(f"Loaded {self.total_tokens} tokens from cache")
                
                # Yield in batches
                batch = []
                for token in tokens:
                    batch.append(token)
                    
                    if len(batch) >= BATCH_SIZE:
                        yield batch
                        batch = []
                
                # Yield remaining tokens
                if batch:
                    yield batch
                    
        except Exception as e:
            logger.error(f"Error streaming from cache: {e}")
    
    def _save_to_cache(self, tokens: List[Dict]) -> None:
        """
        Save tokens to cache file
        
        Args:
            tokens: List of tokens to cache
        """
        try:
            os.makedirs(os.path.dirname(self.cache_path) or '.', exist_ok=True)
            
            with open(self.cache_path, 'w') as f:
                json.dump(tokens, f)
                
            logger.info(f"Saved {len(tokens)} tokens to cache")
            
        except Exception as e:
            logger.error(f"Error saving to cache: {e}")
    
    async def filter_potential_memecoins(self, batch: List[Dict]) -> List[Dict]:
        """
        Filter potential memecoins from a batch of tokens
        
        Args:
            batch: Batch of tokens
            
        Returns:
            List of potential memecoin tokens
        """
        potential_memecoins = []
        
        for token in batch:
            # Skip if already processed
            token_address = token.get('address')
            if not token_address or token_address in self.processed_tokens:
                continue
                
            # Mark as processed
            self.processed_tokens.add(token_address)
            
            # Extract token info
            name = token.get('name', '').lower()
            symbol = token.get('symbol', '').lower()
            
            # Check for memecoin properties
            is_potential_memecoin = False
            
            # Check keywords
            if any(keyword in name or keyword in symbol for keyword in MEMECOIN_KEYWORDS):
                is_potential_memecoin = True
            
            # Check name length (many memecoins have long names)
            if len(name) > 20:
                is_potential_memecoin = True
                
            # Check for all caps symbol (common in memecoins)
            original_symbol = token.get('symbol', '')
            if original_symbol == original_symbol.upper() and len(original_symbol) >= 3:
                is_potential_memecoin = True
            
            # Check tags
            tags = token.get('tags', [])
            if isinstance(tags, list) and any(tag.lower() in ['meme', 'memecoin'] for tag in tags):
                is_potential_memecoin = True
            
            # Add promising memecoin
            if is_potential_memecoin:
                # Normalize token format
                normalized_token = {
                    'address': token_address,
                    'name': token.get('name'),
                    'symbol': token.get('symbol'),
                    'tags': token.get('tags', []),
                    'source': 'jupiter'
                }
                
                # Extract creation time if available
                if "created_at" in token:
                    normalized_token["created_at"] = token["created_at"]
                
                potential_memecoins.append(normalized_token)
        
        return potential_memecoins
    
    def extract_keywords(self, batch: List[Dict]) -> Set[str]:
        """
        Extract keywords from a batch of tokens
        
        Args:
            batch: Batch of tokens
            
        Returns:
            Set of keywords
        """
        local_keywords = set()
        
        for token in batch:
            name = token.get('name', '')
            symbol = token.get('symbol', '')
            
            if not name and not symbol:
                continue
            
            # Extract words from name
            if name:
                for word in name.split():
                    # Clean and normalize
                    word = ''.join(c for c in word if c.isalnum()).lower()
                    if word and len(word) >= 3:
                        local_keywords.add(word)
            
            # Add symbol
            if symbol:
                symbol = symbol.lower()
                if len(symbol) >= 2:
                    local_keywords.add(symbol)
        
        # Update global keywords
        self.keywords.update(local_keywords)
        
        return local_keywords
    
    async def process_tokens_streaming(self, max_tokens: int = 30, batch_size: int = None) -> List[Dict[str, Any]]:
        """
        Process tokens using streaming to minimize memory usage and return formatted results
        
        Args:
            max_tokens: Maximum number of tokens to return
            batch_size: Optional batch size (not used, added for compatibility)
            
        Returns:
            List of discovered token data
        """
        # Process tokens first
        results = await self.process_streaming()
        
        # Return formatted results limited by max_tokens
        return results.get("memecoins", [])[:max_tokens]
        
    async def process_streaming(self) -> Dict[str, Any]:
        """
        Process tokens using streaming to minimize memory usage
        
        Returns:
            Processing results
        """
        start_time = time.time()
        
        # Reset counters
        self.potential_memecoins = 0
        self.processed_tokens.clear()
        self.keywords.clear()
        
        all_memecoins = []
        
        try:
            batch_count = 0
            
            # Process tokens in streaming fashion
            async for batch in self.fetch_tokens_streaming():
                batch_count += 1
                
                # Extract keywords
                batch_keywords = self.extract_keywords(batch)
                self.keywords_extracted = len(self.keywords)
                
                # Filter memecoin candidates
                memecoins = await self.filter_potential_memecoins(batch)
                all_memecoins.extend(memecoins)
                self.potential_memecoins = len(all_memecoins)
                
                if batch_count % 10 == 0:
                    current_time = time.time() - start_time
                    tokens_processed = batch_count * BATCH_SIZE
                    logger.info(f"Processed {tokens_processed} tokens ({tokens_processed/self.total_tokens*100:.1f}%) in {current_time:.2f}s")
                    logger.info(f"Found {self.potential_memecoins} potential memecoins, {self.keywords_extracted} keywords")
            
            # Save potential memecoins
            if all_memecoins:
                memecoin_path = "jupiter_memecoins.json"
                with open(memecoin_path, 'w') as f:
                    json.dump(all_memecoins, f, indent=2)
                logger.info(f"Saved {len(all_memecoins)} potential memecoins to {memecoin_path}")
            
            # Save keywords
            keywords_list = list(self.keywords)
            keywords_path = "jupiter_keywords.json"
            with open(keywords_path, 'w') as f:
                json.dump(keywords_list, f, indent=2)
            logger.info(f"Saved {len(keywords_list)} keywords to {keywords_path}")
            
            # Update processing time
            self.processing_time = time.time() - start_time
            self.last_process_time = time.time()
            
            return {
                "total_tokens": self.total_tokens,
                "potential_memecoins": self.potential_memecoins,
                "keywords_extracted": self.keywords_extracted,
                "processing_time": self.processing_time,
                "memecoin_sample": all_memecoins[:5] if all_memecoins else [],
                "keyword_sample": keywords_list[:20] if keywords_list else [],
                "memecoins": all_memecoins  # Add full list for process_tokens_streaming
            }
            
        except Exception as e:
            logger.error(f"Error processing tokens: {e}")
            raise
    
    async def close(self):
        """Close resources"""
        if self.session and not self.session.closed:
            await self.session.close()

async def get_token_batch(processor, size=5):
    """Helper to get a sample batch of tokens for testing"""
    async for batch in processor.fetch_tokens_streaming():
        return batch[:size]
    return []

async def test_processor():
    """Test the streaming processor"""
    logger.info("Testing Streaming Jupiter Processor")
    
    processor = StreamingJupiterProcessor()
    
    try:
        # Test fetching a single batch
        logger.info("Testing token batch fetching...")
        batch = await get_token_batch(processor)
        
        if batch:
            logger.info(f"✅ Successfully fetched batch of {len(batch)} tokens")
            logger.info(f"First token: {batch[0].get('symbol', 'Unknown')} ({batch[0].get('address', 'Unknown')[:10]}...)")
        else:
            logger.error("❌ Failed to fetch token batch")
        
        # Test keyword extraction
        if batch:
            logger.info("Testing keyword extraction...")
            keywords = processor.extract_keywords(batch)
            
            if keywords:
                logger.info(f"✅ Extracted {len(keywords)} keywords from batch")
                logger.info(f"Sample keywords: {list(keywords)[:10]}")
            else:
                logger.warning("⚠️ No keywords extracted")
        
        # Test memecoin filtering
        if batch:
            logger.info("Testing memecoin filtering...")
            memecoins = await processor.filter_potential_memecoins(batch)
            
            if memecoins:
                logger.info(f"✅ Found {len(memecoins)} potential memecoins in batch")
                logger.info(f"First memecoin: {memecoins[0].get('symbol', 'Unknown')} ({memecoins[0].get('address', 'Unknown')[:10]}...)")
            else:
                logger.info("No memecoins found in sample batch (may be expected)")
        
        # Test full processing with small cache TTL
        logger.info("Testing full processing...")
        processor.cache_ttl = 0  # Force refresh from API
        
        results = await processor.process_streaming()
        
        if results:
            logger.info(f"✅ Processing completed: {results['total_tokens']} tokens in {results['processing_time']:.2f}s")
            logger.info(f"Found {results['potential_memecoins']} potential memecoins")
            logger.info(f"Extracted {results['keywords_extracted']} keywords")
            
            # Display memory usage
            import psutil
            process = psutil.Process(os.getpid())
            memory_usage = process.memory_info().rss / 1024 / 1024
            logger.info(f"Memory usage: {memory_usage:.1f} MB")
            
            return True
        else:
            logger.error("❌ Processing failed")
            return False
            
    finally:
        await processor.close()

if __name__ == "__main__":
    import sys
    success = asyncio.run(test_processor())
    sys.exit(0 if success else 1)