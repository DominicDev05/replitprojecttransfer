"""
Trending Keyword Generator Module

This module generates trending keywords for token discovery based on
current popular tokens and memecoin naming patterns.

Key features:
1. Analyzes trending tokens to extract keywords
2. Combines keywords to create search terms
3. Refreshes keywords every 40 minutes
4. Ensures diversity of search terms
5. Creates approximately 80 search terms per cycle
"""

import os
import time
import json
import logging
import asyncio
import random
import re
from typing import List, Dict, Any, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/trending_keywords.log", mode="a"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("trending_keywords")

class TrendingKeywordGenerator:
    """
    Generates trending keywords for token discovery based on
    current popular tokens and memecoin naming patterns.
    """
    
    def __init__(self):
        """Initialize the trending keyword generator"""
        self.keywords = []
        self.last_update = 0
        self.update_interval = 2400  # 40 minutes
        self.keywords_file = "data/trending_keywords.json"
        
        # Base keywords to always include
        self.base_keywords = [
            "sol", "solana", "meme", "ai", "elon", "doge", "shib", 
            "pepe", "cat", "dog", "moon", "musk", "coin", "inu", 
            "bonk", "book", "boo", "no", "only", "yes", "never", 
            "always", "based", "space", "fox", "bear", "bull", 
            "goat", "king", "queen", "prince", "baby", "alpha",
            "meta", "web3", "defi", "nft", "chat", "gpt", "media",
            "news", "trump", "biden", "elon", "zuck", "tech",
            "token", "bank", "money", "cash", "gold", "silver",
            "orange", "blue", "red", "green", "yellow", "black",
            "white", "fast", "slow", "high", "low", "big", "small"
        ]
        
        # Common memecoin prefix/suffix patterns
        self.prefixes = ["baby", "mini", "mega", "super", "ultra", "tiny", "big", "little", "mega", "giga", "papa", "mama"]
        self.suffixes = ["inu", "token", "sol", "coin", "moon", "dao", "finance", "network", "protocol", "labs", "ai"]
        
        # Load existing keywords if available
        self._load_keywords()
        
        logger.info("Initialized TrendingKeywordGenerator")
    
    def _load_keywords(self) -> None:
        """Load keywords from file"""
        try:
            if os.path.exists(self.keywords_file):
                with open(self.keywords_file, "r") as f:
                    data = json.load(f)
                    self.keywords = data.get("keywords", [])
                    self.last_update = data.get("timestamp", 0)
                logger.info(f"Loaded {len(self.keywords)} keywords from file")
        except Exception as e:
            logger.error(f"Error loading keywords: {str(e)}")
    
    def _save_keywords(self) -> None:
        """Save keywords to file"""
        try:
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(self.keywords_file), exist_ok=True)
            
            data = {
                "keywords": self.keywords,
                "timestamp": self.last_update
            }
            
            with open(self.keywords_file, "w") as f:
                json.dump(data, f, indent=2)
            logger.info(f"Saved {len(self.keywords)} keywords to file")
        except Exception as e:
            logger.error(f"Error saving keywords: {str(e)}")
    
    def _extract_keywords_from_tokens(self, tokens: List[Dict[str, Any]]) -> Set[str]:
        """
        Extract keywords from token names and symbols.
        
        Args:
            tokens: List of token dictionaries
            
        Returns:
            Set of extracted keywords
        """
        keywords = set()
        
        for token in tokens:
            name = token.get("name", "").lower()
            symbol = token.get("symbol", "").lower()
            
            # Split name into words
            name_words = re.findall(r'[a-z0-9]+', name)
            for word in name_words:
                if len(word) >= 2:  # Only keep words with at least 2 characters
                    keywords.add(word)
            
            # Add symbol if it's not just a single character
            if len(symbol) >= 2:
                keywords.add(symbol)
        
        return keywords
    
    def _combine_keywords(self, extracted_keywords: Set[str]) -> List[str]:
        """
        Combine keywords to create search terms.
        
        Args:
            extracted_keywords: Set of extracted keywords
            
        Returns:
            List of combined keywords
        """
        combined = set()
        
        # Add all base keywords
        for keyword in self.base_keywords:
            combined.add(keyword)
        
        # Add all extracted keywords
        for keyword in extracted_keywords:
            combined.add(keyword)
        
        # Create combinations
        for keyword in list(extracted_keywords):
            # Add with prefixes
            for prefix in self.prefixes:
                combined.add(f"{prefix} {keyword}")
            
            # Add with suffixes
            for suffix in self.suffixes:
                combined.add(f"{keyword} {suffix}")
        
        # Convert to list and shuffle
        result = list(combined)
        random.shuffle(result)
        
        # Limit to around 80 keywords
        if len(result) > 80:
            result = result[:80]
        
        return result
    
    async def update_keywords(self) -> None:
        """Update the trending keywords"""
        # Check if we need to update
        if time.time() - self.last_update < self.update_interval and self.keywords:
            logger.debug("Keywords are still fresh, skipping update")
            return
        
        logger.info("Updating trending keywords")
        
        # Get trending tokens
        # For testing, we'll use a sample set of tokens
        sample_tokens = [
            {"name": "Solana Meme Coin", "symbol": "MEME"},
            {"name": "Baby Doge Sol", "symbol": "BDOGE"},
            {"name": "Pepe the Frog", "symbol": "PEPE"},
            {"name": "Artificial Intelligence Token", "symbol": "AI"},
            {"name": "SpaceX Moon", "symbol": "MOON"},
            {"name": "News Protocol", "symbol": "NEWS"},
            {"name": "Bonk Finance", "symbol": "BONK"},
            {"name": "Mega Cat", "symbol": "MCAT"},
            {"name": "Web3 Revolution", "symbol": "WEB3"},
            {"name": "No Token", "symbol": "NO"},
            {"name": "Only Up", "symbol": "ONLY"}
        ]
        
        # Extract keywords
        extracted = self._extract_keywords_from_tokens(sample_tokens)
        
        # Combine keywords
        self.keywords = self._combine_keywords(extracted)
        self.last_update = time.time()
        
        # Save to file
        self._save_keywords()
        
        logger.info(f"Generated {len(self.keywords)} trending keywords")
    
    async def get_keywords(self) -> List[str]:
        """
        Get trending keywords for token discovery.
        
        Returns:
            List of trending keywords
        """
        # Update keywords if needed
        await self.update_keywords()
        
        return self.keywords

async def test_generator():
    """Test the trending keyword generator"""
    generator = TrendingKeywordGenerator()
    keywords = await generator.get_keywords()
    
    logger.info(f"Generated {len(keywords)} keywords")
    logger.info(f"Sample keywords: {keywords[:10]}")

if __name__ == "__main__":
    asyncio.run(test_generator())