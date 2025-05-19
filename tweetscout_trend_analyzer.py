#!/usr/bin/env python3
"""
TweetScout Trend Analyzer

This module integrates with TweetScout API to analyze trending topics on X (Twitter)
and generates diverse keywords for token discovery.
"""

import os
import json
import time
import random
import asyncio
import logging
import aiohttp
from typing import List, Dict, Any, Set, Optional
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("tweetscout_analyzer")

# API key from environment
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY")
API_BASE_URL = "https://api.tweetscout.io"

# Cache settings
CACHE_FILE = "data/trend_keywords.json"
os.makedirs("data", exist_ok=True)

class TweetScoutTrendAnalyzer:
    """
    Analyzes trends from TweetScout API and generates diverse keywords for token discovery.
    """
    
    def __init__(self):
        """Initialize the trend analyzer"""
        self.api_key = TWEETSCOUT_API_KEY
        self.session = None
        self.current_keywords = []
        self.last_update = 0
        self.update_interval = 40 * 60  # 40 minutes in seconds
        self.keyword_history = set()
        self.keyword_index = 0
        self._load_cache()
    
    def _load_cache(self):
        """Load cached trend keywords"""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, "r") as f:
                    data = json.load(f)
                    self.current_keywords = data.get("keywords", [])
                    self.last_update = data.get("timestamp", 0)
                    self.keyword_history = set(data.get("history", []))
                    logger.info(f"Loaded {len(self.current_keywords)} keywords from cache")
        except Exception as e:
            logger.error(f"Error loading trend cache: {e}")
    
    def _save_cache(self):
        """Save trend keywords to cache"""
        try:
            with open(CACHE_FILE, "w") as f:
                data = {
                    "keywords": self.current_keywords,
                    "timestamp": self.last_update,
                    "history": list(self.keyword_history)
                }
                json.dump(data, f)
        except Exception as e:
            logger.error(f"Error saving trend cache: {e}")
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            self.session = aiohttp.ClientSession()
    
    async def close(self):
        """Close the session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def _make_request(self, endpoint: str, params: Dict[str, Any] = None) -> Optional[Dict[str, Any]]:
        """
        Make a request to the TweetScout API.
        
        Args:
            endpoint: API endpoint to call
            params: Query parameters
            
        Returns:
            Response data or None on failure
        """
        await self.ensure_session()
        
        url = f"{API_BASE_URL}/{endpoint}"
        headers = {"X-API-KEY": self.api_key}
        
        try:
            async with self.session.get(url, headers=headers, params=params, timeout=30) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    logger.warning(f"TweetScout API returned status code {response.status} for {endpoint}")
                    return None
        except asyncio.TimeoutError:
            logger.error(f"Timeout while making request to TweetScout API: {endpoint}")
            return None
        except Exception as e:
            logger.error(f"Error making request to TweetScout API: {e}")
            return None
    
    async def get_trending_topics(self) -> List[str]:
        """
        Get trending topics from TweetScout API.
        
        Returns:
            List of trending topics
        """
        topics = []
        
        # Get trending topics from TweetScout
        trends_data = await self._make_request("v2/trends")
        
        if trends_data and "trends" in trends_data:
            for trend in trends_data["trends"][:50]:  # Get top 50 trends
                # Extract topic name and clean it
                topic = trend.get("name", "").strip()
                if topic and len(topic) > 2:
                    # Remove # and @ symbols
                    if topic.startswith("#") or topic.startswith("@"):
                        topic = topic[1:]
                    topics.append(topic)
        
        # Get trending crypto tweets
        crypto_params = {"query": "crypto OR bitcoin OR solana OR ethereum", "count": 50}
        crypto_data = await self._make_request("v2/search/tweets", crypto_params)
        
        if crypto_data and "statuses" in crypto_data:
            for tweet in crypto_data["statuses"]:
                # Extract hashtags and user mentions
                entities = tweet.get("entities", {})
                
                for hashtag in entities.get("hashtags", []):
                    tag_text = hashtag.get("text", "").strip().lower()
                    if tag_text and len(tag_text) > 2:
                        topics.append(tag_text)
                
                for mention in entities.get("user_mentions", []):
                    screen_name = mention.get("screen_name", "").strip().lower()
                    if screen_name and len(screen_name) > 2:
                        topics.append(screen_name)
        
        # Get crypto influencer tweets
        influencer_data = await self._make_request("v2/list/tweets", {
            "list_id": "1293195277246828545",  # Crypto influencers list
            "count": 30
        })
        
        if influencer_data and "tweets" in influencer_data:
            for tweet in influencer_data["tweets"]:
                # Extract hashtags and user mentions
                entities = tweet.get("entities", {})
                
                for hashtag in entities.get("hashtags", []):
                    tag_text = hashtag.get("text", "").strip().lower()
                    if tag_text and len(tag_text) > 2:
                        topics.append(tag_text)
        
        # Return unique topics
        return list(set(topics))
    
    def _extract_keyword_from_topic(self, topic: str) -> str:
        """
        Extract a clean keyword from a topic.
        
        Args:
            topic: Raw topic from TweetScout
            
        Returns:
            Clean keyword
        """
        # Remove common prefixes
        prefixes = ["the", "a", "an"]
        words = topic.lower().split()
        if words and words[0] in prefixes:
            words = words[1:]
        
        if not words:
            return topic.lower()
        
        # For multi-word topics, sometimes just take the most significant word
        if len(words) > 1 and random.random() < 0.4:  # 40% chance
            # Skip common words
            significant_words = [w for w in words if len(w) > 3 and w not in ["with", "this", "that", "from", "have", "what"]]
            if significant_words:
                return random.choice(significant_words)
        
        # Otherwise, use the full topic or a substring
        keyword = "".join(words)
        
        # Sometimes add a modifier
        if random.random() < 0.2:  # 20% chance
            modifiers = ["token", "coin", "defi", "dao", "moon", "pump", "cash", "money", "chain", "sol"]
            keyword = f"{keyword}{random.choice(modifiers)}"
        
        return keyword
    
    def _ensure_diverse_keywords(self, topics: List[str], count: int = 20) -> List[str]:
        """
        Ensure we have diverse keywords with no repetition or similarity.
        
        Args:
            topics: Raw topics from TweetScout
            count: Number of keywords to generate
            
        Returns:
            List of diverse keywords
        """
        if not topics:
            return []
        
        keywords = []
        used_words = set()
        
        # Shuffle topics to ensure randomness
        random.shuffle(topics)
        
        for topic in topics:
            # Skip if we have enough keywords
            if len(keywords) >= count:
                break
            
            # Extract keyword
            keyword = self._extract_keyword_from_topic(topic)
            
            # Skip if too short
            if len(keyword) < 3:
                continue
            
            # Skip if contains any used word to ensure diversity
            if any(word in keyword for word in used_words if len(word) > 3):
                continue
            
            # Skip if in history
            if keyword in self.keyword_history:
                continue
            
            # Skip if too similar to any existing keyword
            if any(self._similarity_score(keyword, k) > 0.5 for k in keywords):
                continue
            
            # Add to keywords and track words
            keywords.append(keyword)
            used_words.update(keyword.split())
            self.keyword_history.add(keyword)
        
        # If we don't have enough keywords, add some random ones
        crypto_keywords = [
            "memecoin", "solana", "ethereum", "bitcoin", "defi", "crypto",
            "altcoin", "token", "pancake", "uniswap", "sushiswap", "raydium",
            "jupiter", "serum", "solsea", "metaplex", "phantom", "wallet",
            "blockchain", "nft", "daonft", "metaverse", "staking", "yield",
            "airdrop", "rugpull", "safemoon", "doge", "shiba", "floki",
            "moonshot", "pump", "dump", "hodl", "whale", "bullish", "bearish"
        ]
        
        while len(keywords) < count:
            # Generate a random keyword
            base = random.choice(crypto_keywords)
            if random.random() < 0.5:  # 50% chance to combine two
                base += random.choice(crypto_keywords)
            
            # Skip if too similar to any existing keyword
            if any(self._similarity_score(base, k) > 0.5 for k in keywords):
                continue
            
            # Skip if in history
            if base in self.keyword_history:
                continue
            
            # Add to keywords
            keywords.append(base)
            self.keyword_history.add(base)
        
        return keywords[:count]  # Ensure we don't exceed count
    
    def _similarity_score(self, a: str, b: str) -> float:
        """
        Calculate similarity score between two strings.
        
        Args:
            a: First string
            b: Second string
            
        Returns:
            Similarity score (0-1)
        """
        # Simple character overlap for now
        a_set = set(a)
        b_set = set(b)
        
        if not a_set or not b_set:
            return 0
        
        overlap = len(a_set.intersection(b_set))
        return overlap / min(len(a_set), len(b_set))
    
    async def update_keywords_if_needed(self) -> bool:
        """
        Update keywords if the update interval has passed.
        
        Returns:
            True if keywords were updated, False otherwise
        """
        current_time = time.time()
        
        # Check if we need to update
        if current_time - self.last_update < self.update_interval and self.current_keywords:
            return False
        
        # Get trending topics
        trending_topics = await self.get_trending_topics()
        
        if not trending_topics:
            logger.warning("No trending topics found, skipping keyword update")
            return False
        
        # Generate diverse keywords
        new_keywords = self._ensure_diverse_keywords(trending_topics)
        
        if not new_keywords:
            logger.warning("Failed to generate new keywords")
            return False
        
        # Update keywords
        self.current_keywords = new_keywords
        self.last_update = current_time
        self.keyword_index = 0
        
        # Save to cache
        self._save_cache()
        
        logger.info(f"Updated keywords: {', '.join(new_keywords)}")
        return True
    
    def get_next_keyword(self) -> str:
        """
        Get the next keyword for token discovery.
        
        Returns:
            Next keyword
        """
        if not self.current_keywords:
            return "solana"
        
        # Get next keyword
        keyword = self.current_keywords[self.keyword_index]
        
        # Update index
        self.keyword_index = (self.keyword_index + 1) % len(self.current_keywords)
        
        return keyword

async def test_analyzer():
    """Test the trend analyzer"""
    analyzer = TweetScoutTrendAnalyzer()
    
    # Update keywords
    updated = await analyzer.update_keywords_if_needed()
    print(f"Keywords updated: {updated}")
    
    # Print keywords
    print(f"Current keywords: {analyzer.current_keywords}")
    
    # Print next keyword a few times
    for _ in range(5):
        print(f"Next keyword: {analyzer.get_next_keyword()}")
    
    await analyzer.close()

if __name__ == "__main__":
    asyncio.run(test_analyzer())