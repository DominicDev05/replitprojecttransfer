"""
DexScreener Token Discovery Module

This module implements token discovery functionality using the DexScreener API.
It uses the search API to find new and trending memecoin tokens on Solana.
"""

import os
import json
import time
import logging
import asyncio
import aiohttp
import random
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Set

# Import dynamic search term generator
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
logger = logging.getLogger('dexscreener_discovery')

# Constants
DEXSCREENER_BASE_URL = 'https://api.dexscreener.com/latest/dex'
RATE_LIMIT_CALLS = 30  # Estimated max calls per minute
SAFETY_FACTOR = 0.95  # Use 95% of rate limit (increased from 80% for better performance)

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

# Common token addresses (SOL, USDC, etc.) to filter out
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

class DexScreenerAPIClient:
    """Client for interacting with the DexScreener API"""
    
    def __init__(self, base_url: str = DEXSCREENER_BASE_URL):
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
                        return {}
            except Exception as e:
                if isinstance(e, aiohttp.ClientConnectorError):
                    logger.error(f"Connection error: {e}. Retrying in 5 seconds...")
                    await asyncio.sleep(5)
                else:
                    logger.error(f"Request error: {e}. Retrying in 5 seconds...")
                    await asyncio.sleep(5)
            
            retry_count += 1
            
        logger.error("Max retries reached for API request")
        return {}
    
    async def close(self):
        """Close the API client session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def search(self, query: str) -> List[Dict[str, Any]]:
        """
        Search for tokens by query
        
        Args:
            query: Search query (token name, symbol, etc.)
            
        Returns:
            List of matching tokens/pairs
        """
        endpoint = '/search'
        params = {
            'q': query
        }
        
        try:
            result = await self._make_request(endpoint, params)
            
            if result and 'pairs' in result:
                # Filter to only Solana tokens
                solana_pairs = [p for p in result['pairs'] if p.get('chainId') == 'solana']
                return solana_pairs
            
            return []
        except Exception as e:
            logger.error(f"Error searching for tokens with query '{query}': {e}")
            return []

class TokenDiscovery:
    """Main token discovery class that identifies new potential memecoin tokens using DexScreener"""
    
    def __init__(self):
        """
        Initialize the token discovery module
        """
        self.api_client = DexScreenerAPIClient()
        self.discovered_tokens = set()
        self.search_term_generator = DynamicSearchTermGenerator()
        
        # Configuration
        self.min_liquidity_usd = 25000  # Minimum liquidity in USD
        self.max_liquidity_usd = 300000  # Maximum liquidity in USD
        self.min_market_cap_usd = 25000  # Minimum market cap in USD
        self.max_market_cap_usd = 5000000  # Maximum market cap in USD
        self.min_volume_24h_usd = 50000  # Minimum 24h volume in USD
        self.max_pair_age_hours = 48  # Maximum age of the pair in hours
    
    async def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover new potential memecoin tokens using parallel processing
        
        Returns:
            List of discovered tokens with detailed information
        """
        logger.info("Starting parallel token discovery process with DexScreener")
        
        # Initialize result containers
        all_tokens = []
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
        logger.info(f"Processing {len(selected_terms)} search terms in parallel")
        
        async def process_search_term(term):
            """Process a single search term and return discovered tokens"""
            nonlocal known_addresses
            term_tokens = []
            
            logger.info(f"Searching for '{term}' tokens")
            pairs = await self.api_client.search(term)
            
            if not pairs:
                logger.warning(f"No results for search term '{term}'")
                return []
            
            logger.info(f"Found {len(pairs)} pairs for term '{term}'")
            
            for pair in pairs:
                # Apply filtering criteria
                if not self._filter_pair(pair):
                    continue
                
                # Extract token data (focusing on the base token, which is usually the memecoin)
                base_token = pair.get('baseToken', {})
                address = base_token.get('address')
                
                # Skip invalid or already known tokens
                async with lock:
                    if not address or address in known_addresses:
                        continue
                    known_addresses.add(address)
                
                # Create token data structure
                token_data = {
                    'address': address,
                    'name': base_token.get('name'),
                    'symbol': base_token.get('symbol'),
                    'dex': pair.get('dexId'),
                    'pair_address': pair.get('pairAddress'),
                    'quote_token': pair.get('quoteToken', {}).get('symbol'),
                    'price_usd': pair.get('priceUsd'),
                    'price_native': pair.get('priceNative'),
                    'liquidity': {
                        'usd': pair.get('liquidity', {}).get('usd'),
                    },
                    'volume': {
                        '24h': pair.get('volume', {}).get('h24'),
                    },
                    'price_change': {
                        '1h': pair.get('priceChange', {}).get('h1'),
                        '6h': pair.get('priceChange', {}).get('h6'),
                        '24h': pair.get('priceChange', {}).get('h24'),
                    },
                    'fdv': pair.get('fdv'),
                    'market_cap': pair.get('marketCap'),
                    'created_at': pair.get('pairCreatedAt'),
                    'updated_at': datetime.now().isoformat(),
                    'discovery_method': f"dexscreener_search_{term}"
                }
                
                term_tokens.append(token_data)
                async with lock:
                    self.discovered_tokens.add(address)
                
                logger.info(f"Discovered token: {base_token.get('name')} ({base_token.get('symbol')}) at {address}")
                logger.info(f"  Price: ${pair.get('priceUsd')}, 24h Volume: ${pair.get('volume', {}).get('h24')}")
            
            return term_tokens
        
        # Create tasks for parallel processing
        tasks = [process_search_term(term) for term in selected_terms]
        
        # Wait for all tasks to complete
        results = await asyncio.gather(*tasks)
        
        # Combine results
        for tokens in results:
            all_tokens.extend(tokens)
        
        logger.info(f"Parallel discovery complete. Found {len(all_tokens)} tokens")
        return all_tokens
    
    def _filter_pair(self, pair: Dict[str, Any]) -> bool:
        """
        Check if a pair meets our filtering criteria
        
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
        if liquidity_usd and not (self.min_liquidity_usd <= liquidity_usd <= self.max_liquidity_usd):
            return False
        
        # Check volume
        volume_24h = pair.get('volume', {}).get('h24')
        if volume_24h and volume_24h < self.min_volume_24h_usd:
            return False
        
        # Check pair age
        pair_created_at = pair.get('pairCreatedAt')
        if pair_created_at:
            try:
                created_at = datetime.fromtimestamp(pair_created_at / 1000)
                age_hours = (datetime.now() - created_at).total_seconds() / 3600
                if age_hours > self.max_pair_age_hours:
                    return False
            except Exception:
                pass
        
        return True
    
    async def close(self):
        """Close the discovery module and cleanup resources"""
        await self.api_client.close()
        await self.search_term_generator.close()

async def get_dexscreener_tokens() -> List[Dict[str, Any]]:
    """
    Get tokens from DexScreener for use in alternative data sources
    
    Returns:
        List of token data from DexScreener
    """
    logger.info("Getting tokens from DexScreener")
    try:
        discovery = TokenDiscovery()
        tokens = await discovery.discover_tokens()
        await discovery.close()
        logger.info(f"Got {len(tokens)} tokens from DexScreener")
        return tokens
    except Exception as e:
        logger.error(f"Error getting tokens from DexScreener: {e}")
        return []

async def main():
    """Main function to run the token discovery process"""
    discovery = TokenDiscovery()
    
    try:
        from app import app
        from db_integration import start_discovery_run, save_tokens, complete_discovery_run
        
        # Start a discovery run for tracking
        with app.app_context():
            # Start discovery run
            discovery_run = start_discovery_run("dexscreener")
            run_id = discovery_run.id if discovery_run else None
            
            # Discover tokens
            tokens = await discovery.discover_tokens()
            
            if tokens:
                # Save to database
                saved_count = save_tokens(tokens, "dexscreener")
                
                # Write results to file for backup
                with open('discovered_tokens_dexscreener.json', 'w') as f:
                    json.dump(tokens, f, indent=2)
                
                print(f"Discovery complete. Found {len(tokens)} new tokens.")
                print(f"Saved {saved_count} tokens to database.")
                print(f"Results also written to discovered_tokens_dexscreener.json")
                
                # Complete the discovery run
                if run_id:
                    complete_discovery_run(run_id, len(tokens), saved_count)
            else:
                logger.warning("No tokens discovered.")
                if run_id:
                    complete_discovery_run(run_id, 0, 0, "No tokens found")
    except ImportError:
        # Database integration not available, save to file only
        logger.warning("Database integration not available. Saving to file only.")
        tokens = await discovery.discover_tokens()
        
        if tokens:
            # Write results to file
            with open('discovered_tokens_dexscreener.json', 'w') as f:
                json.dump(tokens, f, indent=2)
            
            print(f"Discovery complete. Found {len(tokens)} new tokens.")
            print(f"Results written to discovered_tokens_dexscreener.json")
        else:
            logger.warning("No tokens discovered.")
    except Exception as e:
        logger.error(f"Error during token discovery: {e}")
    finally:
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())