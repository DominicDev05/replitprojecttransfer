"""
Jupiter Token Discovery Module

This module implements token discovery functionality using the Jupiter API.
It uses Jupiter's available endpoints to gather new token data from Solana.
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
logger = logging.getLogger('jupiter_discovery')

# Constants
JUPITER_V6_URL = 'https://quote-api.jup.ag/v6'
RATE_LIMIT_CALLS = 20  # Estimated max calls per minute
SAFETY_FACTOR = 0.8  # Use 80% of rate limit to be safe

# Common token addresses (SOL, USDC, etc.)
COMMON_TOKENS = {
    'SOL': 'So11111111111111111111111111111111111111112',
    'USDC': 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v',
    'USDT': 'Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB',
    'BONK': 'DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263',
}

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

class JupiterAPIClient:
    """Client for interacting with the Jupiter API"""
    
    def __init__(self, base_url: str = JUPITER_V6_URL):
        """
        Initialize the Jupiter API client
        
        Args:
            base_url: Jupiter API base URL
        """
        self.base_url = base_url
        self.rate_limiter = RateLimiter(RATE_LIMIT_CALLS, SAFETY_FACTOR)
        self.session = None
        self.known_tokens = set()
        
    async def _ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            self.session = aiohttp.ClientSession(headers={
                'Accept': 'application/json'
            })
    
    async def _make_request(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Make a request to the Jupiter API
        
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
                        logger.warning(f"Rate limited by Jupiter API. Retrying in {retry_delay} seconds...")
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
    
    async def get_token_list(self) -> List[Dict[str, Any]]:
        """
        Get a list of tokens from Jupiter's swap routes
        
        This method probes Jupiter's swap routes by testing swaps with common tokens
        
        Returns:
            List of discovered tokens
        """
        # Start with common tokens we know
        discovered_tokens = []
        self.known_tokens = set(COMMON_TOKENS.values())
        
        # Discover tokens by checking swap routes between common tokens
        for base_name, base_address in COMMON_TOKENS.items():
            for quote_name, quote_address in COMMON_TOKENS.items():
                if base_name == quote_name:
                    continue
                
                logger.info(f"Probing swap route: {base_name} -> {quote_name}")
                
                # Use the quote endpoint to find tokens on this route
                swap_data = await self.get_swap_quote(base_address, quote_address)
                if not swap_data:
                    continue
                
                # Extract tokens from the routes
                for route in swap_data.get('routesInfos', []):
                    for leg in route.get('legs', []):
                        # Check source token
                        source_token = leg.get('source')
                        if source_token and source_token not in self.known_tokens:
                            self.known_tokens.add(source_token)
                            discovered_tokens.append({
                                'address': source_token,
                                'discovered_from': f"{base_name}-{quote_name} route"
                            })
                        
                        # Check destination token
                        destination_token = leg.get('destination')
                        if destination_token and destination_token not in self.known_tokens:
                            self.known_tokens.add(destination_token)
                            discovered_tokens.append({
                                'address': destination_token,
                                'discovered_from': f"{base_name}-{quote_name} route"
                            })
        
        return discovered_tokens
        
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
        
        try:
            return await self._make_request(endpoint, params)
        except Exception as e:
            logger.error(f"Failed to get swap quote for {input_mint} -> {output_mint}: {e}")
            return {}
    
    async def get_route_map(self) -> Dict[str, Any]:
        """
        Get the Jupiter route map
        
        Returns:
            Route map data
        """
        endpoint = '/route-map'
        
        try:
            return await self._make_request(endpoint)
        except Exception as e:
            logger.error(f"Failed to get route map: {e}")
            return {}

class TokenDiscovery:
    """Main token discovery class that identifies new potential memecoin tokens using Jupiter"""
    
    def __init__(self):
        """
        Initialize the token discovery module
        """
        self.api_client = JupiterAPIClient()
        self.discovered_tokens = set()
        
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
        logger.info("Starting token discovery process with Jupiter")
        
        # Discover tokens directly by analyzing swap quotes
        new_tokens = []
        discovered_mints = set(COMMON_TOKENS.values())
        
        # Try swaps between common tokens to discover routes and tokens
        for base_name, base_address in COMMON_TOKENS.items():
            for quote_name, quote_address in COMMON_TOKENS.items():
                if base_name == quote_name:
                    continue
                
                logger.info(f"Analyzing swap route: {base_name} -> {quote_name}")
                
                # Get swap quote
                swap_data = await self.api_client.get_swap_quote(base_address, quote_address)
                
                if not swap_data:
                    logger.warning(f"No swap data for {base_name} -> {quote_name}")
                    continue
                
                # Extract token information from routes
                if 'routesInfos' in swap_data:
                    for i, route in enumerate(swap_data['routesInfos']):
                        logger.info(f"Analyzing route {i+1}/{len(swap_data['routesInfos'])}")
                        
                        # Check all legs of the route for tokens
                        if 'legs' in route:
                            for leg in route['legs']:
                                # Extract tokens from the leg
                                for token_field in ['source', 'destination']:
                                    token_address = leg.get(token_field)
                                    
                                    if token_address and token_address not in discovered_mints:
                                        discovered_mints.add(token_address)
                                        
                                        # Collect token data
                                        token_data = {
                                            "address": token_address,
                                            "discovery_time": datetime.now().isoformat(),
                                            "discovery_source": "Jupiter Swap Quote API",
                                            "discovered_from": f"{base_name}-{quote_name} swap",
                                            "amm_label": leg.get('amm', {}).get('label', 'Unknown'),
                                            "in_route": i+1
                                        }
                                        
                                        new_tokens.append(token_data)
                                        self.discovered_tokens.add(token_address)
                                        
                                        # Log discovery
                                        logger.info(f"Discovered new token at {token_address}")
                                        logger.info(f"  From: {base_name}-{quote_name} swap, AMM: {leg.get('amm', {}).get('label', 'Unknown')}")
        
        logger.info(f"Discovery complete. Found {len(new_tokens)} new tokens")
        return new_tokens
    
    async def close(self):
        """Close the discovery module and cleanup resources"""
        await self.api_client.close()

async def main():
    """Main function to run the token discovery process"""
    discovery = TokenDiscovery()
    
    try:
        # Discover tokens
        tokens = await discovery.discover_tokens()
        
        if tokens:
            # Write results to file
            with open('discovered_tokens_jupiter.json', 'w') as f:
                json.dump(tokens, f, indent=2)
            
            print(f"Discovery complete. Found {len(tokens)} new tokens.")
            print(f"Results written to discovered_tokens_jupiter.json")
        else:
            logger.warning("No tokens discovered.")
    except Exception as e:
        logger.error(f"Error during token discovery: {e}")
    finally:
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())