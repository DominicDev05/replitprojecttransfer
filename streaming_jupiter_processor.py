#!/usr/bin/env python3
"""
Streaming Jupiter Processor

This module provides memory-efficient processing of Jupiter token data
using a streaming approach that prevents out-of-memory errors when
handling large token lists.

Key features:
1. Memory-efficient streaming processing
2. Configurable batch size for optimal performance
3. Caching for frequently accessed data
4. Token filtering to identify potential memecoins
5. Enhanced error handling and reliability
"""

import os
import time
import json
import asyncio
import logging
import traceback
import aiohttp
import random
from datetime import datetime, timedelta
from typing import Dict, List, Any, Set, Optional, Tuple, Generator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("streaming_jupiter_processor")

# Constants
JUPITER_API_URL = "https://token.jup.ag/all"
JUPITER_V4_API_URL = "https://price.jup.ag/v4"
DATA_DIR = "data"
CACHE_FILE = os.path.join(DATA_DIR, "jupiter_cache.json")
TOKEN_LIST_FILE = os.path.join(DATA_DIR, "jupiter_tokens.json")

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

class StreamingJupiterProcessor:
    """
    Memory-efficient processor for Jupiter token data.
    
    Features:
    - Streaming processing to prevent memory issues
    - Configurable batch size for optimal performance
    - Local caching of token data
    - Enhanced error handling and reliability
    """
    
    def __init__(self, batch_size: int = 200):
        """
        Initialize the streaming Jupiter processor.
        
        Args:
            batch_size: Number of tokens to process in each batch
        """
        self.session = None
        self.batch_size = batch_size
        self.rate_limiter = asyncio.Semaphore(10)  # Limit to 10 concurrent requests
        
        # Cache settings
        self.cache = {}
        self.cache_ttl = 3600  # 1 hour
        self.last_token_list_update = 0
        self.token_list_update_interval = 3600  # 1 hour
        self.load_cache()
        
        # Circuit breaker settings
        self.circuit_open = False
        self.circuit_open_time = 0
        self.circuit_reset_timeout = 300  # 5 minutes
        self.failure_threshold = 5
        self.failure_count = 0
        
        # Memecoin keyword patterns
        self.memecoin_patterns = [
            "doge", "shib", "inu", "elon", "moon", "safe", "cum", "chad", "based",
            "wojak", "pepe", "frog", "cat", "meme", "coin", "floki", "rocket", "moon",
            "lambo", "tendies", "ape", "monkey", "gorilla", "banana", "diamond", "hand",
            "hodl", "bull", "bear", "wolf", "food", "bonk", "dork"
        ]
        
        logger.info("Streaming Jupiter processor initialized")
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=60)
            )
            logger.info("Created new aiohttp session")
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("Closed aiohttp session")
    
    def load_cache(self):
        """Load cache from file"""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, "r") as f:
                    cache_data = json.load(f)
                    # Filter out expired entries
                    current_time = time.time()
                    self.cache = {
                        k: v for k, (timestamp, v) in cache_data.items()
                        if current_time - timestamp < self.cache_ttl
                    }
                logger.info(f"Loaded {len(self.cache)} cache entries from {CACHE_FILE}")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.cache = {}
    
    def save_cache(self):
        """Save cache to file"""
        try:
            # Prepare cache data with timestamps
            cache_data = {
                k: (time.time(), v) for k, v in self.cache.items()
            }
            with open(CACHE_FILE, "w") as f:
                json.dump(cache_data, f)
            logger.info(f"Saved {len(self.cache)} cache entries to {CACHE_FILE}")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    async def _fetch_token_list(self, force_refresh: bool = False) -> bool:
        """
        Fetch the Jupiter token list and save it to a file.
        
        Args:
            force_refresh: Whether to force a refresh of the token list
            
        Returns:
            True if successful, False otherwise
        """
        # Check if we need to update the token list
        current_time = time.time()
        if not force_refresh and os.path.exists(TOKEN_LIST_FILE):
            # Check file modification time
            try:
                file_mtime = os.path.getmtime(TOKEN_LIST_FILE)
                if current_time - file_mtime < self.token_list_update_interval:
                    logger.info("Using cached Jupiter token list")
                    return True
            except Exception as e:
                logger.error(f"Error checking token list file: {e}")
        
        logger.info("Fetching Jupiter token list")
        
        # Check circuit breaker
        if self.circuit_open:
            current_time = time.time()
            if current_time - self.circuit_open_time < self.circuit_reset_timeout:
                logger.warning("Circuit breaker open, skipping Jupiter API request")
                return False
            else:
                # Reset circuit breaker
                logger.info("Resetting circuit breaker")
                self.circuit_open = False
                self.failure_count = 0
        
        # Ensure session is active
        await self.ensure_session()
        
        try:
            async with self.session.get(JUPITER_API_URL) as response:
                if response.status != 200:
                    logger.error(f"Error fetching Jupiter token list: {response.status}")
                    self.failure_count += 1
                    if self.failure_count >= self.failure_threshold:
                        self._open_circuit_breaker()
                    return False
                
                # Parse token list
                token_list = await response.json()
                
                # Save token list to file
                with open(TOKEN_LIST_FILE, "w") as f:
                    json.dump(token_list, f)
                
                logger.info(f"Saved {len(token_list)} tokens to {TOKEN_LIST_FILE}")
                self.last_token_list_update = current_time
                
                # Reset failure counter on success
                self.failure_count = 0
                
                return True
                
        except Exception as e:
            logger.error(f"Error fetching Jupiter token list: {e}")
            self.failure_count += 1
            if self.failure_count >= self.failure_threshold:
                self._open_circuit_breaker()
            return False
    
    def _open_circuit_breaker(self):
        """Open the circuit breaker"""
        self.circuit_open = True
        self.circuit_open_time = time.time()
        logger.warning(f"Circuit breaker opened for Jupiter API for {self.circuit_reset_timeout}s")
    
    def _get_token_iterator(self) -> Generator[List[Dict[str, Any]], None, None]:
        """
        Get a generator that yields batches of tokens for memory-efficient processing.
        
        Returns:
            Generator yielding batches of tokens
        """
        try:
            if not os.path.exists(TOKEN_LIST_FILE):
                logger.error(f"Token list file not found: {TOKEN_LIST_FILE}")
                return
            
            # More robust handling of the token list file
            try:
                # First attempt: Try to load the whole file at once
                with open(TOKEN_LIST_FILE, "r") as f:
                    try:
                        all_tokens = json.load(f)
                        if isinstance(all_tokens, list):
                            # Yield tokens in batches
                            for i in range(0, len(all_tokens), self.batch_size):
                                yield all_tokens[i:i+self.batch_size]
                            return
                    except json.JSONDecodeError as e:
                        logger.warning(f"Failed to parse Jupiter token list as single JSON: {e}")
                        # Fall back to line-by-line processing
            
                # Second attempt: Process line by line
                with open(TOKEN_LIST_FILE, "r") as f:
                    # Read token list line by line to avoid loading the entire file into memory
                    current_batch = []
                    for line in f:
                        line = line.strip()
                        
                        # Skip empty lines and non-JSON lines
                        if not line or not (line.startswith("{") or line.startswith("[")):
                            continue
                        
                        # Handle JSON array
                        if line.startswith("["):
                            # Read until the end of the array
                            tokens_json = line
                            if not tokens_json.endswith("]"):
                                tokens_json += "]"
                            
                            # Parse tokens
                            try:
                                tokens = json.loads(tokens_json)
                                
                                # Yield tokens in batches
                                for i in range(0, len(tokens), self.batch_size):
                                    yield tokens[i:i+self.batch_size]
                                
                            except json.JSONDecodeError as e:
                                logger.error(f"Error parsing tokens JSON: {e}")
                                # Re-download the token list next time
                                if os.path.exists(TOKEN_LIST_FILE):
                                    try:
                                        os.rename(TOKEN_LIST_FILE, TOKEN_LIST_FILE + ".corrupted")
                                        logger.warning(f"Renamed corrupted token list file to {TOKEN_LIST_FILE}.corrupted")
                                    except Exception:
                                        pass
                                return
            except Exception as e:
                logger.error(f"Error reading Jupiter token list file: {e}")
                return
                        
                        # Handle individual token entries
                        elif line.startswith("{"):
                        # Read individual token
                        token_json = line
                        if not token_json.endswith("}"):
                            token_json += "}"
                        
                        # Parse token
                        try:
                            token = json.loads(token_json)
                            current_batch.append(token)
                            
                            # Yield batch when it reaches the batch size
                            if len(current_batch) >= self.batch_size:
                                yield current_batch
                                current_batch = []
                        
                        except json.JSONDecodeError as e:
                            logger.error(f"Error parsing token JSON: {e}")
                            continue
                
                # Yield any remaining tokens
                if current_batch:
                    yield current_batch
        
        except Exception as e:
            logger.error(f"Error reading token list file: {e}")
    
    async def _process_token_batch(self, tokens: List[Dict[str, Any]], max_age_hours: int) -> List[Dict[str, Any]]:
        """
        Process a batch of tokens.
        
        Args:
            tokens: Batch of tokens to process
            max_age_hours: Maximum age of tokens to include (in hours)
            
        Returns:
            List of processed token dictionaries
        """
        # Calculate cutoff timestamp
        cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
        cutoff_timestamp = int(cutoff_time.timestamp() * 1000)  # Convert to milliseconds
        
        processed_tokens = []
        for token in tokens:
            try:
                # Extract token data
                token_address = token.get("address")
                token_symbol = token.get("symbol", "")
                token_name = token.get("name", "")
                
                # Skip if missing essential data
                if not token_address or not token_symbol:
                    continue
                
                # Check if token is potentially a memecoin based on name/symbol
                is_potential_memecoin = self._is_potential_memecoin(token_name, token_symbol)
                
                # Get creation date if available in the token data
                token_created_at = token.get("created_at", 0)
                
                # For tokens without creation date, try to get it from cache or API
                if not token_created_at:
                    cache_key = f"creation:{token_address}"
                    if cache_key in self.cache:
                        token_created_at = self.cache[cache_key]
                    else:
                        # We'll get creation date later for potential memecoins
                        pass
                
                # Skip old tokens if we know the creation date
                if token_created_at and token_created_at < cutoff_timestamp:
                    continue
                
                # Add to processed tokens if it's a potential memecoin or new
                if is_potential_memecoin or not token_created_at:
                    processed_token = {
                        "address": token_address,
                        "name": token_name,
                        "symbol": token_symbol,
                        "created_at": token_created_at,
                        "is_potential_memecoin": is_potential_memecoin,
                        "source": "jupiter"
                    }
                    processed_tokens.append(processed_token)
            
            except Exception as e:
                logger.error(f"Error processing token: {e}")
                continue
        
        return processed_tokens
    
    def _is_potential_memecoin(self, name: str, symbol: str) -> bool:
        """
        Check if a token is potentially a memecoin based on its name and symbol.
        
        Args:
            name: Token name
            symbol: Token symbol
            
        Returns:
            True if it's potentially a memecoin, False otherwise
        """
        if not name or not symbol:
            return False
        
        # Convert to lowercase for case-insensitive matching
        name_lower = name.lower()
        symbol_lower = symbol.lower()
        
        # Check against memecoin patterns
        for pattern in self.memecoin_patterns:
            if pattern in name_lower or pattern in symbol_lower:
                return True
        
        return False
    
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get token price from Jupiter API.
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token price in USD or None on failure
        """
        # Check cache
        cache_key = f"price:{token_address}"
        if cache_key in self.cache:
            return self.cache[cache_key]
        
        # Ensure session is active
        await self.ensure_session()
        
        try:
            # Use Jupiter V4 price API
            url = f"{JUPITER_V4_API_URL}/price?ids={token_address}"
            
            async with self.rate_limiter:
                async with self.session.get(url) as response:
                    if response.status != 200:
                        logger.error(f"Error fetching price: {response.status}")
                        return None
                    
                    # Parse response
                    data = await response.json()
                    if data is not None:
                        price_data = data.get("data", {}) if isinstance(data, dict) else {}
                        if price_data and token_address in price_data:
                            token_data = price_data.get(token_address, {})
                            price = token_data.get("price") if isinstance(token_data, dict) else None
                        else:
                            price = None
                    else:
                        price = None
                    
                    if price is not None:
                        # Cache the price
                        self.cache[cache_key] = price
                        return price
                    
                    return None
                    
        except Exception as e:
            logger.error(f"Error getting token price: {e}")
            return None
    
    async def get_token_creation_date(self, token_address: str) -> Optional[int]:
        """
        Get token creation date from cache or external API.
        
        Args:
            token_address: Token mint address
            
        Returns:
            Creation timestamp in milliseconds or None on failure
        """
        # Check cache
        cache_key = f"creation:{token_address}"
        if cache_key in self.cache:
            return self.cache[cache_key]
        
        # For now, we return None as we'll rely on other services
        # to determine token creation date (SolScan, DexScreener, etc.)
        # In a future implementation, this could be extended to use
        # the Solana blockchain API to get the token's creation transaction
        return None
    
    async def get_new_tokens(self, max_age_hours: int = 48, keywords: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Get newly created tokens from the Jupiter token list.
        
        Args:
            max_age_hours: Maximum age of tokens to include (in hours)
            keywords: Optional list of keywords to filter tokens (default: None)
            
        Returns:
            List of new token dictionaries
        """
        logger.info(f"Finding new tokens from Jupiter (max age: {max_age_hours} hours)")
        
        # Fetch token list if needed
        if not await self._fetch_token_list():
            logger.warning("Failed to fetch Jupiter token list")
            return []
        
        # Process tokens in batches
        all_tokens = []
        for token_batch in self._get_token_iterator():
            processed_batch = await self._process_token_batch(token_batch, max_age_hours)
            all_tokens.extend(processed_batch)
        
        # Apply keyword filtering if keywords provided
        if keywords is not None and len(keywords) > 0:
            logger.info(f"Filtering Jupiter tokens by {len(keywords)} keywords")
            filtered_tokens = []
            for token in all_tokens:
                token_name = token.get("name", "") if token else ""
                token_name = token_name.lower() if token_name else ""
                token_symbol = token.get("symbol", "") if token else ""
                token_symbol = token_symbol.lower() if token_symbol else ""
                
                # Check if any keyword is in the token name or symbol
                for keyword in keywords:
                    keyword = keyword.lower()
                    if keyword in token_name or keyword in token_symbol:
                        filtered_tokens.append(token)
                        break
            
            logger.info(f"Filtered Jupiter tokens from {len(all_tokens)} to {len(filtered_tokens)} using keywords")
            all_tokens = filtered_tokens
        
        logger.info(f"Found {len(all_tokens)} potential new tokens from Jupiter")
        
        # Periodically save cache
        if random.random() < 0.2:  # 20% chance to save cache
            self.save_cache()
        
        return all_tokens

# Test function
async def test_processor():
    """Test the streaming Jupiter processor"""
    # Create processor
    processor = StreamingJupiterProcessor()
    
    # Initialize session
    await processor.ensure_session()
    
    try:
        # Find new tokens
        tokens = await processor.get_new_tokens(max_age_hours=24)
        
        # Print results
        print(f"Found {len(tokens)} new tokens")
        for token in tokens[:5]:  # Print first 5 tokens
            print(f"- {token['symbol']}: {token['address']}")
            print(f"  Is potential memecoin: {token['is_potential_memecoin']}")
    
    finally:
        # Close session
        await processor.close()
        
        # Save cache
        processor.save_cache()

if __name__ == "__main__":
    asyncio.run(test_processor())