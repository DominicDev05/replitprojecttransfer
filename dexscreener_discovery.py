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

# Import API diagnostics
try:
    from api_diagnostics import ApiDiagnostics, log_api_metrics
    HAVE_DIAGNOSTICS = True
except ImportError:
    HAVE_DIAGNOSTICS = False
    print("API diagnostics module not available, falling back to basic logging")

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

# Enhanced rate limiting strategy
MAX_PARALLEL_SEARCHES = 8    # Reduced to stay under rate limits
MAX_REQUESTS_PER_MINUTE = 30  # DexScreener API has ~60/min limit, stay well under
RATE_LIMIT_DELAY = 60.0 / MAX_REQUESTS_PER_MINUTE  # 2.0 seconds between requests
MAX_RETRIES = 3              # Maximum number of retries for failed requests
RETRY_BASE_DELAY = 3         # Base delay for exponential backoff (seconds)
JITTER_MAX = 1.0             # Maximum random jitter to add to backoff (seconds)

# Token discovery parameters
MIN_VOLUME_USD = 7500        # Minimum 24h volume in USD
MIN_LIQUIDITY_USD = 1500     # Minimum liquidity in USD
MAX_MARKET_CAP = 12000000    # Maximum market cap to avoid missing tokens that are too large

# Define a function for exponential backoff with jitter
def get_backoff_time(retry_count):
    """
    Calculate backoff time with exponential delay and random jitter
    
    Args:
        retry_count: Current retry attempt
        
    Returns:
        Delay in seconds before next retry
    """
    # Exponential backoff: 2^retry * base_delay + random jitter
    return min(60, (2 ** retry_count) * RETRY_BASE_DELAY + random.uniform(0, JITTER_MAX))
