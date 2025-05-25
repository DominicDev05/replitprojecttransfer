#!/usr/bin/env python3
"""
Complete Social Verification Code for Expert Analysis
=====================================================

ISSUE: Method verify_token_social() hangs BEFORE the first diagnostic print appears.
The hang occurs immediately when main.py calls this method at line 350:
await social_verifier.verify_token_social(token_data)

SYMPTOMS:
- "📡 Starting social media lookup for [token]" appears in logs
- None of the diagnostic prints (🚨 ENTERED verify_social_activity method) appear
- Method never executes past the first line

EXPERT TASK: Find why the method hangs before line 85 executes.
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
    
    # ====================================================================
    # THIS IS THE METHOD THAT HANGS - EXPERT SHOULD EXAMINE LINE BY LINE
    # ====================================================================
    async def verify_token_social(self, token_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        """
        EXPERT: This method hangs BEFORE line 85 executes.
        Main.py calls this at line 350 but no diagnostic prints appear.
        
        Args:
            token_data: Token information including name, symbol, address
            
        Returns:
            Tuple of (is_socially_viable, social_details)
        """
        try:
            print("🚨 ENTERED verify_social_activity method")  # LINE 85 - NEVER APPEARS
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
    
    # ====================================================================
    # SUPPORTING METHODS (These work fine)
    # ====================================================================
    
    def _search_token_tweets_sync(self, name: str, symbol: str, address: str) -> Optional[Dict[str, Any]]:
        """Search for tweets mentioning the token using TweetScout API."""
        logger.info(f"🎯 SYNC METHOD CALLED for token: {name}")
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
                    payload = {"query": query, "count": 30}
                    
                    logger.info(f"🔍 Searching TweetScout for: {query}")
                    response = requests.post(url, headers=self.headers, json=payload, timeout=10)
                    logger.info(f"📊 TweetScout response status: {response.status_code}")
                    
                    if response.status_code == 200:
                        try:
                            data = response.json()
                            # Handle different response formats from TweetScout API
                            if isinstance(data, list):
                                tweets = data
                            elif isinstance(data, dict):
                                tweets = data.get("tweets", data.get("data", []))
                            else:
                                tweets = []
                            
                            if not isinstance(tweets, list):
                                tweets = []
                                
                            all_tweets.extend(tweets)
                            logger.info(f"✅ TweetScout found {len(tweets)} tweets for query: {query}")
                            
                        except ValueError as e:
                            logger.error(f"❌ Failed to parse TweetScout JSON response for {query}: {e}")
                    else:
                        logger.error(f"❌ TweetScout API error {response.status_code} for query: {query}")
                        
                except requests.exceptions.Timeout:
                    logger.error(f"⏰ TweetScout API timeout for query: {query}")
                    continue
                except Exception as e:
                    logger.error(f"❌ Unexpected error in TweetScout API for query {query}: {e}")
                    continue
            
            # Remove duplicate tweets by ID
            unique_tweets = []
            seen_ids = set()
            
            for tweet in all_tweets:
                if isinstance(tweet, dict):
                    tweet_id = tweet.get('id_str', tweet.get('id', ''))
                    if not tweet_id:
                        tweet_id = str(hash(tweet.get('text', '')))
                else:
                    continue
                    
                if tweet_id and tweet_id not in seen_ids:
                    unique_tweets.append(tweet)
                    seen_ids.add(tweet_id)
            
            if unique_tweets:
                logger.info(f"TweetScout found {len(unique_tweets)} unique tweets total")
                return {
                    "tweets": unique_tweets,
                    "search_queries": search_queries,
                    "total_results": len(unique_tweets)
                }
            else:
                logger.info(f"No tweets found for token {name}")
                return None
                
        except Exception as e:
            logger.error(f"Error in TweetScout sync search for {name}: {e}")
            return None

    def _analyze_social_data(self, social_data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze Twitter data to calculate social metrics."""
        try:
            tweets = social_data.get("tweets", [])
            if not tweets:
                return {"social_score": 0, "tweet_count": 0}
            
            # Count metrics
            tweet_count = len(tweets)
            unique_users = len(set(tweet.get('username', '') for tweet in tweets if tweet.get('username')))
            
            # Engagement metrics
            total_engagement = sum(
                tweet.get('retweet_count', 0) + 
                tweet.get('favorite_count', 0) + 
                tweet.get('reply_count', 0)
                for tweet in tweets
            )
            
            avg_engagement = total_engagement / max(tweet_count, 1)
            
            # Calculate social score (0-100)
            base_score = min(50, tweet_count * 2)  # Up to 50 points for volume
            engagement_score = min(30, avg_engagement / 10)  # Up to 30 points for engagement
            diversity_score = min(20, unique_users * 3)  # Up to 20 points for user diversity
            
            social_score = base_score + engagement_score + diversity_score
            
            return {
                "social_score": min(100, social_score),
                "tweet_count": tweet_count,
                "unique_users": unique_users,
                "total_engagement": total_engagement,
                "avg_engagement": avg_engagement,
                "engagement_score": engagement_score
            }
            
        except Exception as e:
            logger.error(f"Error analyzing social data: {e}")
            return {"social_score": 0, "tweet_count": 0}
    
    def _evaluate_social_viability(self, analysis: Dict[str, Any]) -> bool:
        """Determine if token passes social verification based on analysis."""
        try:
            social_score = analysis.get("social_score", 0)
            tweet_count = analysis.get("tweet_count", 0)
            unique_users = analysis.get("unique_users", 0)
            
            # Token passes if it meets minimum criteria
            return (
                social_score >= self.criteria["min_engagement_score"] and
                tweet_count >= self.criteria["min_tweet_count"] and
                unique_users >= self.criteria["min_unique_users"]
            )
            
        except Exception as e:
            logger.error(f"Error evaluating social viability: {e}")
            return False
    
    def get_social_summary(self, social_details: Dict[str, Any]) -> str:
        """Generate a human-readable summary of social verification results."""
        try:
            social_score = social_details.get("social_score", 0)
            tweet_count = social_details.get("tweet_count", 0)
            api_source = social_details.get("api_source", "Unknown")
            
            if api_source == "TweetScout":
                return f"Twitter: {tweet_count} tweets, Score: {social_score}/100"
            elif api_source == "Fallback":
                return f"Fallback scoring: {social_score}/100 (no Twitter data)"
            else:
                return f"Social score: {social_score}/100"
                
        except Exception as e:
            logger.error(f"Error generating social summary: {e}")
            return "Social verification completed"

# ====================================================================
# EXPERT NOTES:
# ====================================================================
"""
1. The main.py file calls await social_verifier.verify_token_social(token_data) at line 350
2. This should execute the verify_token_social method above
3. The first line (print("🚨 ENTERED verify_social_activity method")) NEVER appears in logs
4. This means the method hangs BEFORE it even starts executing
5. Possible causes:
   - Async/await issue preventing method execution
   - Method signature problem
   - Class initialization issue
   - Python threading/coroutine deadlock
   
EXPECTED BEHAVIOR:
When a token like "Coded Coin" (0.0/10 risk score) enters social verification,
we should see "🚨 ENTERED verify_social_activity method" immediately.

ACTUAL BEHAVIOR:
We see "📡 Starting social media lookup for Coded Coin" but no diagnostic prints.

The hang occurs in the method call mechanism itself, not in the TweetScout API.
"""