"""
DexScreener Discovery Module

This module implements token discovery functionality using the DexScreener API.
It searches for new token pairs on Solana DEXes and identifies potential memecoin tokens.
"""

import os
import json
import time
import logging
import asyncio
import aiohttp
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('discovery.log')
    ]
)
logger = logging.getLogger('dexscreener_discovery')

# Constants
DEXSCREENER_API_BASE_URL = 'https://api.dexscreener.com'
RATE_LIMIT_CALLS = 20  # Estimated max calls per minute
SAFETY_FACTOR = 0.8  # Use 80% of rate limit to be safe

class RateLimiter:
    """Simple rate limiter to avoid hitting API limits"""
    
    def __init__(self, calls_per_minute: int, safety_factor: float = 0.8):
        """
        Initialize the rate limiter
        
        Args:
            calls_per_minute: Maximum API calls per minute
            safety_factor: Multiply rate limit by this factor to be extra safe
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

class DexScreenerAPIClient:
    """Client for interacting with the DexScreener API"""
    
    def __init__(self, base_url: str = DEXSCREENER_API_BASE_URL):
        """
        Initialize the DexScreener API client
        
        Args:
            base_url: DexScreener API base URL
        """
        self.base_url = base_url
        self.rate_limiter = RateLimiter(RATE_LIMIT_CALLS, SAFETY_FACTOR)
        self.session = None
        
    async def _ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            self.session = aiohttp.ClientSession(headers={
                'Accept': 'application/json'
            })
    
    async def _make_request(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Make a request to the DexScreener API
        
        Args:
            endpoint: API endpoint to call
            params: Query parameters for the request
            
        Returns:
            Response data as a dictionary
        """
        await self._ensure_session()
        await self.rate_limiter.wait_if_needed()
        
        url = f"{self.base_url}{endpoint}"
        max_retries = 3
        retry_count = 0
        
        while retry_count < max_retries:
            try:
                async with self.session.get(url, params=params) as response:
                    if response.status == 200:
                        return await response.json()
                    elif response.status == 429:  # Rate limited
                        retry_delay = 10 * (retry_count + 1)
                        logger.warning(f"Rate limited by DexScreener API. Retrying in {retry_delay} seconds...")
                        await asyncio.sleep(retry_delay)
                    else:
                        error_text = await response.text()
                        logger.error(f"API request failed with status {response.status}: {error_text}")
                        raise Exception(f"API request failed with status {response.status}: {error_text}")
            except Exception as e:
                if isinstance(e, aiohttp.ClientConnectorError):
                    logger.error(f"Connection error: {e}. Retrying in 5 seconds...")
                    await asyncio.sleep(5)
                else:
                    logger.error(f"Request error: {e}. Retrying in 5 seconds...")
                    await asyncio.sleep(5)
            
            retry_count += 1
            
        raise Exception("Max retries reached for API request")
    
    async def close(self):
        """Close the API client session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def search_pairs(self, query: str, chain: str = "solana") -> List[Dict[str, Any]]:
        """
        Search for pairs matching a query
        
        Args:
            query: Search query (e.g., "new", "meme", etc.)
            chain: Blockchain to search on
            
        Returns:
            List of matching pairs
        """
        # First try the search endpoint
        endpoint = '/latest/dex/search'
        params = {
            'q': query
        }
        
        try:
            response = await self._make_request(endpoint, params)
            # Filter to only include specified chain
            if 'pairs' in response and response['pairs']:
                filtered_pairs = [pair for pair in response['pairs'] if pair.get('chainId') == chain]
                if filtered_pairs:
                    return filtered_pairs
            
            # If search didn't work, try the trending pairs
            logger.info(f"Search didn't return pairs for {query}, trying trending...")
            trending_endpoint = '/latest/dex/trending'
            trending_response = await self._make_request(trending_endpoint)
            
            if 'pairs' in trending_response and trending_response['pairs']:
                return [pair for pair in trending_response['pairs'] if pair.get('chainId') == chain]
            
            return []
        except Exception as e:
            logger.error(f"Failed to search pairs: {e}")
            # Try the trending endpoint as fallback
            try:
                logger.info("Trying trending endpoint as fallback...")
                trending_endpoint = '/latest/dex/trending'
                trending_response = await self._make_request(trending_endpoint)
                
                if 'pairs' in trending_response and trending_response['pairs']:
                    return [pair for pair in trending_response['pairs'] if pair.get('chainId') == chain]
                
                return []
            except Exception as backup_error:
                logger.error(f"Failed to get trending pairs: {backup_error}")
                return []
    
    async def get_pair_info(self, pair_address: str, chain: str = "solana") -> Dict[str, Any]:
        """
        Get detailed information about a pair
        
        Args:
            pair_address: DEX pair address
            chain: Blockchain to search on
            
        Returns:
            Pair information
        """
        endpoint = f'/latest/dex/pairs/{chain}/{pair_address}'
        
        try:
            response = await self._make_request(endpoint)
            if 'pair' in response:
                return response['pair']
            return {}
        except Exception as e:
            logger.error(f"Failed to get pair info for {pair_address}: {e}")
            return {}
    
    async def search_newest_pairs(self, chain: str = "solana") -> List[Dict[str, Any]]:
        """
        Search for newest pairs on the specified chain
        
        Args:
            chain: Blockchain to search on
            
        Returns:
            List of newest pairs
        """
        # Searching for "newest" or time-based keywords can help find newly listed tokens
        keywords = ["newest", "new", "recent", "today"]
        all_pairs = []
        
        for keyword in keywords:
            pairs = await self.search_pairs(keyword, chain)
            all_pairs.extend(pairs)
            
        # Remove duplicates by pair address
        unique_pairs = {}
        for pair in all_pairs:
            if pair.get('pairAddress') not in unique_pairs:
                unique_pairs[pair.get('pairAddress')] = pair
        
        return list(unique_pairs.values())

class TokenDiscovery:
    """Main token discovery class that identifies new potential memecoin tokens using DexScreener"""
    
    def __init__(self):
        """
        Initialize the token discovery module
        """
        self.api_client = DexScreenerAPIClient()
        self.discovered_tokens = set()
        self.processed_pairs = set()
        
        # Configuration
        self.min_liquidity_usd = 25000  # Minimum liquidity in USD
        self.max_liquidity_usd = 300000  # Maximum liquidity in USD
        self.min_market_cap_usd = 25000  # Minimum market cap in USD
        self.max_market_cap_usd = 5000000  # Maximum market cap in USD
        self.min_volume_24h_usd = 50000  # Minimum 24h volume in USD
        self.max_pair_age_hours = 48  # Maximum age of the pair in hours
    
    async def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover new potential memecoin tokens
        
        Returns:
            List of discovered tokens with detailed information
        """
        logger.info("Starting token discovery process with DexScreener")
        
        # Get recently added pairs
        pairs = await self.api_client.search_newest_pairs()
        logger.info(f"Retrieved {len(pairs)} pairs from DexScreener API")
        
        if not pairs:
            logger.warning("No pairs retrieved from DexScreener API")
            return []
        
        # Current time for age calculation
        current_time = datetime.now()
        
        # Track new token addresses
        new_token_addresses = []
        
        # Process each pair
        for pair in pairs:
            # Skip already processed pairs
            if pair.get('pairAddress') in self.processed_pairs:
                continue
            
            # Add to processed pairs
            self.processed_pairs.add(pair.get('pairAddress'))
            
            # Check if the pair has enough liquidity
            liquidity = pair.get('liquidity', {}).get('usd', 0)
            if liquidity < self.min_liquidity_usd or liquidity > self.max_liquidity_usd:
                continue
            
            # Check if the pair is new enough
            # DexScreener often doesn't provide creation time, so we'll check by pair URL
            pair_data = await self.api_client.get_pair_info(pair.get('pairAddress'))
            
            # Skip if we couldn't get detailed pair info
            if not pair_data:
                continue
            
            # Check volume
            volume_24h = pair_data.get('volume', {}).get('h24', 0)
            if volume_24h < self.min_volume_24h_usd:
                continue
            
            # Extract token information (non-stablecoin token)
            base_token = pair_data.get('baseToken', {})
            quote_token = pair_data.get('quoteToken', {})
            
            # Check if quote token is a stablecoin
            quote_symbol = quote_token.get('symbol', '').upper()
            stablecoin_symbols = ['USDC', 'USDT', 'DAI', 'BUSD', 'UST', 'TUSD']
            
            # Choose the non-stablecoin token
            token = None
            if quote_symbol in stablecoin_symbols:
                token = base_token
            elif base_token.get('symbol', '').upper() in stablecoin_symbols:
                token = quote_token
            else:
                # If neither is a stablecoin, choose the base token
                token = base_token
            
            # Skip if token already discovered
            token_address = token.get('address')
            if token_address in self.discovered_tokens:
                continue
            
            # Calculate market cap if available
            price_usd = pair_data.get('priceUsd', 0)
            # Note: DexScreener doesn't always provide supply data, so market cap may be estimated
            
            # Create token object with available information
            token_data = {
                "address": token_address,
                "name": token.get('name', 'Unknown'),
                "symbol": token.get('symbol', 'UNKNOWN'),
                "discovery_time": datetime.now().isoformat(),
                "discovery_source": "DexScreener API",
                "price_usd": price_usd,
                "liquidity_usd": liquidity,
                "volume_24h": volume_24h,
                "pair_address": pair.get('pairAddress'),
                "dex_id": pair_data.get('dexId'),
                "url": pair_data.get('url')
            }
            
            # Add to discovered tokens
            self.discovered_tokens.add(token_address)
            new_token_addresses.append(token_data)
            
            # Log discovery
            logger.info(f"Discovered new token: {token_data['symbol']} ({token_data['name']}) at {token_data['address']}")
            logger.info(f"  Price: ${token_data['price_usd']:.10f}, Liquidity: ${token_data['liquidity_usd']:,.2f}")
            logger.info(f"  Volume 24h: ${token_data['volume_24h']:,.2f}, Pair: {token_data['pair_address']}")
        
        logger.info(f"Discovery complete. Found {len(new_token_addresses)} valid new tokens")
        return new_token_addresses
    
    async def close(self):
        """Close the discovery module and cleanup resources"""
        await self.api_client.close()

async def main():
    """Main function to run the token discovery process"""
    discovery = TokenDiscovery()
    
    try:
        # Discover tokens
        tokens = await discovery.discover_tokens()
        
        # Write results to file
        with open('discovered_tokens_dexscreener.json', 'w') as f:
            json.dump(tokens, f, indent=2)
        
        print(f"Discovery complete. Found {len(tokens)} new tokens.")
        print(f"Results written to discovered_tokens_dexscreener.json")
    except Exception as e:
        logger.error(f"Error during token discovery: {e}")
    finally:
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())