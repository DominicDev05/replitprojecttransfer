#!/usr/bin/env python3
"""
Unified Token Discovery

This module provides a unified approach to discovering new tokens on Solana by combining
multiple data sources (Jupiter and BirdEye) for better reliability.
"""

import os
import sys
import json
import time
import asyncio
import logging
import aiohttp
import random
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class RateLimiter:
    """Simple rate limiter to prevent API bans"""
    
    def __init__(self, calls_per_second=1):
        """
        Initialize rate limiter
        
        Parameters:
        - calls_per_second: Number of calls allowed per second (can be fractional)
        """
        # Convert to int if needed to avoid type errors, but store as float for calculations
        self._calls_per_second = float(calls_per_second)
        self.calls_per_second = calls_per_second  # Can be int or float
        self.min_interval = 1.0 / float(self.calls_per_second)
        self.last_call_time = 0
    
    async def wait(self):
        """Wait if needed to respect rate limit"""
        current_time = time.time()
        elapsed = current_time - self.last_call_time
        
        if elapsed < self.min_interval:
            wait_time = self.min_interval - elapsed
            logger.debug(f"Rate limiting: waiting {wait_time:.2f}s")
            await asyncio.sleep(wait_time)
        
        self.last_call_time = time.time()

class BirdEyeClient:
    """Client for interacting with the BirdEye API for token pricing"""
    
    # API endpoints
    BASE_URL = "https://public-api.birdeye.so"
    PRIMARY_ENDPOINTS = [
        {
            "url": "/defi/price",
            "params": {"address": "{token}"},
            "data_path": "data.value"
        },
        {
            "url": "/defi/token_price_v2", 
            "params": {"address": "{token}"},
            "data_path": "data.value"
        }
    ]
    ALTERNATIVE_ENDPOINTS = [
        {
            "url": "/public/price",
            "params": {"address": "{token}"},
            "data_path": "data.value"
        },
        {
            "url": "/defi/token_metadata",
            "params": {"address": "{token}"},
            "data_path": "data"
        }
    ]
    
    def __init__(self, api_key=None):
        """
        Initialize the BirdEye client
        
        Parameters:
        - api_key: BirdEye API key (optional, will use env var if not provided)
        """
        self.api_key = api_key or os.environ.get("BIRDEYE_API_KEY", "")
        if not self.api_key:
            logger.warning("No BirdEye API key provided")
        
        # Ultra conservative rate limit - 1 call per 5 seconds
        self.rate_limiter = RateLimiter(calls_per_second=0.2)  # Passing 0.2 as float
        
        # Cache for token information
        self.token_cache = {}
        self.cache_expiry = {}
        self.cache_ttl = 300  # 5 minutes
    
    def _make_headers(self):
        """Create headers for API requests"""
        return {
            "X-API-KEY": self.api_key,
            "accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Origin": "https://birdeye.so",
            "Referer": "https://birdeye.so/"
        }
    
    async def _api_get(self, endpoint, params=None):
        """
        Make a GET request to the BirdEye API
        
        Parameters:
        - endpoint: API endpoint
        - params: URL parameters
        
        Returns:
        - API response as JSON or None on error
        """
        # Wait for rate limit
        await self.rate_limiter.wait()
        
        # Build URL
        url = f"{self.BASE_URL}{endpoint}"
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=self._make_headers(), params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        return data
                    elif response.status == 429:
                        # Implement proper exponential backoff with retry
                        retry_attempts = getattr(self, '_retry_count', 0) + 1
                        setattr(self, '_retry_count', retry_attempts)
                        
                        if retry_attempts <= 5:  # Maximum 5 retries
                            # Exponential backoff: 2^retry_attempt seconds (plus small random factor)
                            backoff = (2 ** retry_attempts) + random.uniform(0.1, 0.5)
                            logger.warning(f"Rate limited by BirdEye API. Attempt {retry_attempts}/5. Retrying after {backoff:.2f} seconds...")
                            await asyncio.sleep(backoff)
                            
                            # Retry the same request after backoff
                            return await self._api_get(endpoint, params)
                        else:
                            # Reset retry counter after reaching max attempts
                            setattr(self, '_retry_count', 0)
                            logger.error("BirdEye API failed after maximum retries")
                            return None
                    else:
                        logger.error(f"BirdEye API error: {response.status}")
                        error_text = await response.text()
                        logger.error(error_text)
                        return None
        except Exception as e:
            logger.error(f"Exception in BirdEye API call: {e}")
            return None
    
    async def get_token_price(self, token_address):
        """
        Get token price and information using multiple alternative endpoints
        
        Parameters:
        - token_address: Solana token address
        
        Returns:
        - Token information dict
        """
        # Check cache first
        if token_address in self.token_cache and time.time() < self.cache_expiry.get(token_address, 0):
            logger.debug(f"Using cached price data for {token_address}")
            return self.token_cache[token_address]
        
        # Try all PRIMARY_ENDPOINTS first
        for endpoint in self.PRIMARY_ENDPOINTS:
            params = {}
            for key, value in endpoint["params"].items():
                if isinstance(value, str) and "{token}" in value:
                    params[key] = value.replace("{token}", token_address)
                else:
                    params[key] = value
                    
            data = await self._api_get(endpoint["url"], params)
            
            # Handle errors
            if not data:
                logger.debug(f"Failed to get token price from {endpoint['url']} for {token_address}")
                continue
                
            logger.debug(f"Token Price API Response Keys: {data.keys() if data else 'None'}")
                
            # Handle response format
            if data and "data" in data and "success" in data and data["success"]:
                if "value" in data["data"] and isinstance(data["data"]["value"], (int, float)):
                    # The endpoint returns price as a numeric value
                    price_data = data["data"]
                    
                    # Basic token info with price and price change
                    token_info = {
                        "address": token_address,
                        "price": price_data.get("value", 0),
                        "price_change_24h": price_data.get("priceChange24h", 0),
                        "timestamp": price_data.get("updateUnixTime", int(time.time())),
                        "source": "birdeye"
                    }
                    
                    # Cache the result
                    self.token_cache[token_address] = token_info
                    self.cache_expiry[token_address] = time.time() + self.cache_ttl
                    
                    return token_info
        
        # If primary endpoints fail, try ALTERNATIVE_ENDPOINTS
        for endpoint in self.ALTERNATIVE_ENDPOINTS:
            params = {}
            for key, value in endpoint["params"].items():
                if isinstance(value, str) and "{token}" in value:
                    params[key] = value.replace("{token}", token_address)
                else:
                    params[key] = value
                    
            data = await self._api_get(endpoint["url"], params)
            
            # Handle errors
            if not data:
                logger.debug(f"Failed to get token price from alternative endpoint {endpoint['url']} for {token_address}")
                continue
                
            # Handle response format
            if data and "data" in data:
                # Check if we have value in the data
                price_value = None
                
                if isinstance(data["data"], dict) and "value" in data["data"]:
                    price_value = data["data"]["value"]
                elif isinstance(data["data"], dict) and "price" in data["data"]:
                    price_value = data["data"]["price"]
                    
                if price_value is not None and isinstance(price_value, (int, float)):
                    # Build token info from available fields
                    token_info = {
                        "address": token_address,
                        "price": price_value,
                        "price_change_24h": data["data"].get("priceChange24h", 0),
                        "timestamp": data["data"].get("updateUnixTime", int(time.time())),
                        "source": "birdeye"
                    }
                    
                    # Add other available fields
                    if "symbol" in data["data"]:
                        token_info["symbol"] = data["data"]["symbol"]
                    if "name" in data["data"]:
                        token_info["name"] = data["data"]["name"]
                        
                    # Cache the result
                    self.token_cache[token_address] = token_info
                    self.cache_expiry[token_address] = time.time() + self.cache_ttl
                    
                    return token_info
        
        logger.warning(f"Failed to get token price for {token_address} from all endpoints")
        return None

