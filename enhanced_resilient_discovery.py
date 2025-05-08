"""
Enhanced Resilient Token Discovery Module

This module provides an improved token discovery system that can automatically 
switch between multiple data sources (BirdEye, DexScreener, Jupiter) based on 
their availability and health status.

It incorporates caching for API responses and health monitoring to maintain 
data continuity even when APIs experience temporary outages.
"""

import os
import json
import time
import logging
import asyncio
import random
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Set, Tuple

from api_cache import api_cache, cacheable_api_call, ApiStatus
from dynamic_search_terms import DynamicSearchTermGenerator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('discovery.log')
    ]
)
logger = logging.getLogger('enhanced_resilient_discovery')

# Constants
BIRDEYE_API_KEY = os.environ.get('BIRDEYE_API_KEY')
BIRDEYE_BASE_URL = 'https://public-api.birdeye.so'
DEXSCREENER_BASE_URL = 'https://api.dexscreener.com/latest/dex'
JUPITER_V6_URL = 'https://quote-api.jup.ag/v6'

# Common token addresses (SOL, USDC, etc.)
COMMON_TOKENS = {
    'SOL': 'So11111111111111111111111111111111111111112',
    'USDC': 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v',
    'USDT': 'Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB',
    'BONK': 'DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263',
}

# Search queries for finding memecoin tokens
MEME_SEARCH_TERMS = [
    # Original terms
    'meme', 'dog', 'cat', 'pepe', 'wojak', 'rare', 'elon', 'moon', 'degen',
    'inu', 'shib', 'doge', 'coin', 'chad', 'ai', 'pump', 'fun', 'based',
    
    # Expanded terms for better coverage
    'frog', 'tele', 'gm', 'gn', 'vibe', 'lol', 'kek', 'pamp', 'fomo', 'wgmi',
    'ngmi', 'hodl', 'dao', 'safu', 'wagmi', 'ponzi', 'gem', 'shill', 'ape',
    'punk', 'moon', 'btc', 'eth', 'sol', 'farm', 'yield', 'stake', 'token', 'lfg',
    'lambo', 'guru', 'whale', 'bear', 'bull', 'rekt', 'alpha', 'beta', 'delta',
    'sigma', 'bagholder', 'cope', 'hopium', 'wojak', 'wojack', 'nft', 'defi', 'web3',
    'mfer', 'fren', 'frens', 'crab', 'bart', 'wizard', 'fish', 'shark',
    
    # Solana specific terms
    'sol', 'solana', 'bonk', 'samo', 'step', 'poor', 'dapp', 'saga', 'jwt', 'valhalla',
    'core', 'surge', 'sunny', 'jito', 'helium', 'drift', 'sniper'
]

# Discovery configuration
DEFAULT_CONFIG = {
    'min_liquidity_usd': 25000,   # Minimum liquidity in USD
    'max_liquidity_usd': 300000,  # Maximum liquidity in USD
    'min_market_cap_usd': 25000,  # Minimum market cap in USD
    'max_market_cap_usd': 5000000,  # Maximum market cap in USD
    'min_volume_24h_usd': 50000,  # Minimum 24h volume in USD
    'max_pair_age_hours': 48,     # Maximum age of the pair in hours
}

