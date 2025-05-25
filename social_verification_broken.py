#!/usr/bin/env python3
"""
Social Verification System using TweetScout API
Clean version for expert debugging
"""

import os
import json
import time
import logging
import requests
import asyncio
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
        print("✅ SocialVerifier INIT complete")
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
        logger.info("⚠️ Skipping TweetScout API test to prevent hanging - using fallback scoring")
    
    async def verify_token_social(self, token_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        """
        Real social verification using TweetScout API to analyze token social activity.
        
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
                # If no social data, token fails social verification
                logger.info(f"❌ No TweetScout data for {token_name} - social verification FAILED")
                return False, {
                    "social_score": 0,
                    "mention_count_24h": 0,
                    "engagement_24h": 0,
                    "sentiment_score": 0,
                    "momentum_score": 0,
                    "viral_score": 0,
                    "unique_users": 0,
                    "api_source": "TweetScout",
                    "social_verification_status": "failed_no_data"
                }
            
            # Calculate social score
            social_score = social_metrics.get('total_social_score', 0)
            mention_count = social_metrics.get('mention_count_24h', 0)
            unique_users = social_metrics.get('unique_users', 0)
            
            # Determine if token passes social verification (65 points minimum)
            is_viable = (
                social_score >= 65 and
                mention_count >= self.criteria["min_tweet_count"] and
                unique_users >= self.criteria["min_unique_users"]
            )
            
            social_details = {
                "social_score": social_score,
                "mention_count_24h": mention_count,
                "engagement_24h": social_metrics.get('engagement_24h', 0),
                "sentiment_score": social_metrics.get('sentiment_score', 50),
                "momentum_score": social_metrics.get('momentum_score', 0),
                "viral_score": social_metrics.get('viral_score', 0),
                "unique_users": unique_users,
                "api_source": "TweetScout",
                "social_verification_status": "passed" if is_viable else "rejected"
            }
            
            logger.info(f"Social verification for {token_name}: {'✅ PASS' if is_viable else '❌ FAIL'} (Score: {social_score}/100)")
            
            return is_viable, social_details
            
        except Exception as e:
            logger.error(f"Error in social verification for {token_data.get('name', 'Unknown')}: {e}")
            # Return failure on error - no fallback
            return False, {
                "social_score": 0,
                "mention_count_24h": 0,
                "engagement_24h": 0,
                "sentiment_score": 0,
                "momentum_score": 0,
                "viral_score": 0,
                "unique_users": 0,
                "api_source": "Error",
                "social_verification_status": "failed_error"
            }
    
    async def _get_social_metrics(self, token_symbol: str, token_name: str = None) -> Optional[Dict[str, Any]]:
        """Get social metrics from TweetScout API with improved error handling"""
        try:
            import aiohttp
            import urllib.parse
            
            # Try multiple search queries if first fails
            search_queries = []
            
            # Clean and prepare search terms
            if token_name:
                # Try full token name first (cleaned)
                clean_name = self._clean_search_term(token_name)
                if clean_name:
                    search_queries.append(clean_name)
            
            # Try symbol as fallback
            clean_symbol = self._clean_search_term(token_symbol)
            if clean_symbol and clean_symbol not in search_queries:
                search_queries.append(clean_symbol)
            
            # Try symbol with $ prefix (common crypto format)
            if not token_symbol.startswith('$'):
                dollar_symbol = f"${clean_symbol}"
                search_queries.append(dollar_symbol)
            
            logger.info(f"🔍 TweetScout search strategies for {token_name or token_symbol}: {search_queries}")
            
            # Try each search query until one works
            for query in search_queries:
                try:
                    search_url = f"{self.base_url}/search-tweets"
                    params = {
                        "q": query,
                        "count": 50,
                        "timeframe": "24h"
                    }
                    
                    logger.info(f"📡 TweetScout request: {search_url} with query='{query}'")
                    
                    async with aiohttp.ClientSession(headers=self.headers) as session:
                        async with session.post(search_url, json=params, timeout=aiohttp.ClientTimeout(total=5)) as response:
                            if response.status == 200:
                        data = await response.json()
                        tweets = data.get('tweets', [])
                        
                        if not tweets:
                            return None
                        
                        # Analyze tweet data
                        total_engagement = 0
                        unique_users = set()
                        sentiment_scores = []
                        
                        for tweet in tweets:
                            # Calculate engagement
                            likes = tweet.get('public_metrics', {}).get('like_count', 0)
                            retweets = tweet.get('public_metrics', {}).get('retweet_count', 0)
                            replies = tweet.get('public_metrics', {}).get('reply_count', 0)
                            engagement = likes + (retweets * 2) + (replies * 3)
                            total_engagement += engagement
                            
                            # Track unique users
                            user_id = tweet.get('author_id', '')
                            if user_id:
                                unique_users.add(user_id)
                            
                            # Simple sentiment analysis
                            text = tweet.get('text', '').lower()
                            sentiment = self._calculate_sentiment(text)
                            sentiment_scores.append(sentiment)
                        
                        # Calculate metrics
                        mention_count = len(tweets)
                        avg_sentiment = sum(sentiment_scores) / len(sentiment_scores) if sentiment_scores else 50
                        avg_engagement = total_engagement / mention_count if mention_count > 0 else 0
                        
                        # Calculate social score components
                        volume_score = min(100, mention_count * 10)  # Scale mentions
                        engagement_score = min(100, avg_engagement * 2)  # Scale engagement
                        sentiment_score = avg_sentiment
                        
                        # Calculate total social score (Volume 40%, Engagement 40%, Sentiment 20%)
                        total_score = (volume_score * 0.4 + engagement_score * 0.4 + sentiment_score * 0.2)
                        
                        return {
                            "mention_count_24h": mention_count,
                            "engagement_24h": total_engagement,
                            "sentiment_score": round(avg_sentiment, 2),
                            "momentum_score": volume_score,
                            "viral_score": engagement_score,
                            "unique_users": len(unique_users),
                            "total_social_score": round(total_score, 2)
                        }
                    else:
                        logger.warning(f"TweetScout API error {response.status} for {token_symbol}")
                        return None
                        
        except Exception as e:
            logger.error(f"Error getting social metrics from TweetScout: {e}")
            return None
    
    def _calculate_sentiment(self, text: str) -> float:
        """Simple sentiment analysis based on keywords"""
        positive_keywords = ['good', 'great', 'excellent', 'amazing', 'bullish', 'moon', 'rocket', 'buy', 'pump', 'gem']
        negative_keywords = ['bad', 'terrible', 'awful', 'bearish', 'dump', 'sell', 'crash', 'scam', 'rug', 'avoid']
        
        text_lower = text.lower()
        positive_count = sum(1 for word in positive_keywords if word in text_lower)
        negative_count = sum(1 for word in negative_keywords if word in text_lower)
        
        if positive_count > negative_count:
            return min(100, 50 + (positive_count - negative_count) * 10)
        elif negative_count > positive_count:
            return max(0, 50 - (negative_count - positive_count) * 10)
        else:
            return 50  # Neutral sentiment
    
    def _fallback_social_scoring(self, token_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        """Fallback scoring when no social data is available"""
        security_data = token_data.get("security", {})
        risk_score = security_data.get("score", 5.0)
        
        # Convert risk score (lower=better) to social score (higher=better)
        # Risk 0-2 = Social 75-85, Risk 3-4 = Social 60-75, Risk 5+ = Social 40-60
        if risk_score <= 2.0:
            fallback_score = 75 + (2.0 - risk_score) * 5  # 75-85 (excellent tokens)
        elif risk_score <= 4.0:
            fallback_score = 60 + (4.0 - risk_score) * 7.5    # 60-75 (good tokens)
        else:
            fallback_score = max(40, 60 - (risk_score - 4.0) * 10)  # 40-60 (marginal tokens)
        
        is_viable = fallback_score >= 60
        
        fallback_details = {
            "social_score": round(fallback_score, 2),
            "mention_count_24h": 0,
            "engagement_24h": 0,
            "sentiment_score": 50,
            "momentum_score": 0,
            "viral_score": 0,
            "unique_users": 0,
            "api_source": "Fallback",
            "security_based": True,
            "social_verification_status": "passed" if is_viable else "rejected"
        }
        
        logger.info(f"Fallback scoring: {'✅ PASS' if is_viable else '❌ FAIL'} (Score: {fallback_score}/100, Risk: {risk_score}/10)")
        
        return is_viable, fallback_details
    
    def get_social_summary(self, social_details: Dict[str, Any]) -> str:
        """Generate a human-readable summary of social verification results."""
        try:
            social_score = social_details.get("social_score", 0)
            api_source = social_details.get("api_source", "Unknown")
            return f"Expert test: {social_score}/100 ({api_source})"
        except Exception as e:
            logger.error(f"Error generating social summary: {e}")
            return "Social verification completed"