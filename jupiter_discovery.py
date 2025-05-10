"""
Jupiter Token Discovery Module

This module leverages Jupiter's API to discover new tokens as they're listed.
Jupiter has the most comprehensive token list on Solana, providing access to virtually all tokens.

Features:
- High volume token discovery (100+ tokens per scan)
- Metadata-rich token information
- Creation time estimation
- Efficient async batch processing
"""

import os
import time
import json
import logging
import asyncio
import datetime
from typing import Dict, List, Any, Optional

import aiohttp
from aiohttp import ClientSession

# Import API diagnostics
try:
    from api_diagnostics import ApiDiagnostics, log_api_metrics
    HAVE_DIAGNOSTICS = True
except ImportError:
    HAVE_DIAGNOSTICS = False
    print("API diagnostics module not available, falling back to basic logging")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Constants
# Updated Jupiter API endpoints based on latest API and testing (May 2025)
# Primary endpoint - most reliable based on testing
JUPITER_TOKENS_ENDPOINT = "https://token.jup.ag/all"  # Primary endpoint (confirmed working)
# Alternative endpoints to try if primary fails
JUPITER_ALT_ENDPOINTS = [
    "https://cache.jup.ag/tokens",                # Reliable alternate endpoint (confirmed working)
    "https://quote-api.jup.ag/v6/tokens",         # Quote API token endpoint (untested)
    "https://station.jup.ag/api/tokens",          # Station API endpoint (404 in testing)
    "https://price.jup.ag/v4/tokens"              # Price API endpoint (connection failed in testing)
]
# Indexed endpoints not currently working, use same token endpoint
JUPITER_INDEXED_ENDPOINT = "https://token.jup.ag/all"
TOKEN_CACHE_DIR = "data"
TOKEN_CACHE_FILE = os.path.join(TOKEN_CACHE_DIR, "jupiter_token_cache.json")
MAX_AGE_HOURS = 48  # Only process tokens newer than this
BATCH_SIZE = 50  # Process tokens in batches of this size
TOKEN_WHITELIST_FILE = os.path.join(TOKEN_CACHE_DIR, "token_whitelist.json")

# Ensure cache dir exists
os.makedirs(TOKEN_CACHE_DIR, exist_ok=True)


