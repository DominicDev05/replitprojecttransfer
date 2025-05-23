#!/usr/bin/env python3
"""
Working Social Verification using TweetScout API
Restored from your original working system.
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

class TweetScoutSocialVerifier:
    """
    Working TweetScout-based social verification system.
    This is based on your original working implementation.
    """
    
    def __init__(self):
        """Initialize the TweetScout social verifier"""
        self.api_key = os.getenv("TWEETSCOUT_API_KEY")
        self.base_url = "https://api.tweetscout.io/v2"
        
        # Use X-API-KEY header as per TweetScout docs
        self.headers = {
            "X-API-KEY": self.api_key,
            "Content-Type": "application/json"
        }
        
        # Social verification criteria
        self.min_social_score = 30  # Minimum social score (0-100)
        
        logger.info("TweetScout Social Verifier initialized")
    
    async def verify_token_social(self, token_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify token social activity using TweetScout API.
        
        Args:
            token_data: Token information including name, symbol, address
            
        Returns:
            Tuple of (is_socially_viable, social_details)
        """
        try:
            token_name = token_data.get("name", "")
            token_symbol = token_data.get("symbol", "")
            
            logger.info(f"🐦 Analyzing social activity for {token_name} ({token_symbol})")
            
            # Get social metrics using TweetScout
            social_metrics = await self._get_social_metrics(token_symbol)
            
            if not social_metrics:
                # If no social data, use fallback scoring based on security
                logger.info(f"No TweetScout data for {token_name}, using fallback scoring")
                return self._fallback_social_scoring(token_data)
            
            # Calculate social score
            social_score = social_metrics.get('total_social_score', 0)
            
            # Determine if token passes social verification
            is_viable = social_score >= self.min_social_score
            
            social_details = {
                "social_score": social_score,
                "mention_count_24h": social_metrics.get('mention_count_24h', 0),
                "engagement_24h": social_metrics.get('engagement_24h', 0),
                "sentiment_score": social_metrics.get('sentiment_score', 0),
                "momentum_score": social_metrics.get('momentum_score', 0),
                "viral_score": social_metrics.get('viral_score', 0),
                "social_verification_status": "passed" if is_viable else "rejected"
            }
            
            logger.info(f"Social verification for {token_name}: {'✅ PASS' if is_viable else '❌ FAIL'} (Score: {social_score}/100)")
            
            return is_viable, social_details
            
        except Exception as e:
            logger.error(f"Error in social verification for {token_data.get('name', 'Unknown')}: {e}")
            # Use fallback on error
            return self._fallback_social_scoring(token_data)
    
    async def _get_social_metrics(self, token_symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get social metrics from TweetScout API.
        
        Args:
            token_symbol: Token symbol
            
        Returns:
            Social metrics or None if API fails
        """
        try:
            # Search for token mentions
            search_url = f"{self.base_url}/tweets/search"
            params = {
                "query": f"${token_symbol}",
                "count": 100,
                "result_type": "recent"
            }
            
            response = requests.get(search_url, headers=self.headers, params=params, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                
                # Calculate metrics from the response
                tweets = data.get("tweets", [])
                total_engagement = 0
                sentiment_scores = []
                
                for tweet in tweets:
                    # Calculate engagement
                    likes = tweet.get("likes", 0)
                    retweets = tweet.get("retweets", 0)
                    replies = tweet.get("replies", 0)
                    total_engagement += likes + retweets + replies
                    
                    # Simple sentiment analysis
                    text = tweet.get("text", "").lower()
                    sentiment = self._calculate_sentiment(text)
                    sentiment_scores.append(sentiment)
                
                # Calculate final metrics
                mention_count = len(tweets)
                avg_sentiment = sum(sentiment_scores) / len(sentiment_scores) if sentiment_scores else 50
                
                # Calculate social score components
                volume_score = min(100, mention_count * 5)  # Scale mentions
                engagement_score = min(100, total_engagement / max(1, mention_count) * 2)  # Avg engagement per tweet
                sentiment_score = avg_sentiment
                
                # Calculate total social score
                total_score = (volume_score * 0.4 + engagement_score * 0.4 + sentiment_score * 0.2)
                
                return {
                    "mention_count_24h": mention_count,
                    "engagement_24h": total_engagement,
                    "sentiment_score": round(avg_sentiment, 2),
                    "momentum_score": volume_score,
                    "viral_score": engagement_score,
                    "total_social_score": round(total_score, 2)
                }
            else:
                logger.warning(f"TweetScout API error {response.status_code} for {token_symbol}")
                return None
                
        except Exception as e:
            logger.error(f"Error getting social metrics from TweetScout: {e}")
            return None
    
    def _calculate_sentiment(self, text: str) -> float:
        """Simple sentiment analysis based on keywords"""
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
        
        total_keywords = positive_count + negative_count
        positive_ratio = positive_count / total_keywords if total_keywords > 0 else 0.5
        
        return positive_ratio * 100
    
    def _fallback_social_scoring(self, token_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        """
        Fallback social scoring when TweetScout API is unavailable.
        Uses security score and token characteristics.
        """
        try:
            security_data = token_data.get("security", {})
            security_score = security_data.get("score", 0)
            
            # For new tokens with good security scores, be more lenient
            if security_score >= 70:
                social_score = 75  # Pass social verification
                is_viable = True
            elif security_score >= 50:
                social_score = 50  # Borderline pass
                is_viable = True
            else:
                social_score = 25  # Fail
                is_viable = False
            
            social_details = {
                "social_score": social_score,
                "mention_count_24h": 0,
                "engagement_24h": 0,
                "sentiment_score": 50,
                "momentum_score": 0,
                "viral_score": 0,
                "social_verification_status": "passed" if is_viable else "rejected",
                "fallback_used": True,
                "security_confidence": security_score
            }
            
            logger.info(f"Fallback social scoring: {'✅ PASS' if is_viable else '❌ FAIL'} (Score: {social_score}/100)")
            
            return is_viable, social_details
            
        except Exception as e:
            logger.error(f"Error in fallback social scoring: {e}")
            return False, {"error": str(e), "score": 0}
    
    def get_social_summary(self, analysis: Dict[str, Any]) -> str:
        """Get human-readable summary of social verification"""
        if analysis.get("error"):
            return f"Social verification failed: {analysis['error']}"
        
        score = analysis.get("social_score", 0)
        mentions = analysis.get("mention_count_24h", 0)
        engagement = analysis.get("engagement_24h", 0)
        sentiment = analysis.get("sentiment_score", 50)
        
        if analysis.get("fallback_used"):
            return f"Social Score: {score}/100 (Fallback used)"
        
        return (f"Social Score: {score}/100 | "
                f"Mentions: {mentions} | "
                f"Engagement: {engagement} | "
                f"Sentiment: {sentiment}/100")


# Test function
async def test_tweetscout_social():
    """Test the TweetScout social verification system"""
    verifier = TweetScoutSocialVerifier()
    
    # Test with a sample token
    test_token = {
        "name": "Solana",
        "symbol": "SOL",
        "address": "test_address",
        "security": {"score": 85}
    }
    
    is_viable, analysis = await verifier.verify_token_social(test_token)
    
    print(f"Social verification result: {is_viable}")
    print(f"Analysis: {analysis}")
    
    if is_viable:
        summary = verifier.get_social_summary(analysis)
        print(f"Summary: {summary}")


if __name__ == "__main__":
    import asyncio
    asyncio.run(test_tweetscout_social())