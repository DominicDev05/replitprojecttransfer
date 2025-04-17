"""
Enhanced DexScreener Discovery

This module provides an optimized token discovery system using DexScreener APIs.
It's designed to maximize token discovery while respecting rate limits.
"""

import os
import json
import asyncio
import logging
import random
import time
from datetime import datetime
from typing import List, Dict, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Constants
DEXSCREENER_BASE_URL = "https://api.dexscreener.com/latest/dex"
API_CACHE_TTL = 60 * 5  # 5 minutes

# API Cache (in-memory)
api_cache = {}
discovery_history = []

# Discovery Stats
last_discovery_stats = {
    "start_time": None,
    "end_time": None,
    "tokens_found": 0,
    "total_requests": 0,
    "failed_requests": 0,
    "elapsed_seconds": 0
}

# Enhanced memecoin search terms
# Using a variety of terms to increase chances of finding new memecoins
MEMECOIN_SEARCH_TERMS = [
    # Recent trends and new token indicators
    "new", "launch", "presale", "airdrop", "just", "pump", "moon", "gem", "early",
    
    # Time-related terms to find newest memecoins
    "today", "hour", "minute", "second", "now", "fresh", "latest",
    
    # Animal and meme-related terms still popular for new launches
    "pepe", "shib", "doge", "cat", "frog", "toad", "ape", "monkey", "wojak", 
    
    # Current viral trends (April 2025)
    "ai", "gpt", "crypto", "meme", "viral", "trend", "hype", 
    
    # Specific Solana memecoin terminology
    "solana", "sol", "bonk", "pump", "pamp", "100x", "1000x", "x", "gains",
    
    # Derivatives of popular terms 
    "baby", "mini", "mega", "giga", "king", "queen", "god", "verse", "turbo",
    
    # Newest naming patterns
    "inu", "coin", "token", "network", "protocol", "dao", "labs", "finance",
    
    # Internet and social media references 
    "viral", "twitter", "x", "tiktok", "instagram", "youtube", "telegram"
]

