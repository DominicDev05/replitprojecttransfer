"""
Dynamic Search Terms Generator

This module generates dynamic search terms based on trending tokens and market sentiment.
It uses various data sources to identify trending keywords that can help discover new tokens.
"""

import os
import json
import logging
import asyncio
import time
import aiohttp
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("dynamic_search.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("dynamic_search_terms")

# Constants
CACHE_DIR = "data"
TERMS_CACHE_FILE = os.path.join(CACHE_DIR, "trending_terms.json")
REFRESH_INTERVAL = 1 * 3600  # Reduced to 1 hour to catch trends more frequently
DEFAULT_TERMS = [
    # Base search terms
    "sol", "solana", "meme", "degen", "pepe", "dog", "cat", "ai", "gpt", "moon", 
    
    # Recent trending tokens on Solana (updated for May 2025)
    "solmail", "lbf", "dwm", "leg", "fra", "vs", "ceiling", "chad", "wagmi", "based", 
    "doge", "elon", "neo", "punk", "buddy", "fluffy", "cyber", "pixel", "bonk", "saga",
    "turbo", "hyper", "mega", "super", "ultra", "magic", "power", "alpha",
    
    # Meme-related terms
    "frog", "pepe", "wojak", "doge", "shib", "cat", "kitty", "kitten", "puppy", "ape",
    "monkey", "gorilla", "fish", "shark", "dragon", "unicorn", "bear", "bull", "eagle",
    "fox", "rabbit", "bunny", "mouse", "rat", "pig", "cow", "chicken", "duck", "goose",
    
    # Internet meme/culture terms
    "chad", "wojak", "soyjak", "based", "cringe", "sigma", "alpha", "beta", "gamma",
    "stonks", "meme", "rare", "diamond", "hands", "hodl", "fomo", "ngmi", "wagmi",
    "gigachad", "doomer", "coomer", "wojak", "soyjak", "brainlet", "pepe", "frog",
    
    # Current 2025 memecoin trends
    "giga", "hyper", "ultra", "mega", "super", "mini", "micro", "nano", "macro", "xtra",
    "turbo", "rocket", "moon", "mars", "jupiter", "saturn", "pluto", "galaxy", "cosmos",
    "infinity", "elon", "twitter", "x", "tweet", "trump", "biden", "congress", "senate",
    
    # Prefixes that often appear in successful tokens
    "sol", "baby", "king", "queen", "mr", "mrs", "mini", "meta", "crypto", "digital",
    "royal", "rich", "money", "cash", "gold", "wealth", "lucky", "fortune", "mega",
    "lord", "master", "captain", "general", "doctor", "professor", "prince", "princess",
    
    # Suffixes common in successful tokens
    "inu", "coin", "dao", "ai", "token", "chain", "base", "eth", "sol", "verse",
    "world", "land", "zone", "space", "moon", "star", "rocket", "orbit", "mars",
    "swap", "dex", "finance", "cash", "money", "gold", "silver", "diamond", "emerald",
    "ruby", "pearl", "gem", "crystal", "stone", "rock", "sand", "dirt", "mud"
]

# Additional quality-focused terms (tokens with these in name often have better metrics)
QUALITY_FOCUSED_TERMS = [
    "launch", "new", "just", "trending", "viral", "hot", "gem", "hidden", "undervalued",
    "next", "potential", "community", "early", "low", "cap", "micro", "pump", "moon", "x10",
    "x100", "million", "billion", "safu", "safe", "secure", "verified", "audited", "locked"
]

# Ensure cache directory exists
os.makedirs(CACHE_DIR, exist_ok=True)

class DynamicSearchTerms:
    """
    Generates and manages dynamic search terms based on trending tokens and market sentiment.
    """
    def __init__(self):
        """Initialize the dynamic search terms generator"""
        self.cached_terms = self._load_cached_terms()
        self.last_update = self._get_last_update_time()
        
    def _load_cached_terms(self) -> List[str]:
        """
        Load cached trending terms
        
        Returns:
            List of cached terms or default terms if no cache
        """
        try:
            if os.path.exists(TERMS_CACHE_FILE):
                with open(TERMS_CACHE_FILE, 'r') as f:
                    data = json.load(f)
                    if "terms" in data and isinstance(data["terms"], list):
                        logger.info(f"Loaded {len(data['terms'])} cached trending terms (updated {data.get('updated_at', 'unknown')})")
                        return data["terms"]
        except Exception as e:
            logger.error(f"Error loading cached terms: {e}")
        
        logger.info(f"Using {len(DEFAULT_TERMS)} default search terms")
        return DEFAULT_TERMS
    
    def _get_last_update_time(self) -> datetime:
        """
        Get the last time trending terms were updated
        
        Returns:
            Datetime of last update or epoch if never updated
        """
        try:
            if os.path.exists(TERMS_CACHE_FILE):
                with open(TERMS_CACHE_FILE, 'r') as f:
                    data = json.load(f)
                    if "updated_at" in data:
                        try:
                            return datetime.fromisoformat(data["updated_at"])
                        except ValueError:
                            pass
        except Exception as e:
            logger.error(f"Error getting last update time: {e}")
        
        return datetime.fromtimestamp(0)  # Epoch
    
    def _save_cached_terms(self, terms: List[str]):
        """
        Save trending terms to cache
        
        Args:
            terms: List of trending terms to cache
        """
        try:
            data = {
                "terms": terms,
                "updated_at": datetime.now().isoformat()
            }
            
            with open(TERMS_CACHE_FILE, 'w') as f:
                json.dump(data, f, indent=2)
                
            self.last_update = datetime.now()
            logger.info(f"Saved {len(terms)} trending terms to cache")
        except Exception as e:
            logger.error(f"Error saving cached terms: {e}")
    
    def _should_refresh_terms(self) -> bool:
        """
        Check if trending terms should be refreshed
        
        Returns:
            True if terms should be refreshed, False otherwise
        """
        age = datetime.now() - self.last_update
        return age > timedelta(seconds=REFRESH_INTERVAL)
    
    def _extract_keywords_from_token(self, token: Dict[str, Any]) -> List[str]:
        """
        Extract potential keywords from a token
        
        Args:
            token: Token data
            
        Returns:
            List of extracted keywords
        """
        keywords = []
        
        # Extract from symbol (most important)
        if "symbol" in token and token["symbol"]:
            symbol = str(token["symbol"]).lower().strip()
            if symbol and len(symbol) >= 2 and symbol not in keywords:
                keywords.append(symbol)
        
        # Extract from name
        if "name" in token and token["name"]:
            name = str(token["name"]).lower()
            
            # Split by common delimiters (space, hyphen, underscore, dot)
            for delimiter in [' ', '-', '_', '.']:
                parts = name.split(delimiter)
                
                for part in parts:
                    # Remove non-alphanumeric characters
                    clean_part = ''.join(c for c in part if c.isalnum())
                    if clean_part and 2 <= len(clean_part) <= 15 and clean_part not in keywords:
                        keywords.append(clean_part)
            
            # Also try to extract common prefixes/suffixes that might be keywords
            prefixes = ['sol', 'meta', 'crypto', 'degen', 'meme', 'baby', 'mini']
            for prefix in prefixes:
                if name.startswith(prefix):
                    if prefix not in keywords:
                        keywords.append(prefix)
            
            suffixes = ['inu', 'coin', 'token', 'finance', 'swap', 'dao', 'ai']
            for suffix in suffixes:
                if name.endswith(suffix):
                    if suffix not in keywords:
                        keywords.append(suffix)
                        
            # Try to identify animal/meme references even if they're part of a word
            meme_terms = ['cat', 'dog', 'doge', 'pepe', 'frog', 'moon', 'elon', 'mars']
            for term in meme_terms:
                if term in name and term not in keywords:
                    keywords.append(term)
        
        # Extract from tags if available
        if "tags" in token and isinstance(token["tags"], list):
            for tag in token["tags"]:
                if isinstance(tag, str) and tag.lower() not in keywords:
                    clean_tag = ''.join(c for c in tag.lower() if c.isalnum())
                    if clean_tag and len(clean_tag) >= 2:
                        keywords.append(clean_tag)
                        
        # Limit to reasonable number of keywords per token
        return keywords[:10]
    
    def _extract_unique_keywords(self, tokens: List[Dict[str, Any]], min_length: int = 2, max_length: int = 10) -> List[str]:
        """
        Extract unique keywords from token data
        
        Args:
            tokens: List of token data
            min_length: Minimum keyword length
            max_length: Maximum keyword length
            
        Returns:
            List of unique keywords
        """
        all_keywords = []
        
        for token in tokens:
            keywords = self._extract_keywords_from_token(token)
            all_keywords.extend(keywords)
        
        # Filter by length and uniqueness
        unique_keywords = []
        seen = set()
        
        for keyword in all_keywords:
            if keyword not in seen and min_length <= len(keyword) <= max_length:
                unique_keywords.append(keyword)
                seen.add(keyword)
        
        return unique_keywords
    
    async def _fetch_trending_tokens(self) -> List[Dict[str, Any]]:
        """
        Fetch trending tokens from various sources
        
        Returns:
            List of trending token data
        """
        trending_tokens = []
        timeout = aiohttp.ClientTimeout(total=10)
        
        # Try to fetch from Jupiter API (trending tokens)
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                # Jupiter API for trending tokens
                jupiter_url = "https://jupiter-price-api.quiknode.pro/v4/topTokens"
                async with session.get(jupiter_url) as response:
                    if response.status == 200:
                        data = await response.json()
                        if "data" in data and isinstance(data["data"], list):
                            trending_tokens.extend(data["data"])
                            logger.info(f"Fetched {len(data['data'])} trending tokens from Jupiter API")
        except Exception as e:
            logger.error(f"Error fetching from Jupiter API: {e}")
        
        # Try to fetch from Helius API (recent mints/transactions)
        try:
            helius_api_key = os.environ.get("HELIUS_API_KEY")
            if helius_api_key:
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    helius_url = f"https://api.helius.xyz/v0/tokens?api-key={helius_api_key}"
                    payload = {
                        "query": {
                            "types": ["non_fungible", "fungible"],
                            "mintAccounts": []
                        }
                    }
                    
                    async with session.post(helius_url, json=payload) as response:
                        if response.status == 200:
                            data = await response.json()
                            if isinstance(data, list):
                                trending_tokens.extend(data)
                                logger.info(f"Fetched {len(data)} tokens from Helius API")
        except Exception as e:
            logger.error(f"Error fetching from Helius API: {e}")
        
        # Try to fetch from Solscan API (recently created tokens)
        try:
            solscan_api_key = os.environ.get("SOLSCAN_API_KEY")
            if solscan_api_key:
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    headers = {"token": solscan_api_key}
                    solscan_url = "https://public-api.solscan.io/token/list"
                    params = {"sortBy": "created", "direction": "desc", "limit": 20}
                    
                    async with session.get(solscan_url, params=params, headers=headers) as response:
                        if response.status == 200:
                            data = await response.json()
                            if isinstance(data, list):
                                trending_tokens.extend(data)
                                logger.info(f"Fetched {len(data)} recently created tokens from Solscan API")
        except Exception as e:
            logger.error(f"Error fetching from Solscan API: {e}")
        
        # Try to fetch from DexScreener trending
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                dex_url = "https://api.dexscreener.com/latest/dex/pairs/solana/recent"
                async with session.get(dex_url) as response:
                    if response.status == 200:
                        data = await response.json()
                        if "pairs" in data and isinstance(data["pairs"], list):
                            # Extract the base tokens from pairs
                            for pair in data["pairs"]:
                                if "baseToken" in pair:
                                    trending_tokens.append(pair["baseToken"])
                            logger.info(f"Fetched {len(data['pairs'])} recent pairs from DexScreener API")
        except Exception as e:
            logger.error(f"Error fetching from DexScreener API: {e}")
            
        # If we still have no trending tokens, use a few recent well-known Solana tokens as fallback
        if not trending_tokens:
            logger.warning("No trending tokens found, using fallback list")
            trending_tokens = [
                {"symbol": "bonk", "name": "Bonk"},
                {"symbol": "wif", "name": "dogwifhat"},
                {"symbol": "pyth", "name": "Pyth Network"},
                {"symbol": "wen", "name": "Wen Token"},
                {"symbol": "jito", "name": "Jito"},
                {"symbol": "bern", "name": "Bern"},
                {"symbol": "monad", "name": "Monad"},
                {"symbol": "hnt", "name": "Helium"},
                {"symbol": "xai", "name": "Xai"},
                {"symbol": "silly", "name": "Silly Dragon"}
            ]
        
        return trending_tokens
    
    async def update_trending_terms(self):
        """Update trending terms based on market data"""
        if not self._should_refresh_terms():
            time_since_update = datetime.now() - self.last_update
            hours = time_since_update.total_seconds() / 3600
            logger.info(f"Using cached trending terms (updated {hours:.1f} hours ago)")
            return
        
        try:
            logger.info("Updating trending search terms")
            
            # Fetch trending tokens
            trending_tokens = await self._fetch_trending_tokens()
            
            if trending_tokens:
                # Extract keywords
                keywords = self._extract_unique_keywords(trending_tokens)
                
                if keywords:
                    # Combine with some default terms to ensure coverage
                    combined_terms = list(set(keywords + DEFAULT_TERMS[:20]))
                    
                    # Save to cache
                    self._save_cached_terms(combined_terms)
                    self.cached_terms = combined_terms
                    return
            
            # If we couldn't extract keywords, just use default terms
            self._save_cached_terms(DEFAULT_TERMS)
            self.cached_terms = DEFAULT_TERMS
        except Exception as e:
            logger.error(f"Error updating trending terms: {e}")
            # Ensure we have terms even if update fails
            self.cached_terms = DEFAULT_TERMS
    
    def get_search_terms(self, max_terms: int = 50, include_quality: bool = True) -> List[str]:
        """
        Get search terms to use for token discovery
        
        Args:
            max_terms: Maximum number of terms to return
            include_quality: Whether to include quality-focused terms
            
        Returns:
            List of search terms
        """
        # Ensure we have terms
        if not self.cached_terms:
            self.cached_terms = DEFAULT_TERMS
            
        # Combine with quality terms if requested
        terms = list(self.cached_terms)  # Make a copy to avoid modifying the cached list
        
        if include_quality:
            # Calculate how many quality terms to include (up to 30% of max_terms)
            quality_count = min(len(QUALITY_FOCUSED_TERMS), max(3, int(max_terms * 0.3)))
            
            # Include some quality-focused terms
            terms = terms[:int(max_terms * 0.7)]  # Leave room for quality terms
            terms.extend(QUALITY_FOCUSED_TERMS[:quality_count])
            
            # Make sure terms are unique
            terms = list(dict.fromkeys(terms))
            
            logger.info(f"Added {quality_count} quality-focused terms to search terms")
        
        # Return a subset of terms if requested
        if max_terms and max_terms < len(terms):
            return terms[:max_terms]
            
        return terms

async def main():
    """Test the dynamic search terms generator"""
    terms_generator = DynamicSearchTerms()
    
    # Update trending terms
    await terms_generator.update_trending_terms()
    
    # Get search terms
    search_terms = terms_generator.get_search_terms(max_terms=20)
    print(f"Generated {len(search_terms)} search terms:")
    print(", ".join(search_terms))

if __name__ == "__main__":
    asyncio.run(main())