class BirdEyeClient:
    """Client for BirdEye API with caching support"""
    
    def __init__(self, api_key: str):
        """
        Initialize the BirdEye client
        
        Args:
            api_key: BirdEye API key
        """
        self.api_key = api_key
        self.base_url = BIRDEYE_BASE_URL
        self.session = None
    
    async def _ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            import aiohttp
            self.session = aiohttp.ClientSession(headers={
                'Accept': 'application/json',
                'X-API-KEY': self.api_key
            })
    
    async def close(self):
        """Close the client session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def _make_request(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Make a request to the BirdEye API with caching
        
        Args:
            endpoint: API endpoint to call
            params: Query parameters
            
        Returns:
            Response data
        """
        # Generate cache key
        cache_key = f"birdeye_{endpoint.replace('/', '_')}"
        if params:
            param_str = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
            cache_key += f"_{param_str}"
        
        async def api_call():
            await self._ensure_session()
            url = f"{self.base_url}{endpoint}"
            
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    text = await response.text()
                    logger.error(f"BirdEye API error: {response.status} - {text}")
                    return None
        
        # Make cacheable API call
        try:
            return await cacheable_api_call(cache_key, api_call)
        except Exception as e:
            logger.error(f"Error calling BirdEye API: {e}")
            return None
    
    async def get_new_tokens(self) -> List[Dict[str, Any]]:
        """
        Get new tokens from BirdEye
        
        Returns:
            List of new tokens
        """
        endpoint = '/v1/chaindata/newest'
        params = {
            'chain': 'solana',
            'limit': 20
        }
        
        result = await self._make_request(endpoint, params)
        
        if not result or 'data' not in result:
            logger.error("Failed to get new tokens from BirdEye")
            return []
        
        return result.get('data', [])
    
    async def get_hot_pairs(self) -> List[Dict[str, Any]]:
        """
        Get hot trading pairs from BirdEye
        
        Returns:
            List of hot pairs
        """
        endpoint = '/v1/trending/pairs'
        params = {
            'chain': 'solana',
            'type': 'gainers',  # Options: gainers, losers, updated
            'time': '15m',     # Options: 5m, 15m, 1h, 4h, 12h, 1d, 7d
            'limit': 20
        }
        
        result = await self._make_request(endpoint, params)
        
        if not result or 'data' not in result:
            logger.error("Failed to get hot pairs from BirdEye")
            return []
        
        return result.get('data', [])
    
    async def get_token_info(self, address: str) -> Dict[str, Any]:
        """
        Get detailed token information
        
        Args:
            address: Token address
        
        Returns:
            Token information
        """
        endpoint = f'/v1/token/info'
        params = {
            'chain': 'solana',
            'address': address
        }
        
        result = await self._make_request(endpoint, params)
        
        if not result or 'data' not in result:
            logger.warning(f"Failed to get token info for {address}")
            return {}
        
        return result.get('data', {})

class DexScreenerClient:
    """Client for DexScreener API with caching support"""
    
    def __init__(self):
        """Initialize the DexScreener client"""
        self.base_url = DEXSCREENER_BASE_URL
        self.session = None
    
    async def _ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            import aiohttp
            self.session = aiohttp.ClientSession(headers={
                'Accept': 'application/json'
            })
    
    async def close(self):
        """Close the client session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def _make_request(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Make a request to the DexScreener API with caching
        
        Args:
            endpoint: API endpoint to call
            params: Query parameters
            
        Returns:
            Response data
        """
        # Generate cache key
        cache_key = f"dexscreener_{endpoint.replace('/', '_')}"
        if params:
            param_str = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
            cache_key += f"_{param_str}"
        
        async def api_call():
            await self._ensure_session()
            url = f"{self.base_url}{endpoint}"
            
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    text = await response.text()
                    logger.error(f"DexScreener API error: {response.status} - {text}")
                    return None
        
        # Make cacheable API call
        try:
            return await cacheable_api_call(cache_key, api_call)
        except Exception as e:
            logger.error(f"Error calling DexScreener API: {e}")
            return None
    
    async def search(self, query: str) -> List[Dict[str, Any]]:
        """
        Search for tokens by query
        
        Args:
            query: Search query
            
        Returns:
            List of matching pairs
        """
        endpoint = '/search'
        params = {
            'q': query
        }
        
        result = await self._make_request(endpoint, params)
        
        if not result or 'pairs' not in result:
            logger.error(f"Failed to search tokens with query: {query}")
            return []
        
        # Filter to Solana tokens
        solana_pairs = [p for p in result.get('pairs', []) if p.get('chainId') == 'solana']
        return solana_pairs
    
    async def get_recent_pairs(self) -> List[Dict[str, Any]]:
        """
        Get recent trading pairs from DexScreener
        
        Returns:
            List of pairs
        """
        endpoint = '/pairs/solana'
        params = {
            'from': 0,
            'limit': 20,
            'sort': 'trending'
        }
        
        result = await self._make_request(endpoint, params)
        
        if not result or 'pairs' not in result:
            logger.error("Failed to get pairs from DexScreener")
            return []
        
        return result.get('pairs', [])

