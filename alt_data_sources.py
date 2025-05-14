"""
Alternative Data Sources for Token Discovery

This module provides access to alternative sources for trending token data
when primary sources like DexScreener and BirdEye are unavailable.

Current implementations:
- Helius API for on-chain Solana token activity
- Jupiter API for token metadata and liquidity
"""

import os
import json
import time
import logging
import asyncio
import aiohttp
import random
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Set, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("alt_sources.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("alt_data_sources")

# Constants
HELIUS_API_KEY = os.environ.get("HELIUS_API_KEY")
HELIUS_BASE_URL = "https://api.helius.xyz/v0"
HELIUS_TOKENS_URL = f"{HELIUS_BASE_URL}/tokens/metadata"
HELIUS_TOKEN_METADATA_URL = f"{HELIUS_BASE_URL}/addresses"
HELIUS_ACTIVITIES_URL = f"{HELIUS_BASE_URL}/addresses"

JUPITER_BASE_URL = "https://token.jup.ag"
JUPITER_ALL_TOKENS_URL = f"{JUPITER_BASE_URL}/all"
JUPITER_TOKEN_PRICE_URL = f"{JUPITER_BASE_URL}/price"

CACHE_DIR = "token_cache"
ALT_SOURCES_CACHE_FILE = os.path.join(CACHE_DIR, "alt_sources_tokens.json")

# Ensure cache directory exists
os.makedirs(CACHE_DIR, exist_ok=True)

class AlternativeDataSources:
    """
    Provides access to alternative data sources for token discovery
    when primary sources are unavailable.
    """
    def __init__(self):
        """Initialize the alternative data sources"""
        self.session = None
        self.cache = {}
        self._load_cache()
    
    def _load_cache(self):
        """Load cached token data"""
        try:
            if os.path.exists(ALT_SOURCES_CACHE_FILE):
                with open(ALT_SOURCES_CACHE_FILE, 'r') as f:
                    self.cache = json.load(f)
                    logger.info(f"Loaded alternative sources cache with {len(self.cache)} entries")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.cache = {}
    
    def _save_cache(self):
        """Save token data to cache"""
        try:
            with open(ALT_SOURCES_CACHE_FILE, 'w') as f:
                json.dump(self.cache, f, indent=2)
                
            logger.info(f"Saved alternative sources cache with {len(self.cache)} entries")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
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
    
    async def get_token_creation_date(self, mint: str) -> Optional[str]:
        """
        Get token creation date using Helius API
        
        Args:
            mint: Token mint address
            
        Returns:
            Creation date as ISO string or None if not found
        """
        if not HELIUS_API_KEY:
            logger.warning("Helius API key not set, cannot get token creation date")
            return None
            
        # Check cache first
        cache_key = f"creation_date_{mint}"
        if cache_key in self.cache:
            return self.cache[cache_key]
            
        session = await self.ensure_session()
        url = f"{HELIUS_METADATA_URL}?api-key={HELIUS_API_KEY}"
        
        try:
            data = {
                "mintAccounts": [mint]
            }
            
            async with session.post(url, json=data) as response:
                if response.status == 200:
                    result = await response.json()
                    if result and isinstance(result, list) and len(result) > 0:
                        token_data = result[0]
                        if "onChainMetadata" in token_data and "metadata" in token_data["onChainMetadata"]:
                            metadata = token_data["onChainMetadata"]["metadata"]
                            if "firstProgramUse" in metadata:
                                # Save to cache
                                self.cache[cache_key] = metadata["firstProgramUse"]
                                self._save_cache()
                                return metadata["firstProgramUse"]
        except Exception as e:
            logger.error(f"Error getting token creation date: {e}")
            
        return None
    
    async def get_token_price(self, mint: str) -> float:
        """
        Get token price from Jupiter API
        
        Args:
            mint: Token mint address
            
        Returns:
            Token price in USD
        """
        session = await self.ensure_session()
        url = f"{JUPITER_TOKEN_PRICE_URL}?ids={mint}"
        
        try:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    if mint in data and "price" in data[mint]:
                        return float(data[mint]["price"])
        except Exception as e:
            logger.error(f"Error getting token price from Jupiter: {e}")
            
        return 0.0
    
    async def fetch_from_helius(self, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Fetch recent token activity from Helius API
        
        Args:
            limit: Maximum number of results to return
            
        Returns:
            List of token data dictionaries
        """
        if not HELIUS_API_KEY:
            logger.warning("Helius API key not set, cannot fetch from Helius")
            return []
            
        logger.info(f"Fetching recent transactions from Helius: {HELIUS_TOKENS_URL}")
        
        session = await self.ensure_session()
        url = f"{HELIUS_TOKENS_URL}?api-key={HELIUS_API_KEY}"
        
        try:
            data = {
                "includeOffChain": True,
                "limit": limit
            }
            
            async with session.post(url, json=data) as response:
                if response.status == 200:
                    tokens = await response.json()
                    logger.info(f"Found {len(tokens)} tokens from Helius token metadata")
                    return tokens
                else:
                    logger.warning(f"Error fetching from Helius: {response.status}")
                    return []
        except Exception as e:
            logger.error(f"Error fetching from Helius: {e}")
            return []
    
    async def fetch_token_activities(self) -> List[Dict[str, Any]]:
        """
        Alternative method to fetch token activities using a different Helius endpoint
        
        Returns:
            List of token activities
        """
        if not HELIUS_API_KEY:
            logger.warning("Helius API key not set, cannot fetch token activities")
            return []
            
        # This is just a placeholder for now - would implement a real activities
        # fetch using the parsed transactions endpoint in the future
        return []
    
    async def fetch_from_jupiter(self) -> List[Dict[str, Any]]:
        """
        Fetch token metadata from Jupiter API
        
        Returns:
            List of token data dictionaries
        """
        logger.info(f"Fetching token metadata from Jupiter detailed API: {JUPITER_ALL_TOKENS_URL}")
        
        session = await self.ensure_session()
        
        try:
            async with session.get(JUPITER_ALL_TOKENS_URL) as response:
                if response.status == 200:
                    data = await response.json()
                    tokens = data.get("tokens", []) if isinstance(data, dict) else data
                    
                    logger.info(f"Found {len(tokens)} tokens on Jupiter")
                    
                    # Process in chunks to avoid memory issues
                    chunk_size = 10000
                    valid_tokens = []
                    meme_tokens = []
                    
                    for i in range(0, len(tokens), chunk_size):
                        chunk = tokens[i:i+chunk_size]
                        
                        # Filter tokens with valid data
                        processed_tokens = [
                            token for token in chunk
                            if "address" in token and "symbol" in token and token["address"] and token["symbol"]
                        ]
                        
                        valid_tokens.extend(processed_tokens)
                        logger.info(f"Processed {i+len(chunk)} out of {len(tokens)} tokens from Jupiter")
                        logger.info(f"Found {len(valid_tokens)} valid tokens with mint and symbol")
                        
                        # Filter potential meme tokens based on symbol and name
                        for token in processed_tokens:
                            symbol = token.get("symbol", "").lower()
                            name = token.get("name", "").lower()
                            
                            # Check for common memecoin indicators in name or symbol
                            meme_indicators = ["meme", "pepe", "dog", "cat", "inu", "shib", "doge", "elon", "moon", "ai", "gpt"]
                            is_potential_meme = any(indicator in symbol or indicator in name for indicator in meme_indicators)
                            
                            if is_potential_meme:
                                meme_tokens.append(token)
                        
                        # Avoid memory issues with large datasets
                        if len(meme_tokens) >= 1000:
                            break
                    
                    logger.info(f"Filtered to {len(meme_tokens)} potential meme tokens on Jupiter")
                    return meme_tokens
                else:
                    logger.warning(f"Error fetching from Jupiter: {response.status}")
                    return []
        except Exception as e:
            logger.error(f"Error fetching from Jupiter: {e}")
            return []
    
    @staticmethod
    def extract_token_keywords(data: List[Dict[str, Any]], source: str) -> List[str]:
        """
        Extract keywords from token data based on source
        
        Args:
            data: Token data from API
            source: Source of the data ('helius', 'jupiter')
            
        Returns:
            List of extracted keywords
        """
        keywords = []
        
        if source == 'helius':
            for token in data:
                if "offChainMetadata" in token and "name" in token["offChainMetadata"]:
                    name = token["offChainMetadata"]["name"].lower()
                    for word in name.split():
                        if len(word) >= 3 and word not in keywords:
                            keywords.append(word)
                            
                if "symbol" in token:
                    symbol = token["symbol"].lower()
                    if len(symbol) >= 2 and symbol not in keywords:
                        keywords.append(symbol)
        
        elif source == 'jupiter':
            for token in data:
                if "name" in token:
                    name = token["name"].lower()
                    for word in name.split():
                        if len(word) >= 3 and word not in keywords:
                            keywords.append(word)
                            
                if "symbol" in token:
                    symbol = token["symbol"].lower()
                    if len(symbol) >= 2 and symbol not in keywords:
                        keywords.append(symbol)
        
        return keywords
    
    async def get_tokens_from_helius(self) -> List[Dict[str, Any]]:
        """
        Get tokens from Helius API
        
        Returns:
            List of normalized token data
        """
        raw_tokens = await self.fetch_from_helius(limit=50)
        
        if not raw_tokens:
            return []
            
        # Normalize token data for pipeline
        normalized_tokens = []
        
        for token in raw_tokens:
            try:
                # Skip tokens without required data
                if "mint" not in token or not token["mint"]:
                    continue
                    
                mint = token["mint"]
                symbol = token.get("symbol", "")
                name = token.get("name", "")
                
                # Get additional data from offChainMetadata if available
                if not name and "offChainMetadata" in token and "name" in token["offChainMetadata"]:
                    name = token["offChainMetadata"]["name"]
                    
                if not symbol and "offChainMetadata" in token and "symbol" in token["offChainMetadata"]:
                    symbol = token["offChainMetadata"]["symbol"]
                
                # Skip if we don't have basic identity information
                if not name or not symbol:
                    continue
                
                # Create normalized token data
                normalized = {
                    "mint": mint,
                    "symbol": symbol,
                    "name": name,
                    "price_usd": 0.0,  # We'll fill this in later
                    "volume_24h": 0.0,  # We'll fill this in later
                    "market_cap": 0.0,  # Unknown from Helius
                    "liquidity": 0.0,   # Unknown from Helius
                    "created_at": token.get("firstProgramUse")
                }
                
                normalized_tokens.append(normalized)
            except Exception as e:
                logger.error(f"Error normalizing Helius token: {e}")
        
        logger.info(f"Extracted {len(normalized_tokens)} tokens from Helius metadata")
        return normalized_tokens
    
    async def get_tokens_from_jupiter(self) -> List[Dict[str, Any]]:
        """
        Get tokens from Jupiter API
        
        Returns:
            List of normalized token data
        """
        raw_tokens = await self.fetch_from_jupiter()
        
        if not raw_tokens:
            return []
            
        # Normalize token data for pipeline
        normalized_tokens = []
        
        for token in raw_tokens:
            try:
                # Skip tokens without required data
                if "address" not in token or not token["address"]:
                    continue
                    
                mint = token["address"]
                symbol = token.get("symbol", "")
                name = token.get("name", "")
                
                # Skip if we don't have basic identity information
                if not name or not symbol:
                    continue
                
                # Create normalized token data
                normalized = {
                    "mint": mint,
                    "symbol": symbol,
                    "name": name,
                    "price_usd": 0.0,  # We'll fill this in later
                    "volume_24h": 0.0,  # We'll fill this in later
                    "market_cap": 0.0,  # Unknown from Jupiter
                    "liquidity": 0.0,   # Unknown from Jupiter
                    "created_at": None   # Unknown from Jupiter
                }
                
                normalized_tokens.append(normalized)
            except Exception as e:
                logger.error(f"Error normalizing Jupiter token: {e}")
        
        logger.info(f"Extracted {len(normalized_tokens)} tokens from Jupiter metadata")
        return normalized_tokens
    
    async def get_alternative_keywords(self) -> List[str]:
        """
        Get keywords from alternative sources
        
        Returns:
            List of keywords
        """
        keywords = []
        
        # Get tokens from Helius
        helius_tokens = await self.fetch_from_helius(limit=20)
        if helius_tokens:
            helius_keywords = self.extract_token_keywords(helius_tokens, 'helius')
            keywords.extend(helius_keywords)
        
        # Get tokens from Jupiter
        jupiter_tokens = await self.fetch_from_jupiter()
        if jupiter_tokens:
            # Limit to a reasonable number to avoid processing too many tokens
            jupiter_sample = jupiter_tokens[:100]
            jupiter_keywords = self.extract_token_keywords(jupiter_sample, 'jupiter')
            keywords.extend(jupiter_keywords)
        
        # Remove duplicates and sort
        unique_keywords = sorted(list(set(keywords)))
        
        return unique_keywords[:50]  # Limit to 50 keywords

async def main():
    """Test the alternative data sources"""
    alt_sources = AlternativeDataSources()
    
    try:
        # Test Helius token metadata
        print("Testing Helius token metadata...")
        helius_tokens = await alt_sources.get_tokens_from_helius()
        print(f"Found {len(helius_tokens)} tokens from Helius")
        
        # Test Jupiter token metadata
        print("\nTesting Jupiter token metadata...")
        jupiter_tokens = await alt_sources.get_tokens_from_jupiter()
        print(f"Found {len(jupiter_tokens)} tokens from Jupiter")
        
        # Test alternative keywords
        print("\nTesting alternative keywords...")
        keywords = await alt_sources.get_alternative_keywords()
        print(f"Found {len(keywords)} keywords from alternative sources")
        print(", ".join(keywords[:20]))
    finally:
        await alt_sources.close()

# Create a singleton instance for global use
alt_sources = AlternativeDataSources()

if __name__ == "__main__":
    asyncio.run(main())