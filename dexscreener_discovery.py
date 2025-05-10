"""
DexScreener Discovery Module

This module provides enhanced token discovery capabilities using the DexScreener API.
It uses dynamic search terms to find new tokens with good liquidity and volume.
"""

import os
import json
import time
import logging
import asyncio
import aiohttp
import random
from datetime import datetime, timezone
from typing import List, Dict, Any, Set, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor

from dynamic_search_terms import DynamicSearchTerms

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("dexscreener_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("dexscreener_discovery")

# Constants
DEXSCREENER_BASE_URL = "https://api.dexscreener.com/latest/dex"
DEXSCREENER_SEARCH_URL = f"{DEXSCREENER_BASE_URL}/search"
DEXSCREENER_PAIRS_URL = f"{DEXSCREENER_BASE_URL}/pairs/solana"
CACHE_DIR = "token_cache"
DEXSCREENER_CACHE_FILE = os.path.join(CACHE_DIR, "dexscreener_tokens.json")
MAX_PARALLEL_SEARCHES = 8  # Reduced parallel searches to stay under rate limits
MIN_VOLUME_USD = 25000  # Minimum 24h volume in USD
MIN_LIQUIDITY_USD = 5000  # Minimum liquidity in USD
RATE_LIMIT_DELAY = 2.0  # Increased delay between API calls in seconds to avoid rate limits

# Ensure cache directory exists
os.makedirs(CACHE_DIR, exist_ok=True)

class DexScreenerDiscovery:
    """
    Enhanced token discovery using DexScreener API with dynamic search terms.
    """
    def __init__(self):
        """Initialize the DexScreener discovery"""
        self.session = None
        self.dynamic_terms = DynamicSearchTerms()
    
    async def ensure_session(self) -> aiohttp.ClientSession:
        """
        Ensure we have an active session
        
        Returns:
            Active aiohttp ClientSession
        """
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30)
            )
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    async def search_tokens(self, search_term: str) -> List[Dict[str, Any]]:
        """
        Search for tokens using a specific term
        
        Args:
            search_term: Search term to use
            
        Returns:
            List of token data
        """
        session = await self.ensure_session()
        url = f"{DEXSCREENER_SEARCH_URL}?q={search_term}"
        
        try:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    if "pairs" in data and isinstance(data["pairs"], list):
                        # Filter for Solana tokens with good liquidity
                        solana_pairs = [
                            pair for pair in data["pairs"]
                            if pair.get("chainId") == "solana" and 
                            float(pair.get("liquidity", {}).get("usd", 0)) >= MIN_LIQUIDITY_USD and
                            float(pair.get("volume", {}).get("h24", 0)) >= MIN_VOLUME_USD
                        ]
                        
                        if solana_pairs:
                            logger.info(f"Found {len(solana_pairs)} pairs for term '{search_term}'")
                        else:
                            logger.warning(f"No results for search term '{search_term}'")
                            
                        return solana_pairs
                    
                    logger.warning(f"Invalid response structure for search term '{search_term}'")
                    return []
                else:
                    logger.warning(f"Error searching for term '{search_term}': {response.status}")
                    return []
        except Exception as e:
            logger.error(f"Error searching for term '{search_term}': {e}")
            return []
    
    async def get_token_price(self, token_address: str) -> float:
        """
        Get token price from DexScreener
        
        Args:
            token_address: Token address
            
        Returns:
            Token price in USD
        """
        session = await self.ensure_session()
        url = f"{DEXSCREENER_PAIRS_URL}/{token_address}"
        
        try:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    if "pairs" in data and isinstance(data["pairs"], list) and data["pairs"]:
                        # Get the first pair with price data
                        for pair in data["pairs"]:
                            if "priceUsd" in pair and pair["priceUsd"]:
                                return float(pair["priceUsd"])
        except Exception as e:
            logger.error(f"Error getting token price for {token_address}: {e}")
        
        return 0.0
    
    async def search_with_term(self, search_term: str) -> List[Dict[str, Any]]:
        """
        Search for tokens with a specific term and parse results
        
        Args:
            search_term: Search term to use
            
        Returns:
            List of normalized token data
        """
        logger.info(f"Searching for '{search_term}' tokens")
        
        pairs = await self.search_tokens(search_term)
        tokens = []
        
        for pair in pairs:
            try:
                # Extract token data
                base_token = pair.get("baseToken", {})
                token_address = base_token.get("address", "")
                
                # Skip if no address
                if not token_address:
                    continue
                
                # Extract token data
                token_name = base_token.get("name", "")
                token_symbol = base_token.get("symbol", "")
                price_usd = float(pair.get("priceUsd", 0))
                volume_24h = float(pair.get("volume", {}).get("h24", 0))
                liquidity_usd = float(pair.get("liquidity", {}).get("usd", 0))
                fdv = float(pair.get("fdv", 0))
                
                # Create token data
                token_data = {
                    "mint": token_address,
                    "name": token_name,
                    "symbol": token_symbol,
                    "price": price_usd,
                    "volume_24h": volume_24h,
                    "market_cap": fdv,
                    "liquidity": liquidity_usd,
                    "created_at": None  # DexScreener doesn't provide creation date
                }
                
                # Log discovery
                logger.info(f"Discovered token: {token_name} ({token_symbol}) at {token_address}")
                logger.info(f"  Price: ${price_usd}, 24h Volume: ${volume_24h}")
                
                tokens.append(token_data)
            except Exception as e:
                logger.error(f"Error processing token pair: {e}")
        
        return tokens
    
    async def search_parallel(self, search_terms: List[str]) -> List[Dict[str, Any]]:
        """
        Search for tokens using multiple terms in parallel
        
        Args:
            search_terms: List of search terms to use
            
        Returns:
            List of token data
        """
        logger.info(f"Starting parallel token discovery process with DexScreener")
        logger.info(f"Using {len(search_terms)} dynamic search terms based on trending tokens")
        
        all_tokens = []
        seen_addresses = set()
        
        # Process terms in parallel with rate limiting
        batch_size = MAX_PARALLEL_SEARCHES
        for i in range(0, len(search_terms), batch_size):
            batch_terms = search_terms[i:i+batch_size]
            logger.info(f"Processing {len(batch_terms)} search terms in parallel")
            
            # Start searches in parallel
            tasks = []
            for term in batch_terms:
                # Add a small delay to prevent rate limiting
                await asyncio.sleep(random.uniform(0.1, 0.3))
                tasks.append(self.search_with_term(term))
            
            # Wait for all searches to complete
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Process results
            for result in results:
                if isinstance(result, Exception):
                    logger.error(f"Search failed: {result}")
                    continue
                
                # Add unique tokens to the list
                for token in result:
                    if "mint" in token and token["mint"] not in seen_addresses:
                        all_tokens.append(token)
                        seen_addresses.add(token["mint"])
            
            # Add a delay between batches to prevent rate limiting
            if i + batch_size < len(search_terms):
                await asyncio.sleep(RATE_LIMIT_DELAY)
        
        logger.info(f"Parallel discovery complete. Found {len(all_tokens)} tokens")
        
        return all_tokens
    
    async def get_tokens_with_trending_terms(self, max_terms: int = 50) -> List[Dict[str, Any]]:
        """
        Get tokens using trending search terms
        
        Args:
            max_terms: Maximum number of search terms to use
            
        Returns:
            List of token data
        """
        logger.info("Getting tokens from DexScreener")
        
        # Get dynamic search terms
        await self.dynamic_terms.update_trending_terms()
        search_terms = self.dynamic_terms.get_search_terms(max_terms=max_terms)
        
        # Search for tokens using these terms
        tokens = await self.search_parallel(search_terms)
        
        logger.info(f"Got {len(tokens)} tokens from DexScreener")
        
        return tokens

