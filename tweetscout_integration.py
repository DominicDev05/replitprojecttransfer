#!/usr/bin/env python3
"""
TweetScout Integration for Smart Keyword Generation

This module integrates with TweetScout API to generate diverse keywords
for the high-frequency token discovery system.
"""

import os
import json
import time
import random
import logging
import aiohttp
import asyncio
from typing import List, Dict, Any, Set, Optional
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("tweetscout_integration")

# API key from environment
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY")
API_BASE_URL = "https://api.tweetscout.io/v2"

# Cache settings
CACHE_FILE = "data/tweetscout_keywords.json"
KEYWORD_UPDATE_INTERVAL = 40 * 60  # 40 minutes
os.makedirs("data", exist_ok=True)

class TweetScoutKeywordGenerator:
    """Generates diverse keywords from TweetScout data"""
    
    def __init__(self):
        """Initialize the TweetScout keyword generator"""
        self.api_key = TWEETSCOUT_API_KEY
        self.session = None
        self.keywords = []
        self.last_update = 0
        self.current_index = 0
        self.keyword_history = set()
        self.crypto_list_id = "1293195277246828545"  # Crypto influencers list
        self._load_cache()
    
    def _load_cache(self):
        """Load cached keywords"""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, "r") as f:
                    data = json.load(f)
                    self.keywords = data.get("keywords", [])
                    self.last_update = data.get("timestamp", 0)
                    self.keyword_history = set(data.get("history", []))
                    logger.info(f"Loaded {len(self.keywords)} keywords from TweetScout cache")
        except Exception as e:
            logger.error(f"Error loading TweetScout cache: {e}")
            self._generate_fallback_keywords()
    
    def _save_cache(self):
        """Save keywords to cache"""
        try:
            with open(CACHE_FILE, "w") as f:
                data = {
                    "keywords": self.keywords,
                    "timestamp": self.last_update,
                    "history": list(self.keyword_history)
                }
                json.dump(data, f)
                logger.info(f"Saved {len(self.keywords)} keywords to TweetScout cache")
        except Exception as e:
            logger.error(f"Error saving TweetScout cache: {e}")
    
    def _generate_fallback_keywords(self):
        """Generate fallback keywords if TweetScout API is unavailable"""
        # Base crypto-related keywords
        base_keywords = [
            "solana", "memecoin", "defi", "crypto", "token", 
            "viral", "trending", "pump", "memetoken", "pancake",
            "jupiter", "raydium", "orca", "serum", "birdeye",
            "dogecoin", "bitcoin", "ethereum", "nft", "dao", 
            "MrLean",  # User requested keyword
            "pepe", "shiba", "doge", "moon", "elon", "musk"
        ]
        
        # Generate diverse combinations
        self.keywords = []
        
        # Add some base keywords directly
        self.keywords.extend(random.sample(base_keywords, min(10, len(base_keywords))))
        
        # Add some combined keywords
        for _ in range(10):
            if len(self.keywords) >= 20:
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
        
        # Ensure we have MrLean
        if "MrLean" not in self.keywords:
            self.keywords[0] = "MrLean"
        
        logger.info(f"Generated {len(self.keywords)} fallback keywords")
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            self.session = aiohttp.ClientSession()
    
    async def close(self):
        """Close the session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def _make_request(self, endpoint: str, params: Dict[str, Any] = None, method: str = "GET") -> Optional[Dict[str, Any]]:
        """
        Make a request to the TweetScout API.
        
        Args:
            endpoint: API endpoint to call
            params: Query parameters
            method: HTTP method (GET or POST)
            
        Returns:
            Response data or None on failure
        """
        await self.ensure_session()
        
        url = f"{API_BASE_URL}/{endpoint}"
        
        # Try multiple header formats to handle possible API changes
        headers = {
            "x-api-key": self.api_key,
            "apikey": self.api_key,
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0"
        }
        
        try:
            if method.upper() == "GET":
                async with self.session.get(url, headers=headers, params=params, timeout=30) as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        response_text = await response.text()
                        logger.warning(f"TweetScout API returned status code {response.status} for GET {endpoint}: {response_text[:200]}")
                        
                        # Try alternative endpoint format if we get a 404
                        if response.status == 404:
                            alt_url = f"{API_BASE_URL.replace('/v2', '/v1')}/{endpoint}"
                            logger.info(f"Trying alternative endpoint: {alt_url}")
                            async with self.session.get(alt_url, headers=headers, params=params, timeout=30) as alt_response:
                                if alt_response.status == 200:
                                    return await alt_response.json()
                        return None
            else:  # POST
                async with self.session.post(url, headers=headers, json=params, timeout=30) as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        response_text = await response.text()
                        logger.warning(f"TweetScout API returned status code {response.status} for POST {endpoint}: {response_text[:200]}")
                        
                        # Try alternative endpoint format if we get a 404
                        if response.status == 404:
                            alt_url = f"{API_BASE_URL.replace('/v2', '/v1')}/{endpoint}"
                            logger.info(f"Trying alternative endpoint: {alt_url}")
                            async with self.session.post(alt_url, headers=headers, json=params, timeout=30) as alt_response:
                                if alt_response.status == 200:
                                    return await alt_response.json()
                        return None
        except asyncio.TimeoutError:
            logger.error(f"Timeout while making request to TweetScout API: {endpoint}")
            return None
        except Exception as e:
            logger.error(f"Error making request to TweetScout API: {e}")
            return None
    
    async def get_list_tweets(self) -> List[Dict[str, Any]]:
        """
        Get tweets from the crypto influencers list.
        
        Returns:
            List of tweets
        """
        # Try the list-tweets endpoint first
        params = {"list_id": self.crypto_list_id}
        response = await self._make_request("list-tweets", params)
        
        if response and "tweets" in response:
            logger.info(f"Successfully got tweets from list: {len(response['tweets'])} tweets")
            return response["tweets"]
        
        # If that fails, try the search-tweets endpoint as an alternative
        logger.info("List-tweets endpoint failed, trying search-tweets as fallback")
        search_query = "crypto OR solana OR memecoin OR defi OR token"
        search_response = await self.search_tweets(search_query)
        
        if search_response and len(search_response) > 0:
            logger.info(f"Successfully got tweets from search: {len(search_response)} tweets")
            return search_response
            
        # If both fail, try an alternative endpoint
        logger.info("Trying followers-stats as an alternative data source")
        alt_response = await self._make_request("followers-stats", {"user_id": "1467726470533754880"})  # Official Solana Twitter
        
        if alt_response and "categories" in alt_response:
            tweets = []
            # Convert follower stats to pseudo-tweets for keyword extraction
            for category in alt_response.get("categories", []):
                name = category.get("name", "")
                count = category.get("count", 0)
                if name and count > 10:
                    tweets.append({
                        "full_text": f"#{name} #{name.replace(' ', '')} is trending in Solana with {count} followers",
                        "entities": {
                            "hashtags": [{"text": name}, {"text": name.replace(" ", "")}],
                            "symbols": []
                        }
                    })
            
            if tweets:
                logger.info(f"Created {len(tweets)} pseudo-tweets from follower stats")
                return tweets
        
        return []
    
    async def search_tweets(self, query: str) -> List[Dict[str, Any]]:
        """
        Search for tweets.
        
        Args:
            query: Search query
            
        Returns:
            List of tweets
        """
        params = {"query": query}
        response = await self._make_request("search-tweets", params, method="POST")
        
        if response and "statuses" in response:
            return response["statuses"]
        
        return []
    
    def _extract_keywords_from_tweets(self, tweets: List[Dict[str, Any]]) -> List[str]:
        """
        Extract keywords from tweets.
        
        Args:
            tweets: List of tweets
            
        Returns:
            List of keywords
        """
        keywords = []
        
        for tweet in tweets:
            # Extract hashtags
            entities = tweet.get("entities", {})
            hashtags = entities.get("hashtags", [])
            
            for hashtag in hashtags:
                tag = hashtag.get("text", "").lower()
                if tag and len(tag) > 2:
                    keywords.append(tag)
            
            # Extract cashtags (like $BTC)
            symbols = entities.get("symbols", [])
            for symbol in symbols:
                tag = symbol.get("text", "").lower()
                if tag and len(tag) > 2:
                    keywords.append(tag)
            
            # Extract words from text
            text = tweet.get("full_text", "")
            
            # Look for crypto-related words
            crypto_keywords = ["token", "coin", "crypto", "solana", "sol", "nft", "defi", "dao"]
            for word in text.lower().split():
                # Clean the word
                word = "".join(c for c in word if c.isalnum())
                
                if word and len(word) > 3:
                    # Check if it contains any crypto keyword
                    if any(k in word for k in crypto_keywords):
                        keywords.append(word)
        
        return keywords
    
    def _ensure_keyword_diversity(self, raw_keywords: List[str], max_keywords: int = 20) -> List[str]:
        """
        Ensure keywords are diverse and not similar to each other.
        
        Args:
            raw_keywords: Raw keywords from tweets
            max_keywords: Maximum number of keywords
            
        Returns:
            List of diverse keywords
        """
        if not raw_keywords:
            return []
        
        # Clean and normalize keywords
        cleaned_keywords = []
        for keyword in raw_keywords:
            # Skip if too short
            if len(keyword) < 3:
                continue
            
            # Clean keyword
            clean_keyword = "".join(c for c in keyword if c.isalnum() or c.isspace())
            clean_keyword = clean_keyword.lower()
            
            # Skip common words
            common_words = {"the", "and", "for", "with", "this", "that", "from", "what", "when", "why", "how"}
            if clean_keyword in common_words:
                continue
            
            # Apply additional crypto filtering
            if len(clean_keyword) >= 3 and clean_keyword not in cleaned_keywords:
                cleaned_keywords.append(clean_keyword)
        
        # Ensure diversity
        diverse_keywords = []
        for keyword in cleaned_keywords:
            # Skip if already in history
            if keyword in self.keyword_history:
                continue
            
            # Skip if too similar to already selected keywords
            if any(self._similarity(keyword, k) > 0.7 for k in diverse_keywords):
                continue
            
            diverse_keywords.append(keyword)
            self.keyword_history.add(keyword)
            
            if len(diverse_keywords) >= max_keywords:
                break
        
        # If we don't have enough diverse keywords, add MrLean and some fallbacks
        if len(diverse_keywords) < max_keywords:
            fallbacks = ["MrLean", "solana", "memecoin", "crypto", "token", "defi"]
            for fallback in fallbacks:
                if fallback not in diverse_keywords and len(diverse_keywords) < max_keywords:
                    diverse_keywords.append(fallback)
                    self.keyword_history.add(fallback)
        
        # Ensure "MrLean" is included as requested by the user
        if "MrLean" not in diverse_keywords:
            diverse_keywords[0] = "MrLean"
        
        return diverse_keywords
    
    def _similarity(self, a: str, b: str) -> float:
        """
        Calculate similarity between two strings.
        
        Args:
            a: First string
            b: Second string
            
        Returns:
            Similarity score (0-1)
        """
        a_set = set(a.lower())
        b_set = set(b.lower())
        
        if not a_set or not b_set:
            return 0
        
        intersection = len(a_set.intersection(b_set))
        union = len(a_set.union(b_set))
        
        return intersection / union
    
    async def update_keywords(self) -> bool:
        """
        Update keywords from TweetScout data.
        
        Returns:
            True if keywords were updated, False otherwise
        """
        current_time = time.time()
        
        # Check if we need to update
        if current_time - self.last_update < KEYWORD_UPDATE_INTERVAL and self.keywords:
            return False
        
        logger.info("Updating keywords from TweetScout...")
        
        try:
            # Get tweets from crypto influencers list
            list_tweets = await self.get_list_tweets()
            
            # Get trending crypto tweets
            search_tweets_crypto = await self.search_tweets("crypto OR solana OR memecoin OR defi OR token")
            
            # Get trending meme tweets
            search_tweets_meme = await self.search_tweets("meme OR doge OR pepe OR wojak OR elon OR shiba")
            
            # Combine all tweets
            all_tweets = list_tweets + search_tweets_crypto + search_tweets_meme
            
            if not all_tweets:
                logger.warning("No tweets found from TweetScout, using fallback keywords")
                self._generate_fallback_keywords()
                return True
            
            # Extract keywords from tweets
            raw_keywords = self._extract_keywords_from_tweets(all_tweets)
            
            if not raw_keywords:
                logger.warning("No keywords extracted from tweets, using fallback keywords")
                self._generate_fallback_keywords()
                return True
            
            # Ensure keyword diversity
            new_keywords = self._ensure_keyword_diversity(raw_keywords)
            
            if not new_keywords:
                logger.warning("No diverse keywords generated, using fallback keywords")
                self._generate_fallback_keywords()
                return True
            
            # Update keywords
            self.keywords = new_keywords
            self.last_update = current_time
            self.current_index = 0
            
            # Save to cache
            self._save_cache()
            
            logger.info(f"Updated keywords from TweetScout: {', '.join(new_keywords)}")
            return True
            
        except Exception as e:
            logger.error(f"Error updating keywords from TweetScout: {e}")
            self._generate_fallback_keywords()
            return True
    
    def get_next_keyword(self) -> str:
        """
        Get the next keyword for token discovery.
        
        Returns:
            Next keyword
        """
        if not self.keywords:
            return "solana"
        
        # Get current keyword
        keyword = self.keywords[self.current_index]
        
        # Update index for next call
        self.current_index = (self.current_index + 1) % len(self.keywords)
        
        return keyword

async def test_tweetscout_integration():
    """Test the TweetScout integration"""
    generator = TweetScoutKeywordGenerator()
    
    # Update keywords
    updated = await generator.update_keywords()
    print(f"Keywords updated: {updated}")
    
    # Print keywords
    print(f"Current keywords: {generator.keywords}")
    
    # Print next keyword a few times
    for _ in range(5):
        print(f"Next keyword: {generator.get_next_keyword()}")
    
    await generator.close()

# Export a singleton instance for use by other modules
tweetscout = TweetScoutKeywordGenerator()

if __name__ == "__main__":
    asyncio.run(test_tweetscout_integration())