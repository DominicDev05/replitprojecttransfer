"""
Enhanced DexScreener API Integration

This module provides an improved client for retrieving token data from DexScreener
with enhanced error handling, retry mechanisms, and content decoding capabilities.
"""

import os
import time
import json
import asyncio
import logging
import aiohttp
import random
import brotli  # For handling brotli compression
from typing import Dict, List, Optional, Any, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Constants
DEFAULT_CACHE_TTL = 300  # 5 minutes

class AdaptiveRateLimiter:
    """Adaptive rate limiter with backoff strategy for API calls"""
    
    def __init__(self, initial_calls_per_minute=30, min_calls_per_minute=10, max_calls_per_minute=60):
        """
        Initialize the adaptive rate limiter
        
        Parameters:
        - initial_calls_per_minute: Starting rate limit (calls per minute)
        - min_calls_per_minute: Minimum rate limit after throttling
        - max_calls_per_minute: Maximum rate limit when everything is working well
        """
        self.calls_per_minute = initial_calls_per_minute
        self.min_calls_per_minute = min_calls_per_minute
        self.max_calls_per_minute = max_calls_per_minute
        self.min_interval = 60.0 / self.calls_per_minute
        self.last_call_time = 0
        self.consecutive_failures = 0
        self.consecutive_successes = 0
        
    def update_rate(self, success: bool):
        """
        Update the rate limit based on API response success/failure
        
        Parameters:
        - success: Whether the API call was successful
        """
        if success:
            self.consecutive_failures = 0
            self.consecutive_successes += 1
            
            # Gradually increase rate limit after sustained success
            if self.consecutive_successes >= 10:
                new_rate = min(self.calls_per_minute * 1.1, self.max_calls_per_minute)
                if new_rate != self.calls_per_minute:
                    self.calls_per_minute = new_rate
                    self.min_interval = 60.0 / self.calls_per_minute
                    logger.debug(f"Increased rate limit to {self.calls_per_minute:.1f} calls/minute")
                self.consecutive_successes = 0
        else:
            self.consecutive_successes = 0
            self.consecutive_failures += 1
            
            # Aggressively reduce rate limit on failures
            if self.consecutive_failures >= 2:
                new_rate = max(self.calls_per_minute * 0.5, self.min_calls_per_minute)
                if new_rate != self.calls_per_minute:
                    self.calls_per_minute = new_rate
                    self.min_interval = 60.0 / self.calls_per_minute
                    logger.warning(f"Reduced rate limit to {self.calls_per_minute:.1f} calls/minute after {self.consecutive_failures} failures")
    
    async def wait(self):
        """Wait if needed to respect rate limit"""
        current_time = time.time()
        elapsed = current_time - self.last_call_time
        
        if elapsed < self.min_interval:
            wait_time = self.min_interval - elapsed
            # Add small jitter to avoid synchronized requests
            wait_time += random.uniform(0.1, 0.5)
            logger.debug(f"Rate limiting: waiting {wait_time:.2f}s")
            await asyncio.sleep(wait_time)
        
        self.last_call_time = time.time()

