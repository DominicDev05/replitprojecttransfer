#!/usr/bin/env python3
"""
TweetScout API Fallback Module

This module provides fallback mechanisms when the TweetScout API 
is experiencing outages or rate limits.
"""

import os
import time
import json
import random
import logging
import asyncio
import aiohttp
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("tweetscout_fallback")

# API key from environment
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY")
API_BASE_URL = "https://api.tweetscout.io/v2"

# Cache settings
CACHE_FILE = "data/tweetscout_cache.json"
CACHE_EXPIRY = 3600  # 1 hour
os.makedirs("data", exist_ok=True)

class TweetScoutFallback:
    """
    TweetScout fallback system that provides alternative data when
    the primary API is unavailable.
    """
    
    def __init__(self):
        """Initialize the TweetScout fallback system"""
        self.api_key = TWEETSCOUT_API_KEY
        self.cache = {}
        self.fallback_data = {}
        self.session = None
        self.api_health = False
        self.health_check_time = 0
        self.health_check_interval = 300  # 5 minutes
        self._load_cache()
        self._load_trending_keywords()
    
    def _load_cache(self):
        """Load TweetScout data from cache"""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, "r") as f:
                    cache_data = json.load(f)
                    # Filter out expired entries
                    current_time = time.time()
                    self.cache = {
                        k: v for k, v in cache_data.items()
                        if current_time - v.get("timestamp", 0) < CACHE_EXPIRY
                    }
                    logger.info(f"Loaded {len(self.cache)} items from TweetScout cache")
        except Exception as e:
            logger.error(f"Error loading TweetScout cache: {e}")
            self.cache = {}
    
    def _load_trending_keywords(self):
        """Load trending crypto keywords for fallback use"""
        # These keywords are frequently used in crypto trending discussions
        self.trending_keywords = [
            "memecoin", "solana", "airdrop", "presale", "jupiter", "raydium", 
            "bonk", "pump", "launchpad", "elon", "walmart", "breakout", "bull",
            "new listing", "gem", "100x", "hodl", "moon", "dex", "nft", "defi",
            "gamefi", "alpha", "degen", "fomo", "trader", "bot", "chart", "orca",
            "burn", "liquidity", "coin", "market", "token", "wallet", "stake",
            "yield", "crypto", "exchange", "decentralized", "protocol", "launch"
        ]
        
        # Generate some variations with $ prefix and numbers
        variations = []
        for kw in self.trending_keywords[:20]:
            variations.append(f"${kw}")
            variations.append(f"{kw}2025")
            variations.append(f"{kw.upper()}")
        
        self.trending_keywords.extend(variations)
    
    def _save_cache(self):
        """Save TweetScout data to cache"""
        try:
            with open(CACHE_FILE, "w") as f:
                json.dump(self.cache, f)
        except Exception as e:
            logger.error(f"Error saving TweetScout cache: {e}")
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            self.session = aiohttp.ClientSession(
                headers={
                    "Accept": "application/json",
                    "User-Agent": "SolanaTokenScanner/2.0"
                }
            )
    
    async def close(self):
        """Close the session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def check_api_health(self) -> bool:
        """
        Check TweetScout API health status
        
        Returns:
            True if API is healthy, False otherwise
        """
        current_time = time.time()
        
        # Only check every 5 minutes to avoid excessive API calls
        if current_time - self.health_check_time < self.health_check_interval:
            return self.api_health
            
        self.health_check_time = current_time
        
        await self.ensure_session()
        
        try:
            logger.info(f"Checking TweetScout API health")
            
            # Try a simple endpoint to check health
            url = f"{API_BASE_URL}/list-tweets"
            params = {"list_id": "1405205204938407939"}  # A popular crypto list
            
            headers = {"x-api-key": self.api_key}
            
            async with self.session.get(url, headers=headers, params=params, timeout=5) as response:
                if response.status == 200:
                    self.api_health = True
                    logger.info("TweetScout API is healthy")
                else:
                    response_text = await response.text()
                    self.api_health = False
                    logger.warning(f"TweetScout API health check failed with status {response.status}: {response_text[:200]}")
                
                return self.api_health
                
        except Exception as e:
            self.api_health = False
            logger.error(f"Error checking TweetScout API health: {e}")
            return False
    
    async def get_trending_keywords(self, count: int = 20) -> List[str]:
        """
        Get trending keywords from Twitter, with fallback mechanism
        
        Args:
            count: Number of keywords to return
            
        Returns:
            List of trending keywords
        """
        # Check cache first
        cache_key = f"trending_keywords_{count}"
        if cache_key in self.cache:
            cache_entry = self.cache[cache_key]
            current_time = time.time()
            
            if current_time - cache_entry.get("timestamp", 0) < 3600:  # 1 hour
                logger.info(f"Found trending keywords in cache")
                return cache_entry.get("keywords", [])
        
        # Check API health
        api_healthy = await self.check_api_health()
        
        if not api_healthy:
            logger.warning(f"TweetScout API is unavailable, using fallback keywords")
            return self._get_fallback_keywords(count)
        
        # Try to get from API
        await self.ensure_session()
        
        # Try multiple endpoints to get trending data
        endpoints = [
            {"url": f"{API_BASE_URL}/list-tweets", "params": {"list_id": "1405205204938407939"}},
            {"url": f"{API_BASE_URL}/search-tweets", "params": {"query": "solana memecoin"}},
            {"url": f"{API_BASE_URL}/user-tweets", "params": {"username": "solana"}}
        ]
        
        tweets = []
        
        for endpoint in endpoints:
            if tweets:
                break
                
            try:
                headers = {"x-api-key": self.api_key}
                
                async with self.session.get(endpoint["url"], headers=headers, params=endpoint["params"], timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        tweets = data.get("tweets", [])
                        if tweets:
                            logger.info(f"Got {len(tweets)} tweets from {endpoint['url']}")
                            break
                    else:
                        logger.warning(f"Failed to get tweets from {endpoint['url']}, status: {response.status}")
            except Exception as e:
                logger.error(f"Error getting tweets from {endpoint['url']}: {e}")
        
        if not tweets:
            logger.warning("Failed to get tweets from all endpoints, using fallback keywords")
            return self._get_fallback_keywords(count)
        
        # Extract keywords from tweets
        keywords = []
        
        for tweet in tweets:
            text = tweet.get("full_text", "")
            
            # Extract hashtags and cashtags
            import re
            hashtags = re.findall(r'#(\w+)', text)
            cashtags = re.findall(r'\$(\w+)', text)
            
            # Add with proper prefixes
            for tag in hashtags:
                if len(tag) > 2:
                    keywords.append(f"#{tag.lower()}")
            
            for tag in cashtags:
                if len(tag) > 2:
                    keywords.append(f"${tag.lower()}")
            
            # Extract common crypto terms
            crypto_terms = ["token", "coin", "memecoin", "solana", "launch"]
            for term in crypto_terms:
                if term.lower() in text.lower():
                    keywords.append(term.lower())
        
        # Deduplicate keywords
        unique_keywords = list(set(keywords))
        
        # If we don't have enough keywords, add fallbacks
        if len(unique_keywords) < count:
            fallbacks = self._get_fallback_keywords(count - len(unique_keywords))
            unique_keywords.extend(fallbacks)
        
        # Trim to requested count
        result = unique_keywords[:count]
        
        # Cache the result
        self.cache[cache_key] = {
            "keywords": result,
            "timestamp": time.time()
        }
        self._save_cache()
        
        logger.info(f"Generated {len(result)} trending keywords")
        return result
    
    def _get_fallback_keywords(self, count: int) -> List[str]:
        """
        Get fallback trending keywords when API is unavailable
        
        Args:
            count: Number of keywords to return
            
        Returns:
            List of trending keywords
        """
        # Ensure we have enough unique keywords to sample from
        if len(self.trending_keywords) < count:
            # Generate more variations if needed
            for i in range(100):
                self.trending_keywords.append(f"sol{random.randint(1000, 9999)}")
                self.trending_keywords.append(f"token{random.randint(100, 999)}")
        
        # Randomly sample from trending keywords
        selected = random.sample(self.trending_keywords, min(count, len(self.trending_keywords)))
        
        logger.info(f"Generated {len(selected)} fallback keywords")
        return selected

async def test_fallback():
    """Test the TweetScout fallback system"""
    fallback = TweetScoutFallback()
    
    try:
        # Test API health
        health = await fallback.check_api_health()
        print(f"API health: {health}")
        
        # Test trending keywords
        keywords = await fallback.get_trending_keywords(20)
        
        print(f"Trending keywords: {keywords}")
        
    finally:
        await fallback.close()

if __name__ == "__main__":
    asyncio.run(test_fallback())