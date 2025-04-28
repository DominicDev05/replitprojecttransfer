#!/usr/bin/env python3
"""
Enhanced BirdEye API Client (Fixed Version)

This module provides an improved client for the BirdEye API with advanced
rate limiting, exponential backoff, and multiple fallback strategies.
"""

import os
import time
import random
import asyncio
import logging
import aiohttp
from typing import Dict, List, Optional, Any, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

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

class EnhancedBirdEyeClient:
    """Enhanced client for interacting with the BirdEye API"""
    
    # API endpoints
    BASE_URL = "https://public-api.birdeye.so"
    TOKEN_ENDPOINT = "/defi/price"
    NEWEST_TOKENS_ENDPOINT = "/public/multi_chain/all_tokens"  # Most reliable endpoint
    NEWEST_TOKENS_ALT_ENDPOINT = "/v2/tokens/solana/new"  # Alternative endpoint
    TOKEN_INFO_ENDPOINT = "/v2/defi/token_info"
    
    # The latest working endpoints - updated as a fallback
    FALLBACK_NEW_TOKENS = "/public/multi_chain/tokens"
    FALLBACK_TOKEN_ENDPOINT = "/public/price"
    
    def __init__(self, api_key=None):
        """
        Initialize the enhanced BirdEye client
        
        Parameters:
        - api_key: BirdEye API key (optional, will use env var if not provided)
        """
        self.api_key = api_key or os.environ.get("BIRDEYE_API_KEY", "")
        if not self.api_key:
            logger.warning("No BirdEye API key provided")
        
        # Use adaptive rate limiting with very conservative defaults to avoid rate limiting
        self.rate_limiter = AdaptiveRateLimiter(
            initial_calls_per_minute=10,  # Start very conservatively
            min_calls_per_minute=3,       # Extremely conservative when rate limited
            max_calls_per_minute=20       # Limited maximum even when all is well
        )
        
        # Cache for token information
        self.token_cache = {}
        self.cache_expiry = {}
        self.cache_ttl = 300  # 5 minutes
        
        # State tracking
        self.is_rate_limited = False
        self.last_rate_limited_time = 0
        self.rate_limited_duration = 60  # Initial cooldown of 60 seconds
    
    def _make_headers(self, include_origin=True):
        """
        Create headers for API requests
        
        Parameters:
        - include_origin: Whether to include Origin and Referer headers
        
        Returns:
        - Dictionary of HTTP headers
        """
        headers = {
            "X-API-KEY": self.api_key,
            "accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        }
        
        if include_origin:
            headers.update({
                "Origin": "https://birdeye.so",
                "Referer": "https://birdeye.so/"
            })
            
        return headers
    
    async def _api_get(self, endpoint, params=None, max_retries=5, include_origin=True) -> Tuple[bool, Optional[Dict]]:
        """
        Make a GET request to the BirdEye API with retry logic
        
        Parameters:
        - endpoint: API endpoint
        - params: URL parameters
        - max_retries: Maximum number of retry attempts
        - include_origin: Whether to include Origin headers
        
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
        url = f"{self.BASE_URL}{endpoint}"
        
        # Retry logic
        for attempt in range(1, max_retries + 1):
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(
                        url, 
                        headers=self._make_headers(include_origin=include_origin), 
                        params=params
                    ) as response:
                        if response.status == 200:
                            data = await response.json()
                            # Update rate limiter on success
                            self.rate_limiter.update_rate(True)
                            
                            # Check for error in response (some APIs return 200 but include error messages)
                            if isinstance(data, dict) and data.get("error") and not data.get("success", False):
                                error_message = data.get("error", "Unknown error")
                                if "rate limit" in error_message.lower():
                                    logger.warning(f"Rate limit error in 200 response: {error_message}")
                                    # Treat as rate limiting
                                    self.rate_limiter.update_rate(False)
                                    self._handle_rate_limit()
                                    
                                    if attempt < max_retries:
                                        backoff = min(2 ** attempt, 30)  # Exponential backoff with 30s cap
                                        logger.info(f"Retrying in {backoff:.2f}s (attempt {attempt}/{max_retries})...")
                                        await asyncio.sleep(backoff)
                                        continue
                                else:
                                    logger.warning(f"API returned error: {error_message}")
                                    return False, data
                            
                            return True, data
                            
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
                            
                            logger.warning(f"Rate limited by BirdEye API. Attempt {attempt}/{max_retries}. Retrying after {backoff:.2f} seconds...")
                            
                            if attempt < max_retries:
                                await asyncio.sleep(backoff)
                                continue
                            else:
                                logger.error("Max retries reached for rate limited request")
                                return False, None
                                
                        elif 500 <= response.status < 600:
                            # Server error, retry with backoff
                            self.rate_limiter.update_rate(False)
                            
                            if attempt < max_retries:
                                backoff = min(2 ** attempt * (1 + random.random()), 30)  # Exponential backoff with jitter
                                logger.warning(f"Server error {response.status}. Retrying in {backoff:.2f}s (attempt {attempt}/{max_retries})...")
                                await asyncio.sleep(backoff)
                                continue
                            else:
                                logger.error(f"Max retries reached for server error {response.status}")
                                return False, None
                                
                        else:
                            # Other error
                            logger.error(f"BirdEye API error: {response.status}")
                            error_text = await response.text()
                            logger.error(f"Response: {error_text[:200]}...")  # Limit log size
                            
                            self.rate_limiter.update_rate(False)
                            
                            if attempt < max_retries and 400 <= response.status < 500:
                                backoff = min(2 ** attempt, 10)  # Smaller backoff for client errors
                                logger.warning(f"Client error {response.status}. Retrying in {backoff:.2f}s (attempt {attempt}/{max_retries})...")
                                await asyncio.sleep(backoff)
                                continue
                            
                            return False, None
                            
            except asyncio.TimeoutError:
                logger.warning(f"Request timed out (attempt {attempt}/{max_retries})")
                self.rate_limiter.update_rate(False)
                
                if attempt < max_retries:
                    backoff = min(2 ** attempt, 20)
                    logger.warning(f"Retrying in {backoff:.2f}s...")
                    await asyncio.sleep(backoff)
                    continue
                    
                return False, None
                
            except Exception as e:
                logger.error(f"Exception in BirdEye API call: {e}")
                self.rate_limiter.update_rate(False)
                
                if attempt < max_retries:
                    backoff = min(2 ** attempt, 20)
                    logger.warning(f"Retrying in {backoff:.2f}s...")
                    await asyncio.sleep(backoff)
                    continue
                    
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
    
    async def get_token_price(self, token_address) -> Dict:
        """
        Get token price and information with improved error handling
        
        Parameters:
        - token_address: Solana token address
        
        Returns:
        - Token information dict or empty dict on failure
        """
        # Check cache first
        if token_address in self.token_cache and time.time() < self.cache_expiry.get(token_address, 0):
            logger.debug(f"Using cached data for {token_address}")
            return self.token_cache[token_address]
        
        # Try primary endpoint first
        params = {
            "address": token_address,
            "chain": "solana"
        }
        
        success, data = await self._api_get(self.TOKEN_ENDPOINT, params)
        
        # If primary endpoint failed, try fallback
        if not success or not data:
            logger.warning(f"Primary endpoint failed for token {token_address}, trying fallback...")
            params = {
                "address": token_address,
                "chain": "solana"
            }
            success, data = await self._api_get(self.FALLBACK_TOKEN_ENDPOINT, params)
        
        # Parse response data
        if success and data:
            logger.debug(f"Token Price API Response Keys: {data.keys() if data else 'None'}")
            
            # Try to extract the token info
            token_info = {}
            
            # Handle different response formats from the API
            if "data" in data and "success" in data and data["success"]:
                if "value" in data["data"] and isinstance(data["data"]["value"], (int, float)):
                    # Format for /defi/price endpoint
                    price_data = data["data"]
                    
                    token_info = {
                        "address": token_address,
                        "symbol": "",  # Not available in this API response
                        "name": "",    # Not available in this API response
                        "price": price_data.get("value", 0),
                        "price_change_24h": price_data.get("priceChange24h", 0),
                        "timestamp": price_data.get("updateUnixTime", int(time.time())),
                        "market_cap": 0,
                        "volume_24h": 0,
                        "liquidity": 0,
                        "source": "birdeye-price"
                    }
                elif "value" in data["data"] and isinstance(data["data"]["value"], dict):
                    # Original format for older endpoints
                    value = data["data"]["value"]
                    token_info = {
                        "address": token_address,
                        "symbol": value.get("symbol", ""),
                        "name": value.get("name", ""),
                        "price": value.get("price", 0),
                        "market_cap": value.get("marketCap", 0),
                        "volume_24h": value.get("volume24h", 0),
                        "liquidity": value.get("liquidity", 0),
                        "price_change_24h": value.get("priceChange24h", 0),
                        "timestamp": int(time.time()),
                        "source": "birdeye-value"
                    }
                elif "items" in data["data"] and len(data["data"]["items"]) > 0:
                    # Format with items array
                    value = data["data"]["items"][0]
                    token_info = {
                        "address": token_address,
                        "symbol": value.get("symbol", ""),
                        "name": value.get("name", ""),
                        "price": value.get("price", 0),
                        "market_cap": value.get("marketCap", 0),
                        "volume_24h": value.get("volume24h", 0),
                        "liquidity": value.get("liquidity", 0),
                        "price_change_24h": value.get("priceChange24h", 0),
                        "timestamp": int(time.time()),
                        "source": "birdeye-items"
                    }
            elif isinstance(data, dict) and "price" in data:
                # Direct price format
                token_info = {
                    "address": token_address,
                    "symbol": data.get("symbol", ""),
                    "name": data.get("name", ""),
                    "price": data.get("price", 0),
                    "market_cap": data.get("marketCap", 0),
                    "volume_24h": data.get("volume24h", 0),
                    "liquidity": data.get("liquidity", 0),
                    "price_change_24h": data.get("priceChange24h", 0),
                    "timestamp": int(time.time()),
                    "source": "birdeye-direct"
                }
                
            # If we found token information
            if token_info:
                # Cache the result
                self.token_cache[token_address] = token_info
                self.cache_expiry[token_address] = time.time() + self.cache_ttl
                return token_info
        
        logger.warning(f"Failed to get price data for token {token_address}")
        return {}
    
    async def get_token_info(self, token_address) -> Dict:
        """
        Get detailed token information
        
        Parameters:
        - token_address: Solana token address
        
        Returns:
        - Token information dict or empty dict on failure
        """
        params = {
            "address": token_address,
            "chain": "solana"
        }
        
        success, data = await self._api_get(self.TOKEN_INFO_ENDPOINT, params)
        
        if success and data and "data" in data and data.get("success", False):
            token_data = data["data"]
            token_info = {
                "address": token_address,
                "name": token_data.get("name", ""),
                "symbol": token_data.get("symbol", ""),
                "decimals": token_data.get("decimals", 0),
                "coingecko_id": token_data.get("coingeckoId", ""),
                "total_supply": token_data.get("totalSupply", 0),
                "timestamp": int(time.time()),
                "source": "birdeye-info"
            }
            return token_info
        
        return {}
    
    async def get_recent_tokens(self, max_age_hours=48, max_tokens=50) -> List[Dict]:
        """
        Get recent tokens with improved error handling
        
        Parameters:
        - max_age_hours: Maximum age of tokens in hours
        - max_tokens: Maximum number of tokens to return
        
        Returns:
        - List of discovered tokens
        """
        logger.info(f"Getting recent tokens from BirdEye (max age: {max_age_hours}h, max count: {max_tokens})")
        
        # Try primary endpoint first with updated parameters for the recent_tokens endpoint
        params = {
            "chain": "solana",
            "type": "all",  # Look for all token types
            "page": 1,
            "pageSize": max_tokens
        }
        
        success, data = await self._api_get(self.NEWEST_TOKENS_ENDPOINT, params)
        
        # If primary endpoint fails, try alternative endpoints
        if not success or not data:
            logger.warning("Primary new tokens endpoint failed, trying alternative...")
            
            # Alternative endpoint uses different parameters
            alt_params = {
                "chain": "solana",
                "limit": max_tokens
            }
            success, data = await self._api_get(self.NEWEST_TOKENS_ALT_ENDPOINT, alt_params)
            
            # If that also fails, try fallback
            if not success or not data:
                logger.warning("Alternative endpoint failed, trying fallback...")
                
                # For the fallback endpoint, use different parameters
                fallback_params = {
                    "chain": "solana",
                    "pageSize": max_tokens,
                    "page": 1
                }
                success, data = await self._api_get(self.FALLBACK_NEW_TOKENS, fallback_params)
        
        # Parse token data
        if success and data:
            logger.debug(f"API Response Keys: {data.keys() if data else 'None'}")
            
            # Extract token list
            token_list = []
            if "data" in data and isinstance(data["data"], list):
                token_list = data["data"]
            elif "data" in data and "tokens" in data["data"]:
                token_list = data["data"]["tokens"]
            elif "tokens" in data:
                token_list = data["tokens"]
            elif "data" in data and "list" in data["data"]:
                token_list = data["data"]["list"]
            else:
                logger.warning("Failed to parse API response: unexpected structure")
                return []
            
            # Process tokens
            tokens = []
            now = time.time()
            
            for token_data in token_list:
                try:
                    # Extract basic token information with flexible field mapping
                    token_address = token_data.get("address", token_data.get("tokenAddress", ""))
                    if not token_address:
                        continue
                        
                    token_name = token_data.get("name", token_data.get("tokenName", ""))
                    token_symbol = token_data.get("symbol", token_data.get("tokenSymbol", ""))
                    
                    # Extract timestamp and calculate age - support multiple possible field names
                    creation_timestamp = (token_data.get("firstTransfer", 0) or 
                                         token_data.get("created", 0) or 
                                         token_data.get("createdAt", 0) or
                                         token_data.get("addedTime", 0))
                                         
                    # Convert from ms to seconds if needed
                    if creation_timestamp > 1e12:  # Likely milliseconds
                        creation_timestamp /= 1000
                    
                    age_seconds = now - creation_timestamp
                    age_hours = age_seconds / 3600
                    
                    # Skip tokens older than max_age_hours
                    if age_hours > max_age_hours:
                        continue
                    
                    # Extract token metrics with flexible field mapping
                    price = token_data.get("price", 0)
                    market_cap = token_data.get("marketCap", token_data.get("fdv", 0))
                    volume_24h = token_data.get("volume24h", token_data.get("volume", {}).get("h24", 0))
                    liquidity = token_data.get("liquidity", token_data.get("liquidityUsd", 0))
                    
                    # Create token dictionary
                    token = {
                        "address": token_address,
                        "name": token_name,
                        "symbol": token_symbol,
                        "price": price,
                        "market_cap": market_cap,
                        "volume_24h": volume_24h,
                        "liquidity": liquidity,
                        "creation_time": int(creation_timestamp),
                        "age_hours": age_hours,
                        "timestamp": int(now),
                        "source": "birdeye"
                    }
                    
                    tokens.append(token)
                    
                    # Stop if we have enough tokens
                    if len(tokens) >= max_tokens:
                        break
                        
                except Exception as e:
                    logger.error(f"Error processing token data: {e}")
            
            logger.info(f"Found {len(tokens)} recent tokens within the age limit")
            return tokens
        
        logger.warning("Failed to get recent tokens from any BirdEye endpoint")
        return []

async def test_enhanced_client():
    """Test the enhanced BirdEye client"""
    logger.info("Testing Enhanced BirdEye Client...")
    
    # Create client
    client = EnhancedBirdEyeClient()
    
    # Test token price lookup for a known token (Wrapped SOL)
    sol_address = "So11111111111111111111111111111111111111112"
    logger.info(f"Testing token price lookup for SOL ({sol_address})...")
    
    token_info = await client.get_token_price(sol_address)
    if token_info:
        logger.info(f"SUCCESS: Got SOL price: ${token_info.get('price', 0)}")
        logger.info(f"Token info source: {token_info.get('source', 'unknown')}")
    else:
        logger.error("FAILED: Could not get SOL price")
    
    # Test recent tokens
    logger.info("\nTesting token discovery...")
    tokens = await client.get_recent_tokens(max_age_hours=48, max_tokens=5)
    
    if tokens:
        logger.info(f"SUCCESS: Discovered {len(tokens)} tokens")
        for i, token in enumerate(tokens):
            logger.info(f"{i+1}. {token.get('symbol')} - {token.get('name', '')}")
            logger.info(f"   Address: {token.get('address')}")
            logger.info(f"   Price: ${token.get('price', 0)}")
            logger.info(f"   Age: {token.get('age_hours', 0):.1f} hours")
    else:
        logger.error("FAILED: Could not discover any tokens")

    # Test token info lookup
    logger.info("\nTesting token info lookup...")
    token_data = await client.get_token_info(sol_address)
    
    if token_data:
        logger.info(f"SUCCESS: Got token info for {token_data.get('symbol', 'SOL')}")
        logger.info(f"Name: {token_data.get('name', '')}")
        logger.info(f"Decimals: {token_data.get('decimals', 0)}")
        logger.info(f"Total Supply: {token_data.get('total_supply', 0)}")
    else:
        logger.warning("Could not get detailed token info")
    
    logger.info("\nTest completed")

if __name__ == "__main__":
    asyncio.run(test_enhanced_client())