#!/usr/bin/env python3
"""
High-Frequency Token Discovery System

This module integrates with the existing token discovery system to provide
high-frequency (every 30 seconds) scanning with diverse keywords generated
from social media trends.
"""

import os
import json
import time
import random
import logging
import asyncio
from typing import List, Dict, Any, Set, Optional
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("high_freq_discovery")

# Settings
KEYWORDS_FILE = "data/diverse_keywords.json"
SCAN_INTERVAL = 30  # 30 seconds
KEYWORD_UPDATE_INTERVAL = 40 * 60  # 40 minutes
MAX_KEYWORDS = 20
os.makedirs("data", exist_ok=True)

class SmartKeywordGenerator:
    """Generates diverse keywords for token discovery from social trends"""
    
    def __init__(self):
        """Initialize the smart keyword generator"""
        self.keywords = []
        self.last_update = 0
        self.current_index = 0
        self.used_keywords = set()
        self._load_keywords()
    
    def _load_keywords(self):
        """Load keywords from file"""
        try:
            if os.path.exists(KEYWORDS_FILE):
                with open(KEYWORDS_FILE, "r") as f:
                    data = json.load(f)
                    self.keywords = data.get("keywords", [])
                    self.last_update = data.get("timestamp", 0)
                    self.used_keywords = set(data.get("used", []))
                    logger.info(f"Loaded {len(self.keywords)} diverse keywords from file")
        except Exception as e:
            logger.error(f"Error loading diverse keywords: {e}")
            # Initialize with fallback keywords if loading fails
            self._initialize_fallback_keywords()
    
    def _save_keywords(self):
        """Save keywords to file"""
        try:
            with open(KEYWORDS_FILE, "w") as f:
                data = {
                    "keywords": self.keywords,
                    "timestamp": self.last_update,
                    "used": list(self.used_keywords)
                }
                json.dump(data, f)
                logger.info(f"Saved {len(self.keywords)} diverse keywords to file")
        except Exception as e:
            logger.error(f"Error saving diverse keywords: {e}")
    
    def _initialize_fallback_keywords(self):
        """Initialize with fallback keywords"""
        # Base keywords
        base_keywords = [
            "solana", "memecoin", "defi", "crypto", "token", 
            "viral", "trending", "pump", "memetoken", "pancake",
            "jupiter", "raydium", "orca", "serum", "birdeye",
            "dogecoin", "bitcoin", "ethereum", "nft", "dao", 
            "MrLean",  # User requested keyword
            "pepe", "shiba", "doge", "moon", "elon", "musk",
            "meta", "verse", "ai", "gpt", "exchange", "swap",
            "ape", "monkey", "cat", "dog", "frog", "bull", "bear"
        ]
        
        # Generate diverse combinations
        self.keywords = []
        
        # Add some base keywords directly
        self.keywords.extend(random.sample(base_keywords, min(10, len(base_keywords))))
        
        # Add some combined keywords
        for _ in range(10):
            if len(self.keywords) >= MAX_KEYWORDS:
                break
            
            # Combine two random words
            word1 = random.choice(base_keywords)
            word2 = random.choice(base_keywords)
            
            # Skip if same word or already used
            if word1 == word2 or f"{word1}{word2}" in self.keywords:
                continue
            
            self.keywords.append(f"{word1}{word2}")
        
        # Shuffle
        random.shuffle(self.keywords)
        
        # Trim to MAX_KEYWORDS
        self.keywords = self.keywords[:MAX_KEYWORDS]
        
        logger.info(f"Initialized with {len(self.keywords)} fallback diverse keywords")
    
    def _extract_trends_from_social_data(self) -> List[str]:
        """
        Extract trends from social data.
        
        Note: This simulates extracting trends from social data as the TweetScout API
        requires additional setup. In production, this would use the real API.
        """
        # Crypto and meme-related keywords
        crypto_keywords = [
            "sol", "solana", "btc", "bitcoin", "eth", "ethereum", 
            "crypto", "memecoin", "token", "bsc", "binance", "bnb",
            "altcoin", "meme", "defi", "nft", "dao", "metaverse",
            "web3", "blockchain", "wallet", "exchange", "trade",
            "chart", "price", "market", "cap", "volume", "dex",
            "cex", "swap", "liquidity", "pool", "farm", "stake",
            "yield", "apy", "apr", "token", "coin", "airdrop",
            "early", "gem", "moon", "pump", "dump", "hodl", "fomo",
            "rug", "pull", "safe", "launch", "fair", "presale",
            "ico", "ido", "ieo", "launchpad", "private", "seed",
            "venture", "capital", "vc", "fund", "invest", "trader",
            "trading", "bot", "algorithm", "AI", "ML", "data",
            "analytics", "indicator", "signal", "trend", "breakout"
        ]
        
        # Animal and meme themes
        meme_themes = [
            "dog", "cat", "frog", "ape", "monkey", "fish", "bird",
            "dragon", "unicorn", "bear", "bull", "wolf", "fox",
            "pepe", "wojak", "doge", "shiba", "akita", "floki",
            "elon", "musk", "zuck", "mark", "jack", "jeff", "bezos",
            "gates", "bill", "satoshi", "vitalik", "sam", "ftx",
            "twitter", "x", "meta", "facebook", "instagram", "tiktok",
            "youtube", "reddit", "discord", "telegram", "signal",
            "game", "play", "earn", "p2e", "gpt", "chat", "openai",
            "tesla", "spacex", "nasa", "mars", "moon", "rocket",
            "COPD", "alpha", "beta", "delta", "sigma", "omega",
            "chad", "karen", "boomer", "zoomer", "millennial", "gen",
            "baby", "daddy", "mama", "king", "queen", "prince", "princess",
            "wizard", "witch", "magic", "spell", "potion", "elixir",
            "sword", "shield", "armor", "weapon", "gun", "knife"
        ]
        
        # Current trending keywords (simulated)
        current_trending = [
            "MrLean", "solana", "memecoin", "elon", "twitter"
        ]
        
        # Generate diverse keyword combinations
        all_keywords = []
        
        # Add some trending keywords directly
        all_keywords.extend(current_trending)
        
        # Add some crypto keywords
        all_keywords.extend(random.sample(crypto_keywords, min(10, len(crypto_keywords))))
        
        # Add some meme themes
        all_keywords.extend(random.sample(meme_themes, min(10, len(meme_themes))))
        
        # Add some combined keywords
        for _ in range(20):
            word1 = random.choice(crypto_keywords)
            word2 = random.choice(meme_themes)
            
            if random.random() < 0.5:
                all_keywords.append(f"{word1}{word2}")
            else:
                all_keywords.append(f"{word2}{word1}")
        
        # Shuffle and return
        random.shuffle(all_keywords)
        return all_keywords
    
    def _ensure_keyword_diversity(self, keywords: List[str]) -> List[str]:
        """Ensure keywords are diverse and not similar to each other"""
        diverse_keywords = []
        
        for keyword in keywords:
            # Skip if too short
            if len(keyword) < 3:
                continue
                
            # Skip if already used recently
            if keyword in self.used_keywords:
                continue
            
            # Skip if too similar to already selected keywords
            if any(self._similarity(keyword, k) > 0.7 for k in diverse_keywords):
                continue
            
            diverse_keywords.append(keyword)
            
            # Limit to MAX_KEYWORDS
            if len(diverse_keywords) >= MAX_KEYWORDS:
                break
        
        return diverse_keywords
    
    def _similarity(self, a: str, b: str) -> float:
        """Calculate similarity between two strings (0-1)"""
        a_set = set(a.lower())
        b_set = set(b.lower())
        
        if not a_set or not b_set:
            return 0
        
        intersection = len(a_set.intersection(b_set))
        union = len(a_set.union(b_set))
        
        return intersection / union
    
    def update_keywords_if_needed(self) -> bool:
        """
        Update keywords if needed.
        
        Returns:
            True if keywords were updated, False otherwise
        """
        current_time = time.time()
        
        # Check if we need to update
        if current_time - self.last_update < KEYWORD_UPDATE_INTERVAL and len(self.keywords) >= 5:
            return False
        
        logger.info("Updating diverse token discovery keywords...")
        
        # Extract trends from social data
        trending_keywords = self._extract_trends_from_social_data()
        
        # If we couldn't get trending keywords, use fallback method
        if not trending_keywords:
            logger.warning("Failed to extract trends, using fallback method")
            self._initialize_fallback_keywords()
            self.last_update = current_time
            self._save_keywords()
            return True
        
        # Ensure keyword diversity
        new_keywords = self._ensure_keyword_diversity(trending_keywords)
        
        # If we don't have enough keywords, add some from our fallback set
        if len(new_keywords) < MAX_KEYWORDS:
            fallback_pool = [
                "solana", "memecoin", "defi", "crypto", "token", 
                "viral", "trending", "pump", "memetoken", "pancake",
                "jupiter", "raydium", "orca", "serum", "birdeye",
                "dogecoin", "bitcoin", "ethereum", "nft", "dao",
                "MrLean",  # User requested keyword
                "moon", "finance", "market", "trade", "exchange",
                "stake", "yield", "farm", "pool", "liquidity",
                "swap", "airdrop", "gem", "altcoin", "blockchain"
            ]
            
            # Filter out already used keywords
            fallback_pool = [k for k in fallback_pool if k not in new_keywords and k not in self.used_keywords]
            
            # Shuffle and add as many as needed
            random.shuffle(fallback_pool)
            new_keywords.extend(fallback_pool[:MAX_KEYWORDS - len(new_keywords)])
        
        # Update keywords
        self.keywords = new_keywords
        self.last_update = current_time
        self.current_index = 0
        
        # Add to used keywords
        self.used_keywords.update(new_keywords)
        
        # Keep used keywords reasonable
        if len(self.used_keywords) > 100:
            # Convert to list, trim, and convert back to set
            used_list = list(self.used_keywords)
            self.used_keywords = set(used_list[-100:])
        
        # Save to file
        self._save_keywords()
        
        logger.info(f"Updated diverse keywords: {', '.join(new_keywords)}")
        return True
    
    def get_next_keyword(self) -> str:
        """Get the next keyword for token discovery"""
        if not self.keywords:
            return "solana"
        
        # Get current keyword
        keyword = self.keywords[self.current_index]
        
        # Update index for next call
        self.current_index = (self.current_index + 1) % len(self.keywords)
        
        return keyword