TRENDING_BOOST = True  # Prioritize trending tokens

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
            # Add browser-like headers to avoid 403 errors
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "application/json",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://dexscreener.com/",
                "Origin": "https://dexscreener.com",
                "Cache-Control": "no-cache"
            }
            
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                headers=headers
            )
            logger.info("Created new session with browser-like headers to prevent 403 errors")
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    async def search_tokens(self, search_term: str) -> List[Dict[str, Any]]:
        """
        Search for tokens using a specific term with enhanced diagnostics
        
        Args:
            search_term: Search term to use
            
        Returns:
            List of token data
        """
        session = await self.ensure_session()
        url = f"{DEXSCREENER_SEARCH_URL}?q={search_term}"
        start_time = time.time()
        
        # Add retries for reliability
        max_retries = 3
        retry_delay = 2  # Start with 2 seconds
        
        # Log the request with diagnostics if available
        if HAVE_DIAGNOSTICS:
            await ApiDiagnostics.log_request(
                "dexscreener", 
                url,
                "GET", 
                dict(session.headers) if hasattr(session, "headers") else {}
            )
            
        for retry in range(max_retries):
            try:
                logger.info(f"Searching DexScreener for term '{search_term}' (attempt {retry+1})")
                
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as response:
                    elapsed_time = time.time() - start_time
                    response_body = await response.text()
                    
                    # Log response details
                    status_code = response.status
                    remaining = response.headers.get('X-RateLimit-Remaining', 'unknown')
                    reset = response.headers.get('X-RateLimit-Reset', 'unknown')
                    retry_after = response.headers.get('Retry-After')
                    
                    logger.info(
                        f"DexScreener API response: status={status_code}, "
                        f"search_term='{search_term}', time={elapsed_time:.2f}s, "
                        f"rate_limit_remaining={remaining}, "
                        f"rate_limit_reset={reset}, "
                        f"retry_after={retry_after}"
                    )
                    
                    # Log the full response with diagnostics if available
                    if HAVE_DIAGNOSTICS:
                        await ApiDiagnostics.log_response(
                            "dexscreener",
                            url,
                            response.status,
                            dict(response.headers),
                            response_body,
                            elapsed_time
                        )
                    
                    if response.status == 200:
                        try:
                            data = json.loads(response_body)
                            # Log success metrics
                            if HAVE_DIAGNOSTICS:
                                await log_api_metrics("dexscreener", True, elapsed_time)
                                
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
                        except json.JSONDecodeError:
                            logger.error(f"Invalid JSON response from DexScreener: {response_body[:100]}...")
                            # Don't retry on JSON decode errors - likely not a temporary issue
                            return []
                    elif response.status == 429:
                        logger.warning(f"Rate limited by DexScreener API (429). Retry-After: {retry_after}")
                        # Honor the Retry-After header if provided
                        wait_time = int(retry_after) if retry_after else retry_delay * (retry + 1)
                        logger.info(f"Waiting {wait_time}s before retry...")
                        await asyncio.sleep(wait_time)
                        continue
                    elif response.status >= 500:
                        logger.error(f"DexScreener server error ({response.status}) for '{search_term}'")
                        # Add exponential backoff for server errors
                        wait_time = retry_delay * (2 ** retry)
                        logger.info(f"Waiting {wait_time}s before retry...")
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        logger.warning(f"Error searching for term '{search_term}': {response.status} - {response_body[:200]}")
                        # Don't retry on client errors other than rate limiting
                        if response.status < 500 and response.status != 429:
                            return []
                        await asyncio.sleep(retry_delay)
                        continue
            except asyncio.TimeoutError:
                elapsed_time = time.time() - start_time
                logger.warning(f"Timeout searching for term '{search_term}' (attempt {retry+1})")
                
                # Log the error with diagnostics if available
                if HAVE_DIAGNOSTICS:
                    await ApiDiagnostics.log_error(
                        "dexscreener",
                        url,
                        asyncio.TimeoutError(f"Request timed out after {elapsed_time:.2f}s"),
                        {"search_term": search_term, "retry": retry}
                    )
                    await log_api_metrics("dexscreener", False, elapsed_time)
                
                # Retry with backoff
                if retry < max_retries - 1:
                    wait_time = retry_delay * (retry + 1)
                    logger.info(f"Waiting {wait_time}s before retry...")
                    await asyncio.sleep(wait_time)
                    continue
                return []
            except Exception as e:
                elapsed_time = time.time() - start_time
                logger.error(f"Error searching for term '{search_term}': {e}")
                
                # Log the error with diagnostics if available
                if HAVE_DIAGNOSTICS:
                    await ApiDiagnostics.log_error(
                        "dexscreener",
                        url,
                        e,
                        {"search_term": search_term, "retry": retry}
                    )
                    await log_api_metrics("dexscreener", False, elapsed_time)
                
                # Retry with backoff for network errors
                if retry < max_retries - 1:
                    wait_time = retry_delay * (retry + 1)
                    logger.info(f"Waiting {wait_time}s before retry...")
                    await asyncio.sleep(wait_time)
                    continue
                return []
                
        # If we get here, all retries failed
        logger.error(f"All {max_retries} attempts failed for search term '{search_term}'")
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
        
        # First pass: Extract all tokens and calculate their quality score
        quality_scored_tokens = []
        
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
                price_change_24h = float(pair.get("priceChange", {}).get("h24", 0))
                
                # Check if market cap is within our filter range (70k-11m)
                market_cap_in_range = 70000 <= fdv <= 11000000
                
                # Check if token is new by trying to extract creation date from pair data
                pair_created_at = pair.get("pairCreatedAt", 0)
                age_hours = 0
                if pair_created_at > 0:
                    # Calculate age in hours
                    age_hours = (time.time() - (pair_created_at / 1000)) / 3600
                    is_new = age_hours <= 48  # 48 hours is our filter criteria
                else:
                    is_new = False  # If we can't determine age, assume not new
                
                # Calculate a quality score for prioritization
                # Tokens that are more likely to pass our filters get higher scores
                quality_score = 0
                
                # Market cap score - higher for tokens in our target range
                if market_cap_in_range:
                    quality_score += 40
                elif fdv > 0 and fdv < 70000:
                    # Small market cap, may still be worth checking
                    quality_score += 15
                elif fdv > 11000000 and fdv < 15000000:
                    # Slightly above our range, may still be worth checking
                    quality_score += 10
                
                # Pair age score - newer tokens get higher scores
                if is_new:
                    quality_score += 30
                
                # Volume and liquidity score
                if volume_24h > 10000:
                    quality_score += 15
                
                if liquidity_usd > 25000:
                    quality_score += 15
                
                # Trending tokens bonus (based on recent price movement)
                if TRENDING_BOOST and abs(price_change_24h) > 5:
                    quality_score += 10
                
                # Create token data
                token_data = {
                    "mint": token_address,
                    "name": token_name,
                    "symbol": token_symbol,
                    "price": price_usd,
                    "volume_24h": volume_24h,
                    "market_cap": fdv,
                    "liquidity": liquidity_usd,
                    "created_at": pair_created_at if pair_created_at > 0 else None,
                    "age_hours": age_hours if pair_created_at > 0 else None,
                    "price_change_24h": price_change_24h,
                    "quality_score": quality_score
                }
                
                quality_scored_tokens.append(token_data)
            except Exception as e:
                logger.error(f"Error processing token pair: {str(e)}")
        
        # Sort tokens by quality score and take the top ones
        quality_scored_tokens.sort(key=lambda x: x.get("quality_score", 0), reverse=True)
        
        # Take tokens with best quality scores
        for token in quality_scored_tokens[:10]:  # Limit to top 10 per search term
            # Log discovery with quality score
            logger.info(f"Discovered token: {token['name']} ({token['symbol']}) at {token['mint']}")
            logger.info(f"  Price: ${token['price']}, 24h Volume: ${token['volume_24h']}, Quality Score: {token['quality_score']}")
            tokens.append(token)
        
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
                    logger.error(f"Search failed: {str(result)}")
                    continue
                
                if not isinstance(result, list):
                    logger.warning(f"Unexpected result type: {type(result)}")
                    continue
                
                # Add unique tokens to the list
                for token in result:
                    try:
                        if "mint" in token and token["mint"] not in seen_addresses:
                            all_tokens.append(token)
                            seen_addresses.add(token["mint"])
                    except Exception as e:
                        logger.error(f"Error processing token: {str(e)}")
            
            # Add a delay between batches to prevent rate limiting
            if i + batch_size < len(search_terms):
                await asyncio.sleep(RATE_LIMIT_DELAY)
        
        # Sort tokens by quality score to prioritize better matches
        if all_tokens:
            all_tokens.sort(key=lambda x: x.get("quality_score", 0), reverse=True)
        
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