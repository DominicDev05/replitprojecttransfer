"""
Enhanced DexScreener Trending API Handler

This module contains an improved implementation for accessing the DexScreener trending API,
with detailed headers and robust error handling to overcome the 403 Forbidden issues.
"""

import asyncio
import logging
import time
import random
import json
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

class EnhancedTrendingFetcher:
    """Improved class to handle DexScreener trending token fetching"""
    
    # The correct trending endpoint URL
    TRENDING_URL = "https://api.dexscreener.com/latest/dex/trending"
    
    # Alternative endpoints (in case trending doesn't work)
    TOKENS_URL = "https://api.dexscreener.com/latest/dex/tokens/solana"
    SEARCH_URL = "https://api.dexscreener.com/latest/dex/search"
    PAIRS_URL = "https://api.dexscreener.com/latest/dex/tokens/solana" # Kept for backward compatibility
    
    # Known working DEXes for Solana
    SOLANA_DEXES = ["raydium", "orca", "phoenixdex", "meteora", "tensor", "dooar", "lifinity"]
    
    def __init__(self, chain="solana", max_retries=7, base_delay=2):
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
        
        # Storage for browser-like headers
        self._headers_variants = self._generate_header_variants()
        self._current_header_idx = 0
    
    def _generate_header_variants(self):
        """Generate multiple browser-like header variants to rotate through"""
        variants = []
        
        # Chrome on Windows
        variants.append({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Referer": "https://dexscreener.com/solana",
            "Origin": "https://dexscreener.com",
            "Connection": "keep-alive",
            "Cache-Control": "max-age=0",
            "sec-ch-ua": '"Google Chrome";v="120", "Chromium";v="120", "Not=A?Brand";v="24"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-site"
        })
        
        # Chrome on Mac
        variants.append({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Referer": "https://dexscreener.com/solana",
            "Origin": "https://dexscreener.com",
            "Connection": "keep-alive",
            "Cache-Control": "max-age=0",
            "sec-ch-ua": '"Google Chrome";v="120", "Chromium";v="120", "Not=A?Brand";v="24"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"macOS"',
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-site"
        })
        
        # Firefox on Windows
        variants.append({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate, br",
            "Referer": "https://dexscreener.com/solana",
            "Origin": "https://dexscreener.com",
            "Connection": "keep-alive",
            "DNT": "1",
            "Upgrade-Insecure-Requests": "1"
        })
        
        # Safari on macOS
        variants.append({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.4 Safari/605.1.15",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Referer": "https://dexscreener.com/solana",
            "Origin": "https://dexscreener.com",
            "Connection": "keep-alive"
        })
        
        return variants
    
    def _get_next_headers(self):
        """Get the next set of headers to try"""
        headers = self._headers_variants[self._current_header_idx]
        self._current_header_idx = (self._current_header_idx + 1) % len(self._headers_variants)
        return headers
    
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
        Get trending pairs from DexScreener with improved error handling
        
        Returns:
        - List of trending pairs
        """
        await self._ensure_session()
        await self._wait_for_rate_limit()
        
        params = {"chain": self.chain}
        
        for attempt in range(self.max_retries):
            # Get a fresh set of headers for each attempt
            headers = self._get_next_headers()
            
            try:
                async with self.session.get(self.TRENDING_URL, params=params, headers=headers) as response:
                    if response.status == 200:
                        try:
                            data = await response.json()
                            pairs = data.get("pairs", [])
                            
                            # Filter to only include the specified chain
                            chain_pairs = [p for p in pairs if p.get("chainId") == self.chain]
                            
                            logger.info(f"Successfully fetched {len(chain_pairs)} trending {self.chain} pairs")
                            return chain_pairs
                        except Exception as e:
                            logger.error(f"Error parsing JSON from trending response: {str(e)}")
                            # Try to read the raw response to debug
                            try:
                                text = await response.text()
                                logger.error(f"Raw response (first 200 chars): {text[:200]}")
                            except:
                                pass
                    
                    elif response.status == 403:  # Forbidden
                        logger.warning(f"Received 403 Forbidden from DexScreener (attempt {attempt+1}/{self.max_retries})")
                        
                        # Try a different approach after the first attempt
                        if attempt >= 1:
                            logger.info("Trying alternative approach to get trending data...")
                            alternative_pairs = await self._get_trending_alternative()
                            if alternative_pairs:
                                logger.info(f"Successfully got {len(alternative_pairs)} pairs using alternative method")
                                return alternative_pairs
                    
                    else:
                        logger.error(f"Error fetching trending pairs: HTTP {response.status}")
                        try:
                            text = await response.text()
                            logger.error(f"Error response: {text[:200]}")
                        except:
                            pass
            
            except Exception as e:
                logger.error(f"Exception fetching trending pairs: {str(e)}")
            
            # Wait before retry using exponential backoff
            wait_time = self.base_delay * (2 ** attempt) + random.uniform(0.1, 1.0)
            logger.info(f"Retrying in {wait_time:.2f} seconds (attempt {attempt+1}/{self.max_retries})...")
            await asyncio.sleep(wait_time)
        
        logger.error("Failed to fetch trending pairs after all retries")
        
        # As a last resort, try the alternative method
        return await self._get_trending_alternative()
    
    async def _get_trending_alternative(self) -> List[Dict[str, Any]]:
        """
        Alternative approach to get trending pairs when the trending endpoint fails
        
        Returns:
        - List of pairs
        """
        logger.info("Using alternative approach to get trending data")
        all_pairs = []
        
        # Try to get pairs from top DEXes
        dexes_tried = 0
        for dex in self.SOLANA_DEXES:
            try:
                logger.info(f"Trying to get pairs from {dex}...")
                dex_pairs = await self.get_dex_pairs(dex, sort="volume24h", per_page=10)
                
                if dex_pairs and len(dex_pairs) > 0:
                    logger.info(f"Got {len(dex_pairs)} pairs from {dex}")
                    all_pairs.extend(dex_pairs)
                    dexes_tried += 1
                    
                    # If we have enough pairs already, we can stop
                    if len(all_pairs) >= 20 and dexes_tried >= 2:
                        logger.info(f"Already have {len(all_pairs)} pairs from {dexes_tried} DEXes, enough data collected")
                        break
                else:
                    logger.warning(f"No pairs found from {dex}")
                
                # Add a small delay between requests
                await asyncio.sleep(1)
            except Exception as e:
                logger.error(f"Error getting pairs from {dex}: {str(e)}")
                logger.exception("Full exception details:")
        
        # If we still couldn't get any pairs, try the search endpoint with common keywords
        if not all_pairs:
            logger.info("Trying search endpoint with common keywords")
            search_terms = ["meme", "solana", "sol", "doge", "pepe", "bonk", "memecoin"]
            for term in search_terms:
                search_pairs = await self._search_for_pairs(term)
                if search_pairs:
                    logger.info(f"Found {len(search_pairs)} pairs searching for '{term}'")
                    all_pairs.extend(search_pairs)
                    # If we have enough pairs, no need to continue searching
                    if len(all_pairs) >= 20:
                        break
                await asyncio.sleep(1)  # Small delay between searches
        
        # If searching didn't work either, try the direct tokens endpoint as last resort
        if not all_pairs:
            logger.info("Trying tokens endpoint as absolute last resort")
            all_pairs = await self._get_all_solana_pairs()
        
        # Remove duplicates and sort by volume
        unique_pairs = {}
        for pair in all_pairs:
            pair_address = pair.get("pairAddress")
            if pair_address and pair_address not in unique_pairs:
                unique_pairs[pair_address] = pair
        
        # Convert to list and sort by volume (highest first)
        sorted_pairs = list(unique_pairs.values())
        sorted_pairs.sort(
            key=lambda x: float(x.get("volume", {}).get("h24", 0) or 0), 
            reverse=True
        )
        
        logger.info(f"Alternative method found {len(sorted_pairs)} pairs")
        return sorted_pairs[:25]  # Return top 25 pairs
    
    async def get_dex_pairs(self, dex_id: str, sort="volume24h", 
                          order="desc", page=1, per_page=20) -> List[Dict[str, Any]]:
        """
        Get pairs from a specific DEX with improved error handling
        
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
        
        url = f"https://api.dexscreener.com/latest/dex/pairs/{self.chain}/{dex_id}"
        params = {
            "chain": self.chain,
            "sort": sort,
            "order": order,
            "page": str(page),
            "perPage": str(per_page)
        }
        
        for attempt in range(self.max_retries):
            # Get a fresh set of headers
            headers = self._get_next_headers()
            
            try:
                async with self.session.get(url, params=params, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        pairs = data.get("pairs", [])
                        if pairs is None:
                            pairs = []
                        logger.info(f"Successfully fetched {len(pairs)} pairs from {dex_id}")
                        return pairs
                    else:
                        logger.error(f"Error fetching pairs from {dex_id}: HTTP {response.status}")
            
            except Exception as e:
                logger.error(f"Exception fetching pairs from {dex_id}: {str(e)}")
            
            # Wait before retry (with exponential backoff)
            wait_time = self.base_delay * (2 ** attempt) + random.uniform(0.1, 1.0)
            logger.info(f"Retrying DEX {dex_id} in {wait_time:.2f} seconds...")
            await asyncio.sleep(wait_time)
        
        logger.error(f"Failed to fetch pairs from {dex_id} after all retries")
        return []
    
    async def _get_all_solana_pairs(self) -> List[Dict[str, Any]]:
        """
        Get all Solana pairs as a last resort
        
        Returns:
        - List of pairs or empty list on failure
        """
        await self._ensure_session()
        await self._wait_for_rate_limit()
        
        # Use direct pairs endpoint
        for attempt in range(self.max_retries):
            # Get a fresh set of headers
            headers = self._get_next_headers()
            
            try:
                async with self.session.get(self.PAIRS_URL, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        tokens = data.get("tokens", [])
                        
                        if tokens:
                            logger.info(f"Successfully fetched {len(tokens)} Solana tokens")
                            
                            # Convert token data to pair-like format
                            pairs = []
                            for token in tokens:
                                # Create pair-like structure with baseToken
                                pair = {
                                    "pairAddress": token.get("id"),
                                    "baseToken": {
                                        "address": token.get("address"),
                                        "name": token.get("name"),
                                        "symbol": token.get("symbol")
                                    },
                                    "quoteToken": {
                                        "symbol": "SOL"
                                    },
                                    "priceUsd": token.get("priceUsd"),
                                    "volume": {"h24": token.get("volume", {}).get("h24")},
                                    "liquidity": {"usd": token.get("liquidity", {}).get("usd")},
                                    "dexId": token.get("dexId", "multiple")
                                }
                                pairs.append(pair)
                            
                            return pairs
                    else:
                        logger.error(f"Error fetching Solana pairs: HTTP {response.status}")
            except Exception as e:
                logger.error(f"Exception fetching Solana pairs: {str(e)}")
            
            # Wait before retry
            wait_time = self.base_delay * (2 ** attempt) + random.uniform(0.1, 1.0)
            await asyncio.sleep(wait_time)
        
        return []
    
    async def _search_for_pairs(self, query: str) -> List[Dict[str, Any]]:
        """
        Search for pairs using the search endpoint
        
        Parameters:
        - query: Search query string
        
        Returns:
        - List of pairs matching the search query
        """
        await self._ensure_session()
        await self._wait_for_rate_limit()
        
        params = {"q": query}
        
        for attempt in range(self.max_retries):
            # Get a fresh set of headers
            headers = self._get_next_headers()
            
            try:
                async with self.session.get(self.SEARCH_URL, params=params, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        all_pairs = data.get("pairs", [])
                        
                        if all_pairs is None:
                            all_pairs = []
                            
                        # Filter to just the chain we want
                        pairs = [p for p in all_pairs if p.get("chainId") == self.chain]
                        logger.info(f"Successfully searched for '{query}' and found {len(pairs)} {self.chain} pairs")
                        return pairs
                    else:
                        logger.error(f"Error searching for pairs with query '{query}': HTTP {response.status}")
            
            except Exception as e:
                logger.error(f"Exception searching for pairs with query '{query}': {str(e)}")
            
            # Wait before retry (with exponential backoff)
            wait_time = self.base_delay * (2 ** attempt) + random.uniform(0.1, 1.0)
            logger.info(f"Retrying search for '{query}' in {wait_time:.2f} seconds...")
            await asyncio.sleep(wait_time)
        
        logger.error(f"Failed to search for pairs with query '{query}' after all retries")
        return []
        
    async def get_all_trending_dex_pairs(self) -> List[Dict[str, Any]]:
        """
        Get trending pairs by combining trending endpoint and top DEXes
        
        Returns:
        - List of trending pairs
        """
        # First try the main trending endpoint
        trending_pairs = await self.get_trending_pairs()
        
        # If we got trending pairs, return them
        if trending_pairs and len(trending_pairs) > 0:
            return trending_pairs
        
        # Otherwise, fall back to DEX pairs
        logger.warning("Failed to get trending pairs, using fallback method")
        return await self._get_trending_alternative()


async def test_trending():
    """Test function to verify the enhanced trending fetcher works"""
    logger.info("Testing enhanced DexScreener trending fetcher...")
    
    fetcher = EnhancedTrendingFetcher(chain="solana")
    
    # Get trending pairs
    logger.info("Getting trending pairs...")
    pairs = await fetcher.get_all_trending_dex_pairs()
    
    # Print results
    logger.info(f"Found {len(pairs)} trending pairs")
    for i, pair in enumerate(pairs[:5]):  # Show top 5
        base_token = pair.get("baseToken", {})
        quote_token = pair.get("quoteToken", {})
        logger.info(f"{i+1}. {base_token.get('symbol')}/{quote_token.get('symbol')}")
        logger.info(f"   DEX: {pair.get('dexId')}")
        logger.info(f"   Price: ${pair.get('priceUsd', 'N/A')}")
        logger.info(f"   24h Volume: ${pair.get('volume', {}).get('h24', 'N/A')}")
        logger.info(f"   Liquidity: ${pair.get('liquidity', {}).get('usd', 'N/A')}")
        logger.info("")
    
    # Clean up
    await fetcher.close()
    
    return len(pairs) > 0


if __name__ == "__main__":
    result = asyncio.run(test_trending())
    if result:
        logger.info("✅ Enhanced DexScreener trending test succeeded!")
    else:
        logger.error("❌ Enhanced DexScreener trending test failed!")