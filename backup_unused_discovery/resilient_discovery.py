"""
Resilient Token Discovery Module

This module implements a flexible token discovery approach that can use multiple
data sources (BirdEye, Jupiter, DexScreener) and automatically switch between them
based on availability.
"""

import os
import json
import time
import random
import logging
import asyncio
import aiohttp
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Set, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('discovery.log')
    ]
)
logger = logging.getLogger('resilient_discovery')

# API Constants
BIRDEYE_API_KEY = os.environ.get('BIRDEYE_API_KEY', 'f5abae078099498994db03fa3ecda585')
BIRDEYE_BASE_URL = 'https://public-api.birdeye.so'
JUPITER_V6_URL = 'https://quote-api.jup.ag/v6'
DEXSCREENER_BASE_URL = 'https://api.dexscreener.com/latest/dex'

# Common token addresses (SOL, USDC, etc.)
COMMON_TOKENS = {
    'SOL': 'So11111111111111111111111111111111111111112',
    'USDC': 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v',
    'USDT': 'Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB',
    'BONK': 'DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263',
}

# Discovery configuration
DEFAULT_CONFIG = {
    'min_liquidity_usd': 25000,   # Minimum liquidity in USD
    'max_liquidity_usd': 300000,  # Maximum liquidity in USD
    'min_market_cap_usd': 25000,  # Minimum market cap in USD
    'max_market_cap_usd': 5000000,  # Maximum market cap in USD
    'min_volume_24h_usd': 50000,  # Minimum 24h volume in USD
    'max_pair_age_hours': 48,     # Maximum age of the pair in hours
}

class RateLimiter:
    """Rate limiter to avoid hitting API limits"""
    
    def __init__(self, calls_per_minute: int, safety_factor: float = 0.8):
        """
        Initialize the rate limiter
        
        Args:
            calls_per_minute: Maximum API calls per minute
            safety_factor: Multiply rate limit by this factor for extra safety
        """
        self.call_interval = 60.0 / (calls_per_minute * safety_factor)
        self.last_call_time = 0
        
    async def wait_if_needed(self):
        """Wait if necessary to respect the rate limit"""
        current_time = time.time()
        time_since_last_call = current_time - self.last_call_time
        
        if time_since_last_call < self.call_interval:
            sleep_time = self.call_interval - time_since_last_call
            await asyncio.sleep(sleep_time)
            
        self.last_call_time = time.time()

