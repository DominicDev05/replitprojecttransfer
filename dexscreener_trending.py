"""
DexScreener Trending API Handler

This module correctly implements access to the DexScreener trending API endpoint
with proper headers and error handling to avoid 403 Forbidden errors.
"""

import asyncio
import logging
import time
import random
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import aiohttp for async requests
try:
    import aiohttp
except ImportError:
    logger.error("aiohttp not found. Please install it with 'pip install aiohttp'")
    raise

class TrendingFetcher:
    """Class to handle DexScreener trending token fetching"""
    
    # The correct trending endpoint URL
    TRENDING_URL = "https://api.dexscreener.com/latest/dex/trending"
    
    def __init__(self, chain="solana", max_retries=5, base_delay=2):
        """
        Initialize the trending fetcher
        
        Parameters:
        - chain: Blockchain to fetch trending tokens for (default: solana)
        - max_retries: Maximum number of retries for API calls
        - base_delay: Base delay for exponential backoff (seconds)
        """
        self.chain = chain
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.session = None
        self.last_call_time = 0
        self.min_call_interval = 2.0  # seconds between calls to prevent rate limiting
    
    async def _ensure_session(self):
        """Ensure an aiohttp session exists"""
        if self.session is None:
            self.session = aiohttp.ClientSession()
    
    async def _wait_for_rate_limit(self):
        """Wait if needed to respect rate limits"""
        now = time.time()
        elapsed = now - self.last_call_time
        
        if elapsed < self.min_call_interval:
            wait_time = self.min_call_interval - elapsed + random.uniform(0.1, 0.5)  # Add some jitter
            logger.debug(f"Rate limiting: waiting {wait_time:.2f}s")
            await asyncio.sleep(wait_time)
        
        self.last_call_time = time.time()
    
    async def close(self):
        """Close the session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def get_trending_pairs(self) -> List[Dict[str, Any]]:
        """
        Get trending pairs from DexScreener
        
        Returns:
        - List of trending pairs
        """
        await self._ensure_session()
        await self._wait_for_rate_limit()
        
        params = {"chain": self.chain}
        
        # Browser-like headers to avoid 403 errors
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://dexscreener.com/",
            "Origin": "https://dexscreener.com"
        }
        
        for attempt in range(self.max_retries):
            try:
                async with self.session.get(self.TRENDING_URL, params=params, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        pairs = data.get("pairs", [])
                        
                        # Filter to only include the specified chain
                        chain_pairs = [p for p in pairs if p.get("chainId") == self.chain]
                        
                        logger.info(f"Successfully fetched {len(chain_pairs)} trending {self.chain} pairs")
                        return chain_pairs
                    
                    elif response.status == 429:  # Rate limited
                        wait_time = self.base_delay * (2 ** attempt)  # Exponential backoff
                        logger.warning(f"Rate limited by DexScreener API. Retrying in {wait_time} seconds...")
                        await asyncio.sleep(wait_time)
                    
                    elif response.status == 403:  # Forbidden
                        logger.warning("Received 403 Forbidden from DexScreener trending API")
                        # Try with different headers next time
                        headers["User-Agent"] = f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/{110 + random.randint(1, 20)}.0.0.0"
                        wait_time = self.base_delay * (2 ** attempt)
                        await asyncio.sleep(wait_time)
                    
                    else:
                        logger.error(f"Error fetching trending pairs: HTTP {response.status}")
                        error_text = await response.text()
                        logger.error(f"Response: {error_text[:200]}")
                        
                        # Wait before retry
                        wait_time = self.base_delay * (2 ** attempt)
                        await asyncio.sleep(wait_time)
            
            except Exception as e:
                logger.error(f"Exception fetching trending pairs: {str(e)}")
                
                # Wait before retry
                wait_time = self.base_delay * (2 ** attempt)
                await asyncio.sleep(wait_time)
        
        logger.error("Failed to fetch trending pairs after all retries")
        return []
    
    async def get_dex_pairs(self, dex_id: str, sort="volume24h", 
                          order="desc", page=1, per_page=20) -> List[Dict[str, Any]]:
        """
        Get pairs from a specific DEX
        
        Parameters:
        - dex_id: ID of the DEX (e.g., "raydium", "orca")
        - sort: Field to sort by
        - order: Sort order (asc or desc)
        - page: Page number
        - per_page: Results per page
        
        Returns:
        - List of pairs
        """
        await self._ensure_session()
        await self._wait_for_rate_limit()
        
        url = f"https://api.dexscreener.com/latest/dex/dexes/{dex_id}/pairs"
        params = {
            "chain": self.chain,
            "sort": sort,
            "order": order,
            "page": str(page),
            "perPage": str(per_page)
        }
        
        # Browser-like headers to avoid 403 errors
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://dexscreener.com/",
            "Origin": "https://dexscreener.com"
        }
        
        for attempt in range(self.max_retries):
            try:
                async with self.session.get(url, params=params, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        pairs = data.get("pairs", [])
                        logger.info(f"Successfully fetched {len(pairs)} pairs from {dex_id}")
                        return pairs
                    
                    elif response.status == 429:  # Rate limited
                        wait_time = self.base_delay * (2 ** attempt)  # Exponential backoff
                        logger.warning(f"Rate limited by DexScreener API. Retrying in {wait_time} seconds...")
                        await asyncio.sleep(wait_time)
                    
                    elif response.status == 403:  # Forbidden
                        logger.warning(f"Received 403 Forbidden from DexScreener for DEX {dex_id}")
                        # Try with different headers next time
                        headers["User-Agent"] = f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/{110 + random.randint(1, 20)}.0.0.0"
                        wait_time = self.base_delay * (2 ** attempt)
                        await asyncio.sleep(wait_time)
                    
                    else:
                        logger.error(f"Error fetching pairs from {dex_id}: HTTP {response.status}")
                        error_text = await response.text()
                        logger.error(f"Response: {error_text[:200]}")
                        
                        # Wait before retry
                        wait_time = self.base_delay * (2 ** attempt)
                        await asyncio.sleep(wait_time)
            
            except Exception as e:
                logger.error(f"Exception fetching pairs from {dex_id}: {str(e)}")
                
                # Wait before retry
                wait_time = self.base_delay * (2 ** attempt)
                await asyncio.sleep(wait_time)
        
        logger.error(f"Failed to fetch pairs from {dex_id} after all retries")
        return []
    
    async def get_all_trending_dex_pairs(self) -> List[Dict[str, Any]]:
        """
        Get trending pairs by combining trending endpoint and top DEXes
        
        Returns:
        - List of trending pairs
        """
        all_pairs = []
        
        # First try the trending endpoint
        trending_pairs = await self.get_trending_pairs()
        if trending_pairs:
            all_pairs.extend(trending_pairs)
            logger.info(f"Added {len(trending_pairs)} pairs from trending endpoint")
        
        # If trending didn't work well, add pairs from popular DEXes as a fallback
        if len(all_pairs) < 10:
            popular_dexes = ["raydium", "orca", "jupiter", "meteora"]
            
            for dex in popular_dexes:
                dex_pairs = await self.get_dex_pairs(dex, sort="volume24h", per_page=10)
                if dex_pairs:
                    all_pairs.extend(dex_pairs)
                    logger.info(f"Added {len(dex_pairs)} pairs from {dex}")
        
        # Remove duplicates
        unique_pairs = {}
        for pair in all_pairs:
            pair_address = pair.get("pairAddress")
            if pair_address and pair_address not in unique_pairs:
                unique_pairs[pair_address] = pair
        
        # Convert to list and sort by volume (highest first)
        result = list(unique_pairs.values())
        result.sort(
            key=lambda x: float(x.get("volume", {}).get("h24", 0) or 0), 
            reverse=True
        )
        
        logger.info(f"Total unique trending pairs: {len(result)}")
        return result


async def test_trending():
    """Test function to verify the trending fetcher works"""
    fetcher = TrendingFetcher(chain="solana")
    
    # Get trending pairs
    pairs = await fetcher.get_all_trending_dex_pairs()
    
    # Print results
    print(f"Found {len(pairs)} trending pairs")
    for i, pair in enumerate(pairs[:5]):  # Show top 5
        base_token = pair.get("baseToken", {})
        quote_token = pair.get("quoteToken", {})
        print(f"{i+1}. {base_token.get('symbol')}/{quote_token.get('symbol')}")
        print(f"   DEX: {pair.get('dexId')}")
        print(f"   Price: ${pair.get('priceUsd', 'N/A')}")
        print(f"   24h Volume: ${pair.get('volume', {}).get('h24', 'N/A')}")
        print(f"   Liquidity: ${pair.get('liquidity', {}).get('usd', 'N/A')}")
        print()
    
    # Clean up
    await fetcher.close()


if __name__ == "__main__":
    asyncio.run(test_trending())