class JupiterClient:
    """Client for interacting with the Jupiter API for token discovery"""
    
    # API endpoints
    TOKEN_LIST_URL = "https://token.jup.ag/all"
    
    def __init__(self):
        """Initialize the Jupiter client"""
        # Use a conservative rate limit
        self.rate_limiter = RateLimiter(calls_per_second=1)  # Rate limited
        
        # Cache for token list
        self.token_list_cache = None
        self.token_list_expiry = 0
        self.cache_ttl = 300  # 5 minutes
    
    async def _api_get(self, url, params=None):
        """
        Make a GET request to an API
        
        Parameters:
        - url: Full URL to request
        - params: URL parameters
        
        Returns:
        - API response as JSON or None on error
        """
        # Wait for rate limit
        await self.rate_limiter.wait()
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params) as response:
                    if response.status == 200:
                        # Try to parse as JSON
                        try:
                            data = await response.json()
                            return data
                        except:
                            text = await response.text()
                            logger.error(f"Failed to parse JSON response: {text[:100]}...")
                            return None
                    elif response.status == 429:
                        # Implement proper exponential backoff with retry
                        retry_attempts = getattr(self, '_retry_count', 0) + 1
                        setattr(self, '_retry_count', retry_attempts)
                        
                        if retry_attempts <= 5:  # Maximum 5 retries
                            # Exponential backoff: 2^retry_attempt seconds (plus small random factor)
                            backoff = (2 ** retry_attempts) + random.uniform(0.1, 0.5)
                            logger.warning(f"Rate limited by Jupiter API. Attempt {retry_attempts}/5. Retrying after {backoff:.2f} seconds...")
                            await asyncio.sleep(backoff)
                            
                            # Retry the same request after backoff
                            return await self._api_get(url, params)
                        else:
                            # Reset retry counter after reaching max attempts
                            setattr(self, '_retry_count', 0)
                            logger.error("Jupiter API failed after maximum retries")
                            return None
                    else:
                        logger.error(f"API error: {response.status}")
                        logger.error(await response.text())
                        return None
        except Exception as e:
            logger.error(f"Exception in API call: {e}")
            return None
    
    async def get_token_list(self, force_refresh=False):
        """
        Get the list of all tokens supported by Jupiter
        
        Parameters:
        - force_refresh: Force refresh of token list
        
        Returns:
        - List of tokens
        """
        # Check cache first, unless force refresh
        if not force_refresh and self.token_list_cache and time.time() < self.token_list_expiry:
            logger.debug("Using cached token list")
            return self.token_list_cache
        
        # Fetch token list
        logger.info("Fetching Jupiter token list")
        tokens = await self._api_get(self.TOKEN_LIST_URL)
        
        if tokens:
            logger.info(f"Fetched {len(tokens)} tokens from Jupiter")
            
            # Cache the result
            self.token_list_cache = tokens
            self.token_list_expiry = time.time() + self.cache_ttl
            
            return tokens
        else:
            logger.error("Failed to fetch Jupiter token list")
            return []

