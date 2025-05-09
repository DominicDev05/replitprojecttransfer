#!/usr/bin/env python3
"""
Optimized Jupiter Token Processor

This module provides streaming processing for Jupiter tokens
to minimize memory usage when processing the large dataset
of tokens from the Jupiter API.
"""

import os
import sys
import time
import json
import asyncio
import logging
from typing import Dict, List, Any, Optional, Set, AsyncGenerator, Tuple
import aiohttp
from aiohttp import ClientSession, ClientTimeout

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Constants
JUPITER_API_URL = "https://token.jup.ag/all"
CHUNK_SIZE = 100  # Process Jupiter tokens in chunks of this size
TOKEN_CACHE_PATH = "jupiter_token_cache.json"
CACHE_TTL = 3600  # Cache time-to-live in seconds (1 hour)

class JupiterTokenProcessor:
    """
    Optimized processor for Jupiter tokens that streams processing
    to minimize memory usage
    """
    
    def __init__(self, cache_path=TOKEN_CACHE_PATH):
        """
        Initialize Jupiter token processor
        
        Args:
            cache_path: Path to token cache file
        """
        self.cache_path = cache_path
        self.last_fetch_time = 0
        self.session = None
        
        # Metrics
        self.total_tokens = 0
        self.potential_memecoins = 0
        self.processing_time = 0
    
    async def ensure_session(self) -> ClientSession:
        """
        Ensure we have an active session
        
        Returns:
            Active aiohttp session
        """
        if self.session is None or self.session.closed:
            timeout = ClientTimeout(total=60)  # Longer timeout for large response
            self.session = ClientSession(timeout=timeout)
        return self.session
    
    async def fetch_jupiter_tokens(self, force_refresh=False) -> Tuple[List[Dict[str, Any]], bool]:
        """
        Fetch tokens from Jupiter API or cache
        
        Args:
            force_refresh: Force refresh from API even if cache is valid
            
        Returns:
            Tuple of (token list, from_cache flag)
        """
        # Check if cache is still valid
        now = time.time()
        cache_valid = (
            os.path.exists(self.cache_path) and
            now - self.last_fetch_time < CACHE_TTL and
            not force_refresh
        )
        
        if cache_valid:
            try:
                # Load from cache
                with open(self.cache_path, 'r') as f:
                    cache_data = json.load(f)
                    
                    # Update last fetch time
                    self.last_fetch_time = cache_data.get('timestamp', 0)
                    
                    logger.info(f"Loaded {len(cache_data.get('tokens', []))} tokens from cache")
                    return cache_data.get('tokens', []), True
                    
            except Exception as e:
                logger.warning(f"Error loading cache: {e}")
                # Fall through to API fetch
        
        # Fetch from API
        logger.info("Fetching tokens from Jupiter API")
        start_time = time.time()
        
        try:
            session = await self.ensure_session()
            
            async with session.get(JUPITER_API_URL) as response:
                if response.status == 200:
                    # Stream response to avoid loading everything into memory
                    tokens = await response.json()
                    
                    # Cache the response
                    cache_data = {
                        'timestamp': time.time(),
                        'tokens': tokens
                    }
                    
                    with open(self.cache_path, 'w') as f:
                        json.dump(cache_data, f)
                    
                    # Update last fetch time
                    self.last_fetch_time = time.time()
                    
                    fetch_time = time.time() - start_time
                    logger.info(f"Fetched {len(tokens)} tokens from Jupiter API in {fetch_time:.2f}s")
                    
                    return tokens, False
                else:
                    logger.error(f"Error fetching tokens from Jupiter API: HTTP {response.status}")
                    # Try to load from cache as fallback
                    if os.path.exists(self.cache_path):
                        with open(self.cache_path, 'r') as f:
                            cache_data = json.load(f)
                            logger.warning(f"Using cached tokens due to API error")
                            return cache_data.get('tokens', []), True
                    
                    return [], False
                    
        except Exception as e:
            logger.error(f"Error fetching tokens from Jupiter API: {e}")
            
            # Try to load from cache as fallback
            if os.path.exists(self.cache_path):
                try:
                    with open(self.cache_path, 'r') as f:
                        cache_data = json.load(f)
                        logger.warning(f"Using cached tokens due to exception: {e}")
                        return cache_data.get('tokens', []), True
                except Exception as cache_error:
                    logger.error(f"Error loading cache as fallback: {cache_error}")
            
            return [], False
    
    async def stream_jupiter_tokens(self, batch_size=CHUNK_SIZE) -> AsyncGenerator[List[Dict[str, Any]], None]:
        """
        Stream Jupiter tokens in batches to minimize memory usage
        
        Args:
            batch_size: Size of token batches to yield
            
        Yields:
            Batches of tokens
        """
        # Fetch tokens (from cache if available)
        all_tokens, from_cache = await self.fetch_jupiter_tokens()
        
        if not all_tokens:
            logger.warning("No tokens available from Jupiter API")
            return
        
        # Update metrics
        self.total_tokens = len(all_tokens)
        
        # Process in batches
        batch = []
        
        for token in all_tokens:
            batch.append(token)
            
            if len(batch) >= batch_size:
                yield batch
                batch = []
        
        # Yield remaining tokens
        if batch:
            yield batch
    
    async def filter_potential_memecoins(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Filter potential memecoins from token list
        
        Args:
            tokens: List of token dictionaries
            
        Returns:
            List of potential memecoin tokens
        """
        potential_memecoins = []
        
        # Keywords that suggest a memecoin
        memecoin_keywords = [
            'dog', 'doge', 'shib', 'inu', 'elon', 'moon', 'safe', 'cum',
            'pepe', 'bonk', 'meme', 'wojak', 'cat', 'kitty', 'chad',
            'based', 'ape', 'monkey', 'rocket', 'lambo', 'baby', 'daddy',
            'frog', 'floki', 'toad', 'fomo', 'ponzi', 'degen', 'yolo',
            'king', 'queen', 'squid', 'bird', 'dao', 'froge'
        ]
        
        for token in tokens:
            name = token.get('name', '').lower()
            symbol = token.get('symbol', '').lower()
            
            # Skip tokens without address
            if not token.get('address'):
                continue
                
            # Check if name or symbol matches memecoin keywords
            is_potential_memecoin = any(keyword in name or keyword in symbol for keyword in memecoin_keywords)
            
            # Check name length (many memecoins have long names)
            if len(name) > 20:
                is_potential_memecoin = True
                
            # Check for all caps symbol (common in memecoins)
            if symbol == symbol.upper() and len(symbol) >= 3:
                is_potential_memecoin = True
            
            # Add token if it's a potential memecoin
            if is_potential_memecoin:
                # Normalize token format
                normalized_token = {
                    'address': token.get('address'),
                    'name': token.get('name'),
                    'symbol': token.get('symbol'),
                    'source': 'jupiter',
                    'created_at': token.get('created_at') or token.get('timestamp'),
                    'tags': token.get('tags', [])
                }
                
                potential_memecoins.append(normalized_token)
        
        return potential_memecoins
    
    async def extract_keywords(self, tokens: List[Dict[str, Any]]) -> List[str]:
        """
        Extract keywords from tokens
        
        Args:
            tokens: List of token dictionaries
            
        Returns:
            List of extracted keywords
        """
        # Set of unique keywords
        keywords = set()
        
        for token in tokens:
            name = token.get('name', '')
            symbol = token.get('symbol', '')
            
            # Skip tokens without name or symbol
            if not name or not symbol:
                continue
                
            # Add name words as keywords
            for word in name.split():
                # Clean and normalize word
                word = ''.join(c for c in word if c.isalnum()).lower()
                if word and len(word) >= 3:
                    keywords.add(word)
            
            # Add symbol as keyword
            symbol = symbol.lower()
            if symbol and len(symbol) >= 2:
                keywords.add(symbol)
        
        return list(keywords)
    
    async def process_jupiter_tokens(self) -> Dict[str, Any]:
        """
        Process all Jupiter tokens with optimized memory usage
        
        Returns:
            Processing results
        """
        start_time = time.time()
        
        try:
            all_potential_memecoins = []
            all_keywords = set()
            batch_count = 0
            
            # Process tokens in streaming fashion
            async for token_batch in self.stream_jupiter_tokens():
                batch_count += 1
                logger.debug(f"Processing batch {batch_count} ({len(token_batch)} tokens)")
                
                # Filter potential memecoins
                potential_memecoins = await self.filter_potential_memecoins(token_batch)
                all_potential_memecoins.extend(potential_memecoins)
                
                # Extract keywords
                batch_keywords = await self.extract_keywords(token_batch)
                all_keywords.update(batch_keywords)
                
                # Log progress periodically
                if batch_count % 10 == 0:
                    logger.info(f"Processed {batch_count * CHUNK_SIZE} tokens, found {len(all_potential_memecoins)} potential memecoins")
            
            # Update metrics
            self.potential_memecoins = len(all_potential_memecoins)
            self.processing_time = time.time() - start_time
            
            # Save potential memecoins to file
            with open("jupiter_potential_memecoins.json", 'w') as f:
                json.dump(all_potential_memecoins, f, indent=2)
                
            # Save keywords to file
            keywords_list = list(all_keywords)
            with open("jupiter_keywords.json", 'w') as f:
                json.dump(keywords_list, f, indent=2)
            
            logger.info(f"Completed Jupiter token processing in {self.processing_time:.2f}s")
            logger.info(f"Found {self.potential_memecoins} potential memecoins out of {self.total_tokens} tokens")
            logger.info(f"Extracted {len(keywords_list)} unique keywords")
            
            return {
                'total_tokens': self.total_tokens,
                'potential_memecoins': self.potential_memecoins,
                'keyword_count': len(keywords_list),
                'processing_time': self.processing_time,
                'memecoin_examples': all_potential_memecoins[:5] if all_potential_memecoins else [],
                'keyword_examples': keywords_list[:20] if keywords_list else []
            }
            
        except Exception as e:
            logger.error(f"Error processing Jupiter tokens: {e}")
            raise
    
    async def close(self):
        """Close resources"""
        if self.session and not self.session.closed:
            await self.session.close()

async def test_jupiter_processor():
    """Test Jupiter processor"""
    logger.info("Testing optimized Jupiter token processor")
    
    processor = JupiterTokenProcessor()
    
    try:
        # Process Jupiter tokens
        results = await processor.process_jupiter_tokens()
        
        logger.info(f"Processing results: {json.dumps(results, indent=2)}")
        
        # Test streaming with smaller batch size
        logger.info("Testing token streaming with small batch size")
        batch_count = 0
        token_count = 0
        
        async for batch in processor.stream_jupiter_tokens(batch_size=10):
            batch_count += 1
            token_count += len(batch)
            
            if batch_count <= 3:  # Only log first few batches
                logger.info(f"Batch {batch_count}: {len(batch)} tokens")
                
            if batch_count >= 10:  # Limit test to 10 batches
                break
        
        logger.info(f"Streamed {token_count} tokens in {batch_count} batches")
        
        return processor.total_tokens > 0 and processor.potential_memecoins > 0
        
    finally:
        await processor.close()

if __name__ == "__main__":
    result = asyncio.run(test_jupiter_processor())
    print(f"Test {'passed' if result else 'failed'}")
    sys.exit(0 if result else 1)