class APIClient:
    """Base API client class"""
    
    def __init__(self, name: str, base_url: str, calls_per_minute: int = 60):
        """
        Initialize the API client
        
        Args:
            name: API name for logging
            base_url: API base URL
            calls_per_minute: Rate limit (calls per minute)
        """
        self.name = name
        self.base_url = base_url
        self.rate_limiter = RateLimiter(calls_per_minute)
        self.session = None
        self.is_available = True
        self.last_failure_time = None
        self.consecutive_failures = 0
        self.backoff_time = 60  # Initial backoff time in seconds
        
    async def _ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            self.session = aiohttp.ClientSession()
    
    async def close(self):
        """Close the API client session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    def _get_headers(self) -> Dict[str, str]:
        """Get headers for API requests (to be overridden by subclasses)"""
        return {'Accept': 'application/json'}
    
    async def _make_request(self, 
                           endpoint: str, 
                           params: Optional[Dict[str, Any]] = None,
                           method: str = 'GET') -> Dict[str, Any]:
        """
        Make a request to the API
        
        Args:
            endpoint: API endpoint to call
            params: Query parameters for the request
            method: HTTP method (GET, POST, etc.)
            
        Returns:
            Response data as a dictionary
        """
        # Check if API is available
        if not self.is_available:
            # If API is in backoff mode, check if we should retry
            if self.last_failure_time:
                time_since_failure = (datetime.now() - self.last_failure_time).total_seconds()
                if time_since_failure < self.backoff_time:
                    logger.warning(f"{self.name} API in backoff mode. Skipping request.")
                    return {}
            
            # Reset availability to try again
            self.is_available = True
        
        await self._ensure_session()
        await self.rate_limiter.wait_if_needed()
        
        url = f"{self.base_url}{endpoint}"
        headers = self._get_headers()
        
        try:
            if method == 'GET':
                async with self.session.get(url, params=params, headers=headers) as response:
                    if response.status == 200:
                        self.consecutive_failures = 0
                        return await response.json()
                    else:
                        self._handle_failure(f"API request failed with status {response.status}")
                        return {}
            else:
                logger.error(f"Method {method} not implemented")
                return {}
        except Exception as e:
            self._handle_failure(f"Request error: {e}")
            return {}
    
    def _handle_failure(self, error_message: str):
        """Handle API failure and implement backoff strategy"""
        logger.error(f"{self.name} API error: {error_message}")
        self.is_available = False
        self.last_failure_time = datetime.now()
        self.consecutive_failures += 1
        
        # Exponential backoff with jitter
        jitter = random.uniform(0.5, 1.5)
        self.backoff_time = min(300, 60 * (2 ** min(self.consecutive_failures - 1, 4))) * jitter
        
        logger.warning(f"{self.name} API marked unavailable. Will retry in {self.backoff_time:.1f} seconds.")

class BirdEyeClient(APIClient):
    """Client for BirdEye API"""
    
    def __init__(self, api_key: str):
        """
        Initialize the BirdEye API client
        
        Args:
            api_key: BirdEye API key
        """
        super().__init__('BirdEye', BIRDEYE_BASE_URL, calls_per_minute=60)
        self.api_key = api_key
    
    def _get_headers(self) -> Dict[str, str]:
        """Get headers for BirdEye API requests"""
        headers = super()._get_headers()
        headers['X-API-KEY'] = self.api_key
        return headers
    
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

class JupiterClient(APIClient):
    """Client for Jupiter API"""
    
    def __init__(self):
        """Initialize the Jupiter API client"""
        super().__init__('Jupiter', JUPITER_V6_URL, calls_per_minute=20)
    
    async def get_swap_quote(self, 
                            input_mint: str, 
                            output_mint: str,
                            amount: str = "100000000") -> Dict[str, Any]:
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
                
                swap_data = await self.get_swap_quote(base_address, quote_address)
                if not swap_data or 'routesInfos' not in swap_data:
                    logger.warning(f"No valid swap data for {base_name} -> {quote_name}")
                    continue
                
                # Extract tokens from routes
                for route in swap_data.get('routesInfos', []):
                    for leg in route.get('legs', []):
                        for token_field in ['source', 'destination']:
                            token_address = leg.get(token_field)
                            
                            if token_address and token_address not in known_addresses:
                                known_addresses.add(token_address)
                                
                                # Basic token data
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

class DexScreenerClient(APIClient):
    """Client for DexScreener API"""
    
    def __init__(self):
        """Initialize the DexScreener API client"""
        super().__init__('DexScreener', DEXSCREENER_BASE_URL, calls_per_minute=30)
    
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
    
    async def search_tokens(self, query: str) -> List[Dict[str, Any]]:
        """
        Search for tokens by name or symbol
        
        Args:
            query: Search query
            
        Returns:
            List of matching tokens
        """
        endpoint = '/search'
        params = {
            'q': query
        }
        
        result = await self._make_request(endpoint, params)
        
        if not result or 'pairs' not in result:
            logger.error(f"Failed to search tokens with query: {query}")
            return []
        
        return result.get('pairs', [])

class ResilientDiscovery:
    """Main discovery class that can switch between multiple data sources"""
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        Initialize the discovery module
        
        Args:
            config: Discovery configuration
        """
        self.config = config or DEFAULT_CONFIG
        
        # Initialize API clients
        self.birdeye = BirdEyeClient(BIRDEYE_API_KEY) if BIRDEYE_API_KEY else None
        self.jupiter = JupiterClient()
        self.dexscreener = DexScreenerClient()
        
        # Data sources in priority order
        self.data_sources = []
        if self.birdeye:
            self.data_sources.append(('birdeye', self.birdeye))
        self.data_sources.append(('jupiter', self.jupiter))
        self.data_sources.append(('dexscreener', self.dexscreener))
        
        self.discovered_tokens = set()
    
    async def close(self):
        """Close all API clients"""
        if self.birdeye:
            await self.birdeye.close()
        await self.jupiter.close()
        await self.dexscreener.close()
    
    async def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover new tokens using all available data sources
        
        Returns:
            List of discovered tokens
        """
        logger.info("Starting resilient token discovery")
        all_new_tokens = []
        
        # Try each data source in priority order
        for source_name, client in self.data_sources:
            if not client.is_available:
                logger.warning(f"{source_name.capitalize()} API is currently unavailable. Skipping.")
                continue
            
            logger.info(f"Attempting discovery with {source_name.capitalize()} API")
            new_tokens = await self._discover_with_source(source_name, client)
            
            if new_tokens:
                logger.info(f"Successfully discovered {len(new_tokens)} tokens with {source_name.capitalize()} API")
                all_new_tokens.extend(new_tokens)
            else:
                logger.warning(f"No tokens discovered with {source_name.capitalize()} API")
        
        # Filter out duplicates
        unique_tokens = {}
        for token in all_new_tokens:
            address = token.get('address')
            if address and address not in unique_tokens:
                unique_tokens[address] = token
        
        logger.info(f"Discovery complete. Found {len(unique_tokens)} unique tokens.")
        return list(unique_tokens.values())
    
    async def _discover_with_source(self, source_name: str, client: APIClient) -> List[Dict[str, Any]]:
        """
        Discover tokens with a specific data source
        
        Args:
            source_name: Name of the data source
            client: API client
            
        Returns:
            List of new tokens
        """
        new_tokens = []
        
        try:
            if source_name == 'birdeye':
                # Try to get newest tokens
                tokens = await self.birdeye.get_new_tokens()
                for token in tokens:
                    if self._is_valid_token(token):
                        address = token.get('address')
                        if address and address not in self.discovered_tokens:
                            self.discovered_tokens.add(address)
                            token['discovery_source'] = 'BirdEye API (newest)'
                            token['discovery_time'] = datetime.now().isoformat()
                            new_tokens.append(token)
                
                # Try hot pairs as well
                pairs = await self.birdeye.get_hot_pairs()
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
                                    'pair_data': {
                                        'price_usd': pair.get('priceUsd'),
                                        'volume_24h': pair.get('volume24h'),
                                        'price_change': pair.get('priceChange')
                                    }
                                }
                                new_tokens.append(token_data)
            
            elif source_name == 'jupiter':
                # Discover tokens from swap routes
                route_tokens = await self.jupiter.discover_from_routes()
                for token in route_tokens:
                    address = token.get('address')
                    if address and address not in self.discovered_tokens:
                        self.discovered_tokens.add(address)
                        new_tokens.append(token)
            
            elif source_name == 'dexscreener':
                # Get recent pairs
                pairs = await self.dexscreener.get_recent_pairs()
                for pair in pairs:
                    # Check if the pair meets our criteria
                    if not self._filter_pair(pair):
                        continue
                    
                    # Extract token data
                    base_token = pair.get('baseToken', {})
                    address = base_token.get('address')
                    
                    if address and address not in self.discovered_tokens and address not in COMMON_TOKENS.values():
                        self.discovered_tokens.add(address)
                        
                        # Process token data
                        token_data = {
                            'address': address,
                            'name': base_token.get('name'),
                            'symbol': base_token.get('symbol'),
                            'discovery_source': 'DexScreener API',
                            'discovery_time': datetime.now().isoformat(),
                            'pair_data': {
                                'liquidity_usd': pair.get('liquidity', {}).get('usd'),
                                'volume_24h': pair.get('volume', {}).get('h24'),
                                'price_usd': pair.get('priceUsd'),
                                'price_change': pair.get('priceChange', {}).get('h24')
                            }
                        }
                        
                        new_tokens.append(token_data)
        
        except Exception as e:
            logger.error(f"Error discovering tokens with {source_name}: {e}")
        
        return new_tokens
    
    def _is_valid_token(self, token: Dict[str, Any]) -> bool:
        """
        Check if a token meets our filtering criteria
        
        Args:
            token: Token data
            
        Returns:
            True if the token is valid, False otherwise
        """
        # Skip common tokens we already know about
        address = token.get('address')
        if address in COMMON_TOKENS.values():
            return False
        
        # Apply basic filtering rules based on config
        market_cap = token.get('marketCap')
        if market_cap and not (self.config['min_market_cap_usd'] <= market_cap <= self.config['max_market_cap_usd']):
            return False
        
        return True
    
    def _filter_pair(self, pair: Dict[str, Any]) -> bool:
        """
        Check if a trading pair meets our filtering criteria
        
        Args:
            pair: Trading pair data
            
        Returns:
            True if the pair is valid, False otherwise
        """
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
    discovery = ResilientDiscovery()
    
    try:
        # Discover tokens
        tokens = await discovery.discover_tokens()
        
        if tokens:
            # Write results to file
            with open('discovered_tokens.json', 'w') as f:
                json.dump(tokens, f, indent=2)
            
            print(f"Discovery complete. Found {len(tokens)} new tokens.")
            print(f"Results written to discovered_tokens.json")
        else:
            logger.warning("No tokens discovered.")
    except Exception as e:
        logger.error(f"Error during token discovery: {e}")
    finally:
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())