class UnifiedTokenDiscovery:
    """
    Unified token discovery using multiple data sources for reliability
    """
    
    def __init__(self, birdeye_api_key=None):
        """
        Initialize the unified token discovery
        
        Parameters:
        - birdeye_api_key: BirdEye API key (optional)
        """
        self.birdeye_client = BirdEyeClient(api_key=birdeye_api_key)
        self.jupiter_client = JupiterClient()
        
        # Initialize DexScreener client if available
        try:
            from dexscreener_api import DexScreenerClient
            self.dexscreener_client = DexScreenerClient()
            self.has_dexscreener = True
            logger.info("DexScreener API client initialized")
            
            # Also initialize the enhanced trending fetcher if available
            try:
                # Try to use the enhanced version first
                try:
                    from enhanced_dexscreener_trending import EnhancedTrendingFetcher
                    self.trending_fetcher = EnhancedTrendingFetcher(chain="solana")
                    self.has_trending_fetcher = True
                    logger.info("Enhanced DexScreener Trending fetcher initialized")
                except ImportError:
                    # Fall back to the basic version if enhanced isn't available
                    from dexscreener_trending import TrendingFetcher
                    self.trending_fetcher = TrendingFetcher(chain="solana")
                    self.has_trending_fetcher = True
                    logger.info("Basic DexScreener Trending fetcher initialized")
            except ImportError:
                self.has_trending_fetcher = False
                logger.warning("DexScreener Trending fetcher not available")
        except ImportError:
            self.has_dexscreener = False
            self.has_trending_fetcher = False
            logger.warning("DexScreener API client not available")
        
        # Cache for token data
        self.tokens_cache = {}
        self.cache_expiry = {}
        self.cache_ttl = 300  # 5 minutes
    
    async def discover_tokens(self, max_age_hours=48, max_tokens=20):
        """
        Discover new tokens using multiple data sources
        
        Parameters:
        - max_age_hours: Maximum age of tokens in hours (not used directly)
        - max_tokens: Maximum number of tokens to return
        
        Returns:
        - List of discovered tokens
        """
        logger.info(f"Discovering tokens using unified approach (max count: {max_tokens})")
        
        # List to store discovered tokens from all sources
        all_discovered_tokens = []
        
        # Try to get tokens from Jupiter first
        jupiter_tokens = await self._discover_from_jupiter(max_tokens=max_tokens)
        if jupiter_tokens:
            all_discovered_tokens.extend(jupiter_tokens)
            logger.info(f"Found {len(jupiter_tokens)} tokens from Jupiter")
        
        # If we have DexScreener available and we need more tokens, try that too
        if self.has_dexscreener and len(all_discovered_tokens) < max_tokens:
            try:
                dexscreener_tokens = await self._discover_from_dexscreener(
                    max_tokens=max_tokens - len(all_discovered_tokens)
                )
                if dexscreener_tokens:
                    all_discovered_tokens.extend(dexscreener_tokens)
                    logger.info(f"Found {len(dexscreener_tokens)} additional tokens from DexScreener")
            except Exception as e:
                logger.error(f"Error discovering tokens from DexScreener: {e}")
        
        # Deduplicate by address
        unique_tokens = {}
        for token in all_discovered_tokens:
            if token.get("address") not in unique_tokens:
                unique_tokens[token.get("address")] = token
        
        # Convert back to list and limit to max tokens
        result_tokens = list(unique_tokens.values())
        result_tokens = result_tokens[:max_tokens]
        
        logger.info(f"Successfully discovered {len(result_tokens)} unique tokens from all sources")
        return result_tokens
    
    async def _discover_from_jupiter(self, max_tokens=20):
        """
        Discover tokens from Jupiter token list and enrich with BirdEye price data
        
        Parameters:
        - max_tokens: Maximum number of tokens to return
        
        Returns:
        - List of discovered tokens
        """
        # Get token list from Jupiter
        tokens = await self.jupiter_client.get_token_list()
        
        if not tokens:
            logger.warning("No tokens in Jupiter token list")
            return []
        
        # We'll focus on newer potential tokens first (based on token address patterns)
        # First, group by first character of address to get some spreading
        grouped_tokens = {}
        for token in tokens:
            # Skip tokens without required data
            if not all(key in token for key in ["address", "symbol", "name"]):
                continue
                
            # Skip wrapped SOL and well-known tokens
            symbol = token.get("symbol", "").upper()
            if symbol in ["SOL", "USDC", "USDT", "BTC", "ETH"]:
                continue
            
            # Get the first character of the address (helps identify newer tokens)
            if not token.get("address"):
                continue
                
            first_char = token["address"][0] if token["address"] else "0"
            if first_char not in grouped_tokens:
                grouped_tokens[first_char] = []
            grouped_tokens[first_char].append(token)
        
        # Next, sort each group to get newest tokens per group (heuristic)
        for key in grouped_tokens:
            grouped_tokens[key] = sorted(grouped_tokens[key], 
                                         key=lambda t: t.get("address", ""), 
                                         reverse=True)
        
        # Now select most promising tokens from each group
        candidate_tokens = []
        
        # Get high quality memecoin candidates based on multiple criteria
        # First pass: Get tokens that look like memecoins
        for key in sorted(grouped_tokens.keys()):
            for token in grouped_tokens[key][:10]:  # Top 10 from each group
                # Skip tokens without required data
                if not all(key in token for key in ["address", "symbol", "name"]):
                    continue
                    
                symbol = token.get("symbol", "").upper()
                name = token.get("name", "").upper()
                address = token.get("address", "").lower()
                
                # Quality signals:
                # 1. Likely a pump.fun token
                is_pump_fun = address.endswith('pump')
                
                # 2. Has memecoin keywords
                memecoin_keywords = ["MEME", "DOG", "CAT", "PEPE", "FROG", "SHIB", "APE", "MOON", 
                                     "ELON", "DOGE", "WOJAK", "CHAD", "TRUMP", "BIDEN", "MONKEY"]
                                     
                # 3. Name pattern indicates potential legitimate token
                has_memecoin_keyword = (
                    any(keyword in symbol for keyword in memecoin_keywords) or
                    any(keyword in name for keyword in memecoin_keywords)
                )
                
                # 4. Short symbol is more likely to be promotional token
                has_short_symbol = len(symbol) <= 6
                
                # 5. Symbol pattern looks like an established token (e.g. all caps)
                has_clean_symbol = symbol.isalpha() and symbol.isupper() and len(symbol) <= 6
                
                # Calculate a quality score for this token
                quality_score = 0
                if is_pump_fun:
                    quality_score += 5  # pump.fun tokens are more likely new
                if has_memecoin_keyword:
                    quality_score += 3  # Memecoin keywords indicate target tokens
                if has_short_symbol:
                    quality_score += 2  # Short symbols are more memecoin-like
                if has_clean_symbol:
                    quality_score += 2  # Clean symbols suggest better quality
                
                # Add high-quality candidates
                if quality_score >= 3:
                    candidate_tokens.append((token, quality_score))
        
        # Sort by quality score, descending
        candidate_tokens.sort(key=lambda x: x[1], reverse=True)
        
        # Take top candidates
        top_candidates = [token for token, score in candidate_tokens[:max_tokens * 3]]
        logger.info(f"Found {len(top_candidates)} potential high-quality memecoin candidates from Jupiter")
        
        # Get price data for each token, focusing on ones most likely to have meaningful data
        discovered_tokens = []
        discovered_addresses = set()  # Track to avoid duplicates
        
        for token in top_candidates:
            token_address = token["address"]
            if token_address in discovered_addresses:
                continue
                
            discovered_addresses.add(token_address)
            
            # First try to get price data from BirdEye (primary source)
            price_data = await self.birdeye_client.get_token_price(token_address)
            
            # If BirdEye fails and we have DexScreener, try that as a fallback
            if not price_data and self.has_dexscreener:
                try:
                    dex_token_data = await self.dexscreener_client.get_token_by_address(token_address)
                    if dex_token_data:
                        price_data = {
                            "price": dex_token_data.get("price", 0),
                            "price_change_24h": dex_token_data.get("price_change_24h", 0),
                            "liquidity": dex_token_data.get("liquidity", 0),
                            "volume_24h": dex_token_data.get("volume_24h", 0),
                            "market_cap": dex_token_data.get("market_cap", 0),
                            "source": "dexscreener"
                        }
                        logger.info(f"Using DexScreener as fallback for {token['symbol']} price data")
                except Exception as e:
                    logger.warning(f"DexScreener fallback also failed for {token_address}: {e}")
            
            # Create token entry
            token_entry = {
                "address": token["address"],
                "name": token["name"],
                "symbol": token["symbol"],
                "price": 0,
                "price_change_24h": 0,
                "timestamp": int(time.time()),
                "source": "unified",
                "has_price_data": False,
                "created_at": time.time() - (24 * 3600)  # Default to 24 hours ago
            }
            
            # Update with price data if available
            has_non_zero_market_cap = False
            if price_data:
                market_cap = price_data.get("market_cap", 0)
                has_non_zero_market_cap = market_cap > 0
                
                token_entry.update({
                    "price": price_data.get("price", 0),
                    "price_change_24h": price_data.get("price_change_24h", 0),
                    "liquidity": price_data.get("liquidity", 0),
                    "volume_24h": price_data.get("volume_24h", 0),
                    "market_cap": market_cap,
                    "data_source": price_data.get("source", "birdeye"),
                    "has_price_data": True
                })
            
            # Only include tokens with non-zero market cap or no price data yet (might be very new)
            # If we find it has zero market cap, we skip early to save time
            if has_non_zero_market_cap or not token_entry["has_price_data"]:
                discovered_tokens.append(token_entry)
                
                # Limit to requested token count
                if len(discovered_tokens) >= max_tokens:
                    break
                
            # Add small delay between requests to avoid rate limiting
            await asyncio.sleep(0.5)
        
        return discovered_tokens
    
    async def _discover_from_dexscreener(self, max_tokens=20):
        """
        Discover tokens directly from DexScreener, with improved quality filtering
        
        Parameters:
        - max_tokens: Maximum number of tokens to return
        
        Returns:
        - List of discovered tokens
        """
        if not self.has_dexscreener:
            logger.warning("DexScreener client not available")
            return []
            
        # Try to use the trending fetcher if available (more resilient against 403 errors)
        if self.has_trending_fetcher:
            logger.info("Using enhanced DexScreener trending fetcher")
            try:
                # Get trending pairs
                pairs = await self.trending_fetcher.get_all_trending_dex_pairs()
                if not pairs:
                    logger.warning("No trending pairs found from enhanced fetcher")
                    pairs = []
                else:
                    logger.info(f"Found {len(pairs)} trending pairs from enhanced fetcher")
            except Exception as e:
                logger.error(f"Error using enhanced trending fetcher: {e}")
                pairs = []
        else:
            # Fallback to the regular DexScreener client
            logger.info("Using regular DexScreener discovery")
            pairs = await self.dexscreener_client.discover_new_tokens(max_tokens=max_tokens*2)
            if not pairs:
                logger.warning("No new tokens discovered from DexScreener")
                return []
        
        try:
            # Get tokens directly from DexScreener with enhanced focus on quality tokens
            dex_tokens = await self.dexscreener_client.discover_new_tokens(max_tokens=max_tokens*3)
            
            if not dex_tokens:
                logger.warning("No tokens found from DexScreener")
                return []
            
            logger.info(f"Found {len(dex_tokens)} raw tokens from DexScreener")
            
            # Format tokens to match our standard format and apply quality filters
            formatted_tokens = []
            quality_scored_tokens = []
            
            for token in dex_tokens:
                if not token.get("address"):
                    continue
                
                symbol = token.get("symbol", "").upper()
                name = token.get("name", "").upper()
                address = token.get("address", "").lower()
                market_cap = token.get("market_cap", 0)
                liquidity = token.get("liquidity", 0)
                volume_24h = token.get("volume_24h", 0)
                
                # Skip tokens with zero market cap early
                if market_cap <= 0:
                    continue
                
                # Quality signals:
                # 1. Likely a pump.fun token
                is_pump_fun = address.endswith('pump')
                
                # 2. Has memecoin keywords
                memecoin_keywords = ["MEME", "DOG", "CAT", "PEPE", "FROG", "SHIB", "APE", "MOON", 
                                     "ELON", "DOGE", "WOJAK", "CHAD", "TRUMP", "BIDEN", "MONKEY"]
                                     
                has_memecoin_keyword = (
                    any(keyword in symbol for keyword in memecoin_keywords) or
                    any(keyword in name for keyword in memecoin_keywords)
                )
                
                # 3. Short symbol is more likely to be promotional token
                has_short_symbol = len(symbol) <= 6
                
                # 4. Symbol pattern looks like an established token (e.g. all caps)
                has_clean_symbol = symbol.isalpha() and symbol.isupper() and len(symbol) <= 6
                
                # 5. Market metrics indicate traction
                has_liquidity = liquidity >= 10000  # At least $10k liquidity
                has_volume = volume_24h >= 5000     # At least $5k 24h volume
                has_good_mcap = 25000 <= market_cap <= 1000000  # $25k-$1M market cap
                
                # Calculate quality score
                quality_score = 0
                
                if is_pump_fun:
                    quality_score += 5  # pump.fun tokens are more likely new
                if has_memecoin_keyword:
                    quality_score += 3  # Memecoin keywords indicate target tokens
                if has_short_symbol:
                    quality_score += 2  # Short symbols are more memecoin-like
                if has_clean_symbol:
                    quality_score += 2  # Clean symbols suggest better quality
                if has_liquidity:
                    quality_score += 3  # Having liquidity is critical
                if has_volume:
                    quality_score += 3  # Trading volume indicates interest
                if has_good_mcap:
                    quality_score += 5  # Market cap in our target range is ideal
                
                # Create the formatted token with all fields
                formatted_token = {
                    "address": token.get("address"),
                    "name": token.get("name", "Unknown"),
                    "symbol": token.get("symbol", "????"),
                    "price": token.get("price", 0),
                    "price_change_24h": token.get("price_change_24h", 0),
                    "liquidity": liquidity,
                    "volume_24h": volume_24h,
                    "market_cap": market_cap,
                    "timestamp": int(time.time()),
                    "source": "dexscreener",
                    "dex_id": token.get("dex_id"),
                    "has_price_data": True,
                    "data_source": "dexscreener",
                    "created_at": time.time() - (24 * 3600)  # Default to 24 hours ago
                }
                
                # Only consider tokens with a minimum quality score
                if quality_score >= 5:
                    quality_scored_tokens.append((formatted_token, quality_score))
            
            # Sort by quality score, highest first
            quality_scored_tokens.sort(key=lambda x: x[1], reverse=True)
            
            # Take top quality tokens
            formatted_tokens = [token for token, _ in quality_scored_tokens[:max_tokens]]
            
            logger.info(f"Selected {len(formatted_tokens)} high-quality tokens from DexScreener")
            return formatted_tokens
            
        except Exception as e:
            logger.error(f"Error discovering tokens from DexScreener: {e}")
            return []

async def test_discovery():
    """Test the unified token discovery"""
    discovery = UnifiedTokenDiscovery()
    
    # Discover tokens
    logger.info("Testing token discovery...")
    tokens = await discovery.discover_tokens(max_age_hours=48, max_tokens=5)
    
    logger.info(f"Discovered {len(tokens)} tokens")
    if tokens:
        logger.info(f"First token: {tokens[0]}")

if __name__ == "__main__":
    asyncio.run(test_discovery())