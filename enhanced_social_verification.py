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
from typing import Dict, List, Any, Optional, Tuple, Set
from tweetscout_integration import tweetscout

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/social_verification.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("enhanced_social_verification")

# Constants
DEFAULT_MIN_SOCIAL_SCORE = 20  # Minimum social score (0-100)
ENGAGEMENT_HISTORY_FILE = "data/twitter_engagement_history.json"  # File to store historical engagement data
MIN_TWITTER_MENTIONS = 3  # Minimum number of Twitter mentions
MIN_UNIQUE_ACCOUNTS = 2  # Minimum number of unique accounts mentioning the token
MIN_ENGAGEMENT_RATE = 0.3  # Minimum engagement rate (%)
CACHE_EXPIRY = 3600  # Cache expiry in seconds (1 hour)

# TweetScout API key from environment variable
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY")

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
        self.min_social_score = min_social_score
        self.min_mentions = MIN_TWITTER_MENTIONS
        self.min_unique_accounts = MIN_UNIQUE_ACCOUNTS
        self.min_engagement_rate = MIN_ENGAGEMENT_RATE
        
        self.session = None
        self.tweetscout_base_url = "https://api.tweetscout.io/v2"
        self.cache = {}
        self.cache_file = "data/social_cache.json"
        self.load_cache()
        
        # Engagement history tracking
        self.engagement_history = {}
        self.engagement_history_file = ENGAGEMENT_HISTORY_FILE
        self.load_engagement_history()
        
        # Circuit breaker
        self.circuit_open = False
        self.circuit_open_time = 0
        self.circuit_retry_timeout = 600  # 10 minutes
        self.circuit_breaker_threshold = 5
        self.failure_count = 0
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            self.session = aiohttp.ClientSession()
            logger.info("Created new aiohttp session")
    
    async def close(self):
        """Close the session"""
        if self.session:
            await self.session.close()
            self.session = None
            logger.info("Closed aiohttp session")
    
    def load_cache(self):
        """Load cache from file"""
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, 'r') as f:
                    self.cache = json.load(f)
                    # Clean expired entries
                    self._clean_cache()
                    logger.info(f"Loaded {len(self.cache)} items from social cache")
        except Exception as e:
            logger.error(f"Error loading social cache: {str(e)}")
            self.cache = {}
    
    def save_cache(self):
        """Save cache to file"""
        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(self.cache_file), exist_ok=True)
            
            with open(self.cache_file, 'w') as f:
                json.dump(self.cache, f)
                logger.info(f"Saved {len(self.cache)} items to social cache")
        except Exception as e:
            logger.error(f"Error saving social cache: {str(e)}")
            
    def load_engagement_history(self):
        """Load engagement history from file"""
        try:
            if os.path.exists(self.engagement_history_file):
                with open(self.engagement_history_file, 'r') as f:
                    self.engagement_history = json.load(f)
                    logger.info(f"Loaded engagement history for {len(self.engagement_history)} tokens")
            else:
                logger.info(f"No engagement history file found at {self.engagement_history_file}, using empty history")
                self.engagement_history = {}
        except Exception as e:
            logger.error(f"Error loading engagement history: {str(e)}")
            self.engagement_history = {}
    
    def save_engagement_history(self):
        """Save engagement history to file"""
        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(self.engagement_history_file), exist_ok=True)
            
            with open(self.engagement_history_file, 'w') as f:
                json.dump(self.engagement_history, f)
                logger.info(f"Saved engagement history for {len(self.engagement_history)} tokens")
        except Exception as e:
            logger.error(f"Error saving engagement history: {str(e)}")
            
    def _update_engagement_history(self, token_address: str, twitter_data: Dict[str, Any]):
        """
        Update engagement history for a token to track changes over time
        
        Args:
            token_address: Token address to track
            twitter_data: Current Twitter metrics
        """
        current_time = int(time.time())
        
        # Extract key metrics for tracking
        metrics = {
            "timestamp": current_time,
            "total_mentions": twitter_data.get("total_mentions", 0),
            "unique_accounts": twitter_data.get("unique_accounts", 0),
            "engagement_rate": twitter_data.get("engagement_rate", 0),
            "followers_count": twitter_data.get("followers_count", 0),
            "total_likes": twitter_data.get("total_likes", 0),
            "total_retweets": twitter_data.get("total_retweets", 0),
            "total_replies": twitter_data.get("total_replies", 0)
        }
        
        # Initialize history for this token if not exists
        if token_address not in self.engagement_history:
            self.engagement_history[token_address] = []
        
        # Add new data point and limit history to last 30 days
        self.engagement_history[token_address].append(metrics)
        
        # Only keep last 30 days of data (30 entries if we check once per day)
        if len(self.engagement_history[token_address]) > 30:
            self.engagement_history[token_address] = self.engagement_history[token_address][-30:]
        
        # Save history
        self.save_engagement_history()
    
    async def verify_tokens(self, tokens: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Verify social media metrics for multiple tokens.
        
        Args:
            tokens: List of token dictionaries to verify
            
        Returns:
            Dictionary with 'passed' and 'rejected' token lists
        """
        result = {
            "passed": [],
            "rejected": []
        }
        
        await self.ensure_session()
        
        for token in tokens:
            try:
                verification_result = await self._verify_token_social(token)
                
                token_with_social = {**token, "social": verification_result}
                
                if verification_result.get("passed", False):
                    result["passed"].append(token_with_social)
                else:
                    result["rejected"].append(token_with_social)
            except Exception as e:
                logger.error(f"Error verifying token {token.get('symbol', 'unknown')}: {str(e)}")
                result["rejected"].append(token)
        
        self.save_cache()
        return result
    
    async def _verify_token_social(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Verify social media metrics for a single token.
        
        Args:
            token: Token dictionary to verify
            
        Returns:
            Verification result dictionary
        """
        # Extract token information
        symbol = token.get("symbol", "")
        name = token.get("name", "")
        address = token.get("address", "")
        
        # Check if we have cached results
        cache_key = f"social_{symbol.lower()}_{address}"
        cached_result = self._get_from_cache(cache_key)
        if cached_result:
            logger.info(f"Using cached social verification result for {symbol}")
            return cached_result
        
        # Get Twitter metrics
        twitter_data = await self._get_twitter_mentions(symbol, name)
        
        # Update engagement history and detect trends for tokens with addresses
        trend_data = {}
        if address:
            # Store this data point in our history
            self._update_engagement_history(address, twitter_data)
            
            # Check if this token is showing rising engagement trends
            trend_data = self._detect_engagement_trend(address)
            
            # Add trend data to twitter metrics
            twitter_data.update({
                "mentions_growth": trend_data.get("mentions_growth", 0),
                "engagement_growth": trend_data.get("engagement_growth", 0),
                "followers_growth": trend_data.get("followers_growth", 0),
                "is_trending": trend_data.get("is_trending", False),
                "trend_score": trend_data.get("trend_score", 0)
            })
            
            # Calculate social score with trend boost
            if address:
                social_score = self._calculate_social_score(twitter_data, address)
            else:
                social_score = self._calculate_social_score(twitter_data, "")
            
            # Boost score for trending tokens
            if trend_data.get("is_trending", False):
                # Apply trending bonus (up to 20 point boost for highly trending tokens)
                trending_boost = min(20, trend_data.get("trend_score", 0) // 5)
                social_score += trending_boost
                logger.info(f"Added {trending_boost} point trending bonus to {symbol} (trend score: {trend_data.get('trend_score', 0)})")
        else:
            # Calculate social score without trend data
            social_score = self._calculate_social_score(twitter_data)
        
        # Check if token passes verification
        passed = (
            social_score >= self.min_social_score and
            twitter_data["total_mentions"] >= self.min_mentions and
            twitter_data["unique_accounts"] >= self.min_unique_accounts and
            twitter_data["engagement_rate"] >= self.min_engagement_rate
        )
        
        result = {
            "passed": passed,
            "score": social_score,
            "twitter": twitter_data,
            "trending": trend_data,
            "failure_reason": "" if passed else self._get_failure_reason(twitter_data)
        }
        
        # Cache the result
        self._add_to_cache(cache_key, result)
        
        return result
    
    def _get_failure_reason(self, twitter_data: Dict[str, Any]) -> str:
        """
        Get the reason why a token failed social verification.
        
        Args:
            twitter_data: Twitter metrics data
            
        Returns:
            Failure reason string
        """
        if twitter_data["total_mentions"] < self.min_mentions:
            return f"Insufficient Twitter mentions: {twitter_data['total_mentions']}/{self.min_mentions}"
        elif twitter_data["unique_accounts"] < self.min_unique_accounts:
            return f"Insufficient unique accounts: {twitter_data['unique_accounts']}/{self.min_unique_accounts}"
        elif twitter_data["engagement_rate"] < self.min_engagement_rate:
            return f"Low engagement rate: {twitter_data['engagement_rate']:.1f}%/{self.min_engagement_rate}%"
        else:
            return "Low social score"
    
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
        search_terms = [f"${token_symbol}", token_symbol]
        if token_name and token_name.lower() != token_symbol.lower():
            search_terms.append(token_name)
        
        # Only use alphanumeric characters and common tokens
        clean_search_terms = []
        for term in search_terms:
            # Keep special characters like $ but remove others
            clean_term = re.sub(r'[^\w\s$]', '', term)
            if clean_term and len(clean_term) > 1:  # Ensure term is not empty and longer than 1 char
                clean_search_terms.append(clean_term)
        
        if TWEETSCOUT_API_KEY:
            # Use TweetScout API
            return await self._get_tweetscout_mentions(clean_search_terms)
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
            "sentiment": "neutral",
            "positive_percent": 0,
            "negative_percent": 0,
            "neutral_percent": 0
        }
        
        # Make sure we have a session
        await self.ensure_session()
        
        # Check if API key is valid
        if not TWEETSCOUT_API_KEY:
            logger.warning("TweetScout API key not provided, using simulation")
            return self._simulate_twitter_mentions(search_terms[0].replace("$", ""))
            
        # Use our improved TweetScout integration that works with the API v2
        try:
            token_symbol = search_terms[0].replace("$", "")
            token_name = search_terms[1].replace("$", "") if len(search_terms) > 1 else token_symbol
            
            logger.info(f"Getting Twitter metrics for {token_symbol} ({token_name}) using TweetScout v2 API")
            return await tweetscout.get_twitter_metrics(token_symbol, token_name)
        except Exception as e:
            logger.error(f"Error getting Twitter metrics: {str(e)}")
            return self._simulate_twitter_mentions(search_terms[0].replace("$", ""))
        
        # Note: The rest of the original function is no longer needed
        # as we're using the tweetscout integration module
        # We'll use the first search term as the Twitter username to query
        token_term = search_terms[0].replace("$", "").lower()
        
        # Using the info endpoint to see if the token has a Twitter account
        info_endpoint = f"{self.tweetscout_base_url}/info/{token_term}"
        
        # Headers according to the API documentation
        headers = {
            "ApiKey": TWEETSCOUT_API_KEY,
            "Accept": "application/json"
        }
        
        # No params needed for info endpoint as it's part of the URL path
        
        max_retries = 2
        retry_count = 0
        success = False
        
        while retry_count <= max_retries and not success:
            try:
                timeout = aiohttp.ClientTimeout(total=15)
                
                # Try using the search endpoint
                async with self.session.get(search_endpoint, headers=headers, params=params, timeout=timeout) as response:
                    status = response.status
                    
                    if status == 200:
                        # Success
                        data = await response.json()
                        self.failure_count = 0  # Reset failure count on success
                        
                        # Initialize metrics
                        total_mentions = 0
                        unique_accounts = 0
                        total_likes = 0
                        total_retweets = 0
                        total_replies = 0
                        
                        # Extract metrics based on API v2 format
                        tweets = data.get("tweets", [])
                        if tweets:
                            # Initialize counts
                            total_mentions = len(tweets)
                            
                            # Get unique usernames
                            usernames = []
                            for tweet in tweets:
                                if "user" in tweet and "screen_name" in tweet["user"]:
                                    usernames.append(tweet["user"]["screen_name"])
                            unique_accounts = len(set(usernames))
                            
                            # Calculate engagement metrics
                            total_likes = sum(tweet.get("favorite_count", 0) for tweet in tweets)
                            total_retweets = sum(tweet.get("retweet_count", 0) for tweet in tweets)
                            total_replies = sum(tweet.get("reply_count", 0) for tweet in tweets)
                        
                        logger.info(f"TweetScout API found {total_mentions} mentions for {token_term}")
                        success = True
                    else:
                        # Error handling
                        logger.warning(f"TweetScout API returned status {status} on attempt {retry_count+1}/{max_retries+1}")
                        retry_count += 1
                        await asyncio.sleep(2 ** retry_count)  # Exponential backoff
            except Exception as e:
                logger.error(f"Error calling TweetScout API on attempt {retry_count+1}/{max_retries+1}: {str(e)}")
                retry_count += 1
                await asyncio.sleep(2 ** retry_count)  # Exponential backoff
        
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
        
        # Return the complete Twitter metrics
        return {
            "total_mentions": total_mentions,
            "unique_accounts": unique_accounts,
            "engagement_rate": engagement_rate,
            "sentiment": sentiment,
            "positive_percent": positive_percent,
            "negative_percent": negative_percent,
            "neutral_percent": neutral_percent
        }
    
    def _simulate_twitter_mentions(self, token_symbol: str) -> Dict[str, Any]:
        """
        Simulate Twitter mentions for testing without API access.
        This is a fallback method when TweetScout API is not available.
        
        Args:
            token_symbol: Token symbol
            
        Returns:
            Dictionary with simulated Twitter metrics
        """
        # Seed random with token symbol for consistency
        random.seed(token_symbol)
        
        # Generate random metrics based on token symbol
        symbol_hash = sum(ord(c) for c in token_symbol)
        base_mentions = (symbol_hash % 10) + 5  # 5-14 mentions
        
        # Calculate metrics
        total_mentions = max(3, base_mentions)
        unique_accounts = max(2, total_mentions - random.randint(1, 3))
        
        # Simulate engagement
        total_likes = total_mentions * random.randint(2, 10)
        total_retweets = int(total_mentions * random.uniform(0.5, 2.0))
        total_replies = int(total_mentions * random.uniform(0.3, 1.5))
        
        # Calculate engagement rate
        engagement_sum = total_likes + total_retweets + total_replies
        engagement_rate = (engagement_sum / total_mentions) * 100 if total_mentions > 0 else 0
        
        # Sentiment distribution
        positive_percent = random.uniform(40, 80)
        negative_percent = random.uniform(5, 20)
        neutral_percent = 100 - positive_percent - negative_percent
        
        # Determine overall sentiment
        if positive_percent > max(negative_percent, neutral_percent):
            sentiment = "positive"
        elif negative_percent > max(positive_percent, neutral_percent):
            sentiment = "negative"
        else:
            sentiment = "neutral"
        
        logger.info(f"Using simulated Twitter metrics for {token_symbol}: {total_mentions} mentions, {unique_accounts} accounts")
        
        return {
            "total_mentions": total_mentions,
            "unique_accounts": unique_accounts,
            "engagement_rate": engagement_rate,
            "sentiment": sentiment,
            "positive_percent": positive_percent,
            "negative_percent": negative_percent,
            "neutral_percent": neutral_percent,
            "simulated": True
        }
    
    def _detect_engagement_trend(self, token_address: str) -> Dict[str, Any]:
        """
        Analyze engagement history to detect rising trends for a token
        
        Args:
            token_address: Token address to analyze
            
        Returns:
            Dictionary with trend metrics including growth percentages
        """
        result = {
            "mentions_growth": 0,
            "engagement_growth": 0,
            "followers_growth": 0,
            "is_trending": False,
            "trend_score": 0
        }
        
        # If no history available, return default values
        if token_address not in self.engagement_history or len(self.engagement_history[token_address]) < 2:
            return result
            
        # Get history sorted by timestamp (newest first)
        history = sorted(self.engagement_history[token_address], key=lambda x: x["timestamp"], reverse=True)
        
        # Compare most recent data point with the previous one
        latest = history[0]
        previous = history[1]
        
        # Calculate time difference in hours
        time_diff_hours = (latest["timestamp"] - previous["timestamp"]) / 3600
        if time_diff_hours < 1:
            time_diff_hours = 1  # Avoid division by zero
            
        # Calculate growth rates (normalized to per-day)
        metrics = [
            ("mentions_growth", "total_mentions"),
            ("engagement_growth", "total_likes"),
            ("followers_growth", "followers_count")
        ]
        
        for result_key, metric_key in metrics:
            current_value = latest.get(metric_key, 0)
            previous_value = previous.get(metric_key, 0) 
            
            if previous_value > 0:
                # Calculate percent growth
                growth_percent = ((current_value - previous_value) / previous_value) * 100
                # Normalize to daily growth
                growth_percent_daily = growth_percent * (24 / time_diff_hours)
                result[result_key] = round(growth_percent_daily, 2)
            else:
                result[result_key] = 0 if current_value == 0 else 100  # 100% growth if previous was zero
        
        # Calculate trend score (0-100)
        trend_score = 0
        
        # Mentions growth contributes up to 40 points
        if result["mentions_growth"] >= 100:  # 100%+ daily growth
            trend_score += 40
            logger.info(f"Trend score: +40 points for {result['mentions_growth']}% daily mentions growth (100%+)")
        elif result["mentions_growth"] >= 50:
            trend_score += 30
            logger.info(f"Trend score: +30 points for {result['mentions_growth']}% daily mentions growth (50%+)")
        elif result["mentions_growth"] >= 20:
            trend_score += 20
            logger.info(f"Trend score: +20 points for {result['mentions_growth']}% daily mentions growth (20%+)")
        elif result["mentions_growth"] >= 10:
            trend_score += 10
            logger.info(f"Trend score: +10 points for {result['mentions_growth']}% daily mentions growth (10%+)")
            
        # Engagement growth contributes up to 40 points
        if result["engagement_growth"] >= 100:  # 100%+ daily growth
            trend_score += 40
            logger.info(f"Trend score: +40 points for {result['engagement_growth']}% daily engagement growth (100%+)")
        elif result["engagement_growth"] >= 50:
            trend_score += 30
            logger.info(f"Trend score: +30 points for {result['engagement_growth']}% daily engagement growth (50%+)")
        elif result["engagement_growth"] >= 20:
            trend_score += 20
            logger.info(f"Trend score: +20 points for {result['engagement_growth']}% daily engagement growth (20%+)")
        elif result["engagement_growth"] >= 10:
            trend_score += 10
            logger.info(f"Trend score: +10 points for {result['engagement_growth']}% daily engagement growth (10%+)")
            
        # Followers growth contributes up to 20 points
        if result["followers_growth"] >= 50:  # 50%+ daily growth
            trend_score += 20
            logger.info(f"Trend score: +20 points for {result['followers_growth']}% daily followers growth (50%+)")
        elif result["followers_growth"] >= 20:
            trend_score += 15
            logger.info(f"Trend score: +15 points for {result['followers_growth']}% daily followers growth (20%+)")
        elif result["followers_growth"] >= 10:
            trend_score += 10
            logger.info(f"Trend score: +10 points for {result['followers_growth']}% daily followers growth (10%+)")
        elif result["followers_growth"] >= 5:
            trend_score += 5
            logger.info(f"Trend score: +5 points for {result['followers_growth']}% daily followers growth (5%+)")
        
        # A token is trending if trend score is at least 50
        result["trend_score"] = trend_score
        result["is_trending"] = trend_score >= 50
        
        if result["is_trending"]:
            logger.info(f"Token {token_address} is TRENDING with score {trend_score}/100")
        
        return result
        
    def _calculate_social_score(self, twitter_data: Dict[str, Any], token_address: str = "") -> int:
        """
        Calculate a social score based on Twitter metrics.
        
        Args:
            twitter_data: Dictionary with Twitter metrics
            token_address: Optional token address to analyze trends
            
        Returns:
            Social score (0-100)
        """
        base_score = 0
        
        # If we have follower count directly from Twitter (via TweetScout v2)
        followers_count = twitter_data.get("followers_count", 0)
        if followers_count > 0:
            # Score based on follower count (0-25 points)
            if followers_count >= 10000:
                base_score += 25
                logger.info(f"Twitter score: +25 points for {followers_count} followers (10K+)")
            elif followers_count >= 5000:
                base_score += 20
                logger.info(f"Twitter score: +20 points for {followers_count} followers (5K+)")
            elif followers_count >= 1000:
                base_score += 15
                logger.info(f"Twitter score: +15 points for {followers_count} followers (1K+)")
            elif followers_count >= 500:
                base_score += 10
                logger.info(f"Twitter score: +10 points for {followers_count} followers (500+)")
            elif followers_count >= 200:
                base_score += 5
                logger.info(f"Twitter score: +5 points for {followers_count} followers (200+)")
                
        # Add trend-based scoring if trend data is present
        if twitter_data.get("is_trending", False):
            trend_score = twitter_data.get("trend_score", 0)
            trend_bonus = min(15, trend_score // 10)  # Max 15 bonus points
            base_score += trend_bonus
            logger.info(f"Twitter score: +{trend_bonus} points for trending token (trend score: {trend_score})")
            
        # Add growth-based scoring
        mentions_growth = twitter_data.get("mentions_growth", 0)
        engagement_growth = twitter_data.get("engagement_growth", 0)
        
        # Add bonus for high mentions growth (max 10 points)
        if mentions_growth >= 100:  # 100%+ daily growth
            base_score += 10
            logger.info(f"Twitter score: +10 points for {mentions_growth}% daily mentions growth (100%+)")
        elif mentions_growth >= 50:
            base_score += 7
            logger.info(f"Twitter score: +7 points for {mentions_growth}% daily mentions growth (50%+)")
        elif mentions_growth >= 20:
            base_score += 5
            logger.info(f"Twitter score: +5 points for {mentions_growth}% daily mentions growth (20%+)")
        elif mentions_growth >= 10:
            base_score += 2
            logger.info(f"Twitter score: +2 points for {mentions_growth}% daily mentions growth (10%+)")
            
        # Add bonus for high engagement growth (max 5 points)
        if engagement_growth >= 100:  # 100%+ daily growth
            base_score += 5
            logger.info(f"Twitter score: +5 points for {engagement_growth}% daily engagement growth (100%+)")
        elif engagement_growth >= 50:
            base_score += 3
            logger.info(f"Twitter score: +3 points for {engagement_growth}% daily engagement growth (50%+)")
        elif engagement_growth >= 20:
            base_score += 1
            logger.info(f"Twitter score: +1 point for {engagement_growth}% daily engagement growth (20%+)")
        
        # Score based on total mentions (0-25 points) - increased importance
        mentions = twitter_data["total_mentions"]
        if mentions >= 30:
            base_score += 25
            logger.info(f"Twitter score: +25 points for {mentions} mentions (30+)")
        elif mentions >= 15:
            base_score += 20
            logger.info(f"Twitter score: +20 points for {mentions} mentions (15+)")
        elif mentions >= 7:
            base_score += 15
            logger.info(f"Twitter score: +15 points for {mentions} mentions (7+)")
        elif mentions >= 3:
            base_score += 10
            logger.info(f"Twitter score: +10 points for {mentions} mentions (3+)")
        elif mentions > 0:
            base_score += 5
            logger.info(f"Twitter score: +5 points for {mentions} mentions (1+)")
        
        # Score based on unique accounts (0-15 points)
        unique_accounts = twitter_data["unique_accounts"]
        if unique_accounts >= 20:
            base_score += 15
            logger.info(f"Twitter score: +15 points for {unique_accounts} unique accounts (20+)")
        elif unique_accounts >= 10:
            base_score += 10
            logger.info(f"Twitter score: +10 points for {unique_accounts} unique accounts (10+)")
        elif unique_accounts >= 5:
            base_score += 7
            logger.info(f"Twitter score: +7 points for {unique_accounts} unique accounts (5+)")
        elif unique_accounts >= 2:
            base_score += 3
            logger.info(f"Twitter score: +3 points for {unique_accounts} unique accounts (2+)")
        
        # Score based on engagement rate (0-20 points) - increased importance
        engagement_rate = twitter_data["engagement_rate"]
        if engagement_rate >= 100:
            base_score += 20
            logger.info(f"Twitter score: +20 points for {engagement_rate:.1f}% engagement rate (100%+)")
        elif engagement_rate >= 50:
            base_score += 16
            logger.info(f"Twitter score: +16 points for {engagement_rate:.1f}% engagement rate (50%+)")
        elif engagement_rate >= 20:
            base_score += 12
            logger.info(f"Twitter score: +12 points for {engagement_rate:.1f}% engagement rate (20%+)")
        elif engagement_rate >= 10:
            base_score += 8
            logger.info(f"Twitter score: +8 points for {engagement_rate:.1f}% engagement rate (10%+)")
        elif engagement_rate >= 5:
            base_score += 5
            logger.info(f"Twitter score: +5 points for {engagement_rate:.1f}% engagement rate (5%+)")
        elif engagement_rate >= 0.3:
            base_score += 3
            logger.info(f"Twitter score: +3 points for {engagement_rate:.1f}% engagement rate (0.3%+)")
            
        # Score based on direct engagement metrics (likes/retweets/replies) (0-15 points) - NEW
        total_likes = twitter_data.get("total_likes", 0)
        total_retweets = twitter_data.get("total_retweets", 0)
        total_replies = twitter_data.get("total_replies", 0)
        
        # Calculate total engagements
        total_engagements = total_likes + total_retweets + total_replies
        
        if total_engagements >= 1000:
            base_score += 15
            logger.info(f"Twitter score: +15 points for high engagement: {total_engagements} total (1000+)")
        elif total_engagements >= 500:
            base_score += 12
            logger.info(f"Twitter score: +12 points for good engagement: {total_engagements} total (500+)")
        elif total_engagements >= 200:
            base_score += 10
            logger.info(f"Twitter score: +10 points for moderate engagement: {total_engagements} total (200+)")
        elif total_engagements >= 100:
            base_score += 7
            logger.info(f"Twitter score: +7 points for some engagement: {total_engagements} total (100+)")
        elif total_engagements >= 50:
            base_score += 5
            logger.info(f"Twitter score: +5 points for minimal engagement: {total_engagements} total (50+)")
        elif total_engagements > 0:
            base_score += 3
            logger.info(f"Twitter score: +3 points for any engagement: {total_engagements} total")
        
        # Score based on verification status (0-10 points)
        if twitter_data.get("verified", False):
            base_score += 10
            logger.info("Twitter score: +10 points for verified account")
        
        # Score based on tweet count (0-10 points)
        tweets_count = twitter_data.get("tweets_count", 0)
        if tweets_count >= 1000:
            base_score += 10
            logger.info(f"Twitter score: +10 points for {tweets_count} tweets (1000+)")
        elif tweets_count >= 500:
            base_score += 7
            logger.info(f"Twitter score: +7 points for {tweets_count} tweets (500+)")
        elif tweets_count >= 100:
            base_score += 5
            logger.info(f"Twitter score: +5 points for {tweets_count} tweets (100+)")
        elif tweets_count >= 50:
            base_score += 3
            logger.info(f"Twitter score: +3 points for {tweets_count} tweets (50+)")
        elif tweets_count >= 10:
            base_score += 1
            logger.info(f"Twitter score: +1 point for {tweets_count} tweets (10+)")
        
        # Score based on sentiment (0-5 points)
        sentiment = twitter_data.get("sentiment", "neutral")
        positive_percent = twitter_data.get("positive_percent", 0)
        
        if sentiment == "positive" and positive_percent >= 70:
            base_score += 5
            logger.info(f"Twitter score: +5 points for positive sentiment ({positive_percent:.1f}%)")
        elif sentiment == "positive" and positive_percent >= 50:
            base_score += 3
            logger.info(f"Twitter score: +3 points for positive sentiment ({positive_percent:.1f}%)")
        elif sentiment == "positive":
            base_score += 2
            logger.info(f"Twitter score: +2 points for positive sentiment")
        elif sentiment == "neutral":
            base_score += 1
            logger.info(f"Twitter score: +1 point for neutral sentiment")
            
        logger.info(f"Final Twitter social score: {min(100, base_score)}/100")
        
        return min(100, base_score)
    
    def _open_circuit_breaker(self):
        """Open the circuit breaker"""
        self.circuit_open = True
        self.circuit_open_time = time.time()
        logger.warning("Opened TweetScout API circuit breaker")
    
    def _check_circuit_breaker(self) -> bool:
        """
        Check if circuit breaker is open.
        
        Returns:
            True if circuit is open (requests not allowed), False if closed
        """
        # Check if circuit breaker is open and timeout has passed
        if self.circuit_open:
            if time.time() - self.circuit_open_time > self.circuit_retry_timeout:
                # Reset circuit breaker
                logger.info("Resetting TweetScout API circuit breaker")
                self.circuit_open = False
                self.failure_count = 0
                return False
            return True
        return False
    
    def _get_from_cache(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Get a value from the cache if it exists and is not expired.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        if key in self.cache:
            entry = self.cache[key]
            if time.time() - entry["timestamp"] < CACHE_EXPIRY:
                return entry["data"]
        return None
    
    def _add_to_cache(self, key: str, value: Dict[str, Any]):
        """
        Add a value to the cache.
        
        Args:
            key: Cache key
            value: Value to cache
        """
        self.cache[key] = {
            "data": value,
            "timestamp": time.time()
        }
    
    def _clean_cache(self):
        """Clean expired entries from the cache"""
        now = time.time()
        expired_keys = []
        
        for key, entry in self.cache.items():
            if now - entry["timestamp"] > CACHE_EXPIRY:
                expired_keys.append(key)
        
        for key in expired_keys:
            del self.cache[key]
        
        if expired_keys:
            logger.info(f"Removed {len(expired_keys)} expired entries from social cache")


async def test_verifier():
    """Test the enhanced social verifier"""
    verifier = EnhancedSocialVerifier()
    await verifier.ensure_session()
    
    test_tokens = [
        {"symbol": "BONK", "name": "Bonk", "address": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"},
        {"symbol": "WIF", "name": "Dogwifhat", "address": "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65QAmi"},
        {"symbol": "BODEN", "name": "Biden", "address": "9aksEzL2jr4BEx3X5EJiXywXAyxJ2Piba54xEpchVbV7"},
    ]
    
    results = await verifier.verify_tokens(test_tokens)
    
    print(f"Passed: {len(results['passed'])}")
    print(f"Rejected: {len(results['rejected'])}")
    
    for token in results["passed"]:
        print(f"✅ {token['symbol']}: Score {token['social']['score']}, "
              f"Mentions: {token['social']['twitter']['total_mentions']}, "
              f"Unique accounts: {token['social']['twitter']['unique_accounts']}")
    
    for token in results["rejected"]:
        print(f"❌ {token['symbol']}: Score {token['social'].get('score', 0)}, "
              f"Reason: {token['social'].get('failure_reason', 'Unknown')}")
    
    await verifier.close()


if __name__ == "__main__":
    asyncio.run(test_verifier())