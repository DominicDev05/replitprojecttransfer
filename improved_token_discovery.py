"""
Improved Token Discovery Module

This module provides an enhanced token discovery system that can automatically
switch between multiple data sources (BirdEye, DexScreener, Jupiter) based on
their availability.
"""

import os
import json
import asyncio
import logging
import aiohttp
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# API Keys
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "5c7065736ea347cc930b7e5918384782")

# API Base URLs
BIRDEYE_BASE_URL = "https://api.birdeye.so/v1"
DEXSCREENER_BASE_URL = "https://api.dexscreener.com/latest/dex"
JUPITER_BASE_URL = "https://quote-api.jup.ag/v6"

# API Status Values
API_STATUS_UNKNOWN = "unknown"
API_STATUS_HEALTHY = "healthy"
API_STATUS_DEGRADED = "degraded"
API_STATUS_DOWN = "down"

# API Health State (in-memory cache)
api_health = {
    'birdeye': {
        'status': API_STATUS_UNKNOWN,
        'consecutive_failures': 0,
        'endpoints': {},
        'last_check': None
    },
    'dexscreener': {
        'status': API_STATUS_UNKNOWN,
        'consecutive_failures': 0,
        'endpoints': {},
        'last_check': None
    },
    'jupiter': {
        'status': API_STATUS_UNKNOWN,
        'consecutive_failures': 0,
        'endpoints': {},
        'last_check': None
    }
}

# API Cache (in-memory)
api_cache = {}
API_CACHE_TTL = 60 * 5  # 5 minutes

# Discovery results history
discovery_history = []

