#!/usr/bin/env python3
"""
Rapid Token Discovery System

This module implements a high-frequency token discovery system that scans
every 30 seconds with diverse keywords from social media trends.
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
logger = logging.getLogger("rapid_discovery")

# Settings
KEYWORDS_FILE = "data/discovery_keywords.json"
SCAN_INTERVAL = 30  # 30 seconds
KEYWORD_UPDATE_INTERVAL = 40 * 60  # 40 minutes
MAX_KEYWORDS = 20
os.makedirs("data", exist_ok=True)

class KeywordGenerator:
    """Generates diverse keywords for token discovery"""
    
    def __init__(self, tweetscout_client=None):
        """Initialize the keyword generator"""
        from tweetscout_api_client import TweetScoutClient
        self.tweetscout = tweetscout_client or TweetScoutClient()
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
                    logger.info(f"Loaded {len(self.keywords)} keywords from file")
        except Exception as e:
            logger.error(f"Error loading keywords: {e}")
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
        except Exception as e:
            logger.error(f"Error saving keywords: {e}")
    
    def _initialize_fallback_keywords(self):
        """Initialize with fallback keywords if TweetScout fails"""
        # Create diverse crypto-related keywords
        self.keywords = [
            "solana", "memecoin", "defi", "crypto", "token", 
            "viral", "trending", "pump", "memetoken", "pancake",
            "jupiter", "raydium", "orca", "serum", "birdeye",
            "dogecoin", "bitcoin", "ethereum", "nft", "dao", 
            "MrLean"  # User requested keyword
        ]
        random.shuffle(self.keywords)
        logger.info(f"Initialized with {len(self.keywords)} fallback keywords")
    
    async def _get_trending_keywords_from_tweetscout(self) -> List[str]:
        """Get trending keywords from TweetScout API"""
        trending_keywords = []
        
        try:
            # Get trending tokens from TweetScout
            trends = await self.tweetscout.get_trending_topics()
            if trends:
                for trend in trends[:40]:  # Use top 40 trends
                    keyword = self._clean_keyword(trend)
                    if keyword and len(keyword) > 2:
                        trending_keywords.append(keyword)
            
            # If we don't have enough trends, get trending crypto tweets
            if len(trending_keywords) < MAX_KEYWORDS:
                crypto_tweets = await self.tweetscout.search_tweets("crypto OR solana OR memecoin OR defi", 50)
                if crypto_tweets:
                    for tweet in crypto_tweets:
                        # Extract hashtags and keywords from tweets
                        text = tweet.get("full_text", "")
                        if text:
                            # Extract hashtags
                            hashtags = [word[1:] for word in text.split() if word.startswith("#") and len(word) > 3]
                            for hashtag in hashtags:
                                keyword = self._clean_keyword(hashtag)
                                if keyword and len(keyword) > 2:
                                    trending_keywords.append(keyword)
            
            logger.info(f"Found {len(trending_keywords)} trending keywords from TweetScout")
            return trending_keywords
            
        except Exception as e:
            logger.error(f"Error getting trending keywords from TweetScout: {e}")
            return []
    
    def _clean_keyword(self, keyword: str) -> str:
        """Clean and normalize keyword"""
        # Remove punctuation and special characters
        keyword = "".join(c for c in keyword if c.isalnum() or c.isspace())
        
        # Convert to lowercase
        keyword = keyword.lower()
        
        # Remove common words
        common_words = {"the", "a", "an", "of", "in", "on", "at", "from", "to", "with", "by", "for", "about"}
        words = keyword.split()
        words = [word for word in words if word not in common_words]
        
        # Join back and return
        return "".join(words) if words else ""
    
    def _ensure_keyword_diversity(self, keywords: List[str]) -> List[str]:
        """Ensure keywords are diverse and not similar to each other"""
        diverse_keywords = []
        
        for keyword in keywords:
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
        a_set = set(a)
        b_set = set(b)
        
        if not a_set or not b_set:
            return 0
        
        intersection = len(a_set.intersection(b_set))
        union = len(a_set.union(b_set))
        
        return intersection / union
    
    async def update_keywords_if_needed(self) -> bool:
        """
        Update keywords if needed.
        
        Returns:
            True if keywords were updated, False otherwise
        """
        current_time = time.time()
        
        # Check if we need to update
        if current_time - self.last_update < KEYWORD_UPDATE_INTERVAL and len(self.keywords) >= 5:
            return False
        
        logger.info("Updating token discovery keywords...")
        
        # Get trending keywords from TweetScout
        trending_keywords = await self._get_trending_keywords_from_tweetscout()
        
        # If we couldn't get trending keywords, use fallback method
        if not trending_keywords:
            logger.warning("Failed to get trending keywords, using fallback method")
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
        
        logger.info(f"Updated keywords: {', '.join(new_keywords)}")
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

class RapidTokenDiscovery:
    """High-frequency token discovery system"""
    
    def __init__(self):
        """Initialize the token discovery system"""
        self.keyword_generator = KeywordGenerator()
        self.last_scan = 0
        self.running = False
    
    async def scan_for_tokens(self):
        """Scan for tokens using current keyword"""
        keyword = self.keyword_generator.get_next_keyword()
        logger.info(f"Scanning for tokens with keyword: {keyword}")
        
        # TODO: Implement token scanning with the keyword
        # This would integrate with your existing token discovery system
        # For now, we're just creating the rapid scanning framework
    
    async def update_keywords(self):
        """Update keywords if needed"""
        await self.keyword_generator.update_keywords_if_needed()
    
    async def run(self):
        """Run the token discovery system"""
        self.running = True
        
        logger.info("Starting rapid token discovery system")
        
        # Initial keyword update
        await self.update_keywords()
        
        while self.running:
            current_time = time.time()
            
            # Check if we need to scan
            if current_time - self.last_scan >= SCAN_INTERVAL:
                self.last_scan = current_time
                await self.scan_for_tokens()
            
            # Update keywords if needed (every KEYWORD_UPDATE_INTERVAL)
            await self.update_keywords()
            
            # Sleep a bit to avoid busy waiting
            await asyncio.sleep(1)
    
    def stop(self):
        """Stop the token discovery system"""
        self.running = False

async def test_rapid_discovery():
    """Test the rapid token discovery system"""
    discovery = RapidTokenDiscovery()
    
    # Run for a short time
    discovery_task = asyncio.create_task(discovery.run())
    
    # Let it run for a minute
    await asyncio.sleep(60)
    
    # Stop
    discovery.stop()
    await discovery_task

if __name__ == "__main__":
    asyncio.run(test_rapid_discovery())