class JupiterClient:
    """Client for Jupiter API with caching support"""
    
    def __init__(self):
        """Initialize the Jupiter client"""
        self.base_url = JUPITER_V6_URL
        self.session = None
    
    async def _ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            import aiohttp
            self.session = aiohttp.ClientSession(headers={
                'Accept': 'application/json'
            })
    
    async def close(self):
        """Close the client session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def _make_request(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Make a request to the Jupiter API with caching
        
        Args:
            endpoint: API endpoint to call
            params: Query parameters
            
        Returns:
            Response data
        """
        # Generate cache key
        cache_key = f"jupiter_{endpoint.replace('/', '_')}"
        if params:
            param_str = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
            cache_key += f"_{param_str}"
        
        async def api_call():
            await self._ensure_session()
            url = f"{self.base_url}{endpoint}"
            
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    text = await response.text()
                    logger.error(f"Jupiter API error: {response.status} - {text}")
                    return None
        
        # Make cacheable API call
        try:
            return await cacheable_api_call(cache_key, api_call)
        except Exception as e:
            logger.error(f"Error calling Jupiter API: {e}")
            return None
    
    async def get_swap_quote(self, input_mint: str, output_mint: str, amount: str = "100000000") -> Dict[str, Any]:
        """
        Get a swap quote from Jupiter
        
        Args:
            input_mint: Input token address
            output_mint: Output token address
            amount: Amount in lamports
            
        Returns:
            Swap quote data
        """
        endpoint = '/quote'
        params = {
            "inputMint": input_mint,
            "outputMint": output_mint,
            "amount": amount,
            "slippageBps": 50,
        }
        
        return await self._make_request(endpoint, params)
    
    async def discover_from_routes(self) -> List[Dict[str, Any]]:
        """
        Discover tokens from swap routes
        
        Returns:
            List of discovered tokens
        """
        discovered_tokens = []
        known_addresses = set(COMMON_TOKENS.values())
        
        # Check swaps between common tokens
        for base_name, base_address in COMMON_TOKENS.items():
            for quote_name, quote_address in COMMON_TOKENS.items():
                if base_name == quote_name:
                    continue
                
                logger.info(f"Checking {base_name} -> {quote_name} swap route")
                
                # Get swap quote
                swap_data = await self.get_swap_quote(base_address, quote_address)
                if not swap_data or 'routesInfos' not in swap_data:
                    logger.warning(f"No valid swap data for {base_name} -> {quote_name}")
                    continue
                
                # Extract tokens from routes
                for route in swap_data.get('routesInfos', []):
                    for leg in route.get('legs', []):
                        # Check source and destination tokens
                        for token_field in ['source', 'destination']:
                            token_address = leg.get(token_field)
                            
                            if token_address and token_address not in known_addresses:
                                known_addresses.add(token_address)
                                
                                # Create token data
                                token_data = {
                                    "address": token_address,
                                    "discovery_time": datetime.now().isoformat(),
                                    "discovery_source": "Jupiter API",
                                    "discovered_from": f"{base_name}-{quote_name} swap",
                                    "amm": leg.get('amm', {}).get('label', 'Unknown')
                                }
                                
                                discovered_tokens.append(token_data)
                                logger.info(f"Discovered token {token_address} from {base_name}-{quote_name} route")
        
        return discovered_tokens

