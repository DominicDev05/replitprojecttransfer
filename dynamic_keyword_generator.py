#!/usr/bin/env python3
"""
Dynamic Keyword Generator

This module continuously generates new keywords for token discovery based on:
1. Current trends and viral topics
2. Social media monitoring 
3. Previous successful token patterns
4. Random combinations of effective prefixes/suffixes
5. Trending token analysis

Keywords are rotated to prevent reuse within 24 hours.
"""

import os
import sys
import time
import json
import random
import asyncio
import logging
import datetime
import traceback
import requests
import re
from typing import List, Dict, Set, Any, Optional
from collections import deque

# Import trending token discovery
try:
    from trending_token_discovery import TrendingTokenDiscovery
except ImportError:
    TrendingTokenDiscovery = None

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/keyword_generator.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("keyword_generator")

# Constants
DATA_DIR = "data"
KEYWORDS_FILE = os.path.join(DATA_DIR, "memecoin_keywords.json")
USED_KEYWORDS_FILE = os.path.join(DATA_DIR, "used_keywords.json")
TRENDING_TERMS_FILE = os.path.join(DATA_DIR, "trending_terms.json")
KEYWORD_BLACKLIST_FILE = os.path.join(DATA_DIR, "keyword_blacklist.json")
KEYWORD_REFRESH_INTERVAL = 60  # Generate a new keyword every 60 seconds
TRENDING_REFRESH_INTERVAL = 1200  # Regenerate trending keywords every 20 minutes (1200 seconds)
USED_KEYWORD_EXPIRY = 86400  # 24 hours in seconds

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs("logs", exist_ok=True)

