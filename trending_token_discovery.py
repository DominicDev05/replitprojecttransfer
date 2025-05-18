#!/usr/bin/env python3
"""
Trending Token Discovery Module

This module discovers trending tokens and extracts keywords from their names and symbols.
These keywords are then used to generate additional search terms for the token discovery pipeline.

Key features:
1. Multi-source trending token discovery
2. Intelligent keyword extraction
3. Keyword filtering and ranking
4. Integration with dynamic keyword generator
"""

import os
import json
import asyncio
import logging
import time
from typing import List, Dict, Any, Optional, Set
from datetime import datetime, timedelta
import re
import aiohttp
from collections import Counter

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("trending_discovery")

# Constants
DATA_DIR = "data"
TRENDING_FILE = os.path.join(DATA_DIR, "trending_tokens.json")
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "")
CACHE_TTL = 1800  # 30 minutes
TRAILING_NUMBER_PATTERN = re.compile(r'(\d+)$')

class TrendingTokenDiscovery:
    """
    Discovers trending tokens and extracts keywords for token discovery
    """
    
    def __init__(self):
        """Initialize the trending token discovery"""
        self.session = None
        self.trending_tokens = []
        self.last_update_time = 0
        self.extracted_keywords = set()
        
        # Ensure data directory exists
        os.makedirs(DATA_DIR, exist_ok=True)
        
        # Load cached trending tokens if available
        self._load_cached_trending()
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                headers={"Accept": "application/json"}
            )
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    def _load_cached_trending(self):
        """Load cached trending tokens"""
        try:
            if os.path.exists(TRENDING_FILE):
                with open(TRENDING_FILE, "r") as f:
                    data = json.load(f)
                    self.trending_tokens = data.get("tokens", [])
                    self.last_update_time = data.get("last_update", 0)
                    self.extracted_keywords = set(data.get("keywords", []))
                logger.info(f"Loaded {len(self.trending_tokens)} cached trending tokens")
        except Exception as e:
            logger.error(f"Error loading cached trending tokens: {e}")
            self.trending_tokens = []
            self.last_update_time = 0
            self.extracted_keywords = set()
    
    def _save_cached_trending(self):
        """Save trending tokens to cache"""
        try:
            data = {
                "tokens": self.trending_tokens,
                "last_update": self.last_update_time,
                "keywords": list(self.extracted_keywords)
            }
            with open(TRENDING_FILE, "w") as f:
                json.dump(data, f)
            logger.info(f"Saved {len(self.trending_tokens)} trending tokens to cache")
        except Exception as e:
            logger.error(f"Error saving trending tokens to cache: {e}")
    
    async def get_trending_tokens(self, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """
        Get trending tokens from various sources.
        
        Args:
            force_refresh: Force refresh trending tokens cache
            
        Returns:
            List of trending tokens
        """
        current_time = time.time()
        
        # Return cached trending tokens if available and not expired
        if not force_refresh and self.trending_tokens and current_time - self.last_update_time < CACHE_TTL:
            logger.info(f"Using {len(self.trending_tokens)} cached trending tokens")
            return self.trending_tokens
        
        # Fetch trending tokens from multiple sources
        sources = [
            self._get_birdeye_trending_tokens,
            self._get_dexscreener_trending_tokens,
            self._get_jupiter_trending_tokens
        ]
        
        await self.ensure_session()
        
        # Execute all source functions concurrently
        trending_tokens = []
        tasks = [source() for source in sources]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"Error fetching trending tokens: {result}")
            elif isinstance(result, list):
                trending_tokens.extend(result)
        
        # Remove duplicates by address
        unique_tokens = {}
        for token in trending_tokens:
            address = token.get("address")
            if address and address not in unique_tokens:
                unique_tokens[address] = token
        
        self.trending_tokens = list(unique_tokens.values())
        self.last_update_time = current_time
        
        # Extract keywords from trending tokens
        self.extracted_keywords = self._extract_keywords_from_tokens(self.trending_tokens)
        
        # Save to cache
        self._save_cached_trending()
        
        logger.info(f"Found {len(self.trending_tokens)} unique trending tokens")
        return self.trending_tokens
    
    async def _get_birdeye_trending_tokens(self) -> List[Dict[str, Any]]:
        """
        Get trending tokens from BirdEye API.
        
        Returns:
            List of trending tokens
        """
        # Check if API key is available
        if not BIRDEYE_API_KEY:
            logger.warning("BirdEye API key not available")
            return []
        
        # Try multiple BirdEye endpoints for trending tokens
        endpoints = [
            # Primary endpoint (v2 API)
            "https://public-api.birdeye.so/v2/defi/trending?chain=solana",
            # Fallback endpoint (v1 API)
            "https://public-api.birdeye.so/v1/trending",
            # Alternative API endpoint 
            "https://api.birdeye.so/v1/trending",
            # Marketplace endpoint
            "https://api.birdeye.so/defi/marketplace?sort_by=v24hUSD&sort_type=desc&offset=0&limit=50"
        ]
        
        headers = {
            "X-API-KEY": BIRDEYE_API_KEY, 
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        
        for url in endpoints:
            try:
                if self.session is None:
                    await self.ensure_session()
                
                logger.info(f"Trying BirdEye endpoint: {url}")
                async with self.session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=15)) as response:
                    if response.status == 200:
                        content_type = response.headers.get('Content-Type', '')
                        if 'application/json' not in content_type:
                            logger.warning(f"BirdEye API returned unexpected content type: {content_type}")
                            continue
                            
                        data = await response.json()
                        if data.get("success") and "data" in data:
                            # Handle different response formats
                            tokens = []
                            if isinstance(data["data"], list):
                                tokens = data["data"]
                            elif isinstance(data["data"], dict) and "tokens" in data["data"]:
                                tokens = data["data"]["tokens"]
                                
                            if isinstance(tokens, list) and tokens:
                                logger.info(f"Successfully retrieved {len(tokens)} tokens from BirdEye using {url}")
                                # Format tokens
                                return [
                                    {
                                        "address": token.get("address", ""),
                                        "name": token.get("name", ""),
                                        "symbol": token.get("symbol", ""),
                                        "rank": idx + 1,
                                        "source": "birdeye"
                                    }
                                    for idx, token in enumerate(tokens)
                                ]
                    else:
                        logger.warning(f"BirdEye API endpoint {url} returned status code {response.status}")
            except asyncio.TimeoutError:
                logger.error(f"Timeout fetching from BirdEye endpoint {url}")
            except Exception as e:
                logger.error(f"Error fetching trending tokens from BirdEye endpoint {url}: {e}")
        
        # If all BirdEye endpoints failed, use a Solana DEX-based approach as an alternative
        # This is a fallback method that doesn't rely on BirdEye
        try:
            # Use a reliable Solana DEX API to get top tokens
            url = "https://api.raydium.io/v2/main/pairs"
            logger.info("Attempting to fetch trending tokens from Raydium API as BirdEye fallback")
            
            async with self.session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as response:
                if response.status == 200:
                    data = await response.json()
                    if isinstance(data, list) and len(data) > 0:
                        # Sort by liquidity (typically indicates popularity)
                        data.sort(key=lambda x: float(x.get("liquidity", 0)), reverse=True)
                        
                        # Get top 50 tokens
                        top_pairs = data[:50]
                        
                        # Extract tokens from pairs
                        tokens = []
                        for idx, pair in enumerate(top_pairs):
                            tokens.append({
                                "address": pair.get("tokenAmint", ""),
                                "name": pair.get("tokenAName", f"Unknown {idx}"),
                                "symbol": pair.get("tokenASymbol", f"UNK{idx}"),
                                "rank": idx + 1,
                                "source": "raydium_fallback"
                            })
                        
                        logger.info(f"Successfully retrieved {len(tokens)} tokens from Raydium as BirdEye fallback")
                        return tokens
        except Exception as e:
            logger.error(f"Error fetching tokens from Raydium as BirdEye fallback: {e}")
        
        # As a final fallback, check if we have trending tokens from Jupiter
        # If we do, we'll return an empty list since Jupiter is handled separately
        # and we don't want duplicates
        logger.info("All BirdEye fallbacks failed, relying on Jupiter data instead")
        return []
    
    async def _get_dexscreener_trending_tokens(self) -> List[Dict[str, Any]]:
        """
        Get trending tokens from DexScreener.
        
        Returns:
            List of trending tokens
        """
        url = "https://api.dexscreener.com/latest/dex/search?q=solana%20trending"
        
        try:
            if self.session is None:
                await self.ensure_session()
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    if "pairs" in data:
                        # Extract tokens from pairs
                        tokens = []
                        for idx, pair in enumerate(data["pairs"][:50]):  # Limit to top 50
                            base_token = pair.get("baseToken", {})
                            if base_token and pair.get("chainId") == "solana":
                                tokens.append({
                                    "address": base_token.get("address", ""),
                                    "name": base_token.get("name", ""),
                                    "symbol": base_token.get("symbol", ""),
                                    "rank": idx + 1,
                                    "source": "dexscreener"
                                })
                        return tokens
                else:
                    logger.warning(f"DexScreener API returned status code {response.status}")
        except Exception as e:
            logger.error(f"Error fetching trending tokens from DexScreener: {e}")
        
        return []
    
    async def _get_jupiter_trending_tokens(self) -> List[Dict[str, Any]]:
        """
        Get trending tokens from Jupiter API.
        
        Returns:
            List of trending tokens
        """
        # Prioritize the endpoint we know is working
        endpoints = [
            # Primary endpoint (confirmed working)
            "https://token.jup.ag/all",
            # Alternative endpoints to try
            "https://station.jup.ag/api/trending",
            "https://price.jup.ag/v6/popular",
            "https://price.jup.ag/v4/popular"
        ]
        
        for url in endpoints:
            try:
                if self.session is None:
                    await self.ensure_session()
                
                logger.info(f"Trying Jupiter endpoint: {url}")
                
                # Set proper headers for Jupiter API
                headers = {
                    "Accept": "application/json",
                    "User-Agent": "Solana-Token-Discovery/1.0"
                }
                
                async with self.session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=15)) as response:
                    if response.status == 200:
                        content_type = response.headers.get('Content-Type', '')
                        if 'application/json' not in content_type and 'text/json' not in content_type:
                            logger.warning(f"Jupiter endpoint returned unexpected content type: {content_type}")
                            continue
                            
                        data = await response.json()
                        tokens = []
                        
                        # Handle different response formats
                        if "data" in data and isinstance(data["data"], list):
                            # Standard popular tokens endpoint
                            tokens = data["data"]
                        elif "mintlist" in data:
                            # Alternative format with mintlist
                            tokens = data["mintlist"]
                        elif "tokens" in data and isinstance(data["tokens"], list):
                            # Station API format
                            tokens = data["tokens"]
                        elif isinstance(data, list):
                            # All tokens list from token.jup.ag/all
                            # Get a selection of the most used/popular tokens
                            # We're pulling from a large list, so filter for:
                            # 1. Tokens with non-empty name/symbol
                            # 2. Established tokens (avoid test tokens)
                            # 3. Take just the top 100
                            
                            # Filter for tokens with names and symbols
                            filtered_tokens = [t for t in data if 
                                            t.get("name") and t.get("symbol") and 
                                            t.get("address") and
                                            not t.get("name", "").startswith("test") and
                                            not t.get("symbol", "").startswith("test")]
                            
                            # Sort by tags (verified tokens first)
                            verified_tokens = [t for t in filtered_tokens if "verified" in t.get("tags", [])]
                            other_tokens = [t for t in filtered_tokens if "verified" not in t.get("tags", [])]
                            
                            # Sort verified by extensions (assume higher quality)
                            verified_tokens.sort(key=lambda t: len(t.get("extensions", {})), reverse=True)
                            
                            # Combine verified and other tokens
                            sorted_tokens = verified_tokens + other_tokens
                            
                            # Take top 100 tokens
                            tokens = sorted_tokens[:100]
                            
                        if tokens:
                            logger.info(f"Successfully retrieved {len(tokens)} tokens from Jupiter using {url}")
                            
                            # Format tokens based on the API response structure
                            formatted_tokens = []
                            for idx, token in enumerate(tokens[:100]):  # Limit to 100 tokens
                                # Handle different token formats
                                if isinstance(token, str):
                                    # Just address format
                                    formatted_tokens.append({
                                        "address": token,
                                        "name": f"Unknown {idx+1}",
                                        "symbol": f"UNK{idx+1}",
                                        "rank": idx + 1,
                                        "source": "jupiter"
                                    })
                                else:
                                    # Standard object format
                                    formatted_tokens.append({
                                        "address": token.get("address", token.get("mint", "")),
                                        "name": token.get("name", f"Unknown {idx+1}"),
                                        "symbol": token.get("symbol", f"UNK{idx+1}"),
                                        "rank": idx + 1,
                                        "source": "jupiter"
                                    })
                            
                            return formatted_tokens
                    else:
                        logger.warning(f"Jupiter API endpoint {url} returned status code {response.status}")
            except asyncio.TimeoutError:
                logger.error(f"Timeout fetching from Jupiter endpoint {url}")
            except Exception as e:
                logger.error(f"Error fetching trending tokens from Jupiter endpoint {url}: {e}")
        
        # If all endpoints failed, try a last resort approach with Solana token list
        try:
            url = "https://cdn.jsdelivr.net/gh/solana-labs/token-list@main/src/tokens/solana.tokenlist.json"
            async with self.session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as response:
                if response.status == 200:
                    data = await response.json()
                    if "tokens" in data and isinstance(data["tokens"], list):
                        # Sort by highest market cap/popularity (typically at the top of the token list)
                        tokens = data["tokens"][:50]  # Take only top 50
                        logger.info(f"Using Solana token list as fallback with {len(tokens)} tokens")
                        return [
                            {
                                "address": token.get("address", ""),
                                "name": token.get("name", f"Unknown {idx+1}"),
                                "symbol": token.get("symbol", f"UNK{idx+1}"),
                                "rank": idx + 1,
                                "source": "solana_tokenlist"
                            }
                            for idx, token in enumerate(tokens)
                        ]
        except Exception as e:
            logger.error(f"Error fetching from Solana token list: {e}")
        
        return []
    
    def _extract_keywords_from_tokens(self, tokens: List[Dict[str, Any]]) -> Set[str]:
        """
        Extract keywords from token names and symbols.
        
        Args:
            tokens: List of token dictionaries
            
        Returns:
            Set of extracted keywords
        """
        all_words = []
        
        for token in tokens:
            name = token.get("name", "").lower()
            symbol = token.get("symbol", "").lower()
            
            # Extract words from name
            name_words = re.findall(r'\b[a-zA-Z0-9]+\b', name)
            all_words.extend(name_words)
            
            # Add symbol
            if symbol:
                all_words.append(symbol)
                
                # Also add parts of symbol if it contains separators
                if any(sep in symbol for sep in ['.', '-', '_', '$']):
                    symbol_parts = re.split(r'[.\-_$]', symbol)
                    all_words.extend([p for p in symbol_parts if p])
            
            # Add combined name if it's a multi-word name
            if len(name_words) > 1:
                combined = ''.join(name_words)
                all_words.append(combined)
        
        # Filter and normalize keywords
        keywords = set()
        for word in all_words:
            # Skip very short words
            if len(word) < 3:
                continue
                
            # Skip common words
            if word in {'the', 'and', 'for', 'token', 'coin', 'finance', 'dao'}:
                continue
                
            # Remove trailing numbers for additional keywords
            match = TRAILING_NUMBER_PATTERN.search(word)
            if match:
                base_word = word[:match.start()]
                if len(base_word) >= 3:
                    keywords.add(base_word)
            
            keywords.add(word)
        
        logger.info(f"Extracted {len(keywords)} keywords from trending tokens")
        return keywords
    
    def get_trending_keywords(self) -> List[str]:
        """
        Get keywords from trending tokens.
        
        Returns:
            List of keywords
        """
        return list(self.extracted_keywords)

async def test_trending_discovery():
    """Test the trending token discovery"""
    discovery = TrendingTokenDiscovery()
    try:
        trending_tokens = await discovery.get_trending_tokens(force_refresh=True)
        print(f"Found {len(trending_tokens)} trending tokens")
        
        # Print top 10 trending tokens
        for i, token in enumerate(trending_tokens[:10]):
            print(f"{i+1}. {token['name']} ({token['symbol']}) - Source: {token['source']}")
        
        # Print extracted keywords
        keywords = discovery.get_trending_keywords()
        print(f"Extracted {len(keywords)} keywords: {', '.join(keywords[:20])}...")
    finally:
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(test_trending_discovery())