class BirdEyeClient:
    """Client for BirdEye API with caching"""
    
    def __init__(self, api_key: str):
        """Initialize the BirdEye client"""
        self.api_key = api_key
        self.session = None
        
    async def _ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            self.session = aiohttp.ClientSession(headers={
                "x-api-key": self.api_key
            })
            
    async def close(self):
        """Close the client session"""
        if self.session:
            await self.session.close()
            self.session = None
            
    async def _make_request(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Make a request to the BirdEye API with caching"""
        await self._ensure_session()
        
        # Check cache
        cache_key = f"birdeye:{endpoint}:{json.dumps(params or {})}"
        if cache_key in api_cache:
            cache_entry = api_cache[cache_key]
            # If cache is still valid
            if time.time() < cache_entry['expires']:
                logger.info(f"Using cached data for {endpoint}")
                return cache_entry['data']
        
        # Make the request
        try:
            url = f"{BIRDEYE_BASE_URL}{endpoint}"
            # Set timeout to avoid hanging requests
            timeout = aiohttp.ClientTimeout(total=5)  # 5 second timeout
            async with self.session.get(url, params=params, timeout=timeout) as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise Exception(f"Request error: {response.status}, message='{error_text}', url='{url}'")
                
                data = await response.json()
                
                # Update API health status
                if endpoint not in api_health['birdeye']['endpoints']:
                    api_health['birdeye']['endpoints'][endpoint] = {'status': API_STATUS_HEALTHY}
                else:
                    api_health['birdeye']['endpoints'][endpoint]['status'] = API_STATUS_HEALTHY
                
                api_health['birdeye']['status'] = API_STATUS_HEALTHY
                api_health['birdeye']['consecutive_failures'] = 0
                api_health['birdeye']['last_check'] = datetime.utcnow().isoformat()
                
                # Cache the response
                api_cache[cache_key] = {
                    'data': data,
                    'expires': time.time() + API_CACHE_TTL
                }
                
                return data
        except Exception as e:
            logger.error(f"BirdEye API error: {str(e)}")
            
            # Update API health status
            if endpoint not in api_health['birdeye']['endpoints']:
                api_health['birdeye']['endpoints'][endpoint] = {'status': API_STATUS_DOWN}
            else:
                api_health['birdeye']['endpoints'][endpoint]['status'] = API_STATUS_DOWN
                
            api_health['birdeye']['consecutive_failures'] += 1
            if api_health['birdeye']['consecutive_failures'] >= 5:
                api_health['birdeye']['status'] = API_STATUS_DOWN
            elif api_health['birdeye']['consecutive_failures'] >= 2:
                api_health['birdeye']['status'] = API_STATUS_DEGRADED
            
            api_health['birdeye']['last_check'] = datetime.utcnow().isoformat()
            
            raise
            
    async def get_new_tokens(self) -> List[Dict[str, Any]]:
        """Get new tokens from BirdEye"""
        try:
            data = await self._make_request("/solana/new-tokens")
            return data.get('data', [])
        except Exception as e:
            logger.error(f"Failed to get new tokens from BirdEye: {str(e)}")
            return []
            
    async def get_hot_pairs(self) -> List[Dict[str, Any]]:
        """Get hot trading pairs from BirdEye"""
        try:
            data = await self._make_request("/solana/pairs")
            return data.get('data', [])
        except Exception as e:
            logger.error(f"Failed to get hot pairs from BirdEye: {str(e)}")
            return []
            
    async def get_token_info(self, address: str) -> Dict[str, Any]:
        """Get detailed token information"""
        try:
            data = await self._make_request(f"/solana/token/{address}")
            return data.get('data', {})
        except Exception as e:
            logger.error(f"Failed to get token info from BirdEye: {str(e)}")
            return {}

class DexScreenerClient:
    """Client for DexScreener API with caching"""
    
    def __init__(self):
        """Initialize the DexScreener client"""
        self.session = None
        
    async def _ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            self.session = aiohttp.ClientSession()
            
    async def close(self):
        """Close the client session"""
        if self.session:
            await self.session.close()
            self.session = None
            
    async def _make_request(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Make a request to the DexScreener API with caching"""
        await self._ensure_session()
        
        # Check cache
        cache_key = f"dexscreener:{endpoint}:{json.dumps(params or {})}"
        if cache_key in api_cache:
            cache_entry = api_cache[cache_key]
            # If cache is still valid
            if time.time() < cache_entry['expires']:
                logger.info(f"Using cached data for {endpoint}")
                return cache_entry['data']
        
        # Make the request
        try:
            url = f"{DEXSCREENER_BASE_URL}{endpoint}"
            # Set timeout to avoid hanging requests
            timeout = aiohttp.ClientTimeout(total=5)  # 5 second timeout
            async with self.session.get(url, params=params, timeout=timeout) as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise Exception(f"Request error: {response.status}, message='{error_text}', url='{url}'")
                
                data = await response.json()
                
                # Update API health status
                if endpoint not in api_health['dexscreener']['endpoints']:
                    api_health['dexscreener']['endpoints'][endpoint] = {'status': API_STATUS_HEALTHY}
                else:
                    api_health['dexscreener']['endpoints'][endpoint]['status'] = API_STATUS_HEALTHY
                
                api_health['dexscreener']['status'] = API_STATUS_HEALTHY
                api_health['dexscreener']['consecutive_failures'] = 0
                api_health['dexscreener']['last_check'] = datetime.utcnow().isoformat()
                
                # Cache the response
                api_cache[cache_key] = {
                    'data': data,
                    'expires': time.time() + API_CACHE_TTL
                }
                
                return data
        except Exception as e:
            logger.error(f"DexScreener API error: {str(e)}")
            
            # Update API health status
            if endpoint not in api_health['dexscreener']['endpoints']:
                api_health['dexscreener']['endpoints'][endpoint] = {'status': API_STATUS_DOWN}
            else:
                api_health['dexscreener']['endpoints'][endpoint]['status'] = API_STATUS_DOWN
                
            api_health['dexscreener']['consecutive_failures'] += 1
            if api_health['dexscreener']['consecutive_failures'] >= 5:
                api_health['dexscreener']['status'] = API_STATUS_DOWN
            elif api_health['dexscreener']['consecutive_failures'] >= 2:
                api_health['dexscreener']['status'] = API_STATUS_DEGRADED
            
            api_health['dexscreener']['last_check'] = datetime.utcnow().isoformat()
            
            raise
            
    async def search(self, query: str) -> List[Dict[str, Any]]:
        """Search for tokens by query"""
        try:
            data = await self._make_request(f"/search", params={"q": query})
            return data.get('pairs', [])
        except Exception as e:
            logger.error(f"Failed to search DexScreener: {str(e)}")
            return []
            
    async def get_recent_pairs(self) -> List[Dict[str, Any]]:
        """Get recent trading pairs from DexScreener"""
        try:
            # Use only a few search terms for faster performance
            search_terms = ["pepe", "meme", "elon"]  # Use fewer terms for quicker results
            all_pairs = []
            
            # Process each search term with a reasonable timeout
            for term in search_terms:
                    try:
                        logger.info(f"Searching DexScreener for '{term}'")
                        pairs = await self.search(term)
                        if pairs:
                            logger.info(f"Found {len(pairs)} pairs for '{term}'")
                            all_pairs.extend(pairs)
                        await asyncio.sleep(0.2)  # Reduced delay to speed up process
                    except Exception as e:
                        logger.warning(f"Error searching for '{term}': {str(e)}")
                        continue  # Continue to next term even if this one fails
            
            # Deduplicate by pair address
            unique_pairs = {}
            for pair in all_pairs:
                if pair.get('pairAddress') not in unique_pairs:
                    unique_pairs[pair.get('pairAddress')] = pair
            
            return list(unique_pairs.values())
        except Exception as e:
            logger.error(f"Failed to get recent pairs from DexScreener: {str(e)}")
            return []

class JupiterClient:
    """Client for Jupiter API with caching"""
    
    def __init__(self):
        """Initialize the Jupiter client"""
        self.session = None
        
    async def _ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            self.session = aiohttp.ClientSession()
            
    async def close(self):
        """Close the client session"""
        if self.session:
            await self.session.close()
            self.session = None
            
    async def _make_request(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Make a request to the Jupiter API with caching"""
        await self._ensure_session()
        
        # Check cache
        cache_key = f"jupiter:{endpoint}:{json.dumps(params or {})}"
        if cache_key in api_cache:
            cache_entry = api_cache[cache_key]
            # If cache is still valid
            if time.time() < cache_entry['expires']:
                logger.info(f"Using cached data for {endpoint}")
                return cache_entry['data']
        
        # Make the request
        try:
            url = f"{JUPITER_BASE_URL}{endpoint}"
            # Set timeout to avoid hanging requests
            timeout = aiohttp.ClientTimeout(total=5)  # 5 second timeout
            async with self.session.get(url, params=params, timeout=timeout) as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise Exception(f"Request error: {response.status}, message='{error_text}', url='{url}'")
                
                data = await response.json()
                
                # Update API health status
                if endpoint not in api_health['jupiter']['endpoints']:
                    api_health['jupiter']['endpoints'][endpoint] = {'status': API_STATUS_HEALTHY}
                else:
                    api_health['jupiter']['endpoints'][endpoint]['status'] = API_STATUS_HEALTHY
                
                api_health['jupiter']['status'] = API_STATUS_HEALTHY
                api_health['jupiter']['consecutive_failures'] = 0
                api_health['jupiter']['last_check'] = datetime.utcnow().isoformat()
                
                # Cache the response
                api_cache[cache_key] = {
                    'data': data,
                    'expires': time.time() + API_CACHE_TTL
                }
                
                return data
        except Exception as e:
            logger.error(f"Jupiter API error: {str(e)}")
            
            # Update API health status
            if endpoint not in api_health['jupiter']['endpoints']:
                api_health['jupiter']['endpoints'][endpoint] = {'status': API_STATUS_DOWN}
            else:
                api_health['jupiter']['endpoints'][endpoint]['status'] = API_STATUS_DOWN
                
            api_health['jupiter']['consecutive_failures'] += 1
            if api_health['jupiter']['consecutive_failures'] >= 5:
                api_health['jupiter']['status'] = API_STATUS_DOWN
            elif api_health['jupiter']['consecutive_failures'] >= 2:
                api_health['jupiter']['status'] = API_STATUS_DEGRADED
            
            api_health['jupiter']['last_check'] = datetime.utcnow().isoformat()
            
            raise
            
    async def get_swap_quote(self, input_mint: str, output_mint: str, amount: str = "100000000") -> Dict[str, Any]:
        """Get a swap quote from Jupiter"""
        try:
            data = await self._make_request("/quote", params={
                "inputMint": input_mint,
                "outputMint": output_mint,
                "amount": amount,
                "slippageBps": 50
            })
            return data
        except Exception as e:
            logger.error(f"Failed to get swap quote from Jupiter: {str(e)}")
            return {}
            
    async def discover_from_routes(self) -> List[Dict[str, Any]]:
        """Discover tokens from swap routes"""
        # Common token addresses
        SOL = "So11111111111111111111111111111111111111112"
        USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
        USDT = "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"
        BONK = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        
        # Get tokens from swap routes
        route_pairs = [
            (SOL, USDC),
            (SOL, USDT),
            (SOL, BONK),
            (USDC, SOL)
        ]
        
        discovered_mints = set()
        discovered_tokens = []
        
        for input_mint, output_mint in route_pairs:
            try:
                logger.info(f"Analyzing swap route: {input_mint.split('.')[-1]} -> {output_mint.split('.')[-1]}")
                quote = await self.get_swap_quote(input_mint, output_mint)
                
                if not quote or 'routesInfos' not in quote:
                    logger.warning(f"No valid swap data for {input_mint.split('.')[-1]} -> {output_mint.split('.')[-1]}")
                    continue
                
                # Extract all tokens involved in the routes
                for route in quote.get('routesInfos', []):
                    for market in route.get('marketInfos', []):
                        in_mint = market.get('inputMint')
                        out_mint = market.get('outputMint')
                        
                        if in_mint and in_mint not in discovered_mints and in_mint not in [SOL, USDC, USDT, BONK]:
                            discovered_mints.add(in_mint)
                            discovered_tokens.append({
                                'address': in_mint,
                                'source': 'jupiter',
                                'discovered_at': datetime.utcnow().isoformat()
                            })
                            
                        if out_mint and out_mint not in discovered_mints and out_mint not in [SOL, USDC, USDT, BONK]:
                            discovered_mints.add(out_mint)
                            discovered_tokens.append({
                                'address': out_mint,
                                'source': 'jupiter',
                                'discovered_at': datetime.utcnow().isoformat()
                            })
                
            except Exception as e:
                logger.error(f"Error processing swap route: {str(e)}")
        
        return discovered_tokens

class ImprovedTokenDiscovery:
    """
    Improved token discovery system with API health awareness, caching,
    and automatic fallback between multiple data sources.
    """
    
    def __init__(self):
        """Initialize the token discovery system"""
        self.birdeye = BirdEyeClient(BIRDEYE_API_KEY) if BIRDEYE_API_KEY else None
        self.dexscreener = DexScreenerClient()
        self.jupiter = JupiterClient()
        
    async def close(self):
        """Close all API clients"""
        if self.birdeye:
            await self.birdeye.close()
        await self.dexscreener.close()
        await self.jupiter.close()
        
    def get_preferred_api_order(self) -> List[str]:
        """
        Get preferred API order based on health status
        
        Returns:
            List of API names in preferred order
        """
        # Score APIs based on health status
        api_scores = {
            'birdeye': 0,
            'dexscreener': 0,
            'jupiter': 0
        }
        
        # BirdEye has a higher base score because it provides more token data
        if self.birdeye:
            api_scores['birdeye'] = 4
        
        # DexScreener has a higher base score than Jupiter
        api_scores['dexscreener'] = 3
        api_scores['jupiter'] = 2
        
        # Apply penalties based on health status
        for api_name, api_data in api_health.items():
            if api_data['status'] == API_STATUS_DEGRADED:
                api_scores[api_name] -= 2
            elif api_data['status'] == API_STATUS_DOWN:
                api_scores[api_name] -= 5
                
        # If BirdEye API key is not provided, set its score to -10
        if not self.birdeye:
            api_scores['birdeye'] = -10
                
        # Sort APIs by score
        sorted_apis = sorted(api_scores.items(), key=lambda x: x[1], reverse=True)
        return [api[0] for api in sorted_apis if api[1] > 0]
        
    async def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover potential memecoin tokens using the best available API
        
        Returns:
            List of discovered tokens
        """
        # Get preferred API order
        preferred_apis = self.get_preferred_api_order()
        logger.info(f"API preference order: {preferred_apis}")
        
        # Try APIs in order of preference
        for api_name in preferred_apis:
            logger.info(f"Attempting discovery with {api_name} API")
            try:
                if api_name == 'birdeye' and self.birdeye:
                    try:
                        tokens = await self._discover_with_birdeye()
                        if tokens:
                            logger.info(f"Successfully discovered {len(tokens)} tokens with BirdEye API")
                            # Store discovery result
                            discovery_history.append({
                                'timestamp': datetime.utcnow().isoformat(),
                                'source': 'birdeye',
                                'tokens_found': len(tokens),
                                'successful': True
                            })
                            return tokens
                        else:
                            logger.warning(f"No tokens discovered with BirdEye API, trying next source")
                    except Exception as e:
                        logger.error(f"Failed to discover tokens with BirdEye API: {str(e)}")
                        # Mark API as degraded or down
                        api_health['birdeye']['status'] = API_STATUS_DOWN
                        api_health['birdeye']['consecutive_failures'] += 1
                        # Continue to next API
                        continue
                        
                elif api_name == 'dexscreener':
                    try:
                        logger.info("Attempting discovery with DexScreener API")
                        tokens = await self._discover_with_dexscreener()
                        if tokens:
                            logger.info(f"Successfully discovered {len(tokens)} tokens with DexScreener API")
                            # Store discovery result
                            discovery_history.append({
                                'timestamp': datetime.utcnow().isoformat(),
                                'source': 'dexscreener',
                                'tokens_found': len(tokens),
                                'successful': True
                            })
                            return tokens
                        else:
                            logger.warning(f"No tokens discovered with DexScreener API, trying next source")
                    except Exception as e:
                        logger.error(f"Failed to discover tokens with DexScreener API: {str(e)}")
                        # Mark API as degraded or down
                        api_health['dexscreener']['status'] = API_STATUS_DOWN
                        api_health['dexscreener']['consecutive_failures'] += 1
                        # Continue to next API
                        continue
                        
                elif api_name == 'jupiter':
                    try:
                        logger.info("Attempting discovery with Jupiter API")
                        tokens = await self._discover_with_jupiter()
                        if tokens:
                            logger.info(f"Successfully discovered {len(tokens)} tokens with Jupiter API")
                            # Store discovery result
                            discovery_history.append({
                                'timestamp': datetime.utcnow().isoformat(),
                                'source': 'jupiter',
                                'tokens_found': len(tokens),
                                'successful': True
                            })
                            return tokens
                        else:
                            logger.warning(f"No tokens discovered with Jupiter API")
                    except Exception as e:
                        logger.error(f"Failed to discover tokens with Jupiter API: {str(e)}")
                        # Mark API as degraded or down
                        api_health['jupiter']['status'] = API_STATUS_DOWN
                        api_health['jupiter']['consecutive_failures'] += 1
                
            except Exception as e:
                logger.error(f"Unexpected error discovering tokens with {api_name}: {str(e)}")
                # Store discovery failure
                discovery_history.append({
                    'timestamp': datetime.utcnow().isoformat(),
                    'source': api_name,
                    'tokens_found': 0,
                    'successful': False,
                    'error': str(e)
                })
                
        logger.warning("All APIs failed, returning empty token list")
        return []
        
    async def _discover_with_birdeye(self) -> List[Dict[str, Any]]:
        """
        Discover tokens using BirdEye API
        
        Returns:
            List of discovered tokens
        """
        if not self.birdeye:
            logger.warning("BirdEye API key not provided")
            return []
            
        # Try to get new tokens
        new_tokens = await self.birdeye.get_new_tokens()
        filtered_tokens = [t for t in new_tokens if self._is_valid_token(t)]
        
        if filtered_tokens:
            logger.info(f"Discovered {len(filtered_tokens)} tokens with BirdEye new tokens API")
            return filtered_tokens
            
        # If no new tokens, try hot pairs
        hot_pairs = await self.birdeye.get_hot_pairs()
        filtered_pairs = [p for p in hot_pairs if self._is_valid_token(p)]
        
        logger.info(f"Discovered {len(filtered_pairs)} tokens with BirdEye hot pairs API")
        return filtered_pairs
        
    async def _discover_with_dexscreener(self) -> List[Dict[str, Any]]:
        """
        Discover tokens using DexScreener API
        
        Returns:
            List of discovered tokens
        """
        pairs = await self.dexscreener.get_recent_pairs()
        
        # Filter and convert to standardized format
        tokens = []
        for pair in pairs:
            if self._filter_pair(pair):
                token_address = pair.get('baseToken', {}).get('address')
                if token_address:
                    # Convert from DexScreener format to standard format
                    tokens.append({
                        'address': token_address,
                        'name': pair.get('baseToken', {}).get('name', ''),
                        'symbol': pair.get('baseToken', {}).get('symbol', ''),
                        'price': float(pair.get('priceUsd') or 0),
                        'volume24h': float(pair.get('volume', {}).get('h24') or 0),
                        'liquidity': float(pair.get('liquidity', {}).get('usd') or 0),
                        'fdv': float(pair.get('fdv') or 0),
                        'source': 'dexscreener',
                        'pair_address': pair.get('pairAddress', ''),
                        'discovered_at': datetime.utcnow().isoformat()
                    })
        
        logger.info(f"Discovered {len(tokens)} tokens with DexScreener API")
        return tokens
        
    async def _discover_with_jupiter(self) -> List[Dict[str, Any]]:
        """
        Discover tokens using Jupiter API
        
        Returns:
            List of discovered tokens
        """
        tokens = await self.jupiter.discover_from_routes()
        logger.info(f"Discovered {len(tokens)} tokens with Jupiter API")
        return tokens
        
    def _is_valid_token(self, token: Dict[str, Any]) -> bool:
        """
        Check if a token meets our filtering criteria (BirdEye data format)
        
        Args:
            token: Token data from BirdEye API
            
        Returns:
            True if the token is valid, False otherwise
        """
        # Must have an address
        if not token.get('address'):
            return False
            
        # Must have a name and symbol
        if not token.get('name') or not token.get('symbol'):
            return False
            
        # Must have been created recently (within last 1 month)
        created_at = token.get('created_at')
        if created_at:
            try:
                created_at_dt = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                if (datetime.utcnow() - created_at_dt) > timedelta(days=30):
                    return False
            except (ValueError, TypeError):
                pass
                
        # Must have some minimum liquidity
        liquidity = token.get('liquidity', 0)
        if isinstance(liquidity, dict):
            liquidity = liquidity.get('usd', 0)
        if liquidity < 1000:  # $1000 minimum liquidity
            return False
            
        return True
        
    def _filter_pair(self, pair: Dict[str, Any]) -> bool:
        """
        Check if a trading pair meets our filtering criteria (DexScreener data format)
        
        Args:
            pair: Trading pair data from DexScreener API
            
        Returns:
            True if the pair is valid, False otherwise
        """
        # Must be on Solana
        if pair.get('chainId') != 'solana':
            return False
            
        # Must have a base token address
        if not pair.get('baseToken', {}).get('address'):
            return False
            
        # Must have a reasonable price
        price = float(pair.get('priceUsd') or 0)
        if price <= 0 or price > 1:  # Price should be between 0 and 1 for memecoins
            return False
            
        # Must have minimum liquidity
        liquidity = float(pair.get('liquidity', {}).get('usd') or 0)
        if liquidity < 1000:  # $1000 minimum liquidity
            return False
            
        # Must have some volume
        volume = float(pair.get('volume', {}).get('h24') or 0)
        if volume < 100:  # $100 minimum 24h volume
            return False
            
        return True

async def discover_tokens():
    """
    Run the token discovery process
    
    Returns:
        List of discovered tokens
    """
    discovery = ImprovedTokenDiscovery()
    try:
        return await discovery.discover_tokens()
    finally:
        await discovery.close()

def run_discovery():
    """Run token discovery and return results"""
    return asyncio.run(discover_tokens())

if __name__ == "__main__":
    tokens = run_discovery()
    print(f"Discovered {len(tokens)} tokens")
    for token in tokens[:10]:  # Print first 10 tokens
        print(f"  {token.get('symbol')} - {token.get('address')}")