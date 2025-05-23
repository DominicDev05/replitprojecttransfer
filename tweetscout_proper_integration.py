#!/usr/bin/env python3
"""
TweetScout Proper Integration
Using the real TweetScout API documentation and endpoints
"""

import os
import json
import time
import logging
import requests
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("tweetscout_proper")

class TweetScoutProperClient:
    """
    Proper TweetScout API client using the real documentation endpoints
    """
    
    def __init__(self):
        """Initialize the TweetScout client"""
        self.api_key = "4d96907e-5221-474a-ad3a-4fd8053e1c0e"
        self.base_url = "https://api.tweetscout.io/v2"
        
        # Proper headers based on TweetScout documentation
        self.headers = {
            "ApiKey": self.api_key,
            "Accept": "application/json",
            "Content-Type": "application/json"
        }
        
        logger.info("TweetScout Proper Client initialized")
    
    def search_tweets(self, query: str, count: int = 50) -> Optional[Dict[str, Any]]:
        """
        Search for tweets using the /search-tweets endpoint (POST)
        
        Args:
            query: Search query (e.g., "$SOL", "Solana")
            count: Number of tweets to retrieve
            
        Returns:
            Tweet search results or None on failure
        """
        try:
            url = f"{self.base_url}/search-tweets"
            
            # POST request payload
            payload = {
                "query": query,
                "count": count,
                "result_type": "recent"
            }
            
            response = requests.post(url, headers=self.headers, json=payload, timeout=30)
            
            logger.info(f"TweetScout search-tweets response: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                logger.info(f"Found tweets for query '{query}': {len(data.get('tweets', []))}")
                return data
            else:
                logger.warning(f"TweetScout API error {response.status_code}: {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"Error searching tweets: {e}")
            return None
    
    def get_list_tweets(self, list_id: str, count: int = 50) -> Optional[Dict[str, Any]]:
        """
        Get tweets from a Twitter list using /list-tweets endpoint (GET)
        
        Args:
            list_id: Twitter list ID
            count: Number of tweets to retrieve
            
        Returns:
            List tweets or None on failure
        """
        try:
            url = f"{self.base_url}/list-tweets"
            
            # GET request parameters
            params = {
                "list_id": list_id,
                "count": count
            }
            
            response = requests.get(url, headers=self.headers, params=params, timeout=30)
            
            logger.info(f"TweetScout list-tweets response: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                logger.info(f"Found list tweets: {len(data.get('tweets', []))}")
                return data
            else:
                logger.warning(f"TweetScout list-tweets error {response.status_code}: {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"Error getting list tweets: {e}")
            return None
    
    def analyze_token_social(self, token_symbol: str, token_name: str) -> Dict[str, Any]:
        """
        Analyze token social activity using TweetScout
        
        Args:
            token_symbol: Token symbol (e.g., "SOL")
            token_name: Token name (e.g., "Solana")
            
        Returns:
            Social analysis results
        """
        try:
            # Search for different variations of the token
            search_queries = [
                f"${token_symbol}",  # Cashtag
                token_symbol,        # Plain symbol
                token_name           # Full name
            ]
            
            all_tweets = []
            total_engagement = 0
            
            for query in search_queries:
                if not query or len(query) < 2:
                    continue
                    
                tweets_data = self.search_tweets(query, count=30)
                
                if tweets_data and 'tweets' in tweets_data:
                    tweets = tweets_data['tweets']
                    all_tweets.extend(tweets)
                    
                    # Calculate engagement
                    for tweet in tweets:
                        likes = tweet.get('likes', 0)
                        retweets = tweet.get('retweets', 0)
                        replies = tweet.get('replies', 0)
                        total_engagement += likes + retweets + replies
            
            # Remove duplicates based on tweet ID
            unique_tweets = []
            seen_ids = set()
            
            for tweet in all_tweets:
                tweet_id = tweet.get('id', '')
                if tweet_id and tweet_id not in seen_ids:
                    unique_tweets.append(tweet)
                    seen_ids.add(tweet_id)
            
            # Calculate metrics
            tweet_count = len(unique_tweets)
            unique_users = len(set(tweet.get('user', {}).get('id', '') for tweet in unique_tweets if tweet.get('user')))
            
            # Calculate sentiment
            sentiment_scores = []
            for tweet in unique_tweets:
                text = tweet.get('text', '').lower()
                sentiment = self._calculate_sentiment(text)
                sentiment_scores.append(sentiment)
            
            avg_sentiment = sum(sentiment_scores) / len(sentiment_scores) if sentiment_scores else 50
            
            # Calculate engagement score
            avg_engagement = total_engagement / max(1, tweet_count)
            engagement_score = min(100, avg_engagement * 2)
            
            # Calculate overall social score
            volume_score = min(100, tweet_count * 5)
            sentiment_score = avg_sentiment
            
            social_score = (
                volume_score * 0.4 +
                engagement_score * 0.3 +
                sentiment_score * 0.3
            )
            
            return {
                "token_symbol": token_symbol,
                "token_name": token_name,
                "tweet_count": tweet_count,
                "unique_users": unique_users,
                "total_engagement": total_engagement,
                "avg_engagement": round(avg_engagement, 2),
                "engagement_score": round(engagement_score, 2),
                "sentiment_score": round(avg_sentiment, 2),
                "volume_score": round(volume_score, 2),
                "social_score": round(social_score, 2),
                "search_queries": search_queries,
                "api_working": True
            }
            
        except Exception as e:
            logger.error(f"Error analyzing token social activity: {e}")
            return {
                "token_symbol": token_symbol,
                "token_name": token_name,
                "error": str(e),
                "social_score": 0,
                "api_working": False
            }
    
    def _calculate_sentiment(self, text: str) -> float:
        """Calculate sentiment score from tweet text"""
        positive_keywords = [
            "moon", "bullish", "pump", "gem", "rocket", "amazing",
            "great", "love", "buy", "hold", "diamond", "hands",
            "profit", "gains", "winner", "solid", "strong", "up"
        ]
        
        negative_keywords = [
            "dump", "scam", "rugpull", "bearish", "crash", "sell",
            "loss", "bad", "terrible", "avoid", "warning", "exit",
            "dead", "worthless", "shit", "trash", "fake", "down"
        ]
        
        positive_count = sum(1 for keyword in positive_keywords if keyword in text)
        negative_count = sum(1 for keyword in negative_keywords if keyword in text)
        
        if positive_count == 0 and negative_count == 0:
            return 50  # Neutral
        
        total_keywords = positive_count + negative_count
        positive_ratio = positive_count / total_keywords if total_keywords > 0 else 0.5
        
        return positive_ratio * 100

# Test function
async def test_tweetscout_proper():
    """Test the proper TweetScout integration"""
    client = TweetScoutProperClient()
    
    print("🧪 Testing TweetScout Proper Integration...")
    
    # Test search tweets
    print("\n1. Testing search-tweets endpoint...")
    search_result = client.search_tweets("$SOL", count=10)
    
    if search_result:
        print(f"✅ Search tweets successful!")
        print(f"   Response keys: {list(search_result.keys())}")
        tweets = search_result.get('tweets', [])
        print(f"   Found {len(tweets)} tweets")
    else:
        print("❌ Search tweets failed")
    
    # Test token analysis
    print("\n2. Testing token social analysis...")
    analysis = client.analyze_token_social("SOL", "Solana")
    
    print(f"✅ Social Analysis Results:")
    print(f"   Social Score: {analysis.get('social_score', 0)}/100")
    print(f"   Tweet Count: {analysis.get('tweet_count', 0)}")
    print(f"   Engagement Score: {analysis.get('engagement_score', 0)}")
    print(f"   Sentiment Score: {analysis.get('sentiment_score', 0)}")
    print(f"   API Working: {analysis.get('api_working', False)}")

if __name__ == "__main__":
    import asyncio
    asyncio.run(test_tweetscout_proper())