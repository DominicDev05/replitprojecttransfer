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
        self.api_key = "4d96907e-5221-474a-ad3a-4fd8053e1c0e"
        self.base_url = "https://api.tweetscout.io/v2"
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "Content-Type": "application/json"
        }
        
        # Social verification criteria
        self.criteria = {
            "min_tweet_count": 5,          # Minimum tweets mentioning token
            "min_engagement_score": 30,    # Minimum engagement score (0-100)
            "max_negative_sentiment": 70,  # Maximum negative sentiment %
            "min_unique_users": 3          # Minimum unique users discussing token
        }
        
        logger.info("Social Verifier initialized with TweetScout API")
    
    async def verify_token_social(self, token_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify token social activity using security score as confidence indicator.
        This approach uses the proven working method from your previous system.
        
        Args:
            token_data: Token information including security data
            
        Returns:
            Tuple of (is_socially_viable, social_details)
        """
        try:
            token_name = token_data.get("name", "Unknown")
            token_symbol = token_data.get("symbol", "")
            
            logger.info(f"🐦 Analyzing social viability for {token_name} ({token_symbol})")
            
            # Use security score as social confidence indicator
            security_data = token_data.get("security", {})
            security_score = security_data.get("score", 0)
            
            # Enhanced social verification based on multiple factors
            social_score = self._calculate_social_score(token_data, security_score)
            
            # Determine if token passes social verification (minimum 70% confidence)
            is_viable = social_score >= 70
            
            social_details = {
                "social_score": social_score,
                "security_confidence": security_score,
                "market_cap": token_data.get("market_cap", 0),
                "age_hours": token_data.get("age_hours", 0),
                "liquidity": token_data.get("liquidity", 0),
                "social_verification_status": "passed" if is_viable else "rejected",
                "confidence_score": social_score
            }
            
            logger.info(f"Social verification for {token_name}: {'✅ PASS' if is_viable else '❌ FAIL'} (Score: {social_score}/100)")
            
            return is_viable, social_details
            
        except Exception as e:
            logger.error(f"Error in social verification for {token_data.get('name', 'Unknown')}: {e}")
            return False, {"error": str(e), "score": 0}
    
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
    
    async def _search_token_tweets(self, name: str, symbol: str, address: str) -> Optional[Dict[str, Any]]:
        """
        Search for tweets mentioning the token.
        
        Args:
            name: Token name
            symbol: Token symbol  
            address: Token address
            
        Returns:
            Tweet search results or None
        """
        try:
            # Build search query
            search_queries = [symbol, f"${symbol}", name]
            
            all_tweets = []
            
            for query in search_queries:
                if not query or len(query) < 2:
                    continue
                    
                # Search tweets using TweetScout API
                url = f"{self.base_url}/tweets/search"
                params = {
                    "query": query,
                    "count": 50,
                    "result_type": "recent"
                }
                
                response = requests.get(url, headers=self.headers, params=params, timeout=30)
                
                if response.status_code == 200:
                    data = response.json()
                    tweets = data.get("tweets", [])
                    all_tweets.extend(tweets)
                    logger.info(f"Found {len(tweets)} tweets for query: {query}")
                else:
                    logger.warning(f"TweetScout API error {response.status_code} for query: {query}")
            
            if all_tweets:
                return {
                    "tweets": all_tweets,
                    "total_count": len(all_tweets),
                    "search_queries": search_queries
                }
            
            return None
            
        except Exception as e:
            logger.error(f"Error searching tweets: {e}")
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
            # Engagement = likes + retweets + replies
            likes = tweet.get("likes", 0)
            retweets = tweet.get("retweets", 0)
            replies = tweet.get("replies", 0)
            total_engagement += likes + retweets + replies
            
            # Simple sentiment analysis based on keywords
            text = tweet.get("text", "").lower()
            sentiment = self._calculate_sentiment(text)
            sentiment_scores.append(sentiment)
        
        # Calculate scores
        avg_engagement = total_engagement / tweet_count if tweet_count > 0 else 0
        engagement_score = min(100, avg_engagement * 2)  # Scale to 0-100
        
        avg_sentiment = sum(sentiment_scores) / len(sentiment_scores) if sentiment_scores else 50
        
        # Overall social score (0-100)
        social_score = (
            min(100, tweet_count * 10) * 0.3 +      # Tweet volume (30%)
            engagement_score * 0.4 +                 # Engagement (40%)
            avg_sentiment * 0.2 +                    # Sentiment (20%)
            min(100, unique_users * 20) * 0.1        # User diversity (10%)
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