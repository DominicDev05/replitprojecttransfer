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
from datetime import datetime, timedelta
from typing import List, Dict, Any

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
    
    # Prefixes that often appear in successful tokens
    "sol", "baby", "king", "queen", "mr", "mrs", "mini", "meta", "crypto", "digital",
    "royal", "rich", "money", "cash", "gold", "wealth", "lucky", "fortune", "mega",
    
    # Suffixes common in successful tokens
    "inu", "coin", "dao", "ai", "token", "chain", "base", "eth", "sol", "verse",
    "world", "land", "zone", "space", "moon", "star", "rocket", "orbit", "mars"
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
        
        if "name" in token and token["name"]:
            name = token["name"].lower()
            # Split by common delimiters
            for part in name.split():
                # Remove non-alphanumeric characters
                clean_part = ''.join(c for c in part if c.isalnum())
                if clean_part and len(clean_part) >= 2 and clean_part not in keywords:
                    keywords.append(clean_part)
        
        if "symbol" in token and token["symbol"]:
            symbol = token["symbol"].lower()
            if symbol and len(symbol) >= 2 and symbol not in keywords:
                keywords.append(symbol)
        
        return keywords
    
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
        # For now, just return an empty list since we'll implement the real fetching later
        # We'll use the default terms until we have real data sources
        return []
    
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