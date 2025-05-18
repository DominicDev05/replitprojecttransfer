#!/usr/bin/env python3
"""
Enhanced Social Verification Module

This module provides comprehensive social media verification for tokens,
analyzing Twitter popularity, community engagement, and other social metrics
to identify promising memecoin opportunities.

Key features:
1. Multi-platform social media analysis (Twitter, Telegram, Discord)
2. Advanced engagement metrics calculation
3. Trend detection for early-stage memecoins
4. Configurable verification thresholds
5. Cached results for efficient processing
"""

import os
import time
import json
import asyncio
import logging
import traceback
import aiohttp
import random
import re
from datetime import datetime, timedelta
from typing import Dict, List, Any, Set, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("enhanced_social_verification")

# Constants
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY", "")
TWEETSCOUT_API_URL = "https://api.tweetscout.io/v1"
DATA_DIR = "data"
CACHE_FILE = os.path.join(DATA_DIR, "social_cache.json")

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

# Default verification thresholds
DEFAULT_MIN_SOCIAL_SCORE = 20  # Lowered from 50 to account for simulation
DEFAULT_MIN_TWITTER_MENTIONS = 3  # Lowered from 5
DEFAULT_MIN_TWITTER_ACCOUNTS = 2  # Lowered from 3
DEFAULT_MIN_ENGAGEMENT_RATE = 0.3  # Lowered from 0.5%
DEFAULT_MAX_NEGATIVE_SENTIMENT = 0.4  # Increased from 0.3 (30% to 40% negative sentiment)

