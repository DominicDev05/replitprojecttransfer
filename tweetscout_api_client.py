#!/usr/bin/env python3
"""
TweetScout API Client

This module provides a client for the TweetScout API to get trending discussions
and social sentiment for Solana tokens.
"""

import os
import time
import json
import random
import logging
import asyncio
import aiohttp
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("tweetscout_api")

# API key from environment
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY")
API_BASE_URL = "https://api.tweetscout.io/v2"

# Cache settings
CACHE_FILE = "data/tweetscout_api_cache.json"
CACHE_EXPIRY = 3600  # 1 hour
os.makedirs("data", exist_ok=True)

class TweetScoutAPIClient:
    """
    Client for the TweetScout API to get trending discussions and social sentiment
    for Solana tokens.
    """
    
    def __init__(self):
        """Initialize the TweetScout API client"""
        self.api_key = TWEETSCOUT_API_KEY
        self.cache = {}
        self.session = None
        self.last_request_time = 0
        self.request_interval = 2  # 2 seconds between requests to avoid rate limits
        self.circuit_open = False
        self.circuit_open_time = 0
        self.circuit_reset_timeout = 300  # 5 minutes
        self.failure_count = 0
        self.failure_threshold = 5
        self._load_cache()
    
    def _load_cache(self):
        """Load cache from file"""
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
                    logger.info(f"Loaded {len(self.cache)} items from TweetScout API cache")
        except Exception as e:
            logger.error(f"Error loading TweetScout API cache: {e}")
            self.cache = {}
    
    def _save_cache(self):
        """Save cache to file"""
        try:
            with open(CACHE_FILE, "w") as f:
                json.dump(self.cache, f)
        except Exception as e:
            logger.error(f"Error saving TweetScout API cache: {e}")
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """
        Get a value from cache.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        if key in self.cache:
            cache_entry = self.cache[key]
            current_time = time.time()
            
            if current_time - cache_entry.get("timestamp", 0) < CACHE_EXPIRY:
                return cache_entry.get("data")
                
        return None
    
    def _add_to_cache(self, key: str, value: Any):
        """
        Add a value to cache.
        
        Args:
            key: Cache key
            value: Value to cache
        """
        self.cache[key] = {
            "data": value,
            "timestamp": time.time()
        }
        
        # Save to disk if we have a lot of items or it's been a while
        if len(self.cache) % 20 == 0:
            self._save_cache()
    
    def _open_circuit_breaker(self):
        """Open the circuit breaker"""
        self.circuit_open = True
        self.circuit_open_time = time.time()
        logger.warning("Circuit breaker opened for TweetScout API due to repeated failures")
    
    def _check_circuit_breaker(self) -> bool:
        """
        Check if circuit breaker is open.
        
        Returns:
            True if circuit is closed (requests allowed), False if open
        """
        if not self.circuit_open:
            return True
            
        current_time = time.time()
        if current_time - self.circuit_open_time > self.circuit_reset_timeout:
            self.circuit_open = False
            self.failure_count = 0
            logger.info("Circuit breaker reset for TweetScout API")
            return True
            
        return False
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            self.session = aiohttp.ClientSession()
    
    async def close(self):
        """Close the session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def _make_request(self, endpoint: str, method: str = "GET", 
                           params: Optional[Dict[str, Any]] = None, 
                           json_data: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """
        Make a request to the TweetScout API.
        
        Args:
            endpoint: API endpoint to call
            method: HTTP method (GET or POST)
            params: Query parameters for GET requests
            json_data: JSON data for POST requests
            
        Returns:
            Response data or None on failure
        """
        # Check circuit breaker
        if not self._check_circuit_breaker():
            logger.warning(f"Circuit breaker open, skipping request to {endpoint}")
            return None
        
        # Rate limiting
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        
        if time_since_last_request < self.request_interval:
            await asyncio.sleep(self.request_interval - time_since_last_request)
        
        self.last_request_time = time.time()
        
        # Make the request
        await self.ensure_session()
        
        url = f"{API_BASE_URL}/{endpoint}"
        
        # Header format is "x-api-key" according to documentation
        headers = {"x-api-key": self.api_key}
        
        try:
            if method.upper() == "GET":
                async with self.session.get(url, headers=headers, params=params, timeout=20) as response:
                    if response.status == 200:
                        result = await response.json()
                        # Reset failure count on success
                        self.failure_count = 0
                        logger.debug(f"Successfully retrieved data from {endpoint}")
                        return result
                    else:
                        response_text = await response.text()
                        self.failure_count += 1
                        logger.warning(f"TweetScout API returned status code {response.status} for {method} {endpoint}: {response_text[:200]}")
                        
                        if self.failure_count >= self.failure_threshold:
                            self._open_circuit_breaker()
                            
                        return None
            elif method.upper() == "POST":
                async with self.session.post(url, headers=headers, json=json_data, timeout=20) as response:
                    if response.status == 200:
                        result = await response.json()
                        # Reset failure count on success
                        self.failure_count = 0
                        logger.debug(f"Successfully sent data to {endpoint}")
                        return result
                    else:
                        response_text = await response.text()
                        self.failure_count += 1
                        logger.warning(f"TweetScout API returned status code {response.status} for {method} {endpoint}: {response_text[:200]}")
                        
                        if self.failure_count >= self.failure_threshold:
                            self._open_circuit_breaker()
                            
                        return None
        except asyncio.TimeoutError:
            self.failure_count += 1
            logger.error(f"Timeout while making request to TweetScout API: {endpoint}")
            
            if self.failure_count >= self.failure_threshold:
                self._open_circuit_breaker()
                
            return None
        except Exception as e:
            self.failure_count += 1
            logger.error(f"Error making request to TweetScout API: {e}")
            
            if self.failure_count >= self.failure_threshold:
                self._open_circuit_breaker()
                
            return None
    
    async def get_list_tweets(self, list_id: str, cursor: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Get tweets from a Twitter list.
        
        Args:
            list_id: Twitter list ID
            cursor: Pagination cursor
            
        Returns:
            List tweets data or None on failure
        """
        # Check cache first
        cache_key = f"list_tweets_{list_id}_{cursor}"
        cached_data = self._get_from_cache(cache_key)
        
        if cached_data:
            logger.info(f"Using cached list tweets for list {list_id}")
            return cached_data
        
        # Build params
        params = {"list_id": list_id}
        if cursor:
            params["cursor"] = cursor
        
        # Make request
        result = await self._make_request("list-tweets", "GET", params)
        
        if result:
            self._add_to_cache(cache_key, result)
            
        return result
    
    async def search_tweets(self, query: str, cursor: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Search for tweets.
        
        Args:
            query: Search query
            cursor: Pagination cursor
            
        Returns:
            Search results or None on failure
        """
        # Check cache first
        cache_key = f"search_tweets_{query}_{cursor}"
        cached_data = self._get_from_cache(cache_key)
        
        if cached_data:
            logger.info(f"Using cached search results for query '{query}'")
            return cached_data
        
        # Build params
        params = {"query": query}
        if cursor:
            params["cursor"] = cursor
        
        # Make request
        result = await self._make_request("search-tweets", "GET", params)
        
        if result:
            self._add_to_cache(cache_key, result)
            
        return result
    
    async def get_user_tweets(self, username: str, cursor: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Get tweets from a user's timeline.
        
        Args:
            username: Twitter username
            cursor: Pagination cursor
            
        Returns:
            User tweets or None on failure
        """
        # Check cache first
        cache_key = f"user_tweets_{username}_{cursor}"
        cached_data = self._get_from_cache(cache_key)
        
        if cached_data:
            logger.info(f"Using cached tweets for user @{username}")
            return cached_data
        
        # Build params
        params = {"username": username}
        if cursor:
            params["cursor"] = cursor
        
        # Make request
        result = await self._make_request("user-tweets", "GET", params)
        
        if result:
            self._add_to_cache(cache_key, result)
            
        return result
    
    async def get_followers_stats(self, query: str) -> Optional[Dict[str, Any]]:
        """
        Get stats about a user's followers.
        
        Args:
            query: Twitter username or list name
            
        Returns:
            Followers stats or None on failure
        """
        # Check cache first
        cache_key = f"followers_stats_{query}"
        cached_data = self._get_from_cache(cache_key)
        
        if cached_data:
            logger.info(f"Using cached followers stats for '{query}'")
            return cached_data
        
        # Build params
        params = {"query": query}
        
        # Make request
        result = await self._make_request("followers-stats", "GET", params)
        
        if result:
            self._add_to_cache(cache_key, result)
            
        return result
    
    async def extract_token_mentions(self, tweets: List[Dict[str, Any]]) -> List[str]:
        """
        Extract token mentions from tweets.
        
        Args:
            tweets: List of tweets
            
        Returns:
            List of token symbols or addresses
        """
        token_mentions = []
        
        for tweet in tweets:
            text = tweet.get("full_text", "")
            
            # Extract cashtags like $SOL
            import re
            cashtags = re.findall(r'\$([A-Za-z0-9_]+)', text)
            for cashtag in cashtags:
                if len(cashtag) >= 2 and len(cashtag) <= 10:
                    token_mentions.append(cashtag)
            
            # Extract Solana addresses (if any)
            sol_addresses = re.findall(r'[A-HJ-NP-Za-km-z1-9]{32,44}', text)
            token_mentions.extend(sol_addresses)
        
        # Return unique mentions
        return list(set(token_mentions))
    
    async def get_token_social_data(self, token_symbol: str) -> Dict[str, Any]:
        """
        Get social data for a token.
        
        Args:
            token_symbol: Token symbol or name
            
        Returns:
            Social data including mentions, sentiment, and trending status
        """
        # Check cache first
        cache_key = f"token_social_{token_symbol.lower()}"
        cached_data = self._get_from_cache(cache_key)
        
        if cached_data:
            logger.info(f"Using cached social data for token {token_symbol}")
            return cached_data
        
        # Search for token mentions
        search_results = await self.search_tweets(f"${token_symbol} solana")
        
        if not search_results:
            search_results = await self.search_tweets(token_symbol)
        
        tweets = search_results.get("tweets", []) if search_results else []
        
        # Calculate social metrics
        mention_count = len(tweets)
        
        # Calculate basic sentiment
        positive_count = 0
        negative_count = 0
        
        for tweet in tweets:
            text = tweet.get("full_text", "").lower()
            
            # Very basic sentiment detection
            positive_terms = ["moon", "bullish", "buy", "up", "good", "great", "amazing"]
            negative_terms = ["dump", "bearish", "sell", "down", "bad", "terrible", "scam"]
            
            for term in positive_terms:
                if term in text:
                    positive_count += 1
                    break
                    
            for term in negative_terms:
                if term in text:
                    negative_count += 1
                    break
        
        # Calculate sentiment ratio (0.5 is neutral)
        sentiment = 0.5  # default neutral
        if positive_count + negative_count > 0:
            sentiment = positive_count / (positive_count + negative_count)
        
        # Check if trending
        is_trending = mention_count > 5
        
        # Package data
        social_data = {
            "mention_count": mention_count,
            "sentiment": sentiment,
            "is_trending": is_trending,
            "positive_count": positive_count,
            "negative_count": negative_count,
            "tweets": tweets[:5]  # Store a few sample tweets
        }
        
        # Cache the result
        self._add_to_cache(cache_key, social_data)
        
        return social_data
    
    async def get_trending_tokens(self) -> List[str]:
        """
        Get trending token symbols from Twitter.
        
        Returns:
            List of trending token symbols
        """
        # Try multiple crypto-related lists
        crypto_lists = [
            "1405205204938407939",  # Popular crypto list
            "1341106312784326657",  # Another crypto list
            "917756082387668992"     # Third crypto list
        ]
        
        all_tweets = []
        
        for list_id in crypto_lists:
            list_data = await self.get_list_tweets(list_id)
            
            if list_data:
                tweets = list_data.get("tweets", [])
                all_tweets.extend(tweets)
                
                if len(all_tweets) >= 100:
                    break
        
        # If we couldn't get list tweets, try search fallback
        if len(all_tweets) < 10:
            search_queries = ["solana token", "solana memecoin", "solana crypto"]
            
            for query in search_queries:
                search_data = await self.search_tweets(query)
                
                if search_data:
                    tweets = search_data.get("tweets", [])
                    all_tweets.extend(tweets)
                    
                    if len(all_tweets) >= 100:
                        break
        
        # Extract token mentions
        token_mentions = await self.extract_token_mentions(all_tweets)
        
        return token_mentions
    
    async def get_trending_keywords(self) -> List[str]:
        """
        Get trending keywords from Twitter.
        
        Returns:
            List of trending keywords related to Solana tokens
        """
        # Try to get tweets from multiple sources
        all_tweets = []
        
        # Try list tweets first
        list_data = await self.get_list_tweets("1405205204938407939")  # Popular crypto list
        
        if list_data:
            tweets = list_data.get("tweets", [])
            all_tweets.extend(tweets)
        
        # Try search as backup
        if len(all_tweets) < 20:
            search_terms = ["solana new token", "solana launch", "solana gem"]
            
            for term in search_terms:
                search_data = await self.search_tweets(term)
                
                if search_data:
                    tweets = search_data.get("tweets", [])
                    all_tweets.extend(tweets)
                    
                    if len(all_tweets) >= 50:
                        break
        
        # Try user tweets as last resort
        if len(all_tweets) < 20:
            user_accounts = ["solana", "solanagems", "SolanaDaily"]
            
            for username in user_accounts:
                user_data = await self.get_user_tweets(username)
                
                if user_data:
                    tweets = user_data.get("tweets", [])
                    all_tweets.extend(tweets)
                    
                    if len(all_tweets) >= 50:
                        break
        
        # Extract keywords from tweets
        keywords = []
        
        for tweet in all_tweets:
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
            
            # Extract words that might be tokens
            words = text.split()
            for word in words:
                word = word.strip().lower()
                
                # Words that might be tokens: uppercase, or contain "coin", "token", etc.
                if (word.isupper() and len(word) >= 3 and len(word) <= 8) or \
                   any(term in word for term in ["token", "coin", "nft", "swap", "dex"]):
                    keywords.append(word)
        
        # Deduplicate and filter nonsense
        unique_keywords = []
        for kw in keywords:
            kw = kw.lower()
            if (len(kw) >= 3 and len(kw) <= 20) and kw not in unique_keywords:
                unique_keywords.append(kw)
        
        # If we have too few keywords, add some common ones
        if len(unique_keywords) < 10:
            common_keywords = [
                "solana", "memecoin", "airdrop", "presale", "jupiter", "raydium", 
                "bonk", "pump", "launchpad", "meme"
            ]
            for kw in common_keywords:
                if kw not in unique_keywords:
                    unique_keywords.append(kw)
        
        return unique_keywords[:50]  # Limit to 50 keywords

async def test_client():
    """Test the TweetScout API client"""
    client = TweetScoutAPIClient()
    
    try:
        # Get trending tokens
        trending_tokens = await client.get_trending_tokens()
        print(f"Trending tokens: {trending_tokens[:10]}")
        
        # Get trending keywords
        trending_keywords = await client.get_trending_keywords()
        print(f"Trending keywords: {trending_keywords[:10]}")
        
        # Get token social data
        if trending_tokens:
            token = trending_tokens[0]
            social_data = await client.get_token_social_data(token)
            print(f"Social data for {token}: {social_data}")
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(test_client())