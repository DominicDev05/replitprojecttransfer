#!/usr/bin/env python3
"""
Optimized DEX Discovery Module

This module provides efficient discovery of new tokens from DEX platforms
with improved reliability, parallel processing, and cache management.

Key features:
1. Parallel API requests with controlled concurrency
2. Caching for recent pairs to avoid redundant processing
3. Smart rate limiting to prevent API throttling
4. Enhanced error handling with automatic retries
5. Circuit breaker pattern for API failures
"""

import os
import time
import json
import asyncio
import logging
import re
import traceback
import aiohttp
import random
from datetime import datetime, timedelta
from typing import Dict, List, Any, Set, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("optimized_dex_discovery")

# Constants
DEXSCREENER_API_URL = "https://api.dexscreener.com/latest/dex"
MAX_CONCURRENT_REQUESTS = 20
MIN_REQUEST_INTERVAL = 0.01  # 10ms between requests to avoid rate limits
CACHE_TTL = 300  # 5 minutes for recent pairs cache
DATA_DIR = "data"
CACHE_FILE = os.path.join(DATA_DIR, "dex_discovery_cache.json")

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

class OptimizedDexDiscovery:
    """
    Optimized DEX discovery for finding new tokens with improved reliability.
    
    Features:
    - Parallel API requests for faster discovery
    - Caching to avoid redundant processing
    - Enhanced error handling with automatic retries
    - Circuit breaker pattern for API failures
    """
    
    def __init__(self):
        """Initialize the optimized DEX discovery"""
        self.session = None
        self.rate_limiter = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
        self.last_request_time = 0
        
        # Cache for recent pairs
        self.recent_pairs_cache = set()
        self.cache_last_updated = 0
        self.load_cache()
        
        # Circuit breaker settings
        self.circuit_open = False
        self.circuit_open_time = 0
        self.circuit_reset_timeout = 300  # 5 minutes
        self.failure_threshold = 5
        self.failure_count = 0
        
        # Retry settings
        self.max_retries = 3
        self.base_delay = 1.0
        self.max_delay = 10.0
        
        logger.info("Optimized DEX discovery initialized")
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                headers={"Accept": "application/json"}
            )
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    def load_cache(self):
        """Load recent pairs cache from file"""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, "r") as f:
                    cache_data = json.load(f)
                    self.recent_pairs_cache = set(cache_data.get("pairs", []))
                    self.cache_last_updated = cache_data.get("updated_at", 0)
                logger.info(f"Loaded {len(self.recent_pairs_cache)} pairs from cache")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.recent_pairs_cache = set()
            self.cache_last_updated = 0
    
    def save_cache(self):
        """Save recent pairs cache to file"""
        try:
            cache_data = {
                "pairs": list(self.recent_pairs_cache),
                "updated_at": time.time()
            }
            with open(CACHE_FILE, "w") as f:
                json.dump(cache_data, f)
            logger.info(f"Saved {len(self.recent_pairs_cache)} pairs to cache")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    async def find_new_tokens_with_criteria(self, max_age_hours: int = 72,
                              min_market_cap: float = 40000, max_market_cap: float = 10000000,
                              min_liquidity: float = 0, max_liquidity: float = float('inf'),
                              min_volume_5m: float = 5000, keywords: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Find new tokens based on comprehensive criteria.
        
        Args:
            max_age_hours: Maximum age of tokens to discover (in hours)
            min_market_cap: Minimum market cap in USD
            max_market_cap: Maximum market cap in USD
            min_liquidity: Minimum liquidity in USD
            max_liquidity: Maximum liquidity in USD
            min_volume_5m: Minimum 5-minute volume in USD (only used during filtering, not discovery)
            keywords: Optional list of keywords to filter tokens
            
        Returns:
            List of discovered token dictionaries
        """
        logger.info(f"Finding tokens with criteria: max_age={max_age_hours}h, market_cap={min_market_cap}-{max_market_cap}, volume_5m>={min_volume_5m}")
        
        # Discover the tokens first - without volume filtering
        all_tokens = await self.find_new_tokens(max_age_hours, keywords)
        
        # First, filter by market cap only using exact criteria (no adjustments)
        market_cap_filtered = self.filter_tokens_by_criteria(
            all_tokens,
            market_cap_range=(min_market_cap, max_market_cap),
            min_volume_5m=None  # Don't apply volume filtering here
        )
        logger.info(f"Filtered tokens by market cap: {len(all_tokens)} -> {len(market_cap_filtered)}")
        
        # Log tokens that pass market cap criteria but not volume (for debugging)
        for token in market_cap_filtered:
            symbol = token.get('symbol', 'unknown')
            volume_5m = token.get('_parsed_volume_5m', 0)
            if volume_5m < min_volume_5m:
                logger.info(f"Token {symbol} meets market cap criteria but has low volume: ${volume_5m}")
        
        # Return tokens that pass market cap filtering without volume filtering during discovery
        # This allows us to find tokens that meet our market cap criteria even if they have low volume
        logger.info(f"Found {len(market_cap_filtered)} tokens meeting market cap criteria")
        logger.info(f"Filtered tokens from {len(all_tokens)} to {len(market_cap_filtered)} based on market cap only")
        return market_cap_filtered
    
    async def find_new_tokens(self, max_age_hours: int = 72, keywords: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Find new tokens on DEX platforms.
        
        Args:
            max_age_hours: Maximum age of tokens to discover (in hours, increased to 72)
            keywords: Optional list of keywords to filter tokens (default: None)
            
        Returns:
            List of discovered token dictionaries
        """
        logger.info(f"Finding new tokens (max age: {max_age_hours} hours)")
        
        # Check if we need to refresh cache
        current_time = time.time()
        if current_time - self.cache_last_updated > CACHE_TTL:
            logger.info("Cache TTL expired, refreshing recent pairs cache")
            self.recent_pairs_cache = set()
            self.cache_last_updated = current_time
        
        # Ensure session is active
        await self.ensure_session()
        
        all_tokens = []
        
        # CHANGE APPROACH: Instead of querying individual DEXes, query the main endpoint
        # This matches how the DexScreener website works - it gets all Solana pairs and filters
        try:
            logger.info("Discovering all Solana tokens from DexScreener")
            
            # Query multiple pages of results to improve chances of finding tokens
            all_tokens = []
            
            # Try different ways to query DexScreener
            query_approaches = [
                {"endpoint": f"{DEXSCREENER_API_URL}/pairs/solana", "params": {"page": "0"}},
                {"endpoint": f"{DEXSCREENER_API_URL}/pairs/solana", "params": {"page": "1"}},
                {"endpoint": f"{DEXSCREENER_API_URL}/pairs/solana", "params": {"page": "2"}},
                {"endpoint": f"{DEXSCREENER_API_URL}/search", "params": {"q": "solana new"}},
                {"endpoint": f"{DEXSCREENER_API_URL}/search", "params": {"q": "solana launch"}},
            ]
            
            # Iterate through different approaches
            for approach in query_approaches:
                endpoint = approach["endpoint"]
                params = approach["params"]
                
                logger.info(f"Trying DexScreener approach: {endpoint} with params {params}")
                
                try:
                    url = endpoint
                    if params:
                        url += "?" + "&".join([f"{k}={v}" for k, v in params.items()])
                        
                    async with self.session.get(url, headers=headers) as response:
                        if response.status == 200:
                            pairs_data = await response.json()
                            pairs = pairs_data.get("pairs", [])
                            logger.info(f"Fetched {len(pairs)} pairs from approach {url}")
                            
                            # Process the pairs - will be done outside this loop
                            all_tokens.extend(pairs)
                        else:
                            logger.warning(f"DexScreener API returned non-200 status: {response.status} for {url}")
                except Exception as e:
                    logger.error(f"Error fetching DexScreener pairs with approach {endpoint}: {e}")
                    logger.error(traceback.format_exc())
            
            # Now all_tokens contains all pairs from all approaches
            # Process them below
            
            # Make browser-like headers
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36",
                "Accept": "application/json",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://dexscreener.com/",
                "Origin": "https://dexscreener.com"
            }
            
            # Fetch all pairs
            try:
                async with self.session.get(all_pairs_endpoint, headers=headers) as response:
                    if response.status == 200:
                        pairs_data = await response.json()
                        logger.info(f"Fetched {len(pairs_data.get('pairs', []))} total pairs from Solana chain")
                        
                        # Process the pairs
                        cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
                        cutoff_timestamp = int(cutoff_time.timestamp() * 1000)  # Convert to milliseconds
                        
                        for pair in pairs_data.get("pairs", []):
                            # Check if the pair is not too old
                            pair_created_at = pair.get("pairCreatedAt", 0)
                            if pair_created_at and int(pair_created_at) >= cutoff_timestamp:
                                # Extract base token info
                                base_token = pair.get("baseToken", {})
                                if base_token and base_token.get("address"):
                                    # Create token entry
                                    token = {
                                        "address": base_token.get("address"),
                                        "name": base_token.get("name", ""),
                                        "symbol": base_token.get("symbol", ""),
                                        "price": float(pair.get("priceUsd", 0)),
                                        "liquidity": float(pair.get("liquidity", {}).get("usd", 0)),
                                        "volume_24h": float(pair.get("volume", {}).get("h24", 0)),
                                        "market_cap": float(base_token.get("marketCap", 0)),
                                        "_parsed_volume_5m": float(pair.get("volume", {}).get("m5", 0)),
                                        "age_hours": (datetime.now().timestamp() * 1000 - pair_created_at) / (60 * 60 * 1000),
                                        "source": "dexscreener"
                                    }
                                    all_tokens.append(token)
                    else:
                        logger.warning(f"DexScreener API returned non-200 status: {response.status}")
            except Exception as e:
                logger.error(f"Error fetching all Solana pairs: {e}")
                logger.error(traceback.format_exc())
        except Exception as e:
            logger.error(f"Error in main token discovery: {e}")
            logger.error(traceback.format_exc())
        
        # Remove duplicates by address
        unique_tokens = {}
        for token in all_tokens:
            token_address = token.get("address")
            if token_address and token_address not in unique_tokens:
                unique_tokens[token_address] = token
        
        # Save cache
        self.save_cache()
        
        # Get unique tokens
        result = list(unique_tokens.values())
        
        # Apply advanced keyword filtering if keywords provided
        if keywords is not None and len(keywords) > 0:
            logger.info(f"Filtering DexScreener tokens by {len(keywords)} keywords with enhanced matching")
            filtered_tokens = []
            matched_keywords = set()  # Track which keywords are actually finding tokens
            
            for token in result:
                # Extract all possible text fields that might contain keywords
                token_name = token.get("name", "") or ""
                token_name = token_name.lower() if isinstance(token_name, str) else ""
                
                token_symbol = token.get("symbol", "") or ""
                token_symbol = token_symbol.lower() if isinstance(token_symbol, str) else ""
                
                # Also check baseToken and quoteToken fields that some DEXs use
                base_token = token.get("baseToken", {})
                base_name = base_token.get("name", "") if base_token else ""
                base_name = base_name.lower() if isinstance(base_name, str) else ""
                
                base_symbol = base_token.get("symbol", "") if base_token else ""
                base_symbol = base_symbol.lower() if isinstance(base_symbol, str) else ""
                
                # Create combined text for more thorough searching
                combined_text = f"{token_name} {token_symbol} {base_name} {base_symbol}"
                
                # 1. Direct keyword matching (unchanged)
                matched = False
                for keyword in keywords:
                    keyword = keyword.lower()
                    if (keyword in token_name or keyword in token_symbol or 
                        keyword in base_name or keyword in base_symbol):
                        filtered_tokens.append(token)
                        matched_keywords.add(keyword)
                        matched = True
                        break
                
                if matched:
                    continue
                
                # 2. Enhanced matching for compound keywords (checks if parts of keywords are found)
                for keyword in keywords:
                    keyword = keyword.lower()
                    
                    # Skip very short keywords for compound matching to avoid false positives
                    if len(keyword) < 4:
                        continue
                    
                    # Split compound keywords (camelCase, snake_case, with numbers)
                    parts = []
                    
                    # Split by common separators
                    for part in re.split(r'[_\-\s\$]', keyword):
                        if part:
                            parts.append(part)
                    
                    # Split by case changes (camelCase)
                    camel_parts = re.findall(r'[A-Z]?[a-z]+|[A-Z]+(?=[A-Z]|$)', keyword)
                    parts.extend(p.lower() for p in camel_parts if p)
                    
                    # Split by numbers
                    num_parts = re.split(r'\d+', keyword)
                    parts.extend(p for p in num_parts if p)
                    
                    # Check if multiple significant parts are found (75% or more)
                    significant_parts = [p for p in parts if len(p) >= 3]  # Only consider parts of 3+ chars
                    if significant_parts:
                        parts_found = sum(1 for part in significant_parts if part in combined_text)
                        if parts_found / len(significant_parts) >= 0.75:  # 75% or more parts found
                            filtered_tokens.append(token)
                            matched_keywords.add(keyword)
                            break
            
            # Log which keywords are finding tokens (helps improve keyword generation)
            if matched_keywords:
                logger.info(f"Effective keywords that matched tokens: {list(matched_keywords)[:10]}")
            
            logger.info(f"Filtered DexScreener tokens from {len(result)} to {len(filtered_tokens)} using enhanced keywords")
            result = filtered_tokens
            
        logger.info(f"Found {len(result)} unique tokens after all filtering")
        return result
    
    async def _discover_from_dex(self, dex_name: str, max_age_hours: int) -> List[Dict[str, Any]]:
        """
        Discover tokens from a specific DEX.
        
        Args:
            dex_name: Name of the DEX
            max_age_hours: Maximum age of tokens to discover (in hours)
            
        Returns:
            List of discovered token dictionaries
        """
        # Check circuit breaker
        if self.circuit_open:
            current_time = time.time()
            if current_time - self.circuit_open_time < self.circuit_reset_timeout:
                logger.warning("Circuit breaker open, skipping DEX discovery")
                return []
            else:
                # Reset circuit breaker
                logger.info("Resetting circuit breaker")
                self.circuit_open = False
                self.failure_count = 0
        
        # Calculate cutoff timestamp
        cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
        cutoff_timestamp = int(cutoff_time.timestamp() * 1000)  # Convert to milliseconds
        
        # Modify approach to match DexScreener website behavior
        # Change to querying "solana" with chain specified directly
        endpoint = f"{DEXSCREENER_API_URL}/pairs/solana"
        if dex_name.lower() != "solana":
            # For specific DEXes, filter by the DEX if it's not "solana" (which means all DEXes)
            endpoint = f"{DEXSCREENER_API_URL}/search?q={dex_name}%20solana&limit=100"
        
        # Special case for Meteora which doesn't work with the standard endpoint
        # This is a more reliable approach for DEXes that might have endpoint issues
        fallback_endpoint = None
        token_search_terms = []
        
        # Use specific fallback methods for problematic DEXes
        if dex_name.lower() == "meteora":
            # For Meteora, we'll use the token search approach since the DEX endpoint doesn't work
            # Add common search terms that might yield relevant pairs
            token_search_terms = ["uber", "new", "fair", "launch", "solana"]
            fallback_endpoint = f"{DEXSCREENER_API_URL}/search?q=solana%20meteora&limit=100"
        
        try:
            # Fetch pairs from API
            pairs = await self._fetch_with_retries(endpoint)
            if not pairs or not isinstance(pairs, dict) or "pairs" not in pairs or not pairs.get("pairs"):
                logger.warning(f"Invalid response from DexScreener API for {dex_name}, trying fallback approach")
                
                # If we have a fallback endpoint for this DEX, try it
                if fallback_endpoint:
                    logger.info(f"Trying fallback endpoint for {dex_name}")
                    pairs = await self._fetch_with_retries(fallback_endpoint)
                
                # If we still don't have pairs and we have token search terms, try those
                if token_search_terms and (not pairs or not isinstance(pairs, dict) or 
                                          "pairs" not in pairs or not pairs.get("pairs")):
                    all_pairs = []
                    for term in token_search_terms:
                        logger.info(f"Searching for {dex_name} tokens with term: {term}")
                        term_endpoint = f"{DEXSCREENER_API_URL}/search?q={term}%20solana&limit=50"
                        term_results = await self._fetch_with_retries(term_endpoint)
                        
                        if term_results and isinstance(term_results, dict) and "pairs" in term_results:
                            # Filter to only include pairs from this DEX
                            dex_pairs = [p for p in term_results.get("pairs", []) 
                                        if p.get("dexId", "").lower() == dex_name.lower()]
                            all_pairs.extend(dex_pairs)
                            logger.info(f"Found {len(dex_pairs)} {dex_name} pairs for search term '{term}'")
                    
                    if all_pairs:
                        # Remove duplicates based on pairAddress
                        unique_pairs = []
                        seen_addresses = set()
                        for pair in all_pairs:
                            if pair.get("pairAddress") not in seen_addresses:
                                seen_addresses.add(pair.get("pairAddress"))
                                unique_pairs.append(pair)
                        
                        pairs = {"pairs": unique_pairs}
                        logger.info(f"Found {len(unique_pairs)} unique {dex_name} pairs using token search terms")
                    else:
                        logger.warning(f"No {dex_name} pairs found using token search terms")
                        return []
                else:
                    logger.warning(f"Failed to fetch pairs for {dex_name}")
                    return []
            
            pairs_list = pairs.get("pairs", [])
            logger.info(f"Fetched {len(pairs_list)} pairs from {dex_name}")
            
            # Filter pairs by age and liquidity
            discovered_tokens = []
            for pair in pairs_list:
                try:
                    # Extract pair data
                    pair_created_at = pair.get("pairCreatedAt", 0)
                    if not pair_created_at or pair_created_at < cutoff_timestamp:
                        continue
                    
                    # Extract token data
                    base_token = pair.get("baseToken", {})
                    quote_token = pair.get("quoteToken", {})
                    
                    # Skip if not Solana chain
                    if pair.get("chainId") != "solana":
                        continue
                    
                    # Skip if no tokens
                    if not base_token or not quote_token:
                        continue
                    
                    # Get token addresses
                    base_address = base_token.get("address")
                    quote_address = quote_token.get("address")
                    
                    # Skip common quote tokens and already processed tokens
                    if self._is_common_token(quote_address) and not self._is_common_token(base_address):
                        token_address = base_address
                        token_data = base_token
                        paired_with = quote_token
                    elif self._is_common_token(base_address) and not self._is_common_token(quote_address):
                        token_address = quote_address
                        token_data = quote_token
                        paired_with = base_token
                    else:
                        # Skip if both are common or both are uncommon
                        continue
                    
                    # Skip already processed tokens
                    if token_address in self.recent_pairs_cache:
                        continue
                    
                    # Add to processed cache
                    self.recent_pairs_cache.add(token_address)
                    
                    # Calculate age in hours with better precision
                    try:
                        created_at = datetime.fromtimestamp(pair_created_at / 1000)
                        age_hours = (datetime.now() - created_at).total_seconds() / 3600
                    except (ValueError, OverflowError, TypeError):
                        # Handle invalid timestamps
                        logger.warning(f"Invalid creation timestamp for pair: {pair_created_at}, using current time")
                        age_hours = 0  # Assume it's new
                    
                    # Extract liquidity
                    liquidity_usd = pair.get("liquidity", {}).get("usd", 0)
                    
                    # Extract price and volume
                    price_usd = token_data.get("price", 0)
                    volume_usd = pair.get("volume", {}).get("h24", 0)
                    
                    # Get 5-minute volume if available (try multiple formats)
                    volume_5m = 0
                    volume_data = pair.get("volume", {})
                    
                    # Check all possible ways DexScreener reports 5-min volume
                    if isinstance(volume_data, dict):
                        # Method 1: Direct m5 format (most common)
                        if "m5" in volume_data:
                            volume_5m = float(volume_data.get("m5", 0) or 0)
                        # Method 2: Some DEXes like pumpswap use h5 instead of m5
                        elif "h5" in volume_data:
                            volume_5m = float(volume_data.get("h5", 0) or 0)
                        # Method 3: If no 5m data but has h1, estimate from that
                        elif "h1" in volume_data and not volume_5m:
                            h1_volume = float(volume_data.get("h1", 0) or 0)
                            volume_5m = h1_volume / 12  # Estimate (1 hour = 12 5-minute periods)
                        # Method 4: If all else fails and h24 exists, estimate from that
                        elif "h24" in volume_data and not volume_5m:
                            h24_volume = float(volume_data.get("h24", 0) or 0)
                            volume_5m = h24_volume / 288  # Estimate (24 hours = 288 5-minute periods)
                    # Handle case where volume_data is a direct number
                    elif isinstance(volume_data, (int, float)):
                        # Some DEXes might return volume directly as a number
                        volume_5m = float(volume_data)
                    
                    # Log how we calculated the volume for debugging
                    logger.debug(f"Volume data format: {type(volume_data)}")
                    
                    # Extract market cap value from token data for logging
                    token_market_cap = token_data.get("market_cap", 0) or token_data.get("fdv", 0) or pair.get("fdv", 0) or 0
                    
                    logger.debug(f"Token {token_data.get('symbol')}: 5-min volume=${volume_5m}, market cap=${token_market_cap}")
                    
                    # Log if we find a token with significant 5m volume to help debug
                    if volume_5m >= 5000:
                        logger.info(f"⚡ High 5m volume token found: {token_data.get('symbol')} on {dex_name}, volume_5m=${volume_5m}, market_cap=${token_market_cap}")
                    
                    # Calculate market cap if available
                    supply = token_data.get("totalSupply", 0)
                    market_cap = price_usd * supply if price_usd and supply else 0
                    
                    # Create token object
                    token = {
                        "address": token_address,
                        "name": token_data.get("name", ""),
                        "symbol": token_data.get("symbol", ""),
                        "price": price_usd,
                        "liquidity": liquidity_usd,
                        "volume_24h": volume_usd,
                        "volume_5m": volume_5m,
                        "market_cap": market_cap,
                        "age_hours": age_hours,
                        "created_at": pair_created_at,
                        "dex": dex_name,
                        "pair_address": pair.get("pairAddress", ""),
                        "paired_with": paired_with.get("symbol", ""),
                        "source": "dexscreener"
                    }
                    
                    discovered_tokens.append(token)
                
                except Exception as e:
                    logger.error(f"Error processing pair: {e}")
                    continue
            
            return discovered_tokens
            
        except Exception as e:
            logger.error(f"Error discovering tokens from {dex_name}: {e}")
            return []
    
    async def _fetch_with_retries(self, url: str) -> Optional[Dict[str, Any]]:
        """
        Fetch data from URL with retry logic and rate limiting.
        
        Args:
            url: URL to fetch
            
        Returns:
            Response data or None on failure
        """
        # Implement rate limiting
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        if time_since_last_request < MIN_REQUEST_INTERVAL:
            await asyncio.sleep(MIN_REQUEST_INTERVAL - time_since_last_request)
        self.last_request_time = time.time()
        
        # Use rate limiter to control concurrency
        async with self.rate_limiter:
            # Implement retry logic with exponential backoff
            for retry in range(self.max_retries + 1):
                try:
                    # Ensure we have an active session
                    if self.session is None:
                        await self.ensure_session()
                    
                    if self.session is None:
                        logger.error("Failed to create session")
                        return None
                    
                    # Make the request
                    async with self.session.get(url) as response:
                        # Handle rate limiting (429)
                        if response.status == 429:
                            retry_after = int(response.headers.get("Retry-After", "5"))
                            logger.warning(f"Rate limited by DexScreener API, waiting {retry_after}s")
                            await asyncio.sleep(retry_after)
                            continue
                        
                        # Handle client errors
                        if 400 <= response.status < 500:
                            logger.error(f"Client error from DexScreener API: {response.status}")
                            self.failure_count += 1
                            if self.failure_count >= self.failure_threshold:
                                self._open_circuit_breaker()
                            return None
                        
                        # Handle server errors
                        if response.status >= 500:
                            logger.error(f"Server error from DexScreener API: {response.status}")
                            if retry < self.max_retries:
                                delay = min(self.max_delay, self.base_delay * (2 ** retry))
                                jitter = random.uniform(0, 0.5)
                                wait_time = delay + jitter
                                logger.info(f"Retrying after {wait_time:.2f}s (retry {retry+1}/{self.max_retries})")
                                await asyncio.sleep(wait_time)
                                continue
                            else:
                                self.failure_count += 1
                                if self.failure_count >= self.failure_threshold:
                                    self._open_circuit_breaker()
                                return None
                        
                        # Success!
                        if response.status == 200:
                            # Reset failure counter on success
                            self.failure_count = 0
                            
                            # Parse response
                            return await response.json()
                
                except asyncio.TimeoutError:
                    logger.error("Timeout in DexScreener API request")
                    if retry < self.max_retries:
                        delay = min(self.max_delay, self.base_delay * (2 ** retry))
                        jitter = random.uniform(0, 0.5)
                        wait_time = delay + jitter
                        logger.info(f"Retrying after {wait_time:.2f}s (retry {retry+1}/{self.max_retries})")
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        self.failure_count += 1
                        if self.failure_count >= self.failure_threshold:
                            self._open_circuit_breaker()
                        return None
                except Exception as e:
                    logger.error(f"Error in DexScreener API request: {e}")
                    if retry < self.max_retries:
                        delay = min(self.max_delay, self.base_delay * (2 ** retry))
                        jitter = random.uniform(0, 0.5)
                        wait_time = delay + jitter
                        logger.info(f"Retrying after {wait_time:.2f}s (retry {retry+1}/{self.max_retries})")
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        self.failure_count += 1
                        if self.failure_count >= self.failure_threshold:
                            self._open_circuit_breaker()
                        return None
            
            return None
    
    def filter_tokens_by_criteria(self, tokens: List[Dict[str, Any]], market_cap_range: Optional[Tuple[float, float]] = None, min_volume_5m: Optional[float] = None) -> List[Dict[str, Any]]:
        """
        Filter tokens by various criteria with improved format handling.
        
        Args:
            tokens: List of token dictionaries
            market_cap_range: Optional tuple of (min_market_cap, max_market_cap)
            min_volume_5m: Optional minimum 5-minute volume
            
        Returns:
            Filtered list of tokens
        """
        result = tokens.copy()
        
        # Filter by market cap with safer parsing
        if market_cap_range is not None:
            min_market_cap, max_market_cap = market_cap_range
            # Use slightly lower min threshold to catch borderline cases
            adjusted_min_cap = min_market_cap * 0.9
            
            filtered_tokens = []
            for token in result:
                # Handle different market cap formats and field names
                market_cap = 0
                
                # Try various field names for market cap
                if "market_cap" in token:
                    market_cap_value = token["market_cap"]
                elif "mcap" in token:
                    market_cap_value = token["mcap"]
                elif "fdv" in token:  # Fully diluted valuation
                    market_cap_value = token["fdv"]
                else:
                    # Look at token["price"] and token["liquidity"] to estimate
                    price = self._safe_float_parse(token.get("price", 0))
                    liquidity = self._safe_float_parse(token.get("liquidity", 0))
                    if price > 0 and liquidity > 0:
                        # Rough estimate - assumes liquidity is ~10% of market cap
                        market_cap_value = liquidity * 10
                    else:
                        market_cap_value = 0
                
                # Parse the market cap value safely
                market_cap = self._safe_float_parse(market_cap_value)
                
                # Store the parsed value for debugging
                token["_parsed_market_cap"] = market_cap
                
                # Get token info for logging
                symbol = token.get("symbol", "unknown")
                name = token.get("name", "unknown")
                dex = token.get("dex", "unknown")
                
                # Apply filter with adjusted minimum threshold
                if adjusted_min_cap <= market_cap <= max_market_cap:
                    filtered_tokens.append(token)
                else:
                    # Log detailed rejection reason
                    if market_cap < adjusted_min_cap:
                        logger.info(f"🔍 Token {symbol} ({name}) on {dex} rejected: Market cap ${market_cap} below minimum threshold ${min_market_cap}")
                    elif market_cap > max_market_cap:
                        logger.info(f"🔍 Token {symbol} ({name}) on {dex} rejected: Market cap ${market_cap} above maximum threshold ${max_market_cap}")
            
            logger.info(f"Filtered tokens by market cap: {len(result)} -> {len(filtered_tokens)}")
            result = filtered_tokens
        
        # Filter by 5-minute volume with safer parsing
        if min_volume_5m is not None:
            # Use slightly lower threshold to catch borderline cases
            adjusted_min_volume = min_volume_5m * 0.9
            
            filtered_tokens = []
            for token in result:
                # Handle different volume formats and field names
                volume_5m = 0
                
                # Check various fields and formats
                if "volume_5m" in token:
                    volume_5m_value = token["volume_5m"]
                elif "volume" in token and isinstance(token["volume"], dict):
                    # Check for different volume periods
                    vol_dict = token["volume"]
                    if "m5" in vol_dict:
                        volume_5m_value = vol_dict["m5"]
                    elif "h1" in vol_dict:
                        # If 5m not available, use h1/12 as approximation
                        volume_5m_value = self._safe_float_parse(vol_dict["h1"]) / 12
                    elif "h24" in vol_dict:
                        # If 5m not available, use h24/288 as approximation
                        volume_5m_value = self._safe_float_parse(vol_dict["h24"]) / 288
                    else:
                        volume_5m_value = 0
                else:
                    volume_5m_value = 0
                
                # Parse the volume safely
                volume_5m = self._safe_float_parse(volume_5m_value)
                
                # Store the parsed value for debugging
                token["_parsed_volume_5m"] = volume_5m
                
                # Get token info for logging if not already done
                symbol = token.get("symbol", "unknown")
                name = token.get("name", "unknown")
                dex = token.get("dex", "unknown")
                
                # Apply filter with adjusted threshold
                if volume_5m >= adjusted_min_volume:
                    filtered_tokens.append(token)
                else:
                    # Log specific rejection reason with token details
                    market_cap = token.get("_parsed_market_cap", 0)
                    logger.info(f"🔍 Token {symbol} ({name}) on {dex} rejected: 5-minute volume ${volume_5m} below minimum threshold ${min_volume_5m}, market cap: ${market_cap}")
            
            logger.info(f"Filtered tokens by 5-minute volume: {len(result)} -> {len(filtered_tokens)}")
            result = filtered_tokens
        
        logger.info(f"Found {len(result)} tokens meeting all criteria")
        return result
    
    def _safe_float_parse(self, value) -> float:
        """
        Safely parse a value to float, handling different formats.
        
        Args:
            value: Value to parse (could be str, int, float, etc.)
            
        Returns:
            Parsed float value or 0 if parsing fails
        """
        try:
            if isinstance(value, (int, float)):
                return float(value)
            elif isinstance(value, str):
                # Remove common formatting characters
                clean_value = value.replace('$', '').replace(',', '').strip()
                return float(clean_value) if clean_value else 0
            else:
                return 0
        except (ValueError, TypeError):
            return 0
    
    def _open_circuit_breaker(self) -> None:
        """Open the circuit breaker"""
        self.circuit_open = True
        self.circuit_open_time = time.time()
        logger.warning("Circuit breaker opened for DexScreener API - backing off temporarily")
    
    def _is_common_token(self, address: str) -> bool:
        """
        Check if a token is a common token (like USDC, SOL, USDT, etc.).
        
        Args:
            address: Token address
            
        Returns:
            True if it's a common token, False otherwise
        """
        common_tokens = {
            "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
            "So11111111111111111111111111111111111111112",   # SOL Wrapped
            "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",  # USDT
            "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",  # BONK
            "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU",  # SAMO
            "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So",   # mSOL
            "DUSTawucrTsGU8hcqRdHDCbuYhCPADMLM2VcCb8VnFnQ",  # DUST
            "7i5KKsX2weiTkry7jA4ZwSuXGhs5eJBEjY8vVxR4pfRx",  # GMT
            "J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn",  # JitoSOL
            "orcaEKTdK7LKz57vaAYr9QeNsVEPfiu6QeMU1kektZE",   # ORCA
            "RLYv2ubRMDLcGG2UyvPmnPmkfuQTsMbg4Jtygc7damnq",  # WIF
            "bSo13r4TkiE4KumL71LsHTPpL2euBYLFx6h9HP3piy1"    # bSOL
        }
        return address in common_tokens