class DexScreenerClient:
    """Client for DexScreener API with caching and rate limiting"""
    
    def __init__(self):
        """Initialize the DexScreener client"""
        self.session = None
        self.request_count = 0
        self.last_request_time = 0
        self.rate_limit_delay = 0.2  # 200ms between requests to avoid rate limiting
        
    async def _ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            try:
                import aiohttp
                self.session = aiohttp.ClientSession()
                logger.info("Created aiohttp session")
            except ImportError:
                logger.error("aiohttp is required but not installed")
                raise
            
    async def close(self):
        """Close the client session"""
        if self.session:
            await self.session.close()
            self.session = None
            
    async def _make_request(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Make a request to the DexScreener API with caching and rate limiting"""
        await self._ensure_session()
        
        # Check cache
        cache_key = f"dexscreener:{endpoint}:{json.dumps(params or {})}"
        if cache_key in api_cache:
            cache_entry = api_cache[cache_key]
            # If cache is still valid
            if time.time() < cache_entry['expires']:
                logger.info(f"Using cached data for {endpoint}")
                return cache_entry['data']
        
        # Apply rate limiting
        now = time.time()
        time_since_last_request = now - self.last_request_time
        if time_since_last_request < self.rate_limit_delay:
            await asyncio.sleep(self.rate_limit_delay - time_since_last_request)
        
        self.request_count += 1
        self.last_request_time = time.time()
        
        # Make the request
        try:
            import aiohttp
            url = f"{DEXSCREENER_BASE_URL}{endpoint}"
            # Set timeout to avoid hanging requests
            timeout = aiohttp.ClientTimeout(total=5)  # 5 second timeout
            async with self.session.get(url, params=params, timeout=timeout) as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise Exception(f"Request error: {response.status}, message='{error_text}', url='{url}'")
                
                data = await response.json()
                
                # Cache the response
                api_cache[cache_key] = {
                    'data': data,
                    'expires': time.time() + API_CACHE_TTL
                }
                
                return data
        except Exception as e:
            logger.error(f"DexScreener API error: {str(e)}")
            raise
            
    async def search(self, query: str) -> List[Dict[str, Any]]:
        """Search for tokens by query"""
        try:
            data = await self._make_request(f"/search", params={"q": query})
            return data.get('pairs', [])
        except Exception as e:
            logger.error(f"Failed to search DexScreener: {str(e)}")
            return []
    
    async def get_token_info(self, token_address: str) -> Dict[str, Any]:
        """Get token information for a specific address"""
        try:
            data = await self._make_request(f"/tokens/{token_address}")
            return data.get('pairs', [])
        except Exception as e:
            logger.error(f"Failed to get token info: {str(e)}")
            return []
            
    async def search_multi_term(self, search_terms: List[str], limit_per_term: int = 3) -> List[Dict[str, Any]]:
        """
        Perform multiple searches with different terms to find more tokens
        
        Parameters:
        - search_terms: List of search terms to use
        - limit_per_term: Maximum number of terms to search in one run (to avoid rate limiting)
        
        Returns:
        - List of unique trading pairs found
        """
        # Randomize and limit terms to avoid rate limiting
        shuffled_terms = random.sample(search_terms, min(limit_per_term, len(search_terms)))
        
        all_pairs = []
        failed_searches = 0
        
        logger.info(f"Searching with terms: {shuffled_terms}")
        
        for term in shuffled_terms:
            try:
                logger.info(f"Searching DexScreener for '{term}'")
                pairs = await self.search(term)
                if pairs:
                    logger.info(f"Found {len(pairs)} pairs for '{term}'")
                    all_pairs.extend(pairs)
                else:
                    logger.info(f"No pairs found for '{term}'")
                
                # Respect API rate limits
                await asyncio.sleep(self.rate_limit_delay)
                
            except Exception as e:
                logger.warning(f"Error searching for '{term}': {str(e)}")
                failed_searches += 1
                if failed_searches >= 3:  # If we fail 3 times, slow down
                    logger.warning("Multiple search failures, increasing delay")
                    self.rate_limit_delay *= 1.5
                    await asyncio.sleep(self.rate_limit_delay * 2)
                continue
        
        # Deduplicate by pair address
        unique_pairs = {}
        for pair in all_pairs:
            if pair.get('pairAddress') not in unique_pairs:
                unique_pairs[pair.get('pairAddress')] = pair
        
        logger.info(f"Found {len(unique_pairs)} unique pairs from {len(shuffled_terms)} search terms")
        return list(unique_pairs.values())

class EnhancedDexScreenerDiscovery:
    """Enhanced DexScreener token discovery system"""
    
    def __init__(self):
        """Initialize the token discovery system"""
        self.dexscreener = DexScreenerClient()
        self.search_depth = 2  # Number of paged searches to perform
        self.tokens_per_batch = 15  # Maximum tokens to discover per batch
        
    async def close(self):
        """Close all API clients"""
        await self.dexscreener.close()
        
    async def discover_tokens(self, batch_size: int = 3) -> List[Dict[str, Any]]:
        """
        Discover potential memecoin tokens using DexScreener
        
        Parameters:
        - batch_size: Number of search terms to use per discovery run
        
        Returns:
        - List of discovered tokens
        """
        global last_discovery_stats
        
        # Reset stats
        last_discovery_stats = {
            "start_time": datetime.utcnow().isoformat(),
            "end_time": None,
            "tokens_found": 0,
            "total_requests": 0,
            "failed_requests": 0,
            "elapsed_seconds": 0
        }
        
        start_time = time.time()
        
        # Discover tokens using DexScreener
        try:
            logger.info(f"Starting enhanced token discovery with batch size {batch_size}")
            pairs = await self.dexscreener.search_multi_term(
                MEMECOIN_SEARCH_TERMS, 
                limit_per_term=batch_size
            )
            
            # Filter and transform pairs to token format
            tokens = []
            for pair in pairs:
                if self._filter_pair(pair):
                    # Extract token info
                    base_token = pair.get('baseToken', {})
                    quote_token = pair.get('quoteToken', {})
                    
                    # Check if this is likely a memecoin (base token)
                    if self._is_potential_memecoin(base_token, pair):
                        token_data = self._transform_to_token_format(base_token, pair)
                        tokens.append(token_data)
                    
                    # Sometimes the quote token might be a memecoin too
                    elif self._is_potential_memecoin(quote_token, pair):
                        token_data = self._transform_to_token_format(quote_token, pair)
                        tokens.append(token_data)
            
            # Sort tokens by creation time (newest first) and limit to tokens_per_batch
            sorted_tokens = sorted(
                tokens, 
                key=lambda t: t.get('created_at', '2000-01-01T00:00:00Z'), 
                reverse=True
            )
            result_tokens = sorted_tokens[:self.tokens_per_batch]
            
            # Update stats
            end_time = time.time()
            last_discovery_stats["end_time"] = datetime.utcnow().isoformat()
            last_discovery_stats["tokens_found"] = len(result_tokens)
            last_discovery_stats["total_requests"] = self.dexscreener.request_count
            last_discovery_stats["elapsed_seconds"] = end_time - start_time
            
            # Add discovery run to history
            discovery_history.append({
                'timestamp': datetime.utcnow().isoformat(),
                'source': 'dexscreener_enhanced',
                'tokens_found': len(result_tokens),
                'elapsed_seconds': end_time - start_time,
                'search_terms_used': batch_size
            })
            
            # Limit history size
            if len(discovery_history) > 10:
                discovery_history.pop(0)
                
            logger.info(f"Enhanced discovery found {len(result_tokens)} tokens in {end_time - start_time:.2f} seconds")
            
            return result_tokens
            
        except Exception as e:
            logger.error(f"Error in enhanced DexScreener discovery: {str(e)}")
            
            # Update stats
            end_time = time.time()
            last_discovery_stats["end_time"] = datetime.utcnow().isoformat()
            last_discovery_stats["failed_requests"] = self.dexscreener.request_count
            last_discovery_stats["elapsed_seconds"] = end_time - start_time
            
            return []
    
    def _filter_pair(self, pair: Dict[str, Any]) -> bool:
        """
        Filter trading pairs that meet our criteria
        
        Parameters:
        - pair: Trading pair data from DexScreener
        
        Returns:
        - True if the pair is a candidate for further analysis
        """
        try:
            # Check if it's on Solana
            if pair.get('chainId') != 'solana':
                return False
                
            # Get volume data
            volume = pair.get('volume', {})
            if not volume:
                return False
                
            # Check 24h volume (must be > $1000)
            volume_usd = float(volume.get('h24', 0))
            if volume_usd < 1000:
                return False
                
            # Check liquidity (must be > $5000)
            liquidity = pair.get('liquidity', {})
            if not liquidity:
                return False
                
            liquidity_usd = float(liquidity.get('usd', 0))
            if liquidity_usd < 5000:
                return False
                
            # Check price change (prefer pairs with recent activity)
            price_change = pair.get('priceChange', {})
            if not price_change:
                return False
                
            # Check if it has price data
            price = pair.get('priceUsd')
            if not price:
                return False
                
            return True
            
        except Exception as e:
            logger.warning(f"Error filtering pair: {str(e)}")
            return False
    
    def _is_potential_memecoin(self, token: Dict[str, Any], pair: Dict[str, Any]) -> bool:
        """
        Check if a token is potentially a memecoin
        
        Parameters:
        - token: Token data from pair
        - pair: Full pair data
        
        Returns:
        - True if the token appears to be a potential memecoin
        """
        if not token:
            return False
            
        try:
            # Get token name and symbol
            name = token.get('name', '').lower()
            symbol = token.get('symbol', '').lower()
            
            # Skip stable coins
            if 'usd' in symbol or 'usdc' in symbol or 'usdt' in symbol:
                return False
                
            # Skip major coins
            major_coins = ['sol', 'btc', 'eth', 'bnb', 'ray', 'orca']
            if symbol in major_coins:
                return False
                
            # Get price
            price = float(token.get('price', 0))
            
            # Memecoin price characteristics (very small price or name pattern)
            is_low_price = price < 0.01
            has_meme_name = any(term in name or term in symbol for term in [
                'pepe', 'doge', 'shib', 'cat', 'dog', 'elon', 'musk', 'moon', 'rocket',
                'ape', 'frog', 'wojak', 'chad', 'baby', 'ai', 'gpt'
            ])
            
            return is_low_price or has_meme_name
            
        except Exception as e:
            logger.warning(f"Error checking if potential memecoin: {str(e)}")
            return False
    
    def _transform_to_token_format(self, token: Dict[str, Any], pair: Dict[str, Any]) -> Dict[str, Any]:
        """
        Transform token data from DexScreener format to our standard format
        
        Parameters:
        - token: Token data from DexScreener
        - pair: Pair data containing additional information
        
        Returns:
        - Standardized token data
        """
        try:
            # Extract data
            address = token.get('address', '')
            symbol = token.get('symbol', '')
            name = token.get('name', '')
            
            # Price and market data
            price_usd = float(token.get('price', 0))
            
            # Calculate rough market cap if available
            market_cap = 0
            if price_usd and 'liquidity' in pair and 'priceUsd' in pair:
                # Rough estimate based on liquidity
                liquidity_usd = float(pair.get('liquidity', {}).get('usd', 0))
                market_cap = liquidity_usd * 2  # Very rough approximation
            
            # Standardized format
            return {
                'address': address,
                'symbol': symbol,
                'name': name,
                'price_usd': price_usd,
                'market_cap': market_cap,
                'volume_24h': float(pair.get('volume', {}).get('h24', 0)),
                'liquidity_usd': float(pair.get('liquidity', {}).get('usd', 0)),
                'price_change_24h': float(pair.get('priceChange', {}).get('h24', 0)),
                'created_at': pair.get('pairCreatedAt', ''),
                'discovered_at': datetime.utcnow().isoformat(),
                'source': 'dexscreener_enhanced',
                'pair_address': pair.get('pairAddress', ''),
                'dex': pair.get('dexId', '')
            }
            
        except Exception as e:
            logger.warning(f"Error transforming token data: {str(e)}")
            return {
                'address': token.get('address', ''),
                'symbol': token.get('symbol', ''),
                'name': token.get('name', ''),
                'source': 'dexscreener_enhanced',
                'discovered_at': datetime.utcnow().isoformat()
            }

async def discover_tokens(batch_size: int = 3) -> List[Dict[str, Any]]:
    """Run the enhanced token discovery process"""
    discovery = EnhancedDexScreenerDiscovery()
    try:
        tokens = await discovery.discover_tokens(batch_size=batch_size)
        return tokens
    finally:
        await discovery.close()

def get_discovery_stats() -> Dict[str, Any]:
    """Get the latest discovery statistics"""
    return last_discovery_stats

if __name__ == "__main__":
    import asyncio
    
    async def main():
        tokens = await discover_tokens(batch_size=5)
        print(f"Discovered {len(tokens)} tokens")
        for i, token in enumerate(tokens[:10]):
            print(f"{i+1}. {token['symbol']} ({token['name']}) - ${token['price_usd']:.10f}")
            print(f"   Address: {token['address']}")
            print(f"   Market Cap: ${token['market_cap']:.2f}")
            print(f"   Volume 24h: ${token['volume_24h']:.2f}")
            print(f"   Liquidity: ${token['liquidity_usd']:.2f}")
            print(f"   Created: {token['created_at']}")
            print()
    
    asyncio.run(main())