# Create a standalone function for other modules to use
async def get_dexscreener_tokens(max_tokens: int = 30) -> List[Dict[str, Any]]:
    """
    Get tokens from DexScreener API
    This function is used by the improved discovery system
    
    Args:
        max_tokens: Maximum number of tokens to return
        
    Returns:
        List of token data
    """
    discovery = DexScreenerDiscovery()
    
    try:
        # Calculate max_terms based on max_tokens
        # We typically get 1-3 tokens per term, so use a multiple
        max_terms = min(50, max_tokens * 2)  
        
        tokens = await discovery.get_tokens_with_trending_terms(max_terms=max_terms)
        logger.info(f"get_dexscreener_tokens: Found {len(tokens)} tokens")
        
        # Return up to max_tokens
        return tokens[:max_tokens]
    finally:
        await discovery.close()

async def main():
    """Test the DexScreener discovery"""
    discovery = DexScreenerDiscovery()
    
    try:
        tokens = await discovery.get_tokens_with_trending_terms(max_terms=10)
        print(f"Discovered {len(tokens)} tokens")
        for token in tokens:
            print(f"Token: {token['name']} ({token['symbol']}) at {token['mint']}")
            print(f"  Price: ${token['price']}, 24h Volume: ${token['volume_24h']}")
    finally:
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())