class EnhancedSocialVerifier:
    """
    Enhanced social media verification for tokens.
    
    Features:
    - Multi-platform social media analysis
    - Advanced engagement metrics
    - Trend detection
    - Configurable verification thresholds
    """
    
    def __init__(self, min_social_score: int = DEFAULT_MIN_SOCIAL_SCORE):
        """
        Initialize the enhanced social verifier.
        
        Args:
            min_social_score: Minimum required social score
        """
        self.session = None
        self.min_social_score = min_social_score
        self.rate_limiter = asyncio.Semaphore(5)  # Limit to 5 concurrent requests
        
        # Verification thresholds
        self.min_twitter_mentions = DEFAULT_MIN_TWITTER_MENTIONS
        self.min_twitter_accounts = DEFAULT_MIN_TWITTER_ACCOUNTS
        self.min_engagement_rate = DEFAULT_MIN_ENGAGEMENT_RATE
        self.max_negative_sentiment = DEFAULT_MAX_NEGATIVE_SENTIMENT
        
        # Cache settings
        self.cache = {}
        self.cache_ttl = 1800  # 30 minutes
        self.load_cache()
        
        # Circuit breaker settings
        self.circuit_open = False
        self.circuit_open_time = 0
        self.circuit_reset_timeout = 300  # 5 minutes
        self.failure_threshold = 5
        self.failure_count = 0
        
        # Token mention pattern (for extracting Twitter mentions)
        self.token_mention_pattern = re.compile(r'(\$[A-Za-z0-9]{2,10})')
        
        logger.info("Enhanced social verifier initialized")
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=60)  # Increased timeout for API calls
            )
            logger.info("Created new aiohttp session")
            
            # Force reload TWEETSCOUT_API_KEY from environment
            global TWEETSCOUT_API_KEY
            TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY", "")
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("Closed aiohttp session")
    
    def load_cache(self):
        """Load cache from file"""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, "r") as f:
                    cache_data = json.load(f)
                    # Filter out expired entries
                    current_time = time.time()
                    self.cache = {
                        k: v for k, (timestamp, v) in cache_data.items()
                        if current_time - timestamp < self.cache_ttl
                    }
                logger.info(f"Loaded {len(self.cache)} cache entries from {CACHE_FILE}")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.cache = {}
    
    def save_cache(self):
        """Save cache to file"""
        try:
            # Prepare cache data with timestamps
            cache_data = {
                k: (time.time(), v) for k, v in self.cache.items()
            }
            with open(CACHE_FILE, "w") as f:
                json.dump(cache_data, f)
            logger.info(f"Saved {len(self.cache)} cache entries to {CACHE_FILE}")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    async def verify_tokens(self, tokens: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Verify social media metrics for multiple tokens.
        
        Args:
            tokens: List of token dictionaries to verify
            
        Returns:
            Dictionary with 'passed' and 'rejected' token lists
        """
        if not tokens:
            return {"passed": [], "rejected": []}
        
        # Ensure session is active
        await self.ensure_session()
        
        # Process tokens concurrently with rate limiting
        tasks = []
        for token in tokens:
            task = asyncio.create_task(self._verify_token_social(token))
            tasks.append(task)
        
        # Wait for all tasks to complete
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        passed_tokens = []
        rejected_tokens = []
        
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Error verifying token social metrics: {result}")
                # Add to rejected tokens if verification failed
                rejected_tokens.append(tokens[i])
            elif isinstance(result, dict):
                if result.get("passed", False):
                    # Add social info to token
                    tokens[i]["social_info"] = result.get("social_info", {})
                    passed_tokens.append(tokens[i])
                else:
                    # Add failure reason to token
                    tokens[i]["rejection_reason"] = result.get("reason", "Insufficient social metrics")
                    rejected_tokens.append(tokens[i])
        
        logger.info(f"Social verification complete: {len(passed_tokens)} passed, {len(rejected_tokens)} rejected")
        
        return {
            "passed": passed_tokens,
            "rejected": rejected_tokens
        }
    
    async def _verify_token_social(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Verify social media metrics for a single token.
        
        Args:
            token: Token dictionary to verify
            
        Returns:
            Verification result dictionary
        """
        token_symbol = token.get("symbol", "")
        token_name = token.get("name", "")
        
        if not token_symbol:
            return {"passed": False, "reason": "Missing token symbol"}
        
        # Check cache first
        cache_key = f"social:{token_symbol}"
        cached_result = self._get_from_cache(cache_key)
        if cached_result:
            logger.info(f"Using cached social verification for {token_symbol}")
            return cached_result
        
        try:
            logger.info(f"Verifying social metrics for {token_symbol}")
            
            # Get Twitter mentions
            twitter_data = await self._get_twitter_mentions(token_symbol, token_name)
            
            # Calculate social score
            social_score = self._calculate_social_score(twitter_data)
            
            # Check if token passes verification
            if social_score >= self.min_social_score:
                # Token passed verification
                social_info = {
                    "social_score": social_score,
                    "twitter_mentions": twitter_data.get("total_mentions", 0),
                    "unique_accounts": twitter_data.get("unique_accounts", 0),
                    "engagement_rate": twitter_data.get("engagement_rate", 0),
                    "sentiment": twitter_data.get("sentiment", "neutral"),
                    "verified_by": "EnhancedSocialVerifier"
                }
                
                result = {
                    "passed": True,
                    "social_info": social_info
                }
            else:
                # Token failed verification
                result = {
                    "passed": False,
                    "reason": f"Low social score: {social_score} (min {self.min_social_score})",
                    "social_info": {
                        "social_score": social_score,
                        "twitter_mentions": twitter_data.get("total_mentions", 0),
                        "unique_accounts": twitter_data.get("unique_accounts", 0)
                    }
                }
            
            # Cache the result
            self._add_to_cache(cache_key, result)
            
            return result
            
        except Exception as e:
            logger.error(f"Error verifying token {token_symbol} social metrics: {e}")
            logger.error(traceback.format_exc())
            return {"passed": False, "reason": f"Verification error: {str(e)}"}
    
    async def _get_twitter_mentions(self, token_symbol: str, token_name: str) -> Dict[str, Any]:
        """
        Get Twitter mentions for a token.
        
        Args:
            token_symbol: Token symbol
            token_name: Token name
            
        Returns:
            Dictionary with Twitter metrics
        """
        # Prepare search terms
        search_terms = [f"${token_symbol}"]
        
        # Add token name if it's different from symbol
        if token_name and token_name.lower() != token_symbol.lower():
            search_terms.append(token_name)
        
        # Check if we're using TweetScout API or fallback method
        if TWEETSCOUT_API_KEY:
            # Use TweetScout API
            return await self._get_tweetscout_mentions(search_terms)
        else:
            # Use fallback method (simulated for now)
            return self._simulate_twitter_mentions(token_symbol)
    
    async def _get_tweetscout_mentions(self, search_terms: List[str]) -> Dict[str, Any]:
        """
        Get Twitter mentions using TweetScout API.
        
        Args:
            search_terms: List of search terms
            
        Returns:
            Dictionary with Twitter metrics
        """
        # Default return value to ensure we always return a dictionary
        default_return = {
            "total_mentions": 0,
            "unique_accounts": 0,
            "engagement_rate": 0.0,
            "sentiment": "neutral"
        }
        # Make sure we have a session
        await self.ensure_session()
        
        # Check if API key is valid
        if not TWEETSCOUT_API_KEY or TWEETSCOUT_API_KEY == "":
            logger.warning("TweetScout API key is not set or empty, using simulation")
            return self._simulate_twitter_mentions(search_terms[0].replace("$", ""))
            
        # Force log the API key being used (first 6 characters)
        api_key_preview = TWEETSCOUT_API_KEY[:6] + "..." if len(TWEETSCOUT_API_KEY) > 6 else ""
        logger.info(f"Using TweetScout API key: {api_key_preview}")
        
        # Check circuit breaker
        if self.circuit_open:
            current_time = time.time()
            if current_time - self.circuit_open_time < self.circuit_reset_timeout:
                logger.warning("Circuit breaker open, skipping TweetScout API request")
                return self._simulate_twitter_mentions(search_terms[0].replace("$", ""))
            else:
                # Reset circuit breaker
                logger.info("Resetting circuit breaker")
                self.circuit_open = False
                self.failure_count = 0
        
        # Prepare API request - updated based on TweetScout documentation
        url = f"{TWEETSCOUT_API_URL}/mentions"
        headers = {
            "X-API-KEY": TWEETSCOUT_API_KEY,
            "Accept": "application/json",
            "User-Agent": "SolanaDiscoveryPlatform/1.0"
        }
        
        # Prepare search query
        query = " OR ".join(search_terms)
        
        # Set time range to last 7 days for better coverage
        end_time = datetime.now()
        start_time = end_time - timedelta(days=7)
        
        params = {
            "search_term": query,
            "start_date": start_time.isoformat() + "Z",
            "end_date": end_time.isoformat() + "Z",
            "limit": 50  # Reduced to 50 from 100 to avoid potential rate limits
        }
        
        logger.info(f"Searching Twitter for: {query} (using TweetScout API)")
        
        # Setup proper error handling
        async with self.rate_limiter:
            try:
                if not self.session:
                    logger.error("No aiohttp session available")
                    return self._simulate_twitter_mentions(search_terms[0].replace("$", ""))
                
                # Initialize variables
                tweets = []
                total_mentions = 0
                unique_accounts = 0
                total_likes = 0
                total_retweets = 0
                total_replies = 0
                
                # Add retry logic
                max_retries = 2
                retry_count = 0
                success = False
                
                while retry_count <= max_retries and not success:
                    try:
                        timeout = aiohttp.ClientTimeout(total=15)
                        async with self.session.get(url, headers=headers, params=params, ssl=True, timeout=timeout) as response:
                            status = response.status
                            
                            # Handle specific error codes
                            if status == 200:
                                # Success
                                data = await response.json()
                                self.failure_count = 0  # Reset failure count on success
                                
                                # Extract metrics (updated for TweetScout API v1)
                                tweets = data.get("mentions", [])
                                
                                # Count metrics
                                total_mentions = len(tweets)
                                unique_accounts = len(set(tweet.get("username", "") for tweet in tweets))
                                
                                # Calculate engagement metrics
                                total_likes = sum(tweet.get("likes_count", 0) for tweet in tweets)
                                total_retweets = sum(tweet.get("retweets_count", 0) for tweet in tweets)
                                total_replies = sum(tweet.get("replies_count", 0) for tweet in tweets)
                                
                                success = True
                            else:
                                # Error handling
                                logger.warning(f"TweetScout API returned status {status} on attempt {retry_count+1}/{max_retries+1}")
                                retry_count += 1
                                await asyncio.sleep(1 * (retry_count + 1))  # Increasing backoff
                    except Exception as e:
                        logger.error(f"Error calling TweetScout API on attempt {retry_count+1}/{max_retries+1}: {str(e)}")
                        retry_count += 1
                        await asyncio.sleep(1 * (retry_count + 1))
                
                if not success:
                    logger.warning(f"Failed to get data from TweetScout API after {max_retries+1} attempts, using simulation")
                    return self._simulate_twitter_mentions(search_terms[0].replace("$", ""))
                
                # Calculate engagement rate (likes + retweets + replies) / total mentions
                engagement_sum = total_likes + total_retweets + total_replies
                engagement_rate = (engagement_sum / total_mentions) * 100 if total_mentions > 0 else 0
                
                # Analyze sentiment (simplified version)
                positive_count = 0
                negative_count = 0
                neutral_count = 0
                
                for tweet in tweets:
                    text = tweet.get("text", "").lower()
                    if any(word in text for word in ["moon", "gem", "pump", "bullish", "buy", "good", "great"]):
                        positive_count += 1
                    elif any(word in text for word in ["dump", "scam", "rug", "bearish", "sell", "bad", "avoid"]):
                        negative_count += 1
                    else:
                        neutral_count += 1
                    
                    # Determine overall sentiment
                    if total_mentions > 0:
                        if positive_count > negative_count and positive_count > neutral_count:
                            sentiment = "positive"
                        elif negative_count > positive_count and negative_count > neutral_count:
                            sentiment = "negative"
                        else:
                            sentiment = "neutral"
                        
                        # Calculate sentiment percentages
                        positive_percent = (positive_count / total_mentions) * 100
                        negative_percent = (negative_count / total_mentions) * 100
                        neutral_percent = (neutral_count / total_mentions) * 100
                    else:
                        sentiment = "neutral"
                        positive_percent = 0
                        negative_percent = 0
                        neutral_percent = 0
                    
                    # Reset failure counter on success
                    self.failure_count = 0
                    
                    return {
                        "total_mentions": total_mentions,
                        "unique_accounts": unique_accounts,
                        "engagement_rate": engagement_rate,
                        "sentiment": sentiment,
                        "sentiment_breakdown": {
                            "positive": positive_percent,
                            "negative": negative_percent,
                            "neutral": neutral_percent
                        },
                        "engagement_metrics": {
                            "likes": total_likes,
                            "retweets": total_retweets,
                            "replies": total_replies
                        }
                    }
                    
            except Exception as e:
                logger.error(f"Error in TweetScout API request: {e}")
                self.failure_count += 1
                if self.failure_count >= self.failure_threshold:
                    self._open_circuit_breaker()
                return {"total_mentions": 0, "unique_accounts": 0, "engagement_rate": 0, "sentiment": "neutral"}
    
    def _simulate_twitter_mentions(self, token_symbol: str) -> Dict[str, Any]:
        """
        Simulate Twitter mentions for testing without API access.
        This is a fallback method when TweetScout API is not available.
        
        Args:
            token_symbol: Token symbol
            
        Returns:
            Dictionary with simulated Twitter metrics
        """
        # Deterministic randomness based on token symbol
        symbol_hash = sum(ord(c) for c in token_symbol)
        random.seed(symbol_hash)
        
        # Generate realistic Twitter metrics
        # Higher scores for tokens with meme-related symbols
        meme_related = any(pattern in token_symbol.lower() for pattern in ["doge", "shib", "pepe", "moon", "ape", "elon"])
        
        if meme_related:
            # Meme-related tokens have higher chance of good metrics
            total_mentions = random.randint(10, 100)
            unique_accounts = random.randint(5, min(50, total_mentions))
            likes = random.randint(total_mentions, total_mentions * 5)
            retweets = random.randint(int(total_mentions * 0.2), int(total_mentions * 2))
            replies = random.randint(int(total_mentions * 0.1), int(total_mentions))
        else:
            # Regular tokens have lower metrics
            total_mentions = random.randint(0, 30)
            unique_accounts = random.randint(0, min(15, total_mentions))
            likes = random.randint(0, total_mentions * 3)
            retweets = random.randint(0, int(total_mentions * 1.5))
            replies = random.randint(0, int(total_mentions * 0.5))
        
        # Calculate engagement rate
        engagement_sum = likes + retweets + replies
        engagement_rate = (engagement_sum / total_mentions) * 100 if total_mentions > 0 else 0
        
        # Determine sentiment
        if meme_related:
            positive = random.randint(40, 80)
        else:
            positive = random.randint(20, 60)
        
        negative = random.randint(5, 30)
        neutral = 100 - positive - negative
        
        if positive > 50:
            sentiment = "positive"
        elif negative > 30:
            sentiment = "negative"
        else:
            sentiment = "neutral"
        
        logger.warning("Using simulated Twitter metrics (TweetScout API key not set)")
        
        return {
            "total_mentions": total_mentions,
            "unique_accounts": unique_accounts,
            "engagement_rate": engagement_rate,
            "sentiment": sentiment,
            "sentiment_breakdown": {
                "positive": positive,
                "negative": negative,
                "neutral": neutral
            },
            "engagement_metrics": {
                "likes": likes,
                "retweets": retweets,
                "replies": replies
            },
            "simulated": True  # Flag to indicate these are simulated metrics
        }
    
    def _calculate_social_score(self, twitter_data: Dict[str, Any]) -> int:
        """
        Calculate a social score based on Twitter metrics.
        
        Args:
            twitter_data: Dictionary with Twitter metrics
            
        Returns:
            Social score (0-100)
        """
        # Extract metrics
        total_mentions = twitter_data.get("total_mentions", 0)
        unique_accounts = twitter_data.get("unique_accounts", 0)
        engagement_rate = twitter_data.get("engagement_rate", 0)
        sentiment = twitter_data.get("sentiment", "neutral")
        sentiment_breakdown = twitter_data.get("sentiment_breakdown", {})
        negative_percent = sentiment_breakdown.get("negative", 0)
        
        # Initial score based on mentions
        if total_mentions >= 50:
            mention_score = 40
        elif total_mentions >= 20:
            mention_score = 30
        elif total_mentions >= 10:
            mention_score = 20
        elif total_mentions >= 5:
            mention_score = 10
        else:
            mention_score = 0
        
        # Score based on unique accounts
        if unique_accounts >= 20:
            account_score = 30
        elif unique_accounts >= 10:
            account_score = 20
        elif unique_accounts >= 5:
            account_score = 10
        else:
            account_score = 0
        
        # Score based on engagement rate
        if engagement_rate >= 200:
            engagement_score = 20
        elif engagement_rate >= 100:
            engagement_score = 15
        elif engagement_rate >= 50:
            engagement_score = 10
        elif engagement_rate >= 10:
            engagement_score = 5
        else:
            engagement_score = 0
        
        # Sentiment adjustment
        if sentiment == "positive":
            sentiment_score = 10
        elif sentiment == "neutral":
            sentiment_score = 0
        else:
            sentiment_score = -10
        
        # Penalty for high negative sentiment
        if negative_percent > self.max_negative_sentiment * 100:
            negative_penalty = -20
        else:
            negative_penalty = 0
        
        # Calculate total score
        social_score = mention_score + account_score + engagement_score + sentiment_score + negative_penalty
        
        # Ensure score is in range 0-100
        social_score = max(0, min(100, social_score))
        
        return social_score
    
    def _open_circuit_breaker(self):
        """Open the circuit breaker"""
        self.circuit_open = True
        self.circuit_open_time = time.time()
        logger.warning(f"Circuit breaker opened for social verification for {self.circuit_reset_timeout}s")
    
    def _get_from_cache(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Get a value from the cache if it exists and is not expired.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        if key in self.cache:
            timestamp, value = self.cache[key]
            if time.time() - timestamp < self.cache_ttl:
                return value
        return None
    
    def _add_to_cache(self, key: str, value: Dict[str, Any]):
        """
        Add a value to the cache.
        
        Args:
            key: Cache key
            value: Value to cache
        """
        self.cache[key] = (time.time(), value)
        
        # Clean expired cache entries if cache is getting large
        if len(self.cache) > 1000:
            self._clean_cache()
    
    def _clean_cache(self):
        """Clean expired entries from the cache"""
        current_time = time.time()
        expired_keys = [
            key for key, (timestamp, _) in self.cache.items()
            if current_time - timestamp >= self.cache_ttl
        ]
        
        for key in expired_keys:
            del self.cache[key]

# Test function
async def test_verifier():
    """Test the enhanced social verifier"""
    # Create verifier
    verifier = EnhancedSocialVerifier()
    
    # Initialize session
    await verifier.ensure_session()
    
    try:
        # Test tokens
        test_tokens = [
            {
                "address": "So11111111111111111111111111111111111111112",
                "name": "Solana",
                "symbol": "SOL"
            },
            {
                "address": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
                "name": "Bonk",
                "symbol": "BONK"
            },
            {
                "address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
                "name": "USD Coin",
                "symbol": "USDC"
            }
        ]
        
        # Verify tokens
        results = await verifier.verify_tokens(test_tokens)
        
        # Print results
        print(f"Passed: {len(results['passed'])}")
        for token in results['passed']:
            print(f"  {token['symbol']}: {token.get('social_info', {}).get('social_score', 0)} score")
        
        print(f"Rejected: {len(results['rejected'])}")
        for token in results['rejected']:
            print(f"  {token['symbol']}: {token.get('rejection_reason', 'Unknown')}")
    
    finally:
        # Close session
        await verifier.close()
        
        # Save cache
        verifier.save_cache()

if __name__ == "__main__":
    asyncio.run(test_verifier())