class DynamicKeywordGenerator:
    """
    Dynamically generates and manages keywords for token discovery
    """
    
    def __init__(self):
        """Initialize the keyword generator"""
        # Current active keywords
        self.keywords = set()
        # Queue of used keywords with timestamps
        self.used_keywords = {}
        # Keywords blacklist
        self.blacklist = set()
        # Trending token discovery client
        self.trending_discovery = TrendingTokenDiscovery() if TrendingTokenDiscovery else None
        # Last trending refresh timestamp
        self.last_trending_refresh = 0
        # Trending keywords
        self.trending_keywords = set()
        # Prefix and suffix collections for generating combinations
        self.prefixes = [
            "baby", "mega", "moon", "doge", "pepe", "cat", "shib", "inu", 
            "sol", "magic", "ai", "gpt", "based", "chad", "alpha", "beta",
            "turbo", "hyper", "super", "ultra", "crypto", "meme", "viral",
            "trend", "pump", "rocket", "diamond", "gold", "silver", "iron",
            "maga", "trump", "biden", "elon", "musk", "zuck", "cook", "rare",
            "og", "meta", "web3", "defi", "nft", "dao", "king", "queen", "jack",
            "fast", "quick", "sonic", "flash", "cyber", "pixel", "game", "play",
            "win", "yolo", "fomo", "fud", "ape", "bull", "bear", "whale", "fish",
            "brain", "smart", "wise", "fool", "lucky", "rich", "poor", "funny",
            "happy", "sad", "mad", "crazy", "wild", "chill", "cool", "hot", "ice",
            "fire", "earth", "water", "wind", "storm", "rain", "snow", "sun", "star",
            "moon", "mars", "venus", "jupiter", "saturn", "uranus", "neptune", "pluto",
            "galaxy", "space", "cosmos", "universe", "world", "global", "local", "viral",
            "trend", "top", "best", "worst", "first", "last", "next", "prev", "new", "old",
            "young", "fresh", "stale", "rotten", "sweet", "sour", "bitter", "spicy", "hot",
            "cold", "warm", "cool", "big", "small", "tiny", "huge", "giant", "dwarf", "mini",
            "micro", "macro", "nano", "pico", "femto", "atto", "zepto", "yocto", "kilo", "mega",
            "giga", "tera", "peta", "exa", "zetta", "yotta", "red", "green", "blue", "yellow",
            "orange", "purple", "pink", "black", "white", "gray", "brown", "cyan", "magenta",
            "lime", "olive", "navy", "teal", "aqua", "coral", "gold", "silver", "bronze",
            "platinum", "titanium", "iron", "steel", "copper", "zinc", "lead", "tin", "nickel"
        ]
        self.suffixes = [
            "coin", "token", "finance", "money", "cash", "gold", "silver", "bronze",
            "platinum", "diamond", "emerald", "ruby", "sapphire", "amethyst", "topaz",
            "opal", "pearl", "jade", "onyx", "agate", "crystal", "quartz", "jasper",
            "moon", "star", "planet", "galaxy", "cosmos", "universe", "world", "earth",
            "inu", "dog", "cat", "bird", "fish", "shark", "whale", "dolphin", "octopus",
            "bear", "bull", "wolf", "fox", "rabbit", "tiger", "lion", "leopard", "cheetah",
            "dragon", "phoenix", "griffin", "unicorn", "pegasus", "centaur", "minotaur",
            "ai", "gpt", "chat", "bot", "machine", "learning", "neural", "network", "brain",
            "dao", "defi", "nft", "web3", "meta", "verse", "game", "play", "win", "prize",
            "rocket", "shuttle", "ship", "boat", "yacht", "jet", "plane", "car", "truck",
            "swap", "exchange", "trade", "sell", "buy", "hodl", "hold", "stake", "yield",
            "farm", "harvest", "grow", "bloom", "blossom", "flower", "tree", "forest",
            "king", "queen", "prince", "princess", "duke", "duchess", "lord", "lady",
            "knight", "wizard", "witch", "warlock", "sorcerer", "sorceress", "mage", "druid",
            "warrior", "paladin", "priest", "monk", "rogue", "hunter", "shaman", "necromancer",
            "wif", "hat", "bag", "sword", "shield", "armor", "weapon", "staff", "wand", "bow",
            "arrow", "axe", "hammer", "mace", "spear", "dagger", "blade", "knife", "gun", "rifle",
            "pistol", "shotgun", "cannon", "tank", "bomber", "fighter", "destroyer", "cruiser",
            "carrier", "submarine", "battleship", "dreadnought", "frigate", "corvette", "galleon"
        ]
        # List of viral topics and trends
        self.viral_topics = ["solana", "memecoin", "crypto", "token", "coin", "blockchain", "defi", "nft"]
        
        # Load existing data
        self.load_data()
        
        # Initialize trending topics if none were loaded
        if not self.viral_topics:
            self.update_trending_topics()
        
    def load_data(self):
        """Load existing keywords and blacklist"""
        try:
            # Load current keywords
            if os.path.exists(KEYWORDS_FILE):
                with open(KEYWORDS_FILE, 'r') as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        self.keywords = set(data)
                    elif isinstance(data, dict) and 'keywords' in data:
                        self.keywords = set(data['keywords'])
            
            # Load used keywords with timestamps
            if os.path.exists(USED_KEYWORDS_FILE):
                with open(USED_KEYWORDS_FILE, 'r') as f:
                    self.used_keywords = json.load(f)
            
            # Load blacklist
            if os.path.exists(KEYWORD_BLACKLIST_FILE):
                with open(KEYWORD_BLACKLIST_FILE, 'r') as f:
                    self.blacklist = set(json.load(f))
            
            # Load trending terms
            if os.path.exists(TRENDING_TERMS_FILE):
                with open(TRENDING_TERMS_FILE, 'r') as f:
                    self.viral_topics = json.load(f)
            
            logger.info(f"Loaded {len(self.keywords)} active keywords, {len(self.used_keywords)} used keywords, and {len(self.blacklist)} blacklisted keywords")
        
        except Exception as e:
            logger.error(f"Error loading keyword data: {e}")
            logger.error(traceback.format_exc())
    
    def save_data(self):
        """Save current keywords, used keywords, and blacklist"""
        try:
            # Save current keywords
            with open(KEYWORDS_FILE, 'w') as f:
                json.dump(list(self.keywords), f, indent=2)
            
            # Save used keywords with timestamps
            with open(USED_KEYWORDS_FILE, 'w') as f:
                json.dump(self.used_keywords, f, indent=2)
            
            # Save blacklist
            with open(KEYWORD_BLACKLIST_FILE, 'w') as f:
                json.dump(list(self.blacklist), f, indent=2)
            
            logger.info(f"Saved {len(self.keywords)} active keywords and {len(self.used_keywords)} used keywords")
        
        except Exception as e:
            logger.error(f"Error saving keyword data: {e}")
            logger.error(traceback.format_exc())
    
    def update_trending_topics(self):
        """
        Update list of trending topics from various sources
        
        This function could be expanded to pull from:
        - Twitter API (trending hashtags)
        - Reddit (top posts)
        - News headlines
        - Cryptocurrency trending topics
        """
        try:
            # For now, we'll use a simulated set of trending topics that changes over time
            # This could be replaced with actual API calls in the future
            
            base_trends = [
                "bitcoin", "ethereum", "solana", "meme", "ai", "defi", "nft", "dao",
                "trump", "biden", "election", "policy", "economy", "inflation", "market",
                "sports", "football", "basketball", "baseball", "hockey", "soccer", "tennis",
                "movies", "music", "celebrity", "hollywood", "netflix", "streaming", "viral",
                "tiktok", "instagram", "twitter", "facebook", "social", "youtube", "influencer",
                "gaming", "esports", "playstation", "xbox", "nintendo", "mobile", "pc", "vr",
                "food", "travel", "fitness", "health", "wellness", "lifestyle", "beauty",
                "fashion", "luxury", "discount", "sale", "shopping", "retail", "online",
                "technology", "gadget", "phone", "laptop", "tablet", "wearable", "smart",
                "environment", "climate", "sustainable", "green", "renewable", "clean", "energy",
                "science", "research", "innovation", "discovery", "breakthrough", "future",
                "space", "nasa", "spacex", "mars", "moon", "satellite", "telescope", "astronomy"
            ]
            
            # Add in some memecoin-specific keywords
            memecoin_trends = [
                "pepe", "doge", "shiba", "floki", "bonk", "wojak", "pepecoin", "shibainu",
                "catcoin", "hamster", "monke", "ape", "fox", "dragon", "chad", "alpha",
                "sigma", "based", "elon", "xrp", "lambo", "moon", "rocket", "diamond",
                "hands", "hodl", "fomo", "yolo", "gm", "gn", "king", "queen", "prince",
                "dogwifhat", "doggo", "wagmi", "ngmi", "punk", "wizard", "magic", "crypto",
                "cointrend", "memefest", "cryptoking", "dogverse", "kitten", "pup", "paw"
            ]
            
            # Get current time-based variations
            now = datetime.datetime.now()
            
            # Month names for better keywords
            month_names = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
            current_month = month_names[now.month - 1]
            
            time_trends = [
                f"{current_month}{now.day}", f"{now.month}{now.day}", f"spring{now.year}",
                f"summer{now.year}" if 5 <= now.month <= 8 else "",
                f"fall{now.year}" if 9 <= now.month <= 11 else "",
                f"winter{now.year}" if now.month == 12 or now.month <= 2 else "",
                f"today{now.day}", f"trend{now.day}", f"viral{now.month}", 
                f"{current_month}coin", f"{current_month}token", f"may{now.year}", 
                f"sol{now.day}", f"eth{now.day}",
                f"coin{now.day}", f"token{now.day}"
            ]
            
            # Filter empty strings
            time_trends = [t for t in time_trends if t]
            
            # Combine all trends
            all_trends = base_trends + memecoin_trends + time_trends + list(self.keywords)
            
            # If we have trends, select random ones
            if all_trends:
                # Select a few random ones
                selected_count = min(50, len(all_trends))  # Increased to 50 topics
                selected_trends = random.sample(all_trends, selected_count)
                
                # Update viral topics
                self.viral_topics = selected_trends
                
                # Save to file
                with open(TRENDING_TERMS_FILE, 'w') as f:
                    json.dump(selected_trends, f, indent=2)
                
                logger.info(f"Updated trending topics: {selected_trends[:5]}...")
            else:
                # If somehow we have no trends, use some defaults
                self.viral_topics = ["solana", "memecoin", "crypto", "token", "coin", "blockchain", "defi", "nft"]
                logger.warning("No trends available, using defaults")
            
        except Exception as e:
            logger.error(f"Error updating trending topics: {e}")
            logger.error(traceback.format_exc())
            # Set some default topics in case of error
            self.viral_topics = ["solana", "memecoin", "crypto", "token", "coin", "blockchain", "defi", "nft"]
            logger.warning("Error occurred, using default topics")
    
    def clean_used_keywords(self):
        """Remove expired used keywords (older than 24 hours)"""
        try:
            now = time.time()
            expired_keywords = []
            
            for keyword, timestamp in self.used_keywords.items():
                if now - timestamp > USED_KEYWORD_EXPIRY:
                    expired_keywords.append(keyword)
            
            for keyword in expired_keywords:
                del self.used_keywords[keyword]
            
            if expired_keywords:
                logger.info(f"Removed {len(expired_keywords)} expired keywords from used list")
                self.save_data()
        
        except Exception as e:
            logger.error(f"Error cleaning used keywords: {e}")
            logger.error(traceback.format_exc())
    
    def generate_random_keyword(self) -> str:
        """Generate a random keyword from prefix + suffix combinations"""
        prefix = random.choice(self.prefixes)
        suffix = random.choice(self.suffixes)
        
        # 50% chance of just returning prefix+suffix
        if random.random() < 0.5:
            return f"{prefix}{suffix}"
        
        # 25% chance of adding a number
        elif random.random() < 0.75:
            number = random.randint(1, 9999)
            position = random.choice(["prefix", "suffix"])
            
            if position == "prefix":
                return f"{number}{prefix}{suffix}"
            else:
                return f"{prefix}{suffix}{number}"
        
        # 25% chance of adding a symbol
        else:
            symbols = ["$", "_", "-", ".", "x"]
            symbol = random.choice(symbols)
            return f"{prefix}{symbol}{suffix}"
    
    def generate_trend_based_keyword(self) -> str:
        """Generate a keyword based on current trends"""
        # Periodically update trending topics (10% chance)
        if random.random() < 0.1 or not self.viral_topics:
            self.update_trending_topics()
            
        # If still no topics, use random keyword
        if not self.viral_topics:
            return self.generate_random_keyword()
        
        try:
            trend = random.choice(self.viral_topics)
            
            # Various transformations
            transformations = [
                lambda t: t,  # No change
                lambda t: f"{t}coin",
                lambda t: f"{t}token",
                lambda t: f"{t}{random.randint(1, 9999)}",
                lambda t: f"{random.choice(self.prefixes)}{t}",
                lambda t: f"{t}{random.choice(self.suffixes)}",
                lambda t: f"${t}",
                lambda t: f"{t}ai",
                lambda t: f"{t}eth",
                lambda t: f"{t}sol",
                lambda t: f"{t}inu",
                lambda t: f"baby{t}",
                lambda t: f"mega{t}",
                lambda t: f"{t}moon",
                lambda t: f"{t}pump",
                lambda t: f"king{t}",
                lambda t: f"{t}king",
                lambda t: f"{t}{random.choice(['x', 'y', 'z'])}", 
                lambda t: f"{random.choice(['mr', 'ms', 'dr', 'sir'])}{t}",
                lambda t: f"{t}{random.choice(['pro', 'max', 'plus', 'elite', 'premium', 'ultra'])}"
            ]
            
            transform = random.choice(transformations)
            return transform(trend)
        except (IndexError, KeyError):
            # Fallback to random keyword generation
            logger.warning("Error selecting trend, falling back to random keyword")
            return self.generate_random_keyword()
    
    def add_keyword(self, keyword: str) -> bool:
        """
        Add a new keyword to the active set
        
        Args:
            keyword: Keyword to add
            
        Returns:
            True if added, False if rejected
        """
        # Clean keyword - lowercase, remove spaces and special chars except $ and _
        keyword = keyword.lower().strip()
        keyword = re.sub(r'[^a-z0-9$_-]', '', keyword)
        
        # Check if valid
        if not keyword or len(keyword) < 3:
            logger.debug(f"Rejected keyword '{keyword}' (too short)")
            return False
        
        # Check if in blacklist
        if keyword in self.blacklist:
            logger.debug(f"Rejected keyword '{keyword}' (blacklisted)")
            return False
        
        # Check if used recently
        if keyword in self.used_keywords:
            logger.debug(f"Rejected keyword '{keyword}' (used recently)")
            return False
        
        # Add to keywords
        self.keywords.add(keyword)
        
        # Mark as used
        self.used_keywords[keyword] = time.time()
        
        logger.info(f"Added new keyword: '{keyword}'")
        return True
    
    def generate_new_keyword(self) -> Optional[str]:
        """
        Generate and add a new keyword
        
        Returns:
            The new keyword, or None if failed
        """
        # Prioritize newest trending topics (80% chance instead of 70%)
        if random.random() < 0.8:
            # Try to use the 10 most recent trending topics for better keyword freshness
            if self.viral_topics and len(self.viral_topics) >= 10:
                recent_topics = self.viral_topics[:10]  # Get 10 most recent topics
                trend = random.choice(recent_topics)
                # Generate keyword from recent trend
                transformations = [
                    lambda t: t,  # No change
                    lambda t: f"{t}coin",
                    lambda t: f"{t}token",
                    lambda t: f"{t}{random.randint(1, 9999)}",
                    lambda t: f"baby{t}",
                    lambda t: f"{t}moon",
                    lambda t: f"${t}",
                ]
                transform = random.choice(transformations)
                keyword = transform(trend)
            else:
                # Fall back to standard trend-based method
                keyword = self.generate_trend_based_keyword()
        else:
            keyword = self.generate_random_keyword()
        
        # Try to add
        if self.add_keyword(keyword):
            # Save changes
            self.save_data()
            return keyword
        
        # If failed, try a random one
        for _ in range(5):  # Try up to 5 more times
            keyword = self.generate_random_keyword()
            if self.add_keyword(keyword):
                # Save changes
                self.save_data()
                return keyword
        
        return None
    
    def get_active_keywords(self) -> List[str]:
        """Get list of currently active keywords"""
        return list(self.keywords)
    
    async def run(self):
        """Run the keyword generator continuously"""
        logger.info("Starting dynamic keyword generator")
        
        # Initial cleaning
        self.clean_used_keywords()
        
        # Perform initial trending topics update
        self.update_trending_topics()
        last_trending_update = time.time()
        
        try:
            while True:
                # Update trending topics every 20 minutes
                current_time = time.time()
                if current_time - last_trending_update >= TRENDING_REFRESH_INTERVAL:
                    logger.info("Scheduled update of trending topics (20-minute interval)")
                    self.update_trending_topics()
                    last_trending_update = current_time
                
                # Generate a new keyword (prioritize newest patterns)
                keyword = self.generate_new_keyword()
                if keyword:
                    logger.info(f"Generated new keyword: {keyword}")
                
                # Clean used keywords occasionally
                if random.random() < 0.1:  # 10% chance each iteration
                    self.clean_used_keywords()
                
                # Wait for next cycle
                await asyncio.sleep(KEYWORD_REFRESH_INTERVAL)
        
        except asyncio.CancelledError:
            logger.info("Keyword generator task cancelled")
            # Save data before exiting
            self.save_data()
        
        except Exception as e:
            logger.error(f"Error in keyword generator: {e}")
            logger.error(traceback.format_exc())
            # Save data before exiting
            self.save_data()

async def main():
    """Main function"""
    generator = DynamicKeywordGenerator()
    await generator.run()

if __name__ == "__main__":
    asyncio.run(main())