class EnhancedDexScreenerClient:
    """Enhanced client for interacting with the DexScreener API"""
    
    # API endpoints
    BASE_URL = "https://api.dexscreener.com/latest/dex"
    ALT_BASE_URL = "https://io8.dexscreener.com/u/chart/platform/dexscreener/latest/dex"  # Alternative URL
    SEARCH_ENDPOINT = "/search"
    TOKENS_ENDPOINT = "/tokens"
    PAIRS_ENDPOINT = "/pairs"
    
    def __init__(self):
        """Initialize the enhanced DexScreener client"""
        # Use adaptive rate limiting with conservative defaults
        self.rate_limiter = AdaptiveRateLimiter(
            initial_calls_per_minute=20,  # Start conservatively
            min_calls_per_minute=5,       # Very conservative when rate limited
            max_calls_per_minute=40       # Maximum when all is well
        )
        
        # Cache for API responses
        self.cache = {}
        self.cache_expiry = {}
        self.cache_ttl = DEFAULT_CACHE_TTL
        
        # State tracking
        self.is_rate_limited = False
        self.last_rate_limited_time = 0
        self.rate_limited_duration = 60  # Initial cooldown of 60 seconds
        
        # Track failed endpoints for auto-fallback
        self.endpoint_failures = {}
    
    def _make_headers(self, include_browser_headers=True):
        """
        Create headers for API requests
        
        Parameters:
        - include_browser_headers: Whether to include full browser-like headers
        
        Returns:
        - Dictionary of HTTP headers
        """
        # Basic headers
        headers = {
            "Accept": "application/json",
            "Accept-Encoding": "gzip, deflate, br"  # Support for brotli compression
        }
        
        # Enhanced browser-like headers to avoid 403 errors
        if include_browser_headers:
            headers.update({
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://dexscreener.com/",
                "Origin": "https://dexscreener.com",
                "sec-ch-ua": '"Google Chrome";v="120", "Chromium";v="120", "Not=A?Brand";v="24"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"',
                "sec-fetch-dest": "empty",
                "sec-fetch-mode": "cors",
                "sec-fetch-site": "same-site"
            })
            
        return headers
    
    async def _api_get(self, endpoint, params=None, max_retries=7, use_alt_url=False) -> Tuple[bool, Optional[Dict]]:
        """
        Make a GET request to the DexScreener API with retry logic
        
        Parameters:
        - endpoint: API endpoint
        - params: URL parameters
        - max_retries: Maximum number of retry attempts
        - use_alt_url: Whether to use the alternative base URL
        
        Returns:
        - Tuple of (success, response_data)
        """
        # Check if we're in a cooldown period after rate limiting
        current_time = time.time()
        if self.is_rate_limited and (current_time - self.last_rate_limited_time) < self.rate_limited_duration:
            remaining_cooldown = self.rate_limited_duration - (current_time - self.last_rate_limited_time)
            logger.warning(f"In rate limit cooldown period. Waiting {remaining_cooldown:.1f}s before retrying")
            await asyncio.sleep(max(1, min(remaining_cooldown, 30)))  # Cap at 30s max wait
        
        self.is_rate_limited = False
        
        # Wait for rate limit allowance
        await self.rate_limiter.wait()
        
        # Build URL
        base_url = self.ALT_BASE_URL if use_alt_url else self.BASE_URL
        url = f"{base_url}{endpoint}"
        
        # Check if this endpoint has been failing
        endpoint_key = f"{base_url}{endpoint}"
        if endpoint_key in self.endpoint_failures and self.endpoint_failures[endpoint_key] >= 3:
            if not use_alt_url:
                logger.warning(f"Endpoint {endpoint} has been failing, trying alternative URL")
                return await self._api_get(endpoint, params, max_retries, use_alt_url=True)
        
        # Retry logic
        for attempt in range(1, max_retries + 1):
            try:
                # Create a session with custom decoder for handling brotli content
                async with aiohttp.ClientSession() as session:
                    headers = self._make_headers(include_browser_headers=True)
                    
                    # Add random request ID to avoid caching
                    if params is None:
                        params = {}
                    params['_'] = int(time.time() * 1000)
                    
                    async with session.get(url, params=params, headers=headers) as response:
                        if response.status == 200:
                            # Check content type
                            content_type = response.headers.get('Content-Type', '')
                            
                            # Check encoding
                            content_encoding = response.headers.get('Content-Encoding', '')
                            
                            # Handle different content types and encodings
                            if 'application/json' in content_type:
                                # Regular JSON response
                                data = await response.json()
                                self.rate_limiter.update_rate(True)
                                
                                # Reset failure count for this endpoint
                                self.endpoint_failures[endpoint_key] = 0
                                
                                return True, data
                            
                            elif 'text/html' in content_type:
                                # Some APIs return HTML error pages with 200 status
                                text = await response.text()
                                logger.warning(f"Received HTML response instead of JSON: {text[:100]}...")
                                self.rate_limiter.update_rate(False)
                                
                                # Increment failure count for this endpoint
                                self.endpoint_failures[endpoint_key] = self.endpoint_failures.get(endpoint_key, 0) + 1
                                
                                if attempt < max_retries:
                                    backoff = min(2 ** attempt, 10)  # Exponential backoff
                                    logger.info(f"Retrying in {backoff:.2f}s (attempt {attempt}/{max_retries})...")
                                    await asyncio.sleep(backoff)
                                    continue
                                else:
                                    # Try alternative URL on final attempt
                                    if not use_alt_url:
                                        logger.warning("Switching to alternative URL")
                                        return await self._api_get(endpoint, params, max_retries, use_alt_url=True)
                                    return False, None
                                    
                            else:
                                # Try to parse as raw text and then JSON
                                try:
                                    text = await response.text()
                                    data = json.loads(text)
                                    self.rate_limiter.update_rate(True)
                                    
                                    # Reset failure count for this endpoint
                                    self.endpoint_failures[endpoint_key] = 0
                                    
                                    return True, data
                                except:
                                    logger.warning(f"Failed to parse response as JSON, content-type: {content_type}")
                                    self.rate_limiter.update_rate(False)
                                    
                                    # Increment failure count for this endpoint
                                    self.endpoint_failures[endpoint_key] = self.endpoint_failures.get(endpoint_key, 0) + 1
                                    
                                    if attempt < max_retries:
                                        backoff = min(2 ** attempt, 10)
                                        logger.info(f"Retrying in {backoff:.2f}s (attempt {attempt}/{max_retries})...")
                                        await asyncio.sleep(backoff)
                                        continue
                                    else:
                                        # Try alternative URL on final attempt
                                        if not use_alt_url:
                                            logger.warning("Switching to alternative URL")
                                            return await self._api_get(endpoint, params, max_retries, use_alt_url=True)
                                        return False, None
                                
                        elif response.status == 429:
                            # Rate limited
                            self.rate_limiter.update_rate(False)
                            self._handle_rate_limit()
                            
                            # Get retry-after if available
                            retry_after = response.headers.get("Retry-After")
                            if retry_after and retry_after.isdigit():
                                backoff = int(retry_after)
                            else:
                                backoff = min(2 ** attempt * (1 + random.random()), 60)  # Exponential backoff with jitter, max 60s
                            
                            logger.warning(f"Rate limited by DexScreener API. Attempt {attempt}/{max_retries}. Retrying after {backoff:.2f} seconds...")
                            
                            if attempt < max_retries:
                                await asyncio.sleep(backoff)
                                continue
                            else:
                                logger.error("Max retries reached for rate limited request")
                                
                                # Try alternative URL on final attempt for rate limits
                                if not use_alt_url:
                                    logger.warning("Switching to alternative URL after rate limit")
                                    return await self._api_get(endpoint, params, max_retries, use_alt_url=True)
                                return False, None
                                
                        elif response.status == 403:
                            # Forbidden - could be due to anti-bot protection
                            logger.warning(f"Received 403 Forbidden from DexScreener (attempt {attempt}/{max_retries})")
                            self.rate_limiter.update_rate(False)
                            
                            # Increment failure count for this endpoint
                            self.endpoint_failures[endpoint_key] = self.endpoint_failures.get(endpoint_key, 0) + 1
                            
                            if attempt < max_retries:
                                backoff = random.uniform(2, 5) + attempt  # Increasing backoff with jitter
                                logger.info(f"Retrying in {backoff:.2f}s...")
                                await asyncio.sleep(backoff)
                                continue
                            else:
                                # Try alternative URL on final attempt
                                if not use_alt_url:
                                    logger.warning("Switching to alternative URL after 403")
                                    return await self._api_get(endpoint, params, max_retries, use_alt_url=True)
                                return False, None
                                
                        elif 500 <= response.status < 600:
                            # Server error, retry with backoff
                            logger.warning(f"Server error {response.status} from DexScreener (attempt {attempt}/{max_retries})")
                            self.rate_limiter.update_rate(False)
                            
                            if attempt < max_retries:
                                backoff = min(2 ** attempt * (1 + random.random()), 30)  # Exponential backoff with jitter
                                logger.warning(f"Retrying in {backoff:.2f}s...")
                                await asyncio.sleep(backoff)
                                continue
                            else:
                                logger.error(f"Max retries reached for server error {response.status}")
                                
                                # Try alternative URL on final attempt
                                if not use_alt_url:
                                    logger.warning("Switching to alternative URL after server error")
                                    return await self._api_get(endpoint, params, max_retries, use_alt_url=True)
                                return False, None
                                
                        else:
                            # Other error
                            logger.error(f"DexScreener API error: {response.status}")
                            self.rate_limiter.update_rate(False)
                            
                            # Increment failure count for this endpoint
                            self.endpoint_failures[endpoint_key] = self.endpoint_failures.get(endpoint_key, 0) + 1
                            
                            if attempt < max_retries:
                                backoff = min(2 ** attempt, 20)
                                logger.warning(f"Retrying in {backoff:.2f}s (attempt {attempt}/{max_retries})...")
                                await asyncio.sleep(backoff)
                                continue
                            else:
                                # Try alternative URL on final attempt
                                if not use_alt_url:
                                    logger.warning("Switching to alternative URL after error")
                                    return await self._api_get(endpoint, params, max_retries, use_alt_url=True)
                                return False, None
                            
            except asyncio.TimeoutError:
                logger.warning(f"Request timed out (attempt {attempt}/{max_retries})")
                self.rate_limiter.update_rate(False)
                
                if attempt < max_retries:
                    backoff = min(2 ** attempt, 20)
                    logger.warning(f"Retrying in {backoff:.2f}s...")
                    await asyncio.sleep(backoff)
                    continue
                else:
                    # Try alternative URL on final attempt
                    if not use_alt_url:
                        logger.warning("Switching to alternative URL after timeout")
                        return await self._api_get(endpoint, params, max_retries, use_alt_url=True)
                    return False, None
                    
            except Exception as e:
                logger.error(f"Exception in DexScreener API call: {e}")
                self.rate_limiter.update_rate(False)
                
                if attempt < max_retries:
                    backoff = min(2 ** attempt, 20)
                    logger.warning(f"Retrying in {backoff:.2f}s...")
                    await asyncio.sleep(backoff)
                    continue
                else:
                    # Try alternative URL on final attempt
                    if not use_alt_url:
                        logger.warning("Switching to alternative URL after exception")
                        return await self._api_get(endpoint, params, max_retries, use_alt_url=True)
                    return False, None
                
        # If we got here, all retries failed
        return False, None
    
    def _handle_rate_limit(self):
        """Handle a rate limit response from the API"""
        now = time.time()
        self.is_rate_limited = True
        self.last_rate_limited_time = now
        
        # Increase cooldown period if we're getting rate limited frequently
        if now - self.last_rate_limited_time < 300:  # If last rate limit was less than 5 minutes ago
            self.rate_limited_duration = min(self.rate_limited_duration * 2, 3600)  # Double cooldown, max 1 hour
            logger.warning(f"Frequent rate limiting detected. Increased cooldown to {self.rate_limited_duration}s")
        else:
            # Reset if it's been a while
            self.rate_limited_duration = 60
    
    async def get_trending_tokens(self, chain_id=None, force_refresh=False):
        """
        Get trending tokens using multiple search queries for the latest tokens
        
        Parameters:
        - chain_id: Blockchain chain ID (e.g., "solana")
        - force_refresh: Force refresh instead of using cache
        
        Returns:
        - List of trending tokens or empty list on failure
        """
        # Check cache first (unless force refresh)
        cache_key = f"trending_{chain_id or 'all'}"
        if not force_refresh and cache_key in self.cache and time.time() < self.cache_expiry.get(cache_key, 0):
            logger.debug(f"Using cached trending results for chain {chain_id or 'all'}")
            return self.cache[cache_key]
        
        # Use multiple search queries to find trending/new tokens
        trending_keywords = ["new", "launch", "presale", "trending", "solana"]
        all_tokens = []
        
        for keyword in trending_keywords:
            # Prepare search parameters
            params = {"q": keyword}
            if chain_id:
                params["chainIds"] = chain_id
            
            # Make API request
            success, data = await self._api_get(self.SEARCH_ENDPOINT, params)
            
            if not success or not data:
                logger.warning(f"Failed to search for '{keyword}' tokens on chain {chain_id or 'all'}")
                continue
            
            # Extract tokens from pairs data
            if "pairs" in data and isinstance(data["pairs"], list):
                # Process pairs to extract token information
                for pair in data["pairs"]:
                    # Filter by chain_id if specified
                    if chain_id and pair.get("chainId") != chain_id:
                        continue
                    
                    # Get market cap (fdv) and convert from $thousands to $
                    raw_fdv = pair.get("fdv", 0)
                    if isinstance(raw_fdv, str):
                        try:
                            raw_fdv = float(raw_fdv)
                        except (ValueError, TypeError):
                            raw_fdv = 0
                    
                    market_cap = raw_fdv * 1000  # Convert to actual USD
                    
                    # Extract the base token (usually the token of interest)
                    base_token = {
                        "address": pair.get("baseToken", {}).get("address"),
                        "name": pair.get("baseToken", {}).get("name"),
                        "symbol": pair.get("baseToken", {}).get("symbol"),
                        "price": pair.get("priceUsd"),
                        "price_change_24h": pair.get("priceChange", {}).get("h24"),
                        "created_at": pair.get("pairCreatedAt"),
                        "liquidity": pair.get("liquidity", {}).get("usd"),
                        "volume_24h": pair.get("volume", {}).get("h24"),
                        "fdv": raw_fdv,  # Original FDV for reference
                        "market_cap": market_cap,  # Properly scaled market cap
                        "chain_id": pair.get("chainId"),
                        "dex_id": pair.get("dexId"),
                        "pair_address": pair.get("pairAddress"),
                        "source": f"trending-{keyword}"
                    }
                    
                    all_tokens.append(base_token)
            
            # Small delay between searches to avoid rate limiting
            await asyncio.sleep(1)
        
        # Deduplicate tokens by address
        unique_tokens = {}
        for token in all_tokens:
            if token and token.get("address") and token.get("address") not in unique_tokens:
                unique_tokens[token["address"]] = token
        
        # Convert to list and sort by creation time (most recent first)
        token_list = list(unique_tokens.values())
        token_list.sort(key=lambda x: x.get("created_at", 0) or 0, reverse=True)
        
        # Save to cache
        self.cache[cache_key] = token_list
        self.cache_expiry[cache_key] = time.time() + self.cache_ttl
        
        logger.info(f"Found {len(token_list)} trending tokens using multiple search approach")
        return token_list
    
    async def search_tokens(self, query, chain_id=None, force_refresh=False):
        """
        Search for tokens by name or symbol with improved error handling
        
        Parameters:
        - query: Search query (token name or symbol)
        - chain_id: Optional blockchain chain ID (e.g., "solana")
        - force_refresh: Force refresh instead of using cache
        
        Returns:
        - List of matching tokens or empty list on failure
        """
        # Check cache first (unless force refresh)
        cache_key = f"search_{query}_{chain_id or 'all'}"
        if not force_refresh and cache_key in self.cache and time.time() < self.cache_expiry.get(cache_key, 0):
            logger.debug(f"Using cached search results for '{query}' on chain {chain_id or 'all'}")
            return self.cache[cache_key]
        
        # Make API request
        params = {"q": query}
        success, data = await self._api_get(self.SEARCH_ENDPOINT, params)
        
        if not success or not data:
            logger.warning(f"Failed to search for tokens with query '{query}'")
            return []
        
        # Extract tokens from pairs data
        tokens = []
        if "pairs" in data and isinstance(data["pairs"], list):
            # Process pairs to extract token information
            for pair in data["pairs"]:
                # Filter by chain_id if specified
                if chain_id and pair.get("chainId") != chain_id:
                    continue
                    
                # For backward compatibility, default to Solana if no chain_id specified
                if not chain_id and pair.get("chainId") != "solana":
                    continue
                
                # Get fdv and convert it to proper market cap in USD
                raw_fdv = pair.get("fdv", 0)
                
                # Convert to float if it's a string
                if isinstance(raw_fdv, str):
                    try:
                        raw_fdv = float(raw_fdv)
                    except (ValueError, TypeError):
                        raw_fdv = 0
                
                # DexScreener reports FDV in $thousands, need proper scaling
                # Based on our testing and current token market caps, the correct scaling is:
                market_cap = raw_fdv * 1000
                
                base_token = {
                    "address": pair.get("baseToken", {}).get("address"),
                    "name": pair.get("baseToken", {}).get("name"),
                    "symbol": pair.get("baseToken", {}).get("symbol"),
                    "price": pair.get("priceUsd"),
                    "price_change_24h": pair.get("priceChange", {}).get("h24"),
                    "liquidity": pair.get("liquidity", {}).get("usd"),
                    "volume_24h": pair.get("volume", {}).get("h24"),
                    "fdv": raw_fdv,  # Original FDV for reference
                    "market_cap": market_cap,  # Properly scaled market cap in USD
                    "created_at": pair.get("pairCreatedAt"),
                    "dex_id": pair.get("dexId"),
                    "pair_address": pair.get("pairAddress"),
                    "source": "dexscreener-search"
                }
                tokens.append(base_token)
        
        # Cache the result
        self.cache[cache_key] = tokens
        self.cache_expiry[cache_key] = time.time() + self.cache_ttl
        
        return tokens
    
    async def get_token_by_address(self, address, force_refresh=False):
        """
        Get token information by address with improved error handling
        
        Parameters:
        - address: Token address
        - force_refresh: Force refresh instead of using cache
        
        Returns:
        - Token information or empty dict on failure
        """
        # Check cache first (unless force refresh)
        cache_key = f"token_{address}"
        if not force_refresh and cache_key in self.cache and time.time() < self.cache_expiry.get(cache_key, 0):
            logger.debug(f"Using cached token data for {address}")
            return self.cache[cache_key]
        
        # Make API request
        endpoint = f"{self.TOKENS_ENDPOINT}/{address}"
        success, data = await self._api_get(endpoint)
        
        if not success or not data:
            logger.warning(f"Failed to get token data for {address}")
            return {}
        
        # Extract token information from pairs
        token_info = {}
        if "pairs" in data and isinstance(data["pairs"], list) and len(data["pairs"]) > 0:
            # Use the first pair with the highest liquidity
            pairs = sorted(data["pairs"], key=lambda x: float(x.get("liquidity", {}).get("usd", 0) or 0), reverse=True)
            pair = pairs[0]
            
            if pair.get("baseToken", {}).get("address") == address:
                token = pair.get("baseToken", {})
            else:
                token = pair.get("quoteToken", {})
            
            # Get fdv and convert it to proper market cap in USD
            raw_fdv = pair.get("fdv", 0)
            
            # Convert to float if it's a string
            if isinstance(raw_fdv, str):
                try:
                    raw_fdv = float(raw_fdv)
                except (ValueError, TypeError):
                    raw_fdv = 0
            
            # DexScreener reports FDV in $thousands, need proper scaling
            # Based on our testing and current token market caps, the correct scaling is:
            market_cap = raw_fdv * 1000
            
            token_info = {
                "address": token.get("address"),
                "name": token.get("name"),
                "symbol": token.get("symbol"),
                "price": pair.get("priceUsd"),
                "price_change_24h": pair.get("priceChange", {}).get("h24"),
                "liquidity": pair.get("liquidity", {}).get("usd"),
                "volume_24h": pair.get("volume", {}).get("h24"),
                "fdv": raw_fdv,  # Original FDV for reference
                "market_cap": market_cap,  # Properly scaled market cap in USD
                "created_at": pair.get("pairCreatedAt"),
                "dex_id": pair.get("dexId"),
                "pair_address": pair.get("pairAddress"),
                "source": "dexscreener-token"
            }
        
        # Cache the result
        if token_info:
            self.cache[cache_key] = token_info
            self.cache_expiry[cache_key] = time.time() + self.cache_ttl
        
        return token_info
    
    async def get_token_pairs(self, address, force_refresh=False):
        """
        Get all pairs for a token address with improved error handling
        
        Parameters:
        - address: Token address
        - force_refresh: Force refresh instead of using cache
        
        Returns:
        - List of pairs or empty list on failure
        """
        # Check cache first (unless force refresh)
        cache_key = f"pairs_{address}"
        if not force_refresh and cache_key in self.cache and time.time() < self.cache_expiry.get(cache_key, 0):
            logger.debug(f"Using cached pairs data for {address}")
            return self.cache[cache_key]
        
        # Make API request
        endpoint = f"{self.TOKENS_ENDPOINT}/{address}"
        success, data = await self._api_get(endpoint)
        
        if not success or not data:
            logger.warning(f"Failed to get pairs for token {address}")
            return []
        
        # Extract pairs
        pairs = []
        if "pairs" in data and isinstance(data["pairs"], list):
            pairs = data["pairs"]
        
        # Cache the result
        self.cache[cache_key] = pairs
        self.cache_expiry[cache_key] = time.time() + self.cache_ttl
        
        return pairs
    
    async def discover_new_tokens(self, max_tokens=20, force_refresh=True):
        """
        Discover recent new tokens with improved search strategy
        
        Parameters:
        - max_tokens: Maximum number of tokens to return
        - force_refresh: Force refresh cache to get latest tokens (default: True)
        
        Returns:
        - List of discovered tokens or empty list on failure
        """
        # Multi-approach discovery
        logger.info("Starting token discovery using multiple search strategies")
        all_tokens = []
        
        # First get trending tokens using our improved method
        logger.info("Getting trending tokens with force_refresh=" + str(force_refresh))
        trending_tokens = await self.get_trending_tokens(chain_id="solana", force_refresh=force_refresh)
        if trending_tokens:
            logger.info(f"Found {len(trending_tokens)} trending tokens")
            all_tokens.extend(trending_tokens)
            
        # If we already have enough tokens, no need for additional searches
        if len(all_tokens) >= max_tokens * 2:  # Get extra for filtering
            pass
        else:
            # Try other search terms (our search strategy already includes "new", "launch", etc)
            # These are more memecoin-specific terms
            search_queries = ["meme", "pepe", "doge", "inu", "ai", "gpt", "dog", "cat", "moon"]
            
            for query in search_queries:
                if len(all_tokens) >= max_tokens * 2:
                    break
                    
                logger.info(f"Searching for '{query}' tokens with force_refresh={str(force_refresh)}")
                tokens = await self.search_tokens(query, force_refresh=force_refresh)
                if tokens:
                    logger.info(f"Found {len(tokens)} {query} tokens")
                    all_tokens.extend(tokens)
                
                # Small delay between searches
                await asyncio.sleep(1)
        
        # Deduplicate tokens by address
        unique_tokens = {}
        for token in all_tokens:
            if token and token.get("address") and token.get("address") not in unique_tokens:
                unique_tokens[token["address"]] = token
        
        # If we don't have any tokens, try a more exhaustive search
        if not unique_tokens:
            logger.warning("Failed to find any tokens using standard searches, trying backup approach")
            
            # Try a single generic search that should return results
            tokens = await self.search_tokens("token", force_refresh=force_refresh)
            if tokens:
                logger.info(f"Found {len(tokens)} tokens in backup search 'token'")
                for token in tokens:
                    if token and token.get("address") and token.get("address") not in unique_tokens:
                        unique_tokens[token["address"]] = token
        
        # Convert to list and sort by creation time (most recent first)
        token_list = list(unique_tokens.values())
        
        # First try to sort by creation time if available
        token_list.sort(key=lambda x: x.get("created_at", 0) or 0, reverse=True)
        
        # If not using creation time, try to sort by filtering for tokens that look like memecoins
        # based on name, symbol, or high volatility
        def memecoin_score(token):
            """Calculate a rough 'memecoin likelihood' score"""
            score = 0
            
            # Check name for memecoin keywords
            name = token.get("name", "").lower()
            symbol = token.get("symbol", "").lower()
            
            meme_keywords = ["dog", "doge", "shib", "pepe", "cat", "meme", "inu", "elon", "moon", "safe", 
                            "baby", "ai", "chat", "gpt", "token", "coin"]
            
            for keyword in meme_keywords:
                if keyword in name or keyword in symbol:
                    score += 5
            
            # Tokens with short names are often memecoins
            if len(name) < 10:
                score += 2
                
            # Tokens with all caps symbols are often memecoins
            if token.get("symbol", "") == token.get("symbol", "").upper():
                score += 2
                
            # High price change is common for memecoins
            price_change = float(token.get("price_change_24h", 0) or 0)
            if abs(price_change) > 10:  # >10% change in 24h
                score += 3
                
            return score
        
        # Add memecoin score to tokens and resort if needed
        for token in token_list:
            token["memecoin_score"] = memecoin_score(token)
        
        # If creation time isn't reliable, sort by memecoin score instead
        if not any(token.get("created_at") for token in token_list):
            token_list.sort(key=lambda x: x.get("memecoin_score", 0), reverse=True)
        
        logger.info(f"Discovered {len(token_list)} unique tokens")
        return token_list[:max_tokens]

