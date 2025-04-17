"""
BirdEye Discovery Module

This module implements the token discovery functionality using the BirdEye API.
It fetches new token pairs from Solana DEXes and identifies potential memecoin tokens.
"""

import os
import time
import json
import logging
import asyncio
import aiohttp
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('discovery.log')
    ]
)
logger = logging.getLogger('birdeye_discovery')

# Constants
BIRDEYE_API_KEY = os.environ.get('BIRDEYE_API_KEY', 'f5abae078099498994db03fa3ecda585')
BIRDEYE_API_BASE_URL = 'https://api.birdeye.so'
RATE_LIMIT_CALLS = 60  # Max calls per minute
SAFETY_FACTOR = 0.9  # Use 90% of rate limit to be safe

# DEX pool identifiers on Solana
DEX_POOL_PROGRAMS = {
    "RAYDIUM": "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8",
    "ORCA": "9W959DqEETiGZocYWCQPaJ6sBmUzgfxXfqGeTEdp3aQP"
}

class RateLimiter:
    """Simple rate limiter to avoid hitting API limits"""
    
    def __init__(self, calls_per_minute: int, safety_factor: float = 0.9):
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

class BirdEyeAPIClient:
    """Client for interacting with the BirdEye API"""
    
    def __init__(self, api_key: str, base_url: str = BIRDEYE_API_BASE_URL):
        """
        Initialize the BirdEye API client
        
        Args:
            api_key: BirdEye API key
            base_url: BirdEye API base URL
        """
        self.api_key = api_key
        self.base_url = base_url
        self.rate_limiter = RateLimiter(RATE_LIMIT_CALLS, SAFETY_FACTOR)
        self.session = None
        
    async def _ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            self.session = aiohttp.ClientSession(headers={
                'X-API-KEY': self.api_key,
                'Accept': 'application/json'
            })
    
    async def _make_request(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Make a request to the BirdEye API
        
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
                        retry_delay = 5 * (retry_count + 1)
                        logger.warning(f"Rate limited by BirdEye API. Retrying in {retry_delay} seconds...")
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
    
    async def get_recently_added_pairs(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get recently added DEX pairs
        
        Args:
            limit: Maximum number of pairs to return
            
        Returns:
            List of recently added pairs
        """
        endpoint = '/v2/defi/recently_added_pairs'
        params = {
            'sort_by': 'timestamp',
            'sort_type': 'desc',
            'offset': 0,
            'limit': limit
        }
        
        try:
            response = await self._make_request(endpoint, params)
            return response.get('data', {}).get('items', [])
        except Exception as e:
            logger.error(f"Failed to get recently added pairs: {e}")
            return []

    async def get_token_info(self, token_address: str) -> Dict[str, Any]:
        """
        Get detailed information about a token
        
        Args:
            token_address: Solana token address
            
        Returns:
            Token information
        """
        endpoint = f'/v2/tokens/token_info'
        params = {
            'address': token_address
        }
        
        try:
            response = await self._make_request(endpoint, params)
            return response.get('data', {})
        except Exception as e:
            logger.error(f"Failed to get token info for {token_address}: {e}")
            return {}
    
    async def get_token_price(self, token_address: str) -> Dict[str, Any]:
        """
        Get current price information for a token
        
        Args:
            token_address: Solana token address
            
        Returns:
            Token price information
        """
        endpoint = f'/v2/tokens/price'
        params = {
            'address': token_address
        }
        
        try:
            response = await self._make_request(endpoint, params)
            return response.get('data', {})
        except Exception as e:
            logger.error(f"Failed to get token price for {token_address}: {e}")
            return {}
    
    async def get_token_market_info(self, token_address: str) -> Dict[str, Any]:
        """
        Get market information for a token
        
        Args:
            token_address: Solana token address
            
        Returns:
            Token market information
        """
        endpoint = f'/v2/tokens/market_info'
        params = {
            'address': token_address
        }
        
        try:
            response = await self._make_request(endpoint, params)
            return response.get('data', {})
        except Exception as e:
            logger.error(f"Failed to get market info for {token_address}: {e}")
            return {}
    
    async def get_token_holders(self, token_address: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get top holders for a token
        
        Args:
            token_address: Solana token address
            limit: Maximum number of holders to return
            
        Returns:
            List of token holders
        """
        endpoint = f'/v2/tokens/holders'
        params = {
            'address': token_address,
            'offset': 0,
            'limit': limit
        }
        
        try:
            response = await self._make_request(endpoint, params)
            return response.get('data', {}).get('items', [])
        except Exception as e:
            logger.error(f"Failed to get token holders for {token_address}: {e}")
            return []

class TokenDiscovery:
    """Main token discovery class that identifies new potential memecoin tokens"""
    
    def __init__(self, api_key: str = BIRDEYE_API_KEY):
        """
        Initialize the token discovery module
        
        Args:
            api_key: BirdEye API key
        """
        self.api_client = BirdEyeAPIClient(api_key)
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
        logger.info("Starting token discovery process")
        
        # Get recently added pairs
        pairs = await self.api_client.get_recently_added_pairs(limit=200)
        logger.info(f"Retrieved {len(pairs)} recently added pairs from BirdEye API")
        
        if not pairs:
            logger.warning("No pairs retrieved from BirdEye API")
            return []
        
        # Current time for age calculation
        current_time = datetime.now()
        
        # Track new token addresses
        new_token_addresses = set()
        
        # Process each pair
        for pair in pairs:
            # Skip already processed pairs
            if pair.get('pairAddress') in self.processed_pairs:
                continue
            
            # Add to processed pairs
            self.processed_pairs.add(pair.get('pairAddress'))
            
            # Check if the pair is new enough
            timestamp = pair.get('timestamp', 0) / 1000  # Convert to seconds
            pair_time = datetime.fromtimestamp(timestamp)
            pair_age = current_time - pair_time
            
            if pair_age > timedelta(hours=self.max_pair_age_hours):
                continue
            
            # Check if the pair has enough liquidity
            liquidity = pair.get('liquidity', 0)
            if liquidity < self.min_liquidity_usd or liquidity > self.max_liquidity_usd:
                continue
            
            # Get the token address (token0 or token1, prefer non-stable tokens)
            token0_address = pair.get('token0Address')
            token1_address = pair.get('token1Address')
            
            # Skip if both tokens are already discovered
            if token0_address in self.discovered_tokens and token1_address in self.discovered_tokens:
                continue
            
            # Check for stable coins and prefer non-stable token
            token0_symbol = pair.get('token0Symbol', '').upper()
            token1_symbol = pair.get('token1Symbol', '').upper()
            
            stable_coin_symbols = ['USDC', 'USDT', 'DAI', 'BUSD', 'UST', 'TUSD']
            
            if token0_symbol in stable_coin_symbols and token1_symbol not in stable_coin_symbols:
                # Token1 is the non-stable token
                if token1_address not in self.discovered_tokens:
                    new_token_addresses.add(token1_address)
            elif token1_symbol in stable_coin_symbols and token0_symbol not in stable_coin_symbols:
                # Token0 is the non-stable token
                if token0_address not in self.discovered_tokens:
                    new_token_addresses.add(token0_address)
            else:
                # Neither or both are stable coins, add both if not already discovered
                if token0_address not in self.discovered_tokens:
                    new_token_addresses.add(token0_address)
                if token1_address not in self.discovered_tokens:
                    new_token_addresses.add(token1_address)
        
        logger.info(f"Found {len(new_token_addresses)} potential new tokens")
        
        # Get detailed information for each new token
        discovered_tokens = []
        
        for token_address in new_token_addresses:
            # Get token info
            token_info = await self.api_client.get_token_info(token_address)
            if not token_info:
                continue
            
            # Get token price and market info
            token_price = await self.api_client.get_token_price(token_address)
            market_info = await self.api_client.get_token_market_info(token_address)
            
            # Skip tokens without proper market data
            market_cap = market_info.get('marketCap', 0)
            if market_cap < self.min_market_cap_usd or market_cap > self.max_market_cap_usd:
                continue
            
            volume_24h = market_info.get('volume', {}).get('h24', 0)
            if volume_24h < self.min_volume_24h_usd:
                continue
            
            # Get token holders
            holders = await self.api_client.get_token_holders(token_address)
            
            # Calculate concentration metrics
            total_holders = token_info.get('holder', 0)
            if total_holders == 0:
                continue
            
            top_holder_percentage = 0
            top_10_holders_percentage = 0
            
            if holders:
                top_holder = holders[0].get('owner', {}).get('amount', 0) if holders else 0
                total_supply = token_info.get('supply', 1)
                
                if total_supply > 0:
                    top_holder_percentage = (top_holder / total_supply) * 100
                    
                    # Calculate top 10 holders percentage
                    top_10_sum = sum(holder.get('owner', {}).get('amount', 0) for holder in holders[:10])
                    top_10_holders_percentage = (top_10_sum / total_supply) * 100
            
            # Skip tokens with high concentration
            if top_holder_percentage > 35:  # More than 35% held by top holder
                continue
            
            # Create token object with all information
            token = {
                "address": token_address,
                "name": token_info.get('name', 'Unknown'),
                "symbol": token_info.get('symbol', 'UNKNOWN'),
                "decimals": token_info.get('decimals', 0),
                "discovery_time": datetime.now().isoformat(),
                "discovery_source": "BirdEye API",
                "market_cap": market_cap,
                "price_usd": token_price.get('value', 0),
                "liquidity_usd": market_info.get('liquidity', 0),
                "volume_24h": volume_24h,
                "volume_7d": market_info.get('volume', {}).get('d7', 0),
                "volume_change_24h": market_info.get('volumeChange', {}).get('h24', 0),
                "holders_count": total_holders,
                "top_holder_percentage": top_holder_percentage,
                "top_10_holders_percentage": top_10_holders_percentage,
                "creation_time": datetime.fromtimestamp(token_info.get('createdTime', 0) / 1000).isoformat(),
                "creator_address": token_info.get('creator', ''),
                "mint_disabled": token_info.get('extension', {}).get('mintDisabled', False)
            }
            
            # Add to discovered tokens
            self.discovered_tokens.add(token_address)
            discovered_tokens.append(token)
            
            # Log discovery
            logger.info(f"Discovered new token: {token['symbol']} ({token['name']}) at {token['address']}")
            logger.info(f"  Market Cap: ${token['market_cap']:,.2f}, Liquidity: ${token['liquidity_usd']:,.2f}")
            logger.info(f"  Price: ${token['price_usd']:.10f}, Volume 24h: ${token['volume_24h']:,.2f}")
            logger.info(f"  Holders: {token['holders_count']}, Top Holder: {token['top_holder_percentage']:.2f}%")
        
        logger.info(f"Discovery complete. Found {len(discovered_tokens)} valid new tokens")
        return discovered_tokens
    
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
        with open('discovered_tokens.json', 'w') as f:
            json.dump(tokens, f, indent=2)
        
        print(f"Discovery complete. Found {len(tokens)} new tokens.")
        print(f"Results written to discovered_tokens.json")
    except Exception as e:
        logger.error(f"Error during token discovery: {e}")
    finally:
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())