class HighFrequencyDiscovery:
    """
    High-frequency token discovery system that interfaces with the existing
    token discovery pipeline.
    """
    
    def __init__(self):
        """Initialize the high-frequency discovery system"""
        self.keyword_generator = SmartKeywordGenerator()
        self.last_scan = 0
        self.running = False
        
        # Import discovery modules
        from optimized_dex_discovery import OptimizedDexDiscovery
        from birdeye_api_v2 import EnhancedBirdEyeClient
        
        # Initialize discovery components
        self.dex_discovery = OptimizedDexDiscovery()
        self.birdeye_client = EnhancedBirdEyeClient()
    
    async def scan_for_tokens_with_keyword(self, keyword: str):
        """
        Scan for tokens using a specific keyword.
        
        Args:
            keyword: Keyword to use for scanning
        """
        logger.info(f"Scanning for tokens with keyword: {keyword}")
        
        try:
            # Try BirdEye search first
            birdeye_tokens = await self.birdeye_client.search_tokens(keyword)
            if birdeye_tokens:
                logger.info(f"Found {len(birdeye_tokens)} tokens from BirdEye using keyword '{keyword}'")
                # Process these tokens in your existing pipeline
                # self.process_tokens(birdeye_tokens)
            
            # Try DexScreener search
            dex_tokens = await self.dex_discovery.search_tokens(keyword)
            if dex_tokens:
                logger.info(f"Found {len(dex_tokens)} tokens from DexScreener using keyword '{keyword}'")
                # Process these tokens in your existing pipeline
                # self.process_tokens(dex_tokens)
            
        except Exception as e:
            logger.error(f"Error scanning for tokens with keyword '{keyword}': {e}")
    
    async def run_high_frequency_discovery(self):
        """Run the high-frequency discovery process"""
        self.running = True
        
        logger.info("Starting high-frequency token discovery system")
        
        # Initial keyword update
        self.keyword_generator.update_keywords_if_needed()
        
        while self.running:
            current_time = time.time()
            
            # Check if we need to scan
            if current_time - self.last_scan >= SCAN_INTERVAL:
                self.last_scan = current_time
                
                # Get next keyword
                keyword = self.keyword_generator.get_next_keyword()
                
                # Scan for tokens
                await self.scan_for_tokens_with_keyword(keyword)
            
            # Update keywords if needed (every KEYWORD_UPDATE_INTERVAL)
            self.keyword_generator.update_keywords_if_needed()
            
            # Sleep a bit to avoid busy waiting
            await asyncio.sleep(1)
    
    def stop(self):
        """Stop the high-frequency discovery system"""
        self.running = False

# Main function to run the high-frequency discovery system
async def run_high_frequency_discovery():
    """Run the high-frequency discovery system"""
    discovery = HighFrequencyDiscovery()
    await discovery.run_high_frequency_discovery()

if __name__ == "__main__":
    # Run the high-frequency discovery system
    asyncio.run(run_high_frequency_discovery())