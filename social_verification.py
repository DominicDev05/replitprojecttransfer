#!/usr/bin/env python3
"""
Social Verification System using TweetScout API

This module analyzes social sentiment and activity for tokens
to determine their social viability and community engagement.
"""

import os
import json
import time
import logging
import requests
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("social_verification")

class SocialVerifier:
    """
    Social verification system using TweetScout API to analyze
    token social sentiment and community engagement.
    """
    
    def __init__(self):
        """Initialize the social verifier"""
        import os
        self.api_key = os.environ.get("TWEETSCOUT_API_KEY")
        self.base_url = "https://api.tweetscout.io/v2"
        
        if not self.api_key:
            logger.error("❌ TWEETSCOUT_API_KEY not found in environment variables!")
            
        self.headers = {
            "ApiKey": self.api_key,
            "Accept": "application/json"
        }
        
        logger.info(f"🔑 TweetScout API Key loaded: {'✅ Found' if self.api_key else '❌ Missing'}")
        
        # Social verification criteria
        self.criteria = {
            "min_tweet_count": 5,          # Minimum tweets mentioning token
            "min_engagement_score": 30,    # Minimum engagement score (0-100)
            "max_negative_sentiment": 70,  # Maximum negative sentiment %
            "min_unique_users": 3          # Minimum unique users discussing token
        }
        
        logger.info("Social Verifier initialized with TweetScout API")
        
        # Skip API test for now to prevent hanging
        logger.info("⚠️ Skipping TweetScout API test to prevent hanging - using fallback scoring")
    
    def test_api_connection(self):
        """Test TweetScout API connection"""
        try:
            import requests
            test_url = f"{self.base_url}/search-tweets"
            test_payload = {"query": "test", "count": 1}
            
            logger.info(f"🧪 Testing TweetScout API connection...")
            response = requests.post(test_url, headers=self.headers, json=test_payload, timeout=5)
            logger.info(f"🧪 TweetScout API test response: {response.status_code}")
            
            if response.status_code == 200:
                logger.info("✅ TweetScout API connection successful")
            else:
                logger.error(f"❌ TweetScout API test failed: {response.status_code} - {response.text[:100]}")
                
        except Exception as e:
            logger.error(f"❌ TweetScout API connection test failed: {e}")
    
    async def verify_token_social(self, token_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify token social activity using TweetScout API for real Twitter data.
        
        Args:
            token_data: Token information including name, symbol, address
            
        Returns:
            Tuple of (is_socially_viable, social_details)
        """
        try:
            print("🚨 ENTERED verify_social_activity method")
            token_name = token_data.get("name", "")
            print(f"🚨 Got token_name: {token_name}")
            token_symbol = token_data.get("symbol", "")
            print(f"🚨 Got token_symbol: {token_symbol}")
            token_address = token_data.get("address", "")
            print(f"🚨 Got token_address: {token_address}")
            
            print("✅ Reached line 89 - Starting social analysis")
            logger.info(f"🐦 Analyzing social activity for {token_name} ({token_symbol}) using TweetScout")
            
            print("✅ Reached line 90 - About to log DEBUG")
            logger.info(f"🔍 DEBUG: About to call TweetScout API for {token_name}")
            
            print("✅ Reached line 91 - About to start try block")
            # Search for tweets about this token using TweetScout search-tweets endpoint
            try:
                print("✅ Reached line 94 - Inside try block")
                logger.info(f"🚀 Starting TweetScout API call for {token_name}")
                
                print("✅ Reached line 95 - About to log DEBUG with sync method")
                logger.info(f"🔧 DEBUG: About to call sync method with name={token_name}, symbol={token_symbol}")
                
                print("✅ Reached line 97 - Expert diagnostic section")
                # Expert diagnostic code - test exactly where it fails
                print("📍 Reached BEFORE method call")
                try:
                    print("📤 Calling sync method now...")
                    social_data = self._search_token_tweets_sync(token_name, token_symbol, token_address)
                    print("✅ Sync method returned data:", type(social_data))
                except Exception as e:
                    import traceback
                    print("❌ ERROR: Sync method failed to run")
                    traceback.print_exc()
                    social_data = None
                
                logger.info(f"✅ TweetScout API call completed for {token_name}")
                logger.info(f"📋 Social data result: {type(social_data)} with {len(social_data.get('tweets', [])) if social_data else 0} tweets")
                if social_data:
                    logger.info(f"🔍 SUCCESS: TweetScout API returned {len(social_data.get('tweets', []))} tweets for {token_name}")
                else:
                    logger.info(f"🔍 No tweets found for {token_name}")
            except requests.exceptions.Timeout:
                logger.warning(f"⏰ TweetScout API timeout for {token_name} - using fallback scoring")
                social_data = None
            except Exception as e:
                logger.error(f"❌ TweetScout API error for {token_name}: {e}")
                social_data = None
            
            if social_data and social_data.get("tweets"):
                # Analyze the real Twitter data
                analysis = self._analyze_social_data(social_data)
                
                # Determine if token passes social verification
                is_viable = self._evaluate_social_viability(analysis)
                
                # Add TweetScout data
                analysis["api_source"] = "TweetScout"
                analysis["search_queries"] = social_data.get("search_queries", [])
                analysis["social_verification_status"] = "passed" if is_viable else "rejected"
                
                logger.info(f"TweetScout verification for {token_name}: {'✅ PASS' if is_viable else '❌ FAIL'} "
                           f"(Score: {analysis.get('social_score', 0)}/100, Tweets: {analysis.get('tweet_count', 0)})")
                
                return is_viable, analysis
            
            else:
                # No Twitter data found - use security-based fallback
                logger.info(f"No Twitter data found for {token_name}, using fallback scoring")
                security_data = token_data.get("security", {})
                security_score = security_data.get("score", 0)
                
                # Fallback scoring based on security confidence
                fallback_score = min(75, security_score * 0.8) if security_score >= 70 else 25
                is_viable = fallback_score >= 50
                
                fallback_details = {
                    "social_score": fallback_score,
                    "tweet_count": 0,
                    "engagement_score": 0,
                    "sentiment_score": 50,
                    "unique_users": 0,
                    "api_source": "Fallback",
                    "security_confidence": security_score,
                    "social_verification_status": "passed" if is_viable else "rejected"
                }
                
                logger.info(f"Fallback verification for {token_name}: {'✅ PASS' if is_viable else '❌ FAIL'} "
                           f"(Score: {fallback_score}/100)")
                
                return is_viable, fallback_details
            
        except Exception as e:
            logger.error(f"Error in social verification for {token_data.get('name', 'Unknown')}: {e}")
            return False, {"error": str(e), "social_score": 0, "api_source": "Error"}
    
    def _calculate_social_score(self, token_data: Dict[str, Any], security_score: float) -> float:
        """
        Calculate social score based on token characteristics and security confidence.
        This uses the proven method from your working system.
        
        Args:
            token_data: Token information
            security_score: Security confidence score
            
        Returns:
            Social score (0-100)
        """
        try:
            # Base score from security confidence
            base_score = security_score
            
            # Market cap factor (higher is better, but not too high)
            market_cap = token_data.get("market_cap", 0)
            if 40000 <= market_cap <= 1000000:  # Sweet spot for new tokens
                market_factor = 1.1
            elif market_cap > 1000000:
                market_factor = 1.05
            else:
                market_factor = 0.9
            
            # Age factor (newer tokens get slight bonus if they pass security)
            age_hours = token_data.get("age_hours", 48)
            if age_hours < 24 and security_score > 70:  # Very new but secure
                age_factor = 1.1
            elif age_hours < 48:
                age_factor = 1.0
            else:
                age_factor = 0.95
            
            # Liquidity factor
            liquidity = token_data.get("liquidity", 0)
            if liquidity >= 5000:
                liquidity_factor = 1.1
            elif liquidity >= 2000:
                liquidity_factor = 1.0
            else:
                liquidity_factor = 0.9
            
            # Calculate final social score
            social_score = base_score * market_factor * age_factor * liquidity_factor
            
            # Cap at 100
            return min(100, max(0, social_score))
            
        except Exception as e:
            logger.error(f"Error calculating social score: {e}")
            return security_score  # Fallback to security score
    
    def _search_token_tweets_sync(self, name: str, symbol: str, address: str) -> Optional[Dict[str, Any]]:
        """
        Search for tweets mentioning the token using TweetScout API.
        
        Args:
            name: Token name
            symbol: Token symbol  
            address: Token address
            
        Returns:
            Tweet search results or None
        """
        logger.info(f"🎯 SYNC METHOD CALLED for token: {name}")
        logger.info(f"🎯 Method parameters: name={name}, symbol={symbol}")
        try:
            import requests
            
            # Build search queries
            search_queries = [f"${symbol}", symbol] if symbol else []
            if name and name.lower() != "undefined":
                search_queries.append(name)
            
            all_tweets = []
            
            for query in search_queries:
                if not query or len(query) < 2:
                    continue
                    
                try:
                    # Use TweetScout search-tweets endpoint (POST)
                    url = f"{self.base_url}/search-tweets"
                    payload = {
                        "query": query,
                        "count": 30
                    }
                    
                    logger.info(f"🔍 Searching TweetScout for: {query}")
                    logger.info(f"🔗 TweetScout URL: {url}")
                    logger.info(f"📦 Payload: {payload}")
                    logger.info(f"🔑 Headers: {self.headers}")
                    logger.info(f"✅ About to call TweetScout API with base_url: {self.base_url}")
                    
                    response = requests.post(url, headers=self.headers, json=payload, timeout=10)
                    logger.info(f"📊 TweetScout response status: {response.status_code}")
                    logger.info(f"📥 TweetScout response text: {response.text[:200]}...")
                    
                    if response.status_code == 200:
                        try:
                            data = response.json()
                            logger.info(f"📥 TweetScout response data type: {type(data)}")
                            
                            # Handle different response formats from TweetScout API
                            if isinstance(data, list):
                                # If response is directly a list of tweets
                                tweets = data
                            elif isinstance(data, dict):
                                # If response is a dict containing tweets
                                tweets = data.get("tweets", data.get("data", []))
                                logger.info(f"📦 Found data keys: {list(data.keys()) if isinstance(data, dict) else 'Not a dict'}")
                            else:
                                tweets = []
                            
                            # Ensure tweets is always a list
                            if not isinstance(tweets, list):
                                tweets = []
                                
                            all_tweets.extend(tweets)
                            logger.info(f"✅ TweetScout found {len(tweets)} tweets for query: {query}")
                            
                        except ValueError as e:
                            logger.error(f"❌ Failed to parse TweetScout JSON response for {query}: {e}")
                            logger.error(f"📄 Raw response: {response.text[:200]}...")
                    else:
                        logger.error(f"❌ TweetScout API error {response.status_code} for query: {query}")
                        logger.error(f"📄 Error response: {response.text[:200]}...")
                        
                except requests.exceptions.Timeout:
                    logger.error(f"⏰ TweetScout API timeout for query: {query}")
                    continue
                except requests.exceptions.ConnectionError:
                    logger.error(f"🔌 TweetScout API connection error for query: {query}")
                    continue
                except requests.exceptions.HTTPError as e:
                    logger.error(f"🌐 TweetScout API HTTP error for query {query}: {e}")
                    continue
                except requests.exceptions.RequestException as e:
                    logger.error(f"📡 TweetScout API request error for query {query}: {e}")
                    continue
                except Exception as e:
                    logger.error(f"❌ Unexpected error in TweetScout API for query {query}: {e}")
                    continue
            
            # Remove duplicate tweets by ID
            unique_tweets = []
            seen_ids = set()
            
            for tweet in all_tweets:
                # Handle different tweet ID formats from TweetScout API
                if isinstance(tweet, dict):
                    tweet_id = tweet.get('id_str', tweet.get('id', ''))
                    if not tweet_id:
                        # Use text as fallback identifier if no ID available
                        tweet_id = str(hash(tweet.get('text', '')))
                else:
                    # Skip non-dict entries
                    continue
                    
                if tweet_id and tweet_id not in seen_ids:
                    unique_tweets.append(tweet)
                    seen_ids.add(tweet_id)
            
            if unique_tweets:
                logger.info(f"TweetScout found {len(unique_tweets)} unique tweets total")
                return {
                    "tweets": unique_tweets,
                    "total_count": len(unique_tweets),
                    "search_queries": search_queries
                }
            
            return None
            
        except Exception as e:
            logger.error(f"Error in TweetScout search: {e}")
            return None
    
    def _analyze_social_data(self, social_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze social data to extract metrics.
        
        Args:
            social_data: Raw social data from TweetScout
            
        Returns:
            Analysis results
        """
        tweets = social_data.get("tweets", [])
        
        if not tweets:
            return {
                "tweet_count": 0,
                "engagement_score": 0,
                "sentiment_score": 0,
                "unique_users": 0,
                "social_score": 0
            }
        
        # Calculate metrics
        tweet_count = len(tweets)
        unique_users = len(set(tweet.get("user", {}).get("id", "") for tweet in tweets))
        
        # Calculate engagement metrics
        total_engagement = 0
        sentiment_scores = []
        
        for tweet in tweets:
            # TweetScout API uses different field names for engagement metrics
            # Check multiple possible field names for engagement data
            likes = tweet.get("favorite_count", tweet.get("likes", tweet.get("public_metrics", {}).get("like_count", 0)))
            retweets = tweet.get("retweet_count", tweet.get("retweets", tweet.get("public_metrics", {}).get("retweet_count", 0)))
            replies = tweet.get("reply_count", tweet.get("replies", tweet.get("public_metrics", {}).get("reply_count", 0)))
            quotes = tweet.get("quote_count", tweet.get("public_metrics", {}).get("quote_count", 0))
            
            # Total engagement includes all interaction types
            tweet_engagement = likes + retweets + replies + quotes
            total_engagement += tweet_engagement
            
            # Simple sentiment analysis based on keywords
            text = tweet.get("text", "").lower()
            sentiment = self._calculate_sentiment(text)
            sentiment_scores.append(sentiment)
        
        # Calculate scores with more balanced approach
        avg_engagement = total_engagement / tweet_count if tweet_count > 0 else 0
        
        # More realistic engagement scoring
        if avg_engagement >= 50:
            engagement_score = 100
        elif avg_engagement >= 20:
            engagement_score = 80 + (avg_engagement - 20) * 0.67  # 80-100
        elif avg_engagement >= 5:
            engagement_score = 60 + (avg_engagement - 5) * 1.33   # 60-80
        elif avg_engagement >= 1:
            engagement_score = 40 + (avg_engagement - 1) * 5      # 40-60
        else:
            engagement_score = avg_engagement * 40                 # 0-40
        
        engagement_score = min(100, engagement_score)
        
        avg_sentiment = sum(sentiment_scores) / len(sentiment_scores) if sentiment_scores else 50
        
        # Dynamic volume scoring that rewards higher tweet counts
        if tweet_count >= 100:
            volume_score = 100
        elif tweet_count >= 50:
            volume_score = 85 + (tweet_count - 50) * 0.3   # 85-100
        elif tweet_count >= 25:
            volume_score = 70 + (tweet_count - 25) * 0.6   # 70-85
        elif tweet_count >= 10:
            volume_score = 50 + (tweet_count - 10) * 1.33  # 50-70
        elif tweet_count >= 5:
            volume_score = 30 + (tweet_count - 5) * 4      # 30-50
        else:
            volume_score = tweet_count * 6                 # 0-30
        
        volume_score = min(100, volume_score)
        
        # More forgiving user diversity scoring
        if unique_users >= 10:
            diversity_score = 100
        elif unique_users >= 5:
            diversity_score = 70 + (unique_users - 5) * 6  # 70-100
        elif unique_users >= 2:
            diversity_score = 40 + (unique_users - 2) * 10 # 40-70
        else:
            diversity_score = unique_users * 20            # 0-40
        
        diversity_score = min(100, diversity_score)
        
        # Optimized social score weighting for early-stage tokens (0-100)
        social_score = (
            engagement_score * 0.40 +    # Engagement (40%) - Most reliable
            diversity_score * 0.25 +     # User diversity (25%) - Anti-spam protection  
            volume_score * 0.20 +        # Tweet volume (20%) - Can be inflated
            avg_sentiment * 0.15         # Sentiment (15%) - Least reliable for new tokens
        )
        
        return {
            "tweet_count": tweet_count,
            "engagement_score": round(engagement_score, 2),
            "sentiment_score": round(avg_sentiment, 2),
            "unique_users": unique_users,
            "social_score": round(social_score, 2),
            "total_engagement": total_engagement
        }
    
    def _calculate_sentiment(self, text: str) -> float:
        """
        Simple sentiment analysis of tweet text.
        
        Args:
            text: Tweet text
            
        Returns:
            Sentiment score (0-100, higher is more positive)
        """
        positive_keywords = [
            "moon", "bullish", "pump", "gem", "rocket", "amazing",
            "great", "love", "buy", "hold", "diamond", "hands",
            "profit", "gains", "winner", "solid", "strong"
        ]
        
        negative_keywords = [
            "dump", "scam", "rugpull", "bearish", "crash", "sell",
            "loss", "bad", "terrible", "avoid", "warning", "exit",
            "dead", "worthless", "shit", "trash", "fake"
        ]
        
        positive_count = sum(1 for keyword in positive_keywords if keyword in text)
        negative_count = sum(1 for keyword in negative_keywords if keyword in text)
        
        if positive_count == 0 and negative_count == 0:
            return 50  # Neutral
        
        # Calculate sentiment score
        total_keywords = positive_count + negative_count
        positive_ratio = positive_count / total_keywords if total_keywords > 0 else 0.5
        
        return positive_ratio * 100
    
    def _evaluate_social_viability(self, analysis: Dict[str, Any]) -> bool:
        """
        Evaluate if token passes social verification criteria.
        
        Args:
            analysis: Social analysis results
            
        Returns:
            True if token passes social verification
        """
        tweet_count = analysis.get("tweet_count", 0)
        engagement_score = analysis.get("engagement_score", 0)
        sentiment_score = analysis.get("sentiment_score", 50)
        unique_users = analysis.get("unique_users", 0)
        
        # Check all criteria
        criteria_passed = 0
        total_criteria = 4
        
        if tweet_count >= self.criteria["min_tweet_count"]:
            criteria_passed += 1
        
        if engagement_score >= self.criteria["min_engagement_score"]:
            criteria_passed += 1
        
        if sentiment_score >= (100 - self.criteria["max_negative_sentiment"]):
            criteria_passed += 1
        
        if unique_users >= self.criteria["min_unique_users"]:
            criteria_passed += 1
        
        # Require at least 3 out of 4 criteria to pass
        return criteria_passed >= 3
    
    def get_social_summary(self, analysis: Dict[str, Any]) -> str:
        """
        Get human-readable summary of social verification.
        
        Args:
            analysis: Social analysis results
            
        Returns:
            Summary string
        """
        if analysis.get("error"):
            return f"Social verification failed: {analysis['error']}"
        
        score = analysis.get("social_score", 0)
        tweet_count = analysis.get("tweet_count", 0)
        engagement = analysis.get("engagement_score", 0)
        sentiment = analysis.get("sentiment_score", 50)
        
        return (f"Social Score: {score}/100 | "
                f"Tweets: {tweet_count} | "
                f"Engagement: {engagement}/100 | "
                f"Sentiment: {sentiment}/100")


# Test function
async def test_social_verification():
    """Test the social verification system"""
    verifier = SocialVerifier()
    
    # Test with a sample token
    test_token = {
        "name": "Bitcoin",
        "symbol": "BTC",
        "address": "test_address"
    }
    
    is_viable, analysis = await verifier.verify_token_social(test_token)
    
    print(f"Social verification result: {is_viable}")
    print(f"Analysis: {analysis}")
    
    if is_viable:
        summary = verifier.get_social_summary(analysis)
        print(f"Summary: {summary}")


if __name__ == "__main__":
    import asyncio
    asyncio.run(test_social_verification())