class EnhancedTokenDiscovery:
    """
    Enhanced token discovery system that automatically selects the most reliable
    data source based on health status and availability
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        Initialize the enhanced token discovery system
        
        Args:
            config: Discovery configuration
        """
        self.config = config or DEFAULT_CONFIG
        
        # Initialize API clients
        self.birdeye = BirdEyeClient(BIRDEYE_API_KEY) if BIRDEYE_API_KEY else None
        self.dexscreener = DexScreenerClient()
        self.jupiter = JupiterClient()
        
        # Initialize dynamic search term generator
        self.search_term_generator = DynamicSearchTermGenerator()
        
        # Track discovered tokens
        self.discovered_tokens = set()
    
    async def close(self):
        """Close all API clients"""
        if self.birdeye:
            await self.birdeye.close()
        await self.dexscreener.close()
        await self.jupiter.close()
        await self.search_term_generator.close()
    
    async def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover new potential memecoin tokens using the most reliable data source
        
        Returns:
            List of discovered tokens
        """
        logger.info("Starting enhanced token discovery")
        
        # Get preferred API order based on health status
        api_order = api_cache.get_preferred_api_order()
        logger.info(f"API priority order: {', '.join(api_order)}")
        
        all_tokens = []
        used_source = None
        
        # Try each API in order of preference
        for api_name in api_order:
            if used_source:
                # We already have results from a higher-priority source
                break
                
            if api_name == 'birdeye' and self.birdeye:
                logger.info("Attempting discovery with BirdEye API")
                tokens = await self._discover_with_birdeye()
                if tokens:
                    all_tokens.extend(tokens)
                    used_source = 'birdeye'
                    logger.info(f"Successfully discovered {len(tokens)} tokens with BirdEye API")
            
            elif api_name == 'dexscreener':
                logger.info("Attempting discovery with DexScreener API")
                tokens = await self._discover_with_dexscreener()
                if tokens:
                    all_tokens.extend(tokens)
                    used_source = 'dexscreener'
                    logger.info(f"Successfully discovered {len(tokens)} tokens with DexScreener API")
            
            elif api_name == 'jupiter':
                logger.info("Attempting discovery with Jupiter API")
                tokens = await self._discover_with_jupiter()
                if tokens:
                    all_tokens.extend(tokens)
                    used_source = 'jupiter'
                    logger.info(f"Successfully discovered {len(tokens)} tokens with Jupiter API")
        
        if not used_source:
            logger.warning("No API source was able to discover tokens, trying all sources as fallback")
            
            # As a fallback, try all sources even if they're marked unhealthy
            if self.birdeye:
                tokens = await self._discover_with_birdeye()
                if tokens:
                    all_tokens.extend(tokens)
                    logger.info(f"Fallback: Discovered {len(tokens)} tokens with BirdEye API")
            
            tokens = await self._discover_with_dexscreener()
            if tokens:
                all_tokens.extend(tokens)
                logger.info(f"Fallback: Discovered {len(tokens)} tokens with DexScreener API")
            
            tokens = await self._discover_with_jupiter()
            if tokens:
                all_tokens.extend(tokens)
                logger.info(f"Fallback: Discovered {len(tokens)} tokens with Jupiter API")
        
        # Filter out duplicates
        unique_tokens = {}
        for token in all_tokens:
            address = token.get('address')
            if address and address not in unique_tokens:
                unique_tokens[address] = token
        
        logger.info(f"Discovery complete. Found {len(unique_tokens)} unique tokens from {used_source or 'multiple sources'}")
        return list(unique_tokens.values())
    
    async def _discover_with_birdeye(self) -> List[Dict[str, Any]]:
        """
        Discover tokens using BirdEye API
        
        Returns:
            List of discovered tokens
        """
        if not self.birdeye:
            logger.warning("BirdEye API key not configured")
            return []
        
        try:
            new_tokens = []
            
            # Try to get newest tokens
            tokens = await self.birdeye.get_new_tokens()
            if tokens:
                for token in tokens:
                    if self._is_valid_token(token):
                        address = token.get('address')
                        if address and address not in self.discovered_tokens:
                            self.discovered_tokens.add(address)
                            token['discovery_source'] = 'BirdEye API (newest)'
                            token['discovery_time'] = datetime.now().isoformat()
                            new_tokens.append(token)
            
            # If we didn't get enough tokens, try hot pairs as well
            if len(new_tokens) < 5:
                pairs = await self.birdeye.get_hot_pairs()
                if pairs:
                    for pair in pairs:
                        # Extract token info from pair
                        for token_key in ['base', 'target']:
                            if token_key in pair:
                                token_info = pair[token_key]
                                address = token_info.get('address')
                                
                                if address and address not in self.discovered_tokens and address not in COMMON_TOKENS.values():
                                    self.discovered_tokens.add(address)
                                    token_data = {
                                        'address': address,
                                        'name': token_info.get('name'),
                                        'symbol': token_info.get('symbol'),
                                        'discovery_source': 'BirdEye API (hot pairs)',
                                        'discovery_time': datetime.now().isoformat(),
                                        'price_usd': pair.get('priceUsd'),
                                        'volume_24h': pair.get('volume24h'),
                                        'price_change_24h': pair.get('priceChange')
                                    }
                                    new_tokens.append(token_data)
            
            return new_tokens
        except Exception as e:
            logger.error(f"Error discovering tokens with BirdEye: {e}")
            return []
    
    async def _discover_with_dexscreener(self) -> List[Dict[str, Any]]:
        """
        Discover tokens using DexScreener API with parallel processing
        
        Returns:
            List of discovered tokens
        """
        try:
            # Initialize result containers
            new_tokens = []
            known_addresses = set(COMMON_TOKENS.values())
            lock = asyncio.Lock()  # For thread-safe updates to shared data
            
            # Get dynamic search terms based on trending tokens
            try:
                # Get trending search terms from our dynamic generator
                search_terms = await self.search_term_generator.get_search_terms(limit=50)
                logger.info(f"Using {len(search_terms)} dynamic search terms based on trending tokens")
            except Exception as e:
                # Fallback to static terms if there's an error
                logger.warning(f"Error getting dynamic search terms: {e}. Using static terms instead.")
                search_terms = MEME_SEARCH_TERMS.copy()
                random.shuffle(search_terms)
            
            # Use more search terms in parallel to significantly increase token discovery
            # Process 15 search terms concurrently
            selected_terms = search_terms[:15]
            logger.info(f"Processing {len(selected_terms)} search terms in parallel with DexScreener")
            
            async def process_search_term(term):
                """Process a single search term and return discovered tokens"""
                term_tokens = []
                
                logger.info(f"Searching for '{term}' tokens")
                pairs = await self.dexscreener.search(term)
                
                if not pairs:
                    logger.warning(f"No results for search term '{term}'")
                    return []
                
                logger.info(f"Found {len(pairs)} pairs for term '{term}'")
                
                for pair in pairs:
                    # Apply filtering criteria
                    if not self._filter_pair(pair):
                        continue
                    
                    # Extract base token (usually the memecoin)
                    base_token = pair.get('baseToken', {})
                    address = base_token.get('address')
                    
                    # Thread-safe check and update of known addresses
                    async with lock:
                        if not address or address in known_addresses or address in self.discovered_tokens:
                            continue
                        
                        # Add to discovered tokens
                        self.discovered_tokens.add(address)
                        known_addresses.add(address)
                    
                    # Create token data
                    token_data = {
                        'address': address,
                        'name': base_token.get('name'),
                        'symbol': base_token.get('symbol'),
                        'dex': pair.get('dexId'),
                        'pair_address': pair.get('pairAddress'),
                        'quote_token': pair.get('quoteToken', {}).get('symbol'),
                        'price_usd': pair.get('priceUsd'),
                        'price_native': pair.get('priceNative'),
                        'liquidity_usd': pair.get('liquidity', {}).get('usd'),
                        'volume_24h': pair.get('volume', {}).get('h24'),
                        'price_change_24h': pair.get('priceChange', {}).get('h24'),
                        'market_cap': pair.get('marketCap'),
                        'created_at': pair.get('pairCreatedAt'),
                        'discovery_time': datetime.now().isoformat(),
                        'discovery_source': f"DexScreener API (search: {term})"
                    }
                    
                    new_tokens.append(token_data)
                    logger.info(f"Discovered token: {base_token.get('name')} ({base_token.get('symbol')}) at {address}")
            
            # If we didn't get enough tokens from search, try recent pairs
            if len(new_tokens) < 5:
                logger.info("Getting additional tokens from recent pairs")
                pairs = await self.dexscreener.get_recent_pairs()
                
                if pairs:
                    for pair in pairs:
                        # Apply filtering criteria
                        if not self._filter_pair(pair):
                            continue
                        
                        # Extract base token
                        base_token = pair.get('baseToken', {})
                        address = base_token.get('address')
                        
                        if not address or address in known_addresses or address in self.discovered_tokens:
                            continue
                        
                        # Add to discovered tokens
                        self.discovered_tokens.add(address)
                        
                        # Create token data
                        token_data = {
                            'address': address,
                            'name': base_token.get('name'),
                            'symbol': base_token.get('symbol'),
                            'dex': pair.get('dexId'),
                            'pair_address': pair.get('pairAddress'),
                            'quote_token': pair.get('quoteToken', {}).get('symbol'),
                            'price_usd': pair.get('priceUsd'),
                            'price_native': pair.get('priceNative'),
                            'liquidity_usd': pair.get('liquidity', {}).get('usd'),
                            'volume_24h': pair.get('volume', {}).get('h24'),
                            'price_change_24h': pair.get('priceChange', {}).get('h24'),
                            'market_cap': pair.get('marketCap'),
                            'created_at': pair.get('pairCreatedAt'),
                            'discovery_time': datetime.now().isoformat(),
                            'discovery_source': "DexScreener API (recent pairs)"
                        }
                        
                        new_tokens.append(token_data)
                        logger.info(f"Discovered token from recent pairs: {base_token.get('name')} ({base_token.get('symbol')})")
            
            return new_tokens
        except Exception as e:
            logger.error(f"Error discovering tokens with DexScreener: {e}")
            return []
    
    async def _discover_with_jupiter(self) -> List[Dict[str, Any]]:
        """
        Discover tokens using Jupiter API
        
        Returns:
            List of discovered tokens
        """
        try:
            # Use the Jupiter client to discover tokens from swap routes
            return await self.jupiter.discover_from_routes()
        except Exception as e:
            logger.error(f"Error discovering tokens with Jupiter: {e}")
            return []
    
    def _is_valid_token(self, token: Dict[str, Any]) -> bool:
        """
        Check if a token meets our filtering criteria (BirdEye data format)
        
        Args:
            token: Token data
            
        Returns:
            True if the token is valid, False otherwise
        """
        # Skip common tokens
        address = token.get('address')
        if address in COMMON_TOKENS.values():
            return False
        
        # Check market cap if available
        market_cap = token.get('marketCap')
        if market_cap and not (self.config['min_market_cap_usd'] <= market_cap <= self.config['max_market_cap_usd']):
            return False
        
        return True
    
    def _filter_pair(self, pair: Dict[str, Any]) -> bool:
        """
        Check if a trading pair meets our filtering criteria (DexScreener data format)
        
        Args:
            pair: Trading pair data
            
        Returns:
            True if the pair is valid, False otherwise
        """
        # Check basic requirements
        if not pair or 'baseToken' not in pair or 'quoteToken' not in pair:
            return False
        
        # Skip pairs without USD price
        if not pair.get('priceUsd'):
            return False
        
        # Check liquidity
        liquidity_usd = pair.get('liquidity', {}).get('usd')
        if liquidity_usd and not (self.config['min_liquidity_usd'] <= liquidity_usd <= self.config['max_liquidity_usd']):
            return False
        
        # Check volume
        volume_24h = pair.get('volume', {}).get('h24')
        if volume_24h and volume_24h < self.config['min_volume_24h_usd']:
            return False
        
        # Check pair age
        pair_created_at = pair.get('pairCreatedAt')
        if pair_created_at:
            try:
                created_at = datetime.fromtimestamp(pair_created_at / 1000)
                age_hours = (datetime.now() - created_at).total_seconds() / 3600
                if age_hours > self.config['max_pair_age_hours']:
                    return False
            except Exception:
                pass
        
        return True

async def main():
    """Main function to run the token discovery process"""
    discovery = EnhancedTokenDiscovery()
    
    try:
        # Discover tokens
        tokens = await discovery.discover_tokens()
        
        if tokens:
            # Write results to file
            with open('discovered_tokens_enhanced.json', 'w') as f:
                json.dump(tokens, f, indent=2)
            
            print(f"Discovery complete. Found {len(tokens)} new tokens.")
            print(f"Results written to discovered_tokens_enhanced.json")
        else:
            logger.warning("No tokens discovered.")
    except Exception as e:
        logger.error(f"Error during token discovery: {e}")
    finally:
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())