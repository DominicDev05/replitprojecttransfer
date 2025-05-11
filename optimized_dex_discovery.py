"""
Optimized DexScreener Token Discovery Pipeline

This module implements a focused token discovery pipeline that:
1. Identifies trending topics/terms
2. Generates targeted search terms
3. Uses DexScreener exclusively to find new tokens (<48h old)
4. Pre-filters tokens to focus on those likely to pass filtering

The pipeline is optimized for finding new, trending memecoin tokens on Solana.
"""

import os
import json
import logging
import asyncio
import time
import random
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Set

import aiohttp

# Import our new Helius discovery module
from helius_discovery import HeliusDiscovery

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("optimized_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("optimized_dex_discovery")

# Constants
MAX_AGE_HOURS = 48  # Only discover tokens less than 48 hours old
MIN_LIQUIDITY = 25000  # Minimum liquidity in USD for discovery (note: filter uses 50k)
MAX_LIQUIDITY = 300000  # Maximum liquidity in USD for discovery (same as filter)
MIN_MARKET_CAP = 50000  # Minimum market cap for discovery - $50K
MAX_MARKET_CAP = 10000000  # Maximum market cap for discovery - $10M
MIN_5MIN_VOLUME = 10000  # Minimum 5-minute volume - $10K
MIN_VOLUME_5M = MIN_5MIN_VOLUME  # Alias for consistent naming
MAX_RETRIES = 3  # Maximum number of retries for API calls
RETRY_DELAY = 2  # Base delay between retries in seconds
MAX_PARALLEL_SEARCHES = 10  # Maximum number of parallel search requests (increased for faster discovery)
RESULTS_DIR = "data"
DISCOVERED_TOKENS_FILE = os.path.join(RESULTS_DIR, "discovered_tokens.json")
TIMESTAMP_FORMAT = "%Y%m%d_%H%M%S"
TRENDING_TERMS_CACHE = os.path.join(RESULTS_DIR, "trending_terms.json")
RECENT_PAIRS_CACHE = os.path.join(RESULTS_DIR, "recent_pairs.json")
CACHE_TTL = 1200  # Cache TTL in seconds (20 minutes for more frequent trend updates)

# Base URL for DexScreener API
DEXSCREENER_BASE_URL = "https://api.dexscreener.com/latest/dex"

# List of default search terms to use when no trends are available
DEFAULT_SEARCH_TERMS = [
    # Base search terms
    "sol", "solana", "meme", "degen", "pepe", "dog", "cat", "ai", "gpt", "moon", 
    
    # Recent trending tokens on Solana (updated for May 2025)
    "solmail", "lbf", "dwm", "leg", "fra", "vs", "ceiling", "chad", "wagmi", "based", 
    "doge", "elon", "neo", "punk", "buddy", "fluffy", "cyber", "pixel", "bonk", "saga",
    "turbo", "hyper", "mega", "super", "ultra", "magic", "power", "alpha",
    "wen", "wif", "wojak"
]

class TrendDiscovery:
    """Discovers current trends and generates search terms"""
    
    def __init__(self):
        """Initialize trend discovery"""
        self.trending_terms = self._load_cached_trends()
        self.last_update = self._get_last_update_time()
        
    def _load_cached_trends(self) -> List[str]:
        """Load cached trending terms or return defaults"""
        try:
            if os.path.exists(TRENDING_TERMS_CACHE):
                with open(TRENDING_TERMS_CACHE, 'r') as f:
                    data = json.load(f)
                    if "terms" in data and isinstance(data["terms"], list):
                        age_hours = (datetime.now() - datetime.fromisoformat(data.get("updated_at", "2020-01-01T00:00:00"))) \
                                    .total_seconds() / 3600
                        if age_hours < 12:  # Use cache if less than 12 hours old
                            logger.info(f"Loaded {len(data['terms'])} cached trending terms")
                            return data["terms"]
        except Exception as e:
            logger.error(f"Error loading cached trends: {e}")
        
        logger.info(f"Using {len(DEFAULT_SEARCH_TERMS)} default search terms")
        return DEFAULT_SEARCH_TERMS
    
    def _get_last_update_time(self) -> datetime:
        """Get the last time trending terms were updated"""
        try:
            if os.path.exists(TRENDING_TERMS_CACHE):
                with open(TRENDING_TERMS_CACHE, 'r') as f:
                    data = json.load(f)
                    if "updated_at" in data:
                        return datetime.fromisoformat(data["updated_at"])
        except Exception as e:
            logger.error(f"Error getting last update time: {e}")
        
        return datetime.min  # Return a very old date if no update time found
    
    def _save_trending_terms(self, terms: List[str]):
        """Save trending terms to cache"""
        try:
            os.makedirs(RESULTS_DIR, exist_ok=True)
            with open(TRENDING_TERMS_CACHE, 'w') as f:
                json.dump({
                    "terms": terms,
                    "updated_at": datetime.now().isoformat(),
                    "count": len(terms)
                }, f, indent=2)
            logger.info(f"Saved {len(terms)} trending terms to cache")
        except Exception as e:
            logger.error(f"Error saving trending terms: {e}")
    
    async def discover_trends(self) -> List[str]:
        """
        Discover current trends from various sources
        
        This looks at:
        1. Recent DexScreener pairs to extract token name patterns
        2. Social media mentions (if available)
        3. Recent trading activity
        
        Returns:
            List of trending terms
        """
        logger.info("Discovering current trends...")
        
        # If we have fresh cached terms, use them
        cache_age_hours = (datetime.now() - self.last_update).total_seconds() / 3600
        if self.trending_terms and cache_age_hours < 6:
            logger.info(f"Using {len(self.trending_terms)} cached trending terms (updated {cache_age_hours:.1f}h ago)")
            return self.trending_terms
        
        # Get recent pairs from DexScreener to analyze trends
        recent_trends = await self._analyze_recent_pairs()
        
        # Combine with default terms to ensure coverage
        combined_terms = list(set(recent_trends + DEFAULT_SEARCH_TERMS))
        random.shuffle(combined_terms)  # Randomize order to avoid bias
        
        logger.info(f"Discovered {len(combined_terms)} trending terms ({len(recent_trends)} from recent analysis)")
        
        # Save to cache
        self._save_trending_terms(combined_terms)
        self.trending_terms = combined_terms
        self.last_update = datetime.now()
        
        return combined_terms
    
    async def _analyze_recent_pairs(self) -> List[str]:
        """
        Analyze recent pairs from DexScreener to extract trending terms
        
        Returns:
            List of trending terms
        """
        # Get recent pairs
        recent_pairs = await self._get_recent_pairs()
        
        if not recent_pairs:
            logger.warning("No recent pairs found for trend analysis")
            return []
        
        # Extract terms from token names and symbols
        terms = []
        for pair in recent_pairs:
            try:
                # Extract from base token
                base_token = pair.get("baseToken", {})
                if base_token:
                    # Add symbol as a term (lowercase)
                    symbol = base_token.get("symbol", "").lower()
                    if symbol and len(symbol) >= 3:
                        terms.append(symbol)
                    
                    # Extract words from name
                    name = base_token.get("name", "")
                    if name:
                        # Split by spaces, hyphens, underscores
                        words = [w.lower() for w in name.replace("-", " ").replace("_", " ").split() 
                                 if len(w) >= 3]
                        terms.extend(words)
            except Exception as e:
                logger.debug(f"Error extracting terms from pair: {e}")
        
        # Count term frequency
        term_counts = {}
        for term in terms:
            term_counts[term] = term_counts.get(term, 0) + 1
        
        # Get top trending terms (terms that appear multiple times)
        trending_terms = [term for term, count in term_counts.items() 
                          if count > 1 and term not in ["token", "coin"]]
        
        logger.info(f"Extracted {len(trending_terms)} trending terms from recent pairs")
        return trending_terms
    
    async def _get_recent_pairs(self) -> List[Dict[str, Any]]:
        """
        Get recent pairs from DexScreener
        
        Returns:
            List of recent pairs
        """
        # Fetch recent pairs from DexScreener, with infrequent caching to reduce API load
        url = f"{DEXSCREENER_BASE_URL}/pairs/solana/recent"
        
        # Check if cache exists and is less than 15 minutes old
        use_cache = False
        cached_pairs = []
        try:
            if os.path.exists(RECENT_PAIRS_CACHE):
                with open(RECENT_PAIRS_CACHE, 'r') as f:
                    data = json.load(f)
                    if "pairs" in data and "updated_at" in data:
                        updated_at = datetime.fromisoformat(data["updated_at"])
                        age_minutes = (datetime.now() - updated_at).total_seconds() / 60
                        
                        # Only use cache if less than 15 minutes old to ensure fresh discoveries
                        if age_minutes < 15:  
                            logger.info(f"Using {len(data['pairs'])} cached recent pairs ({age_minutes:.1f}m old)")
                            cached_pairs = data["pairs"]
                            use_cache = True
                        else:
                            logger.info(f"Cache exists but too old ({age_minutes:.1f}m), fetching fresh data")
        except Exception as e:
            logger.error(f"Error checking cache: {e}")
            
        if use_cache:
            return cached_pairs
            
        # Cache is too old or doesn't exist, fetch fresh data
        logger.info(f"Fetching recent pairs from DexScreener: {url}")
        
        async with aiohttp.ClientSession() as session:
            for retry in range(MAX_RETRIES):
                try:
                    async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                        if response.status == 200:
                            data = await response.json()
                            
                            if not isinstance(data, dict) or "pairs" not in data:
                                logger.warning(f"Unexpected response format from {url}")
                                continue
                            
                            pairs = data.get("pairs", [])
                            logger.info(f"Retrieved {len(pairs)} recent pairs from DexScreener")
                            
                            # Save to cache
                            self._save_cached_pairs(pairs)
                            
                            return pairs
                        else:
                            logger.warning(f"Error fetching recent pairs: {response.status} (retry {retry+1}/{MAX_RETRIES})")
                    
                    # Add delay between retries
                    if retry < MAX_RETRIES - 1:
                        wait_time = RETRY_DELAY * (2 ** retry)
                        logger.info(f"Waiting {wait_time}s before retry {retry+2}/{MAX_RETRIES}...")
                        await asyncio.sleep(wait_time)
                        
                except Exception as e:
                    logger.error(f"Error fetching recent pairs: {e} (retry {retry+1}/{MAX_RETRIES})")
                    if retry < MAX_RETRIES - 1:
                        wait_time = RETRY_DELAY * (2 ** retry)
                        logger.info(f"Waiting {wait_time}s before retry {retry+2}/{MAX_RETRIES}...")
                        await asyncio.sleep(wait_time)
        
        logger.warning("Failed to fetch recent pairs after all retries")
        
        # As a fallback, use cached pairs even if old (better than nothing)
        if cached_pairs:
            logger.warning(f"Using older cached pairs ({len(cached_pairs)}) as fallback after API failure")
            return cached_pairs
            
        return []
    
    def _load_cached_pairs(self) -> List[Dict[str, Any]]:
        """Load cached pairs if they exist and are fresh"""
        try:
            if os.path.exists(RECENT_PAIRS_CACHE):
                with open(RECENT_PAIRS_CACHE, 'r') as f:
                    data = json.load(f)
                    if "pairs" in data and "updated_at" in data:
                        updated_at = datetime.fromisoformat(data["updated_at"])
                        age_seconds = (datetime.now() - updated_at).total_seconds()
                        
                        if age_seconds < CACHE_TTL:
                            logger.info(f"Using {len(data['pairs'])} cached recent pairs ({age_seconds / 60:.1f}m old)")
                            return data["pairs"]
        except Exception as e:
            logger.error(f"Error loading cached pairs: {e}")
        
        return []
    
    def _save_cached_pairs(self, pairs: List[Dict[str, Any]]):
        """Save pairs to cache"""
        try:
            os.makedirs(RESULTS_DIR, exist_ok=True)
            with open(RECENT_PAIRS_CACHE, 'w') as f:
                json.dump({
                    "pairs": pairs,
                    "updated_at": datetime.now().isoformat(),
                    "count": len(pairs)
                }, f, indent=2)
            logger.info(f"Saved {len(pairs)} recent pairs to cache")
        except Exception as e:
            logger.error(f"Error saving recent pairs: {e}")

class DexScreenerDiscovery:
    """Discovers tokens using DexScreener API and alternative sources"""
    
    def __init__(self):
        """Initialize the discovery module"""
        self.session = None
        self.trend_discovery = TrendDiscovery()
        # Initialize Helius discovery module for alternative token discovery
        self.helius_discovery = HeliusDiscovery()
        # Import time and datetime at the class level to avoid circular imports
        import time
        import datetime
        self.time = time
        self.datetime = datetime
        self.timeout = aiohttp.ClientTimeout(total=10)
    
    async def ensure_session(self):
        """Ensure aiohttp session exists"""
        try:
            if self.session is None or self.session.closed:
                self.session = aiohttp.ClientSession(timeout=self.timeout)
            return self.session
        except Exception as e:
            logger.error(f"Error creating session: {e}")
            return None
    
    async def close(self):
        """Close all sessions and resources"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
            
        # Close Helius discovery session
        try:
            await self.helius_discovery.close()
        except Exception as e:
            logger.error(f"Error closing Helius discovery: {e}")
            
    async def _run_dexscreener_search(self) -> List[Dict[str, Any]]:
        """Run the DexScreener search process"""
        try:
            # Get search terms from trend discovery
            search_terms = await self.trend_discovery.discover_trends()
            logger.info(f"Using {len(search_terms)} search terms for DexScreener discovery")
            
            # Search for tokens using those terms
            discovered_tokens = await self.search_parallel(search_terms)
            return discovered_tokens
        except Exception as e:
            logger.error(f"Error in DexScreener search: {e}")
            return []
    
    async def _run_helius_discovery(self) -> List[Dict[str, Any]]:
        """Run the Helius discovery process to find tokens directly from blockchain data"""
        try:
            helius_api_key = os.environ.get("HELIUS_API_KEY")
            if not helius_api_key:
                logger.warning("Helius API key not found, skipping Helius discovery")
                return []
                
            logger.info("Starting Helius on-chain token discovery")
            return await self.helius_discovery.discover_tokens()
        except Exception as e:
            logger.error(f"Error in Helius discovery: {e}")
            return []
    
    async def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover tokens using the full optimized pipeline:
        1. Discover trends
        2. Generate search terms
        3. Search DexScreener with those terms
        4. Prioritize the most recent pairs endpoint (newest tokens)
        5. Filter for tokens <48h old
        6. Include tokens from Helius blockchain discovery
        
        Returns:
            List of discovered tokens
        """
        logger.info("Starting optimized token discovery pipeline...")
        
        # PRIORITY 1: Get recent pairs directly first (most likely to find newest tokens)
        recent_tokens = await self.get_recent_pairs()
        logger.info(f"Found {len(recent_tokens)} tokens from recent pairs endpoint")
        
        # Build initial set of seen addresses
        seen_addresses = {token["address"] for token in recent_tokens}
        
        # Run DexScreener search and Helius discovery in parallel
        logger.info("Starting parallel discovery tasks...")
        tasks = [
            # PRIORITY 2: Discover trends and search DexScreener
            self._run_dexscreener_search(),
            
            # PRIORITY 3: Use Helius API for on-chain token discovery
            self._run_helius_discovery()
        ]
        
        # Wait for all discovery methods to complete
        dex_tokens, helius_tokens = await asyncio.gather(*tasks)
        
        logger.info(f"Found {len(dex_tokens)} tokens from DexScreener search")
        logger.info(f"Found {len(helius_tokens)} tokens from Helius discovery")
        
        # Combine results (avoiding duplicates)
        all_tokens = recent_tokens.copy()  # Start with recent tokens as they're higher priority
        
        # Add DexScreener search results
        for token in dex_tokens:
            if token["address"] not in seen_addresses:
                all_tokens.append(token)
                seen_addresses.add(token["address"])
                
        # Add Helius on-chain discovery results
        for token in helius_tokens:
            if token["address"] not in seen_addresses:
                all_tokens.append(token)
                seen_addresses.add(token["address"])
        
        logger.info(f"Combined total: {len(all_tokens)} unique tokens discovered from all sources")
        
        # Pre-filter tokens to keep only those <48h old and meeting basic criteria
        filtered_tokens = await self.prefilter_tokens(all_tokens)
        logger.info(f"After pre-filtering: {len(filtered_tokens)} tokens remain")
        
        # Log the newest tokens we found
        if filtered_tokens:
            logger.info("\nNewest tokens discovered:")
            sorted_tokens = sorted(filtered_tokens, key=lambda x: x.get("age_hours", float('inf')))
            for i, token in enumerate(sorted_tokens[:5]):
                age = token.get("age_hours", "Unknown")
                created_time = self.datetime.datetime.fromtimestamp(token.get('created_at', 0)/1000) if token.get('created_at') else "Unknown"
                logger.info(f"{i+1}. {token.get('symbol')} - {token.get('name')} - Age: {age:.1f}h - Created: {created_time}")
        
        return filtered_tokens
    
    async def search_parallel(self, search_terms: List[str]) -> List[Dict[str, Any]]:
        """
        Search for tokens using multiple terms in parallel
        
        Args:
            search_terms: List of search terms
            
        Returns:
            List of token data
        """
        await self.ensure_session()
        logger.info(f"Searching DexScreener with {len(search_terms)} terms in parallel batches")
        
        all_tokens = []
        seen_addresses = set()
        
        # Process in batches to avoid rate limiting
        batch_size = MAX_PARALLEL_SEARCHES
        for i in range(0, len(search_terms), batch_size):
            batch_terms = search_terms[i:i+batch_size]
            logger.info(f"Processing batch {i//batch_size + 1}/{(len(search_terms) + batch_size - 1)//batch_size}: {len(batch_terms)} terms")
            
            # Start searches in parallel with minimal delay
            tasks = []
            for term in batch_terms:
                # Add minimal delay between requests (reduced to improve throughput)
                await asyncio.sleep(random.uniform(0.05, 0.1))
                tasks.append(self.search_with_term(term))
            
            # Wait for all searches to complete
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Process results
            for result, term in zip(results, batch_terms):
                if isinstance(result, Exception):
                    logger.error(f"Search failed for term '{term}': {str(result)}")
                    continue
                
                # Extract tokens from pairs (ensure result is a list)
                if isinstance(result, list):
                    tokens = self.extract_tokens_from_pairs(result, term)
                else:
                    logger.warning(f"Unexpected result type for term '{term}': {type(result)}")
                    continue
                
                # Add unique tokens to the list
                for token in tokens:
                    if token["address"] not in seen_addresses:
                        all_tokens.append(token)
                        seen_addresses.add(token["address"])
            
            # Add delay between batches to prevent rate limiting
            if i + batch_size < len(search_terms):
                logger.info(f"Waiting between batches to prevent rate limiting...")
                await asyncio.sleep(random.uniform(1.0, 2.0))
        
        logger.info(f"Parallel search complete. Found {len(all_tokens)} unique tokens")
        return all_tokens
    
    async def search_with_term(self, search_term: str) -> List[Dict[str, Any]]:
        """
        Search DexScreener for tokens matching a specific term
        
        Args:
            search_term: Search term
            
        Returns:
            List of pairs data
        """
        url = f"{DEXSCREENER_BASE_URL}/search?q={search_term}"
        logger.info(f"Searching DexScreener for term '{search_term}'")
        
        timeout = aiohttp.ClientTimeout(total=10)
        retry_delay = RETRY_DELAY
        
        for retry in range(MAX_RETRIES):
            start_time = time.time()
            
            # Create a fresh session for this request
            try:
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    try:
                        async with session.get(url) as response:
                            # Log rate limit headers if present
                            rate_limit_remaining = response.headers.get('x-ratelimit-remaining', 'unknown')
                            rate_limit_reset = response.headers.get('x-ratelimit-reset', 'unknown')
                            retry_after = response.headers.get('retry-after')
                            
                            elapsed_time = time.time() - start_time
                            
                            if response.status == 200:
                                data = await response.json()
                                
                                logger.info(
                                    f"DexScreener API response: status={response.status}, "
                                    f"search_term='{search_term}', time={elapsed_time:.2f}s, "
                                    f"rate_limit_remaining={rate_limit_remaining}, "
                                    f"rate_limit_reset={rate_limit_reset}, "
                                    f"retry_after={retry_after}"
                                )
                                
                                if not isinstance(data, dict) or "pairs" not in data:
                                    logger.warning(f"Unexpected response format for search term '{search_term}'")
                                    continue
                                
                                pairs = data["pairs"]
                                if pairs:
                                    logger.info(f"Found {len(pairs)} pairs for term '{search_term}'")
                                    return pairs
                                else:
                                    logger.warning(f"No results for search term '{search_term}'")
                                    return []
                            
                            elif response.status == 429:
                                # Rate limited, extract retry-after if available
                                wait_time = int(retry_after) if retry_after else retry_delay * (2 ** retry)
                                logger.warning(f"Rate limited when searching for '{search_term}'. Waiting {wait_time}s...")
                                await asyncio.sleep(wait_time)
                                continue
                            
                            else:
                                logger.error(f"Error status {response.status} for search term '{search_term}'")
                                
                                # Retry with backoff for 5xx errors
                                if response.status >= 500 and retry < MAX_RETRIES - 1:
                                    wait_time = retry_delay * (2 ** retry)
                                    logger.info(f"Server error, retrying in {wait_time}s...")
                                    await asyncio.sleep(wait_time)
                                    continue
                                
                                return []
                    
                    except asyncio.TimeoutError:
                        elapsed_time = time.time() - start_time
                        logger.error(f"Timeout searching for term '{search_term}' ({elapsed_time:.2f}s)")
                    
                    except Exception as e:
                        elapsed_time = time.time() - start_time
                        logger.error(f"HTTP error searching for term '{search_term}': {e}")
            
            except Exception as e:
                elapsed_time = time.time() - start_time
                logger.error(f"Session error searching for term '{search_term}': {e}")
            
            # Retry with backoff for any errors
            if retry < MAX_RETRIES - 1:
                wait_time = retry_delay * (2 ** retry)
                logger.info(f"Waiting {wait_time}s before retry...")
                await asyncio.sleep(wait_time)
                continue
            
            return []
        
        logger.warning(f"Failed to search for term '{search_term}' after {MAX_RETRIES} retries")
        return []
    
    async def get_recent_pairs(self) -> List[Dict[str, Any]]:
        """
        Get recent pairs directly from DexScreener with improved error handling
        
        Returns:
            List of normalized token data
        """
        url = f"{DEXSCREENER_BASE_URL}/pairs/solana/recent"
        logger.info(f"Fetching recent pairs from DexScreener (discover_tokens pipeline): {url}")
        
        timeout = aiohttp.ClientTimeout(total=15)  # Extended timeout
        pairs = []
        
        for retry in range(MAX_RETRIES):
            # Create a new session for each retry
            try:
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    try:
                        logger.info(f"Attempt {retry+1}/{MAX_RETRIES} to fetch recent pairs")
                        async with session.get(url) as response:
                            if response.status == 200:
                                data = await response.json()
                                
                                if not isinstance(data, dict) or "pairs" not in data:
                                    logger.warning(f"Unexpected response format from {url}")
                                    continue
                                
                                pairs = data.get("pairs", [])
                                if not pairs:
                                    logger.warning("No pairs found in recent pairs response")
                                    continue
                                
                                logger.info(f"Successfully retrieved {len(pairs)} recent pairs from DexScreener")
                                break  # Success - exit retry loop
                            else:
                                logger.warning(f"Error fetching recent pairs: {response.status} (attempt {retry+1}/{MAX_RETRIES})")
                                
                    except aiohttp.ClientError as e:
                        logger.error(f"HTTP error fetching recent pairs: {e} (attempt {retry+1}/{MAX_RETRIES})")
            except Exception as e:
                logger.error(f"Session error fetching recent pairs: {e} (attempt {retry+1}/{MAX_RETRIES})")
            
            # Add delay between retries with exponential backoff
            if retry < MAX_RETRIES - 1:
                wait_time = RETRY_DELAY * (2 ** retry)
                logger.info(f"Waiting {wait_time}s before retry {retry+2}/{MAX_RETRIES}...")
                await asyncio.sleep(wait_time)
        
        if not pairs:
            logger.warning("Failed to fetch recent pairs after all retries")
            
            # Try loading from cache as a fallback
            try:
                if os.path.exists(RECENT_PAIRS_CACHE):
                    with open(RECENT_PAIRS_CACHE, 'r') as f:
                        data = json.load(f)
                        if "pairs" in data:
                            pairs = data["pairs"]
                            if pairs:
                                updated_at = data.get("updated_at", "unknown time")
                                logger.warning(f"Using cached pairs ({len(pairs)} pairs) from {updated_at} as fallback")
            except Exception as e:
                logger.error(f"Error loading cached pairs as fallback: {e}")
            
            if not pairs:
                return []
            
        try:
            # Extract tokens from pairs
            tokens = self.extract_tokens_from_pairs(pairs, "recent")
            logger.info(f"Extracted {len(tokens)} tokens from {len(pairs)} pairs")
            
            # Add timestamp to each token for debugging
            for token in tokens:
                token["discovery_time"] = datetime.now().isoformat()
                
            return tokens
        except Exception as e:
            logger.error(f"Error extracting tokens from pairs: {e}")
            return []
    
    def extract_tokens_from_pairs(self, pairs: List[Dict[str, Any]], source: str) -> List[Dict[str, Any]]:
        """
        Extract token information from pairs
        
        Args:
            pairs: List of pair data from DexScreener
            source: Source of the pairs (search term or 'recent')
            
        Returns:
            List of normalized token data
        """
        if not pairs:
            return []
        
        tokens = []
        skipped_age = 0
        skipped_volume = 0
        skipped_market_cap = 0
        
        for pair in pairs:
            try:
                # Only process Solana pairs
                if pair.get("chainId") != "solana":
                    continue
                
                # Get base token (the token that isn't SOL, USDC, USDT, etc.)
                base_token = pair.get("baseToken", {})
                quote_token = pair.get("quoteToken", {})
                
                # Skip if missing required data
                if not base_token or not quote_token:
                    continue
                
                # Extract data
                now_ms = int(time.time() * 1000)
                created_ms = pair.get("pairCreatedAt")
                age_hours = None
                
                # IMPROVED FILTERING - Step 1: Age check (strictly required)
                # Skip tokens older than MAX_AGE_HOURS right away during extraction
                if created_ms:
                    age_hours = (now_ms - created_ms) / (1000 * 60 * 60)
                    if age_hours > MAX_AGE_HOURS:
                        # Skip this token - it's too old
                        skipped_age += 1
                        continue
                else:
                    # If we can't determine age, we're not interested
                    continue
                
                # IMPROVED FILTERING - Step 2: Volume check
                # Skip tokens with low 5-minute volume
                volume_5m = pair.get("volume", {}).get("m5", 0)
                volume_h1 = pair.get("volume", {}).get("h1", 0)
                
                # If we have 5m volume data, use it directly
                if volume_5m is not None and float(volume_5m) < MIN_5MIN_VOLUME:
                    skipped_volume += 1
                    continue
                
                # If no 5m volume but we have h1 volume, estimate 5m volume
                # (This is fallback logic in case 5m volume isn't available)
                elif volume_h1 is not None and float(volume_h1) / 12 < MIN_5MIN_VOLUME:
                    skipped_volume += 1
                    continue
                    
                # IMPROVED FILTERING - Step 3: Market Cap check
                raw_fdv = pair.get("fdv", 0)
                
                # Skip tokens with zero or too low/high market cap
                if raw_fdv is not None:
                    try:
                        market_cap = float(raw_fdv)
                        if market_cap < MIN_MARKET_CAP:
                            skipped_market_cap += 1
                            continue
                        if market_cap > MAX_MARKET_CAP:
                            skipped_market_cap += 1
                            continue
                    except (ValueError, TypeError):
                        # If we can't parse the market cap, we'll still collect the token
                        # but add a log message
                        logger.debug(f"Could not parse market cap value: {raw_fdv}")
                
                # Get raw data with safer defaults
                raw_liquidity = pair.get("liquidity", {}).get("usd", 0)
                raw_volume_24h = pair.get("volume", {}).get("h24", 0)
                raw_fdv = pair.get("fdv", 0)
                
                # Properly format numeric values and ensure they're not None
                if raw_liquidity is None:
                    raw_liquidity = 0
                if raw_volume_24h is None:
                    raw_volume_24h = 0
                if raw_fdv is None:
                    raw_fdv = 0
                
                # Convert string numbers to float if needed
                try:
                    liquidity = float(raw_liquidity)
                except (ValueError, TypeError):
                    liquidity = 0
                
                try:
                    volume_24h = float(raw_volume_24h)
                except (ValueError, TypeError):
                    volume_24h = 0
                    
                try:
                    market_cap = float(raw_fdv)  # Map fdv to market_cap (fully diluted valuation)
                except (ValueError, TypeError):
                    market_cap = 0
                
                token = {
                    "address": base_token.get("address"),
                    "name": base_token.get("name"),
                    "symbol": base_token.get("symbol"),
                    "price": pair.get("priceUsd"),
                    "price_change_24h": pair.get("priceChange", {}).get("h24", 0),
                    "liquidity": liquidity,  # Pre-processed for safe numeric value
                    "volume_24h": volume_24h,  # Pre-processed for safe numeric value
                    "volume_5m": volume_5m,  # Store 5m volume for later filtering
                    "volume_1h": volume_h1,  # Store 1h volume for later filtering
                    "fdv": raw_fdv,
                    "market_cap": market_cap,  # Map fdv to market_cap since that's what filter expects
                    "created_at": created_ms,
                    "dex_id": pair.get("dexId"),
                    "pair_address": pair.get("pairAddress"),
                    "source": f"dexscreener-{source}",
                    "age_hours": age_hours,
                    
                    # Additional data for filtering
                    "top_holder_percentage": None,  # Will be filled later if needed
                    "memecoin_score": self._calculate_memecoin_score(base_token.get("name"), base_token.get("symbol"))
                }
                
                # Skip if missing critical data
                if not token["address"] or not token["price"]:
                    continue
                
                # Log new token discoveries (less than 24h old)
                if token["age_hours"] is not None and token["age_hours"] < 24:
                    logger.info(f"Found new token ({token['age_hours']:.1f}h old): {token['symbol']} - {token['name']} - 5min vol: ${volume_5m}")
                
                tokens.append(token)
                
            except Exception as e:
                logger.debug(f"Error extracting token from pair: {e}")
        
        logger.info(f"Extracted {len(tokens)} tokens from {len(pairs)} pairs (skipped {skipped_age} for age, {skipped_volume} for low volume, {skipped_market_cap} for market cap)")
        return tokens
    
    def _calculate_memecoin_score(self, name: Optional[str], symbol: Optional[str]) -> int:
        """
        Calculate a simple score indicating how likely this is to be a memecoin
        
        Args:
            name: Token name
            symbol: Token symbol
            
        Returns:
            Score from 0-10, higher means more likely to be a memecoin
        """
        if not name and not symbol:
            return 0
        
        score = 0
        name_lower = (name or "").lower()
        symbol_lower = (symbol or "").lower()
        
        # Check for common meme-related keywords
        meme_keywords = ["meme", "doge", "shib", "cat", "dog", "pepe", "moon", "elon", 
                         "inu", "bonk", "wojak", "chad", "based", "wif", "fluffy"]
        
        for keyword in meme_keywords:
            if keyword in name_lower or keyword in symbol_lower:
                score += 2
                break
        
        # Short names/symbols are common for memecoins
        if symbol and len(symbol) <= 5:
            score += 1
        
        # ALL CAPS symbols are common for memecoins
        if symbol and symbol.isupper() and len(symbol) > 1:
            score += 1
        
        # Funny/unusual names are common
        if name and ("$" in name or name.isupper()):
            score += 1
        
        return min(10, max(0, score))
    
    async def prefilter_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Pre-filter tokens to focus on those that are likely to pass the full filtering stage
        
        Args:
            tokens: List of token data
            
        Returns:
            List of filtered token data
        """
        logger.info(f"Pre-filtering {len(tokens)} tokens...")
        
        # Calculate creation time for all tokens
        now_ms = int(time.time() * 1000)
        
        filtered_tokens = []
        
        for token in tokens:
            try:
                # Check age if creation timestamp is available
                if token.get("created_at"):
                    created_ms = int(token["created_at"])
                    age_hours = (now_ms - created_ms) / (1000 * 60 * 60)
                    
                    # Skip tokens older than MAX_AGE_HOURS
                    if age_hours > MAX_AGE_HOURS:
                        continue
                    
                    # Add age_hours to token data
                    token["age_hours"] = age_hours
                
                # Apply basic filtering criteria
                if token.get("liquidity") and token["liquidity"] < MIN_LIQUIDITY:
                    continue
                
                if token.get("liquidity") and token["liquidity"] > MAX_LIQUIDITY:
                    continue
                    
                if token.get("fdv") and token["fdv"] < MIN_MARKET_CAP:
                    continue
                
                if token.get("fdv") and token["fdv"] > MAX_MARKET_CAP:
                    continue
                
                # If it passes pre-filtering, add to filtered list
                filtered_tokens.append(token)
                
            except Exception as e:
                logger.debug(f"Error pre-filtering token {token.get('symbol')}: {e}")
        
        logger.info(f"Pre-filtering complete. {len(filtered_tokens)} tokens passed")
        return filtered_tokens
    
    def save_discovered_tokens(self, tokens: List[Dict[str, Any]]):
        """
        Save discovered tokens to file
        
        Args:
            tokens: List of token data
        """
        if not tokens:
            logger.warning("No tokens to save")
            return
        
        try:
            # Create directory if it doesn't exist
            os.makedirs(RESULTS_DIR, exist_ok=True)
            
            # Save to main file
            with open(DISCOVERED_TOKENS_FILE, 'w') as f:
                json.dump(tokens, f, indent=2)
            
            # Also save timestamped copy
            timestamp = datetime.now().strftime(TIMESTAMP_FORMAT)
            timestamped_file = f"discovered_tokens_{timestamp}.json"
            
            with open(timestamped_file, 'w') as f:
                json.dump(tokens, f, indent=2)
            
            logger.info(f"Saved {len(tokens)} discovered tokens to {DISCOVERED_TOKENS_FILE} and {timestamped_file}")
            
        except Exception as e:
            logger.error(f"Error saving discovered tokens: {e}")

async def main():
    """Run the discovery pipeline"""
    logger.info("Starting optimized DexScreener token discovery pipeline")
    
    discovery = DexScreenerDiscovery()
    
    try:
        # Run the full discovery pipeline
        discovered_tokens = await discovery.discover_tokens()
        
        # Save results
        discovery.save_discovered_tokens(discovered_tokens)
        
        logger.info(f"Discovery pipeline complete. Found {len(discovered_tokens)} tokens")
        
    finally:
        # Clean up
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())