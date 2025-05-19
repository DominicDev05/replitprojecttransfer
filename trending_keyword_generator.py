"""
Trending Keyword Generator

This module generates new trending keywords every 5 minutes
and ensures keywords aren't reused in the same cycle.
"""

import os
import json
import time
import random
import asyncio
import logging
from typing import List, Dict, Set, Any, Optional
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("trending_keywords.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("trending_keywords")

# Create data directory
os.makedirs("data/trending_keywords", exist_ok=True)

class TrendingKeywordGenerator:
    """
    Generates and manages trending keywords for token discovery.
    """
    
    def __init__(self):
        """Initialize the keyword generator"""
        # File paths
        self.keywords_file = "data/trending_keywords/active_keywords.json"
        self.used_keywords_file = "data/trending_keywords/used_keywords.json"
        
        # Keyword lists
        self.active_keywords = set()
        self.used_keywords = set()
        self.current_keywords = []
        
        # Keyword sources
        self.seed_terms = [
            # Base terms
            "solana", "sol", "token", "crypto", "coin", "meme", "nft", "defi",
            
            # Themes
            "dog", "cat", "pepe", "elon", "doge", "shiba", "inu", "floki", "wif", "hat",
            "moon", "pump", "ape", "frog", "bird", "panda", "dragon", "lion", "tiger",
            "game", "gaming", "metaverse", "defi", "ai", "artificial intelligence",
            
            # Attributes
            "new", "trending", "viral", "hype", "gem", "moon", "next", "best",
            "100x", "1000x", "million", "billion", "launch", "presale", "ico", "ido",
            
            # Platforms
            "raydium", "orca", "jupiter", "tensor", "pumpswap", "bonk", "jito", "pyth",
            
            # Actions
            "buy", "sell", "hodl", "hold", "mint", "stake", "farm", "yield", "airdrop", 
            
            # Narratives
            "meme", "memecoin", "shitcoin", "based", "safu", "fair", "stealth", "early",
            "community", "dao", "dex", "cex", "exchange", "trade", "wallet",
            
            # Times
            "minute", "hour", "day", "week", "month", "year", "today", "tomorrow", "yesterday",
            
            # Brands/Celebrities
            "bitcoin", "ethereum", "binance", "coinbase", "ftx", "elon", "musk", "zuck",
            "openai", "chatgpt", "gpt", "nvidia", "amd", "intel", "meta", "facebook", 
            "google", "amazon", "apple", "microsoft",
            
            # Trending topics 
            "gme", "amc", "wsb", "wallstreetbets", "tiktok", "xai", "gen-z", "alpha",
            "beta", "sigma", "delta", "gamma", "omega", "zeta", "eta", "theta",
            "gen-z", "gen-alpha", "millennial", "boomer", "zoomer",
        ]
        
        # Combination templates
        self.templates = [
            "{term}",                     # Single term
            "solana {term}",              # Solana + term
            "{term} token",               # Term + token
            "{term} coin",                # Term + coin
            "new {term}",                 # New + term
            "trending {term}",            # Trending + term
            "{term} memecoin",            # Term + memecoin
            "{term} launch",              # Term + launch
            "{term} airdrop",             # Term + airdrop
            "{term} coin solana",         # Term + coin + solana
            "{term} {platform}",          # Term + platform
            "{term} {action}",            # Term + action
            "{theme} {attribute}",        # Theme + attribute
            "{attribute} {theme}",        # Attribute + theme
            "solana {attribute} {theme}", # Solana + attribute + theme
            "{theme} {action}",           # Theme + action
            "{theme} on {platform}",      # Theme + on + platform
            "{attribute} {theme} token",  # Attribute + theme + token
            "{term1} {term2}",            # Two random terms
            "{term1} {term2} {term3}",    # Three random terms
        ]
        
        # Last generation time
        self.last_generation_time = 0
        self.generation_interval = 300  # 5 minutes in seconds
        
        # Load existing keywords
        self._load_keywords()
        
        logger.info("Trending keyword generator initialized")
    
    def _load_keywords(self):
        """Load keywords from files"""
        try:
            # Load active keywords
            if os.path.exists(self.keywords_file):
                with open(self.keywords_file, "r") as f:
                    data = json.load(f)
                    self.active_keywords = set(data.get("keywords", []))
                    
                logger.info(f"Loaded {len(self.active_keywords)} active keywords")
            
            # Load used keywords
            if os.path.exists(self.used_keywords_file):
                with open(self.used_keywords_file, "r") as f:
                    data = json.load(f)
                    self.used_keywords = set(data.get("keywords", []))
                    
                logger.info(f"Loaded {len(self.used_keywords)} used keywords")
        except Exception as e:
            logger.error(f"Error loading keywords: {e}")
    
    def _save_keywords(self):
        """Save keywords to files"""
        try:
            # Save active keywords
            with open(self.keywords_file, "w") as f:
                json.dump({"keywords": list(self.active_keywords)}, f, indent=2)
                
            # Save used keywords
            with open(self.used_keywords_file, "w") as f:
                json.dump({"keywords": list(self.used_keywords)}, f, indent=2)
                
            logger.info(f"Saved {len(self.active_keywords)} active keywords and {len(self.used_keywords)} used keywords")
        except Exception as e:
            logger.error(f"Error saving keywords: {e}")
    
    def _generate_keywords(self, count: int = 30) -> List[str]:
        """
        Generate new trending keywords.
        
        Args:
            count: Number of keywords to generate
            
        Returns:
            List of generated keywords
        """
        # Initialize category lists
        terms = self.seed_terms
        themes = [t for t in terms if len(t) <= 10 and " " not in t]
        attributes = ["new", "trending", "viral", "hype", "gem", "moon", "next", "best", 
                    "100x", "1000x", "launch", "presale", "million", "billion"]
        platforms = ["raydium", "orca", "jupiter", "tensor", "pumpswap", "bonk", "jito", "pyth"]
        actions = ["buy", "sell", "hodl", "hold", "mint", "stake", "farm", "yield", "airdrop"]
        
        # Generate keywords using templates
        generated = set()
        
        for _ in range(count * 2):  # Generate more than needed to account for duplicates
            if len(generated) >= count:
                break
                
            # Select random template
            template = random.choice(self.templates)
            
            # Fill in template
            keyword = template
            
            if "{term}" in keyword:
                keyword = keyword.replace("{term}", random.choice(terms))
                
            if "{theme}" in keyword:
                keyword = keyword.replace("{theme}", random.choice(themes))
                
            if "{attribute}" in keyword:
                keyword = keyword.replace("{attribute}", random.choice(attributes))
                
            if "{platform}" in keyword:
                keyword = keyword.replace("{platform}", random.choice(platforms))
                
            if "{action}" in keyword:
                keyword = keyword.replace("{action}", random.choice(actions))
                
            if "{term1}" in keyword:
                keyword = keyword.replace("{term1}", random.choice(terms))
                
            if "{term2}" in keyword:
                keyword = keyword.replace("{term2}", random.choice(terms))
                
            if "{term3}" in keyword:
                keyword = keyword.replace("{term3}", random.choice(terms))
            
            # Normalize keyword
            keyword = keyword.strip().lower()
            
            # Add to generated set if not in used keywords
            if keyword not in self.used_keywords and len(keyword) <= 50:
                generated.add(keyword)
        
        return list(generated)
    
    def add_trending_keywords(self, keywords: List[str]):
        """
        Add trending keywords to active list.
        
        Args:
            keywords: List of keywords to add
        """
        # Add keywords to active set
        before_count = len(self.active_keywords)
        self.active_keywords.update(keywords)
        
        # Save keywords
        self._save_keywords()
        
        added_count = len(self.active_keywords) - before_count
        logger.info(f"Added {added_count} trending keywords")
    
    def mark_keywords_used(self, keywords: List[str]):
        """
        Mark keywords as used.
        
        Args:
            keywords: List of keywords to mark
        """
        # Add keywords to used set
        before_count = len(self.used_keywords)
        self.used_keywords.update(keywords)
        
        # Remove from active set
        self.active_keywords.difference_update(keywords)
        
        # Save keywords
        self._save_keywords()
        
        added_count = len(self.used_keywords) - before_count
        logger.info(f"Marked {added_count} keywords as used")
    
    def get_unused_keywords(self, count: int = 30) -> List[str]:
        """
        Get unused keywords from active set.
        
        Args:
            count: Number of keywords to return
            
        Returns:
            List of unused keywords
        """
        # Get unused keywords
        unused = self.active_keywords.difference(self.used_keywords)
        
        # If we have enough unused keywords, return a random selection
        if len(unused) >= count:
            selected = random.sample(list(unused), count)
        else:
            # Not enough unused keywords, generate more
            self.generate_trending_keywords(count * 2)
            
            # Try again with newly generated keywords
            unused = self.active_keywords.difference(self.used_keywords)
            selected = random.sample(list(unused), min(count, len(unused)))
            
        # Update current keywords
        self.current_keywords = selected
        
        return selected
    
    def generate_trending_keywords(self, count: int = 30) -> List[str]:
        """
        Generate new trending keywords if needed.
        
        Args:
            count: Number of keywords to generate
            
        Returns:
            List of generated keywords
        """
        now = time.time()
        
        # Check if it's time to generate new keywords
        if now - self.last_generation_time < self.generation_interval:
            remaining = int(self.generation_interval - (now - self.last_generation_time))
            logger.info(f"Not time to generate new keywords yet, {remaining}s remaining")
            return []
            
        # Generate new keywords
        logger.info(f"Generating {count} new trending keywords")
        keywords = self._generate_keywords(count)
        
        # Add keywords to active set
        self.add_trending_keywords(keywords)
        
        # Update last generation time
        self.last_generation_time = now
        
        return keywords
    
    def get_keyword_stats(self) -> Dict[str, Any]:
        """
        Get keyword statistics.
        
        Returns:
            Dictionary with statistics
        """
        return {
            "active_keywords": len(self.active_keywords),
            "used_keywords": len(self.used_keywords),
            "unused_keywords": len(self.active_keywords.difference(self.used_keywords)),
            "current_keywords": self.current_keywords,
            "last_generation": datetime.fromtimestamp(self.last_generation_time).strftime("%Y-%m-%d %H:%M:%S") if self.last_generation_time > 0 else "Never"
        }

# Global instance
keyword_generator = TrendingKeywordGenerator()

def get_trending_keywords(count: int = 30) -> List[str]:
    """
    Get trending keywords.
    
    Args:
        count: Number of keywords to return
        
    Returns:
        List of trending keywords
    """
    # Get unused keywords
    keywords = keyword_generator.get_unused_keywords(count)
    
    # Mark keywords as used
    keyword_generator.mark_keywords_used(keywords)
    
    return keywords

def generate_new_keywords(count: int = 30) -> List[str]:
    """
    Generate new trending keywords.
    
    Args:
        count: Number of keywords to generate
        
    Returns:
        List of generated keywords
    """
    return keyword_generator.generate_trending_keywords(count)

def get_keyword_stats() -> Dict[str, Any]:
    """
    Get keyword statistics.
    
    Returns:
        Dictionary with statistics
    """
    return keyword_generator.get_keyword_stats()

async def keyword_generation_daemon():
    """Run keyword generation daemon"""
    logger.info("Starting keyword generation daemon")
    
    try:
        while True:
            # Generate new keywords every 5 minutes (300 seconds)
            keywords = generate_new_keywords(30)
            
            if keywords:
                logger.info(f"Generated {len(keywords)} new keywords")
                logger.info(f"Sample keywords: {', '.join(keywords[:5])}")
            
            # Sleep for 5 minutes
            await asyncio.sleep(300)
            
    except asyncio.CancelledError:
        logger.info("Keyword generation daemon cancelled")
    except Exception as e:
        logger.error(f"Error in keyword generation daemon: {e}")

async def run_daemon():
    """Run the keyword generation daemon"""
    # Start daemon
    task = asyncio.create_task(keyword_generation_daemon())
    
    try:
        # Run indefinitely
        await asyncio.sleep(float("inf"))
    except asyncio.CancelledError:
        # Cancel daemon
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

async def test_generator():
    """Test the keyword generator"""
    try:
        # Generate initial keywords
        print("Generating initial keywords...")
        keywords = generate_new_keywords(30)
        
        print(f"Generated {len(keywords)} initial keywords:")
        for kw in keywords:
            print(f"  - {kw}")
            
        # Get trending keywords
        print("\nGetting trending keywords...")
        trending = get_trending_keywords(10)
        
        print(f"Got {len(trending)} trending keywords:")
        for kw in trending:
            print(f"  - {kw}")
            
        # Get stats
        print("\nKeyword statistics:")
        stats = get_keyword_stats()
        for key, value in stats.items():
            if key == "current_keywords":
                print(f"  - {key}: {', '.join(value)}")
            else:
                print(f"  - {key}: {value}")
                
    except Exception as e:
        print(f"Error in test: {e}")

if __name__ == "__main__":
    # Run the test
    asyncio.run(test_generator())