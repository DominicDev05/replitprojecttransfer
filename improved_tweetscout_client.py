#!/usr/bin/env python3
"""
Enhanced TweetScout API Client

This module provides a more resilient TweetScout API client that handles
authentication issues, server errors, and implements smart fallbacks.

Features:
1. Multiple authentication header formats
2. Automatic fallback to working endpoints
3. Smart caching for reliability during outages
4. Exponential backoff for rate limits
"""

import os
import time
import json
import random
import asyncio
import logging
from typing import Dict, List, Any, Optional, Tuple, Set
import aiohttp
from datetime import datetime, timedelta
import traceback

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("improved_tweetscout")

# Cache settings
CACHE_FILE = "tweetscout_cache.json"
CACHE_EXPIRY = 3600 * 8  # 8 hours for general cache
KEYWORDS_CACHE_EXPIRY = 3600 * 12  # 12 hours for keywords

class ImprovedTweetScoutClient:
    """Enhanced TweetScout API client with resilient error handling"""
    
    def __init__(self, cache_file: str = CACHE_FILE):
        """Initialize the client with robust error handling"""
        self.api_key = os.environ.get("TWEETSCOUT_API_KEY")
        self.base_url = "https://api.tweetscout.io/v2"
        self.cache_file = cache_file
        self.cache = {}
        self.keywords_cache = {}
        self.last_requests = {}
        self.min_request_interval = 1.0  # seconds
        self.session = None
        self.working_header_format = None
        self.working_list_id = None
        
        # Popular crypto Twitter lists to try
        self.crypto_lists = [
            "1405205204938407939",  # Popular crypto list
            "1341106312784326657",  # Another crypto list
            "917756082387668992",   # Third crypto list
            "1723405467429322797"   # Crypto trending list
        ]
        
        # Header format variations to try
        self.header_formats = [
            {"ApiKey": self.api_key},
            {"x-api-key": self.api_key},
            {"X-API-KEY": self.api_key},
            {"api-key": self.api_key},
            {"Authorization": f"Bearer {self.api_key}"}
        ]
        
        # Load cached data
        self._load_cache()
    
    def _load_cache(self) -> None:
        """Load cache from file"""
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, 'r') as f:
                    data = json.load(f)
                    self.cache = data.get('cache', {})
                    self.keywords_cache = data.get('keywords_cache', {})
                    self.working_header_format = data.get('working_header_format')
                    self.working_list_id = data.get('working_list_id')
                    logger.info(f"Loaded {len(self.cache)} items from cache")
                    logger.info(f"Loaded {len(self.keywords_cache)} keyword sets from cache")
                    if self.working_header_format:
                        logger.info(f"Loaded working header format: {list(self.working_header_format.keys())[0]}")
                    if self.working_list_id:
                        logger.info(f"Loaded working list ID: {self.working_list_id}")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.cache = {}
            self.keywords_cache = {}
    
    def _save_cache(self) -> None:
        """Save cache to file"""
        try:
            data = {
                'cache': self.cache,
                'keywords_cache': self.keywords_cache,
                'working_header_format': self.working_header_format,
                'working_list_id': self.working_list_id
            }
            with open(self.cache_file, 'w') as f:
                json.dump(data, f)
            logger.info(f"Saved {len(self.cache)} items to cache")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """Get a value from cache if not expired"""
        if key in self.cache:
            timestamp, value = self.cache[key]
            if time.time() - timestamp < CACHE_EXPIRY:
                return value
        return None
    
    def _add_to_cache(self, key: str, value: Any) -> None:
        """Add a value to cache"""
        self.cache[key] = (time.time(), value)
        
        # Save cache periodically (every 100 items or once per hour)
        if len(self.cache) % 100 == 0 or not hasattr(self, 'last_save') or time.time() - self.last_save > 3600:
            self._save_cache()
            self.last_save = time.time()
    
    def _get_keywords_from_cache(self) -> List[str]:
        """Get keywords from cache if not expired"""
        if 'keywords' in self.keywords_cache:
            timestamp, keywords = self.keywords_cache['keywords']
            if time.time() - timestamp < KEYWORDS_CACHE_EXPIRY:
                return keywords
        return []
    
    def _add_keywords_to_cache(self, keywords: List[str]) -> None:
        """Add keywords to cache"""
        self.keywords_cache['keywords'] = (time.time(), keywords)
        self._save_cache()
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
            self.last_save = time.time()
    
    async def close(self) -> None:
        """Close the session and save cache"""
        if self.session and not self.session.closed:
            await self.session.close()
        self._save_cache()
    
    async def _throttle_request(self, endpoint: str) -> None:
        """Throttle requests to avoid rate limiting"""
        now = time.time()
        if endpoint in self.last_requests:
            elapsed = now - self.last_requests[endpoint]
            if elapsed < self.min_request_interval:
                await asyncio.sleep(self.min_request_interval - elapsed)
        self.last_requests[endpoint] = time.time()
    
    async def _make_request(self, 
                           endpoint: str, 
                           params: Optional[Dict[str, Any]] = None, 
                           method: str = "GET",
                           use_cached_working_format: bool = True,
                           retry_count: int = 0) -> Optional[Any]:
        """
        Make a request to the TweetScout API with multiple authentication attempts
        
        Args:
            endpoint: API endpoint (without base URL)
            params: Query parameters
            method: HTTP method
            use_cached_working_format: Whether to try cached working format first
            retry_count: Number of retries attempted
            
        Returns:
            API response or None if all attempts failed
        """
        await self.ensure_session()
        
        # Prepare URL and cache key
        url = f"{self.base_url}/{endpoint}"
        cache_key = f"{url}:{json.dumps(params or {})}"
        
        # Check cache first
        cached_result = self._get_from_cache(cache_key)
        if cached_result:
            logger.info(f"Using cached response for {endpoint}")
            return cached_result
        
        # Throttle requests
        await self._throttle_request(endpoint)
        
        # If we know a working format and endpoint, try it first
        if use_cached_working_format and self.working_header_format:
            try:
                headers = self.working_header_format
                async with self.session.request(method, url, headers=headers, params=params, timeout=20) as response:
                    if response.status == 200:
                        result = await response.json()
                        self._add_to_cache(cache_key, result)
                        return result
                    else:
                        # If the cached format no longer works, clear it and try all formats
                        logger.warning(f"Cached header format failed with status {response.status}")
                        self.working_header_format = None
            except Exception as e:
                logger.warning(f"Error using cached header format: {e}")
                self.working_header_format = None
        
        # Try all header formats
        for header_format in self.header_formats:
            format_name = list(header_format.keys())[0]
            try:
                logger.info(f"Trying {endpoint} with {format_name} header...")
                async with self.session.request(method, url, headers=header_format, params=params, timeout=20) as response:
                    if response.status == 200:
                        logger.info(f"Success with {format_name} header for {endpoint}")
                        result = await response.json()
                        self._add_to_cache(cache_key, result)
                        
                        # Remember this format works
                        self.working_header_format = header_format
                        self._save_cache()
                        
                        return result
                    elif response.status == 502 and retry_count < 3:
                        # Retry with exponential backoff on 502 (server error)
                        retry_delay = 2 ** retry_count
                        logger.warning(f"Got 502 for {endpoint}, retrying in {retry_delay}s")
                        await asyncio.sleep(retry_delay)
                        return await self._make_request(endpoint, params, method, False, retry_count + 1)
                    elif response.status == 429:
                        # Rate limited, back off and retry
                        logger.warning(f"Rate limited on {endpoint}, backing off")
                        await asyncio.sleep(10 + random.random() * 5)
                        return await self._make_request(endpoint, params, method, False, retry_count + 1)
                    else:
                        response_text = await response.text()
                        logger.warning(f"Failed with {format_name} for {endpoint}. Status: {response.status}, Response: {response_text[:200]}")
            except asyncio.TimeoutError:
                logger.warning(f"Timeout with {format_name} header for {endpoint}")
            except Exception as e:
                logger.error(f"Error with {format_name} header for {endpoint}: {e}")
        
        # All attempts failed, try to return cached data even if expired
        if cache_key in self.cache:
            _, value = self.cache[cache_key]
            logger.warning(f"Using expired cache for {endpoint} as all attempts failed")
            return value
            
        logger.error(f"All attempts failed for {endpoint}")
        return None
    
    async def _find_working_list(self) -> Optional[str]:
        """Find a working Twitter list for crypto content"""
        
        # If we already know a working list, use it
        if self.working_list_id:
            logger.info(f"Using cached working list ID: {self.working_list_id}")
            return self.working_list_id
        
        # Try all lists until one works
        for list_id in self.crypto_lists:
            logger.info(f"Testing list-tweets with list ID {list_id}...")
            result = await self._make_request("list-tweets", {"list_id": list_id})
            if result and 'tweets' in result and result['tweets']:
                logger.info(f"Found working list ID: {list_id} with {len(result['tweets'])} tweets")
                self.working_list_id = list_id
                self._save_cache()
                return list_id
        
        logger.warning("Could not find a working Twitter list")
        return None
    
    async def get_trending_keywords(self, min_keywords: int = 100, max_age_hours: int = 48) -> List[str]:
        """
        Get trending keywords from Twitter crypto discussions
        
        Args:
            min_keywords: Minimum number of keywords to return
            max_age_hours: Maximum age of tweets to consider
            
        Returns:
            List of trending keywords
        """
        # Try cache first
        cached_keywords = self._get_keywords_from_cache()
        if cached_keywords and len(cached_keywords) >= min_keywords:
            logger.info(f"Using {len(cached_keywords)} cached keywords")
            return cached_keywords
        
        keywords = set()
        
        # First try list-tweets with a working list
        logger.info("Updating keywords from TweetScout...")
        working_list = await self._find_working_list()
        
        if working_list:
            result = await self._make_request("list-tweets", {"list_id": working_list})
            if result and 'tweets' in result:
                tweets = result['tweets']
                logger.info(f"Got {len(tweets)} tweets from list {working_list}")
                keywords.update(await self._extract_keywords_from_tweets(tweets))
        
        # If list-tweets failed or didn't provide enough keywords, try search-tweets
        if len(keywords) < min_keywords:
            logger.info("List-tweets endpoint failed or insufficient keywords, trying search-tweets as fallback")
            search_queries = [
                "solana memecoin", 
                "solana token", 
                "solana launch", 
                "solana crypto",
                "solana new"
            ]
            
            for query in search_queries:
                if len(keywords) >= min_keywords:
                    break
                    
                result = await self._make_request("search-tweets", {"query": query})
                if result and 'tweets' in result:
                    tweets = result['tweets']
                    logger.info(f"Got {len(tweets)} tweets from search '{query}'")
                    keywords.update(await self._extract_keywords_from_tweets(tweets))
        
        # If search-tweets failed or didn't provide enough keywords, try followers-stats
        if len(keywords) < min_keywords:
            logger.info("Trying followers-stats as an alternative data source")
            accounts = ["solana", "jupiter_chain", "raydium", "solanafndn", "magiceden"]
            
            for account in accounts:
                if len(keywords) >= min_keywords:
                    break
                    
                result = await self._make_request("followers-stats", {"query": account})
                if result and 'data' in result:
                    followers_data = result['data']
                    if 'followers' in followers_data:
                        followers = followers_data['followers']
                        logger.info(f"Got {len(followers)} followers from account '{account}'")
                        
                        # Extract keywords from follower descriptions
                        for follower in followers:
                            if 'description' in follower and follower['description']:
                                keywords.update(self._extract_keywords_from_text(follower['description']))
                    
                    # Also extract from account description itself
                    if 'account' in followers_data and 'description' in followers_data['account']:
                        keywords.update(self._extract_keywords_from_text(followers_data['account']['description']))
        
        # If all failed or didn't provide enough keywords, try user-tweets
        if len(keywords) < min_keywords:
            logger.info("Trying user-tweets as another alternative data source")
            accounts = ["solana", "raydiumprotocol", "magiceden", "solanafndn", "phantom"]
            
            for account in accounts:
                if len(keywords) >= min_keywords:
                    break
                    
                result = await self._make_request("user-tweets", {"username": account})
                if result and 'tweets' in result:
                    tweets = result['tweets']
                    logger.info(f"Got {len(tweets)} tweets from user '{account}'")
                    keywords.update(await self._extract_keywords_from_tweets(tweets))
        
        # Convert to list, add some fallback keywords if we're still short
        keywords_list = list(keywords)
        if len(keywords_list) < min_keywords:
            logger.warning(f"Only found {len(keywords_list)} keywords, adding fallback keywords")
            fallback_keywords = [
                "solana", "memecoin", "sol", "bonk", "dogwifhat", "based", "wojak", 
                "jupiter", "raydium", "orca", "meme", "airdrop", "pepe", "moon", 
                "pump", "baby", "token", "doge", "cat", "dog", "ape", "fox", "bull",
                "bear", "king", "queen", "prince", "dao", "defi", "nft", "game"
            ]
            keywords_list.extend([k for k in fallback_keywords if k not in keywords])
        
        # Deduplicate and limit
        keywords_list = list(set(keywords_list))[:1000]
        logger.info(f"Generated {len(keywords_list)} keywords for token discovery")
        
        # Cache the result
        self._add_keywords_to_cache(keywords_list)
        
        return keywords_list
    
    async def _extract_keywords_from_tweets(self, tweets: List[Dict[str, Any]]) -> Set[str]:
        """Extract relevant keywords from tweet data"""
        keywords = set()
        
        for tweet in tweets:
            if 'full_text' in tweet and tweet['full_text']:
                text = tweet['full_text']
                keywords.update(self._extract_keywords_from_text(text))
        
        return keywords
    
    def _extract_keywords_from_text(self, text: str) -> Set[str]:
        """Extract keywords from text using NLP techniques"""
        # Simple keyword extraction - convert to lowercase and split by whitespace
        if not text:
            return set()
            
        # Remove URLs
        text = ' '.join([word for word in text.split() if not word.startswith('http')])
        
        # Split and clean
        words = text.lower().split()
        
        # Filter out short words, common stopwords, and non-alphanumeric tokens
        stopwords = {"and", "the", "is", "in", "to", "a", "for", "of", "with", "on", "at", "from", "by", "or", "not"}
        filtered_words = set()
        
        for word in words:
            # Clean the word - remove punctuation from ends
            word = word.strip(".,!?:;\"'()[]{}\\/-_=+*&^%$#@~`|<>")
            
            # Skip short words, stopwords, and words with special characters
            if (len(word) >= 3 and 
                word not in stopwords and 
                any(c.isalnum() for c in word) and
                not word.startswith('@') and
                not word.startswith('#')):
                filtered_words.add(word)
        
        return filtered_words
    
    async def verify_social_presence(self, token_name: str, token_symbol: str) -> Dict[str, Any]:
        """
        Verify if a token has social media presence
        
        Args:
            token_name: Name of the token
            token_symbol: Symbol of the token
            
        Returns:
            Dict with verification results
        """
        # Prepare search terms
        search_terms = []
        
        # Add token name and symbol
        if token_name:
            search_terms.append(token_name.lower())
        if token_symbol:
            search_terms.append(token_symbol.lower())
            
        # Add combinations
        if token_name and token_symbol and token_name != token_symbol:
            search_terms.append(f"{token_name} {token_symbol}".lower())
        
        # Initialize results
        results = {
            "has_presence": False,
            "mention_count": 0,
            "recent_mentions": 0,
            "engagement_score": 0,
            "verification_source": "unknown",
            "confidence": 0
        }
        
        # Try search-tweets first (most accurate)
        mentions_found = False
        for term in search_terms:
            if mentions_found:
                break
                
            result = await self._make_request("search-tweets", {"query": term})
            if result and 'tweets' in result:
                tweets = result['tweets']
                
                if tweets:
                    recent_count = 0
                    total_engagement = 0
                    now = datetime.now()
                    
                    for tweet in tweets:
                        # Calculate engagement
                        retweet_count = tweet.get('retweet_count', 0)
                        favorite_count = tweet.get('favorite_count', 0)
                        quote_count = tweet.get('quote_count', 0)
                        reply_count = tweet.get('reply_count', 0)
                        
                        engagement = retweet_count + favorite_count + quote_count + reply_count
                        total_engagement += engagement
                        
                        # Check if recent (last 24h)
                        if 'created_at' in tweet:
                            try:
                                created_at = datetime.strptime(tweet['created_at'], "%a %b %d %H:%M:%S %z %Y")
                                if now - created_at.replace(tzinfo=None) < timedelta(hours=24):
                                    recent_count += 1
                            except:
                                pass  # Ignore date parsing errors
                    
                    # Update results
                    results["has_presence"] = True
                    results["mention_count"] = len(tweets)
                    results["recent_mentions"] = recent_count
                    results["engagement_score"] = total_engagement
                    results["verification_source"] = "search-tweets"
                    results["confidence"] = min(0.95, 0.5 + (len(tweets) / 20))
                    mentions_found = True
                    
                    logger.info(f"Found {len(tweets)} mentions of {term} with {total_engagement} engagement")
        
        # If search-tweets didn't find anything, try followers-stats
        if not mentions_found:
            accounts = ["solana", "raydiumprotocol", "magiceden", "phantom"]
            
            for account in accounts:
                if mentions_found:
                    break
                    
                result = await self._make_request("followers-stats", {"query": account})
                if result and 'data' in result and 'followers' in result['data']:
                    followers = result['data']['followers']
                    
                    # Look for token name/symbol in follower descriptions
                    matching_followers = []
                    for follower in followers:
                        if 'description' in follower and follower['description']:
                            description = follower['description'].lower()
                            
                            # Check if any search term is in the description
                            if any(term in description for term in search_terms):
                                matching_followers.append(follower)
                    
                    if matching_followers:
                        # Update results
                        results["has_presence"] = True
                        results["mention_count"] = len(matching_followers)
                        results["verification_source"] = "followers-stats"
                        results["confidence"] = min(0.8, 0.3 + (len(matching_followers) / 10))
                        mentions_found = True
                        
                        logger.info(f"Found {len(matching_followers)} follower mentions in {account} account")
        
        # Return verification results
        if results["has_presence"]:
            logger.info(f"Social verification PASSED for {token_name} ({token_symbol})")
        else:
            logger.info(f"Social verification FAILED for {token_name} ({token_symbol})")
            
        return results
    
    def __del__(self):
        """Clean up resources"""
        try:
            if hasattr(self, 'session') and self.session and not self.session.closed:
                # Create a new event loop for the close operation
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(self.close())
                loop.close()
        except:
            pass


async def test():
    """Test the improved TweetScout client"""
    client = ImprovedTweetScoutClient()
    
    try:
        # Test getting trending keywords
        keywords = await client.get_trending_keywords(min_keywords=10)
        print(f"Got {len(keywords)} keywords: {keywords[:10]}...")
        
        # Test social verification
        result = await client.verify_social_presence("Solana", "SOL")
        print(f"Verification result for Solana: {result}")
        
        # Test with a fake token
        result = await client.verify_social_presence("FakeTokenXYZ123", "FAKETOKEN")
        print(f"Verification result for fake token: {result}")
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(test())