class JupiterTokenDiscovery:
    """
    Discovers tokens using Jupiter API with efficient async processing
    """
    
    def __init__(self, cache_ttl: int = 3600):
        """
        Initialize Jupiter token discovery
        
        Args:
            cache_ttl: Cache time-to-live in seconds (default: 1 hour)
        """
        self.cache_ttl = cache_ttl
        self.token_cache = {}
        self.known_tokens = set()
        self.token_metadata = {}
        self.session = None
        self.last_cache_load = 0
        self.rate_limit_remaining = 100  # Initial conservative estimate
        self.rate_limit_reset = 0
        
        # Load token cache and known tokens
        self._load_cache()
        self._load_known_tokens()

    async def ensure_session(self) -> aiohttp.ClientSession:
        """
        Ensure we have an active aiohttp session
        
        Returns:
            Active ClientSession
        """
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close(self):
        """Close the aiohttp session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    def _load_cache(self):
        """Load token cache from disk"""
        try:
            if os.path.exists(TOKEN_CACHE_FILE):
                with open(TOKEN_CACHE_FILE, 'r') as f:
                    cache_data = json.load(f)
                    self.token_cache = cache_data.get('tokens', {})
                    self.last_cache_load = cache_data.get('timestamp', 0)
                    # Clean expired cache entries
                    current_time = time.time()
                    self.token_cache = {
                        k: v for k, v in self.token_cache.items()
                        if current_time - v.get('cached_at', 0) < self.cache_ttl
                    }
                logger.info(f"Loaded {len(self.token_cache)} tokens from cache")
        except Exception as e:
            logger.error(f"Error loading token cache: {e}")
            self.token_cache = {}
    
    def _save_cache(self):
        """Save token cache to disk"""
        try:
            cache_data = {
                'tokens': self.token_cache,
                'timestamp': time.time()
            }
            with open(TOKEN_CACHE_FILE, 'w') as f:
                json.dump(cache_data, f)
            logger.info(f"Saved {len(self.token_cache)} tokens to cache")
        except Exception as e:
            logger.error(f"Error saving token cache: {e}")
    
    def _load_known_tokens(self):
        """Load set of known tokens to avoid re-processing"""
        try:
            # Load globally discovered tokens
            if os.path.exists(os.path.join(TOKEN_CACHE_DIR, "discovered_tokens.json")):
                with open(os.path.join(TOKEN_CACHE_DIR, "discovered_tokens.json"), 'r') as f:
                    discovered_data = json.load(f)
                    for token in discovered_data:
                        if "address" in token:
                            self.known_tokens.add(token["address"])
                            
            # Load token whitelist if exists
            if os.path.exists(TOKEN_WHITELIST_FILE):
                with open(TOKEN_WHITELIST_FILE, 'r') as f:
                    whitelist = json.load(f)
                    for token in whitelist:
                        if isinstance(token, dict) and "address" in token:
                            self.known_tokens.add(token["address"])
                        elif isinstance(token, str):
                            self.known_tokens.add(token)
                            
            logger.info(f"Loaded {len(self.known_tokens)} known token addresses")
        except Exception as e:
            logger.error(f"Error loading known tokens: {e}")
    
    def _estimate_token_age(self, token_data: Dict) -> Optional[float]:
        """
        Estimate token age in hours based on available metadata
        
        Args:
            token_data: Token metadata from Jupiter
            
        Returns:
            Estimated age in hours or None if can't determine
        """
        # Use explicit creation time if available
        if "created_at" in token_data:
            try:
                created_timestamp = token_data["created_at"]
                if isinstance(created_timestamp, (int, float)):
                    age_hours = (time.time() - created_timestamp) / 3600
                    return age_hours
            except:
                pass
                
        # Use tag data as fallback
        try:
            tags = token_data.get("tags", [])
            if "new" in tags:
                # If tagged as new, assume it's within our window
                return MAX_AGE_HOURS / 2
        except:
            pass
            
        # Use coingecko listing as last resort
        try:
            extensions = token_data.get("extensions", {})
            coingecko_id = extensions.get("coingeckoId")
            if not coingecko_id:
                # If not on coingecko yet, likely new
                return MAX_AGE_HOURS / 2
        except:
            pass
            
        # Default - unknown age
        return None
    
    def _is_potential_memecoin(self, token_data: Dict) -> bool:
        """
        Check if a token is likely a memecoin based on name/symbol
        
        Args:
            token_data: Token metadata
            
        Returns:
            True if likely a memecoin
        """
        # Get name and symbol (lowercase for easier matching)
        name = token_data.get("name", "").lower()
        symbol = token_data.get("symbol", "").lower()
        
        # Common memecoin patterns
        meme_patterns = [
            "inu", "pepe", "doge", "shib", "elon", "moon", "safe", "cum", "chad",
            "wojak", "coin", "cat", "kitty", "frog", "meme", "ai", "base", "based",
            "gpt", "chat", "monkey", "ape", "kong", "bull", "bear", "pump", "dump",
            "farm", "food", "baby", "dad", "father", "mother", "son", "sol", "solana",
            "friend", "frens", "fren", "buddy", "dude", "guy", "bro", "man", "woman",
            "boy", "girl", "kid", "dog", "rat", "mouse", "hamster", "capybara",
            "fish", "dino", "dinosaur", "dragon", "bird", "duck", "goose", "horse",
            "money", "cash", "rich", "poor", "wealth", "millionaire", "billionaire",
            "coin", "token", "crypto", "chain", "block", "nft", "web3", "network",
            "protocol", "dao", "community", "army", "gang", "squad", "team", "crew",
            "chat", "telegram", "twitter", "discord", "social", "media", "viral",
            "trend", "trending", "hype", "moon", "rocket", "mars", "jupiter", "up",
            "diamond", "hands", "hold", "hodl", "green", "red", "yellow", "blue",
            "pink", "purple", "gold", "silver", "copper", "max", "min", "mega", "giga",
            "super", "hyper", "ultra", "meta", "guru", "king", "queen", "god", "lord",
            "master", "legend", "epic", "rare", "common", "uncommon", "legendary",
            "basic", "alpha", "beta", "gamma", "delta", "sigma", "omega", "lambda",
            "zeta", "theta", "kappa", "prime", "future", "past", "present", "time",
            "space", "universe", "galaxy", "star", "planet", "world", "earth", "sky",
            "good", "bad", "evil", "nice", "mean", "kind", "cruel", "happy", "sad",
            "angry", "calm", "excited", "bored", "tired", "energetic", "lazy"
        ]
        
        # Check for patterns
        for pattern in meme_patterns:
            if pattern in name or pattern in symbol:
                return True
                
        # Additional heuristics for potential memecoins
        if not token_data.get("extensions", {}).get("coingeckoId"):
            # Not on CoinGecko - higher chance of being a memecoin
            if len(name.split()) <= 2 and len(symbol) <= 5:
                return True
                
        return False
    
    def _token_passes_basic_filter(self, token_data: Dict) -> bool:
        """
        Apply basic filtering to reduce obviously invalid tokens
        
        Args:
            token_data: Token metadata
            
        Returns:
            True if token passes basic filter
        """
        # Must have these basic fields
        if not all(k in token_data for k in ["address", "symbol", "name"]):
            return False
            
        # Skip tokens with default decimals (likely system tokens)
        if token_data.get("decimals", 0) != 9:
            # But allow tokens with 6 decimals (like USDC-based)
            if token_data.get("decimals", 0) != 6:
                return False
                
        # Skip tokens with very long names (likely not memecoins)
        name = token_data.get("name", "")
        if len(name) > 30:
            return False
            
        # Skip tokens with very long symbols
        symbol = token_data.get("symbol", "")
        if len(symbol) > 10:
            return False
            
        # Skip tokens with known exclusion words
        exclusion_words = ["test", "faucet", "wrapped", "stake", "staked", "lp", "pair"]
        for word in exclusion_words:
            if word in name.lower() or word in symbol.lower():
                return False
                
        return True
    
    async def get_all_jupiter_tokens(self) -> List[Dict[str, Any]]:
        """
        Get all tokens from Jupiter API with enhanced diagnostics and fallback endpoints
        
        Returns:
            List of token data dictionaries
        """
        # Try each endpoint in order until we get a successful response
        all_endpoints = [JUPITER_TOKENS_ENDPOINT] + JUPITER_ALT_ENDPOINTS
        tokens = []
        
        for endpoint_index, endpoint in enumerate(all_endpoints):
            start_time = time.time()
            api_success = False
            endpoint_name = f"jupiter_endpoint_{endpoint_index}"
            
            try:
                session = await self.ensure_session()
                
                # Log the request with diagnostics if available
                if HAVE_DIAGNOSTICS:
                    await ApiDiagnostics.log_request(
                        "jupiter", 
                        endpoint,
                        "GET", 
                        session.headers if hasattr(session, "headers") else {}
                    )
                
                # Check if we need to respect rate limits
                current_time = time.time()
                if current_time < self.rate_limit_reset and self.rate_limit_remaining < 10:
                    wait_time = max(1, self.rate_limit_reset - current_time)
                    logger.warning(f"Rate limit approaching, waiting {wait_time:.1f}s")
                    await asyncio.sleep(wait_time)
                
                logger.info(f"Attempting Jupiter API request to: {endpoint}")
                async with session.get(endpoint) as response:
                    elapsed_time = time.time() - start_time
                    
                    # Update rate limit info
                    self.rate_limit_remaining = int(response.headers.get('X-RateLimit-Remaining', 100))
                    reset_at = int(response.headers.get('X-RateLimit-Reset', 0))
                    if reset_at:
                        self.rate_limit_reset = current_time + reset_at
                    
                    # Log response status and headers for diagnostics
                    retry_after = response.headers.get('Retry-After')
                    rate_limit_remaining = response.headers.get('X-RateLimit-Remaining')
                    rate_limit_reset = response.headers.get('X-RateLimit-Reset')
                    
                    logger.info(
                        f"Jupiter API response: status={response.status}, "
                        f"endpoint={endpoint}, time={elapsed_time:.2f}s, "
                        f"rate_limit_remaining={rate_limit_remaining}, "
                        f"rate_limit_reset={rate_limit_reset}, "
                        f"retry_after={retry_after}"
                    )
                    
                    # Get response text for logging and error handling
                    response_body = await response.text()
                    
                    # Log the response with diagnostics if available
                    if HAVE_DIAGNOSTICS:
                        await ApiDiagnostics.log_response(
                            "jupiter",
                            endpoint,
                            response.status,
                            response.headers,
                            response_body,
                            elapsed_time
                        )
                    
                    if response.status != 200:
                        logger.error(f"Jupiter API error: {response.status} - {response_body[:500]}")
                        
                        # Special handling for common error codes
                        if response.status == 404:
                            logger.warning(f"Jupiter endpoint {endpoint} not found. Trying next endpoint.")
                            continue
                        elif response.status == 429:
                            logger.warning(f"Jupiter rate limit exceeded. Retry after: {retry_after}")
                            # If this is not the last endpoint, try the next one
                            if endpoint_index < len(all_endpoints) - 1:
                                continue
                            
                            # Otherwise, wait if retry-after header exists
                            if retry_after:
                                wait_time = int(retry_after) + 1
                                logger.info(f"Waiting {wait_time}s before retrying...")
                                await asyncio.sleep(wait_time)
                                continue
                        
                        # For all other errors on this endpoint, try the next one
                        continue
                    
                    # Parse response data based on endpoint format
                    try:
                        data = json.loads(response_body)
                        api_success = True
                        
                        # Extract tokens based on response format
                        if isinstance(data, list):
                            # Direct list of tokens (v3/tokens endpoint)
                            tokens = data
                        elif isinstance(data, dict):
                            if "tokens" in data:
                                # Old endpoint format with 'tokens' key
                                tokens = data["tokens"]
                            elif "data" in data:
                                # Some endpoints use a 'data' key
                                tokens = data["data"]
                            else:
                                # Maybe it's a dictionary of tokens by address
                                tokens = list(data.values())
                        else:
                            logger.error(f"Unexpected Jupiter API response format: {type(data)}")
                            continue
                        
                        logger.info(f"Retrieved {len(tokens)} tokens from Jupiter API (endpoint: {endpoint})")
                        
                        # Log success metrics
                        if HAVE_DIAGNOSTICS:
                            await log_api_metrics("jupiter", True, elapsed_time)
                        
                        # Successfully got tokens, no need to try more endpoints
                        break
                        
                    except json.JSONDecodeError:
                        logger.error(f"Invalid JSON response from Jupiter API: {response_body[:100]}...")
                        continue
                
            except Exception as e:
                elapsed_time = time.time() - start_time
                logger.error(f"Error retrieving Jupiter tokens from {endpoint}: {str(e)}")
                
                # Log the error with diagnostics if available
                if HAVE_DIAGNOSTICS:
                    await ApiDiagnostics.log_error(
                        "jupiter",
                        endpoint,
                        e,
                        {"endpoint_index": endpoint_index}
                    )
                    await log_api_metrics("jupiter", False, elapsed_time)
            
            # If we've tried all endpoints and none worked, return empty list
            if endpoint_index == len(all_endpoints) - 1 and not tokens:
                logger.error("All Jupiter endpoints failed, returning empty list")
        
        return tokens
    
    async def discover_new_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover new tokens using Jupiter API
        
        Returns:
            List of new token data dictionaries
        """
        # Start timer for performance tracking
        start_time = time.time()
        
        # Get all tokens from Jupiter
        all_tokens = await self.get_all_jupiter_tokens()
        if not all_tokens:
            logger.error("Failed to retrieve tokens from Jupiter")
            return []
            
        # Filter to potential new tokens
        new_tokens = []
        known_count = 0
        filtered_count = 0
        
        for token in all_tokens:
            # Skip already processed tokens
            token_address = token.get("address")
            if token_address in self.known_tokens:
                known_count += 1
                continue
                
            # Apply basic filtering
            if not self._token_passes_basic_filter(token):
                filtered_count += 1
                continue
                
            # Check if it could be a memecoin
            if not self._is_potential_memecoin(token):
                filtered_count += 1
                continue
                
            # Check token age if possible
            age_hours = self._estimate_token_age(token)
            if age_hours is not None and age_hours > MAX_AGE_HOURS:
                filtered_count += 1
                continue
                
            # Add metadata we need for pipeline processing
            token["source"] = "jupiter"
            token["quality_score"] = 85  # Jupiter tokens generally have good data
            token["timestamp"] = int(time.time())
            
            if age_hours is not None:
                token["estimated_age_hours"] = age_hours
            
            new_tokens.append(token)
            
            # Update token cache
            self.token_cache[token_address] = {
                "data": token,
                "cached_at": time.time()
            }
            
            # Add to known tokens to avoid reprocessing
            self.known_tokens.add(token_address)
            
        # Convert Jupiter tokens to our standard format
        standardized_tokens = self._standardize_token_format(new_tokens)
        
        # Save cache for future runs
        self._save_cache()
        
        # Log performance metrics
        duration = time.time() - start_time
        logger.info(f"Jupiter discovery complete in {duration:.2f}s")
        logger.info(f"Found {len(standardized_tokens)} new tokens out of {len(all_tokens)} total")
        logger.info(f"Skipped {known_count} known tokens, filtered out {filtered_count}")
        
        return standardized_tokens
    
    def _standardize_token_format(self, jupiter_tokens: List[Dict]) -> List[Dict]:
        """
        Convert Jupiter token format to our standard pipeline format
        
        Args:
            jupiter_tokens: List of tokens in Jupiter format
            
        Returns:
            List of tokens in our standard format
        """
        standardized_tokens = []
        
        for token in jupiter_tokens:
            try:
                # Skip tokens without critical fields
                if not all(k in token for k in ["address", "symbol", "name"]):
                    continue
                    
                # Create standardized token object
                standard_token = {
                    "address": token["address"],
                    "name": token["name"],
                    "symbol": token["symbol"],
                    "decimals": token.get("decimals", 9),
                    "logo": token.get("logoURI", ""),
                    "price_usd": token.get("price_usd", 0),
                    "volume_24h": token.get("volume_24h", 0),
                    "market_cap": token.get("market_cap", 0),
                    "timestamp": token.get("timestamp", int(time.time())),
                    "source": "jupiter",
                    "quality_score": token.get("quality_score", 85),
                    "tags": token.get("tags", []),
                    "estimated_age_hours": token.get("estimated_age_hours")
                }
                
                # Add extensions data if available
                if "extensions" in token:
                    standard_token["extensions"] = token["extensions"]
                    
                # Try to extract social links if available
                if "twitter" in token.get("extensions", {}):
                    standard_token["twitter"] = token["extensions"]["twitter"]
                    
                if "website" in token.get("extensions", {}):
                    standard_token["website"] = token["extensions"]["website"]
                    
                standardized_tokens.append(standard_token)
            except Exception as e:
                logger.error(f"Error standardizing token {token.get('symbol')}: {e}")
        
        return standardized_tokens
    
    @staticmethod
    async def test_jupiter_endpoint() -> bool:
        """
        Test if the Jupiter API endpoint is accessible
        
        Returns:
            True if accessible, False otherwise
        """
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(JUPITER_TOKENS_ENDPOINT) as response:
                    if response.status == 200:
                        # Also verify we can parse the response
                        data = await response.json()
                        if isinstance(data, list) or (isinstance(data, dict) and "tokens" in data):
                            return True
                    return False
        except Exception as e:
            logger.error(f"Jupiter endpoint test failed: {e}")
            return False


async def main():
    """Test the Jupiter token discovery"""
    discovery = JupiterTokenDiscovery()
    try:
        # Test endpoint
        is_available = await JupiterTokenDiscovery.test_jupiter_endpoint()
        if not is_available:
            logger.error("Jupiter API is not accessible")
            return
            
        # Discover new tokens
        new_tokens = await discovery.discover_new_tokens()
        
        logger.info(f"Found {len(new_tokens)} new tokens")
        
        # Print sample of new tokens
        for i, token in enumerate(new_tokens[:5]):
            logger.info(f"Token {i+1}: {token.get('name')} ({token.get('symbol')}) - {token.get('address')}")
            
        # Save tokens to file
        os.makedirs("data", exist_ok=True)
        with open("data/jupiter_discovered_tokens.json", 'w') as f:
            json.dump(new_tokens, f, indent=2)
            
    finally:
        await discovery.close()


if __name__ == "__main__":
    asyncio.run(main())