async def test_enhanced_client():
    """Test the enhanced DexScreener client"""
    logger.info("Testing Enhanced DexScreener Client...")
    
    # Create client
    client = EnhancedDexScreenerClient()
    
    # Test token discovery
    logger.info("\nTesting token discovery...")
    tokens = await client.discover_new_tokens(max_tokens=5)
    
    if tokens:
        logger.info(f"SUCCESS: Discovered {len(tokens)} tokens")
        for i, token in enumerate(tokens):
            logger.info(f"{i+1}. {token.get('symbol')} - {token.get('name', '')}")
            logger.info(f"   Address: {token.get('address')}")
            logger.info(f"   Price: ${token.get('price', 0)}")
            logger.info(f"   Memecoin score: {token.get('memecoin_score', 0)}")
            logger.info(f"   Source: {token.get('source', 'unknown')}")
            logger.info("")
    else:
        logger.error("FAILED: Could not discover any tokens")
    
    # Test token lookup by address if we found any tokens
    if tokens and len(tokens) > 0:
        address = tokens[0]['address']
        logger.info(f"\nTesting token lookup by address: {address}")
        token_info = await client.get_token_by_address(address)
        
        if token_info:
            logger.info(f"SUCCESS: Found token: {token_info.get('symbol')} (${token_info.get('price', 0)})")
            logger.info(f"Liquidity: ${token_info.get('liquidity', 0)}")
            logger.info(f"24h Volume: ${token_info.get('volume_24h', 0)}")
            logger.info(f"Source: {token_info.get('source', 'unknown')}")
        else:
            logger.error("FAILED: Could not get token info by address")
    
    logger.info("\nTest completed")

if __name__ == "__main__":
    asyncio.run(test_enhanced_client())