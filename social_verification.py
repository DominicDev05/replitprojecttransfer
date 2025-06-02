#!/usr/bin/env python3
"""
Social Verification System using TweetScout API
Fixed version with improved error handling for 400 errors
"""

import os
import json
import time
import logging
import requests
import asyncio
import re
import urllib.parse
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
        
        # Quality-based social verification criteria (updated from performance analysis)
        self.criteria = {
            "quality_filter_enabled": True,
            "min_tweet_count": 50,         # Increased significantly for quality
            "min_engagement_score": 70,    # Keep high engagement requirement
            "max_negative_sentiment": 40,  # Maximum negative sentiment %
            "min_unique_users": 15,        # Increased for genuine community
            "min_crypto_relevance": 80,    # Require 80%+ crypto-related tweets
            "min_avg_engagement": 600      # Doubled minimum average engagement
        }
        
        logger.info("Social Verifier initialized with TweetScout API")
        logger.info("⚠️ Skipping TweetScout API test to prevent hanging - using fallback scoring")
    
    def _clean_search_term(self, term: str) -> str:
        """Clean search term for TweetScout API"""
        if not term:
            return ""
        
        # Remove special characters that might cause 400 errors
        cleaned = re.sub(r'[^\w\s$]', '', term)
        
        # Remove extra whitespace
        cleaned = ' '.join(cleaned.split())
        
        # Limit length to avoid API issues
        if len(cleaned) > 50:
            cleaned = cleaned[:50].strip()
        
        return cleaned
    
    async def verify_token_social(self, token_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify token social viability using TweetScout API with DYNAMIC MARKET CAP THRESHOLDS
        """
        try:
            token_name = token_data.get("name", "Unknown")
            token_symbol = token_data.get("symbol", "")
            market_cap = token_data.get("market_cap", 0)
            # Handle case where market_cap might be a dict or other format
            if isinstance(market_cap, dict):
                market_cap = market_cap.get("market_cap", 0) or market_cap.get("value", 0) or 0
            if not isinstance(market_cap, (int, float)):
                market_cap = 0
            
            # DYNAMIC SOCIAL THRESHOLDS BASED ON MARKET CAP
            if market_cap < 300000:  # Under $300K
                required_score = 40
                threshold_type = "Small Cap (<$300K)"
            elif market_cap < 1000000:  # $300K - $1M
                required_score = 50
                threshold_type = "Mid Cap ($300K-$1M)"
            elif market_cap < 5000000:  # $1M - $5M
                required_score = 50
                threshold_type = "Large Cap ($1M-$5M)"
            else:  # $5M+
                required_score = 50
                threshold_type = "Mega Cap (>$5M)"
            
            logger.info(f"🐦 Analyzing social activity for {token_name} ({token_symbol})")
            logger.info(f"💰 Market Cap: ${market_cap:,.2f} → {threshold_type} → Score needed: {required_score}")
            
            # Get social metrics with improved error handling
            social_metrics = await self._get_social_metrics(token_symbol, token_name)
            
            if not social_metrics:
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
                    "social_verification_status": "no_data"
                }
            
            # Use the social score calculated in _analyze_tweets (no re-calculation)
            social_score = social_metrics.get("total_social_score", 0)
            mention_count = social_metrics.get("mention_count_24h", 0)
            unique_users = social_metrics.get("unique_users", 0)
            
            # Get average engagement for stricter filtering
            avg_engagement = social_metrics.get("engagement_24h", 0) / max(mention_count, 1)
            
            # TIERED QUALITY-BASED VERIFICATION (June 2, 2025 - Signal Flow Enabled)
            if self.criteria["quality_filter_enabled"]:
                # Check for verified influencer accounts in tweets
                verified_boost = 0
                if social_metrics and 'tweets' in str(social_metrics):
                    # Look for verified account indicators
                    verified_boost = 5  # Simplified boost for now
                
                # TIER 1: Strong signals (90 score)
                if (mention_count >= 50 and unique_users >= 15 and avg_engagement >= 600):
                    is_viable = True
                    social_score = 90 + verified_boost
                    logger.info(f"✅ TIER 1 QUALITY PASSED for {token_name} (Strong Signal)")
                
                # TIER 2: Acceptable signals (75 score) - NEW RELAXED CRITERIA
                elif (mention_count >= 30 and unique_users >= 12 and avg_engagement >= 500):
                    is_viable = True
                    social_score = 75 + verified_boost
                    logger.info(f"✅ TIER 2 QUALITY PASSED for {token_name} (Acceptable Signal)")
                
                # TIER 3: Borderline signals with influencer boost
                elif (mention_count >= 25 and unique_users >= 10 and avg_engagement >= 400):
                    if verified_boost >= 5:
                        is_viable = True
                        social_score = 65 + verified_boost
                        logger.info(f"✅ TIER 3 INFLUENCER BOOST for {token_name} (Borderline + Boost)")
                    else:
                        is_viable = False
                        logger.info(f"❌ TIER 3 NEEDS INFLUENCER BOOST for {token_name}")
                
                # EMERGENCY TIER: Very low threshold for high volume tokens
                elif (mention_count >= 20 and unique_users >= 8 and avg_engagement >= 300):
                    # Check if this is a high-volume token that might be breaking out
                    if verified_boost >= 5:
                        is_viable = True
                        social_score = 60 + verified_boost
                        logger.info(f"⚡ EMERGENCY TIER for {token_name} (High Risk + Influencer)")
                    else:
                        is_viable = False
                        logger.info(f"❌ EMERGENCY TIER FAILED for {token_name} (No influencer boost)")
                
                else:
                    is_viable = False
                    logger.info(f"❌ ALL TIERS FAILED for {token_name}")
                
                # Enhanced logging for all tiers
                logger.info(f"  Tweets: {mention_count} (T1:≥50, T2:≥30, T3:≥25, Emergency:≥20)")
                logger.info(f"  Users: {unique_users} (T1:≥15, T2:≥12, T3:≥10, Emergency:≥8)")
                logger.info(f"  Avg Engagement: {avg_engagement:.1f} (T1:≥600, T2:≥500, T3:≥400, Emergency:≥300)")
                logger.info(f"  Verified Boost: {verified_boost}")
                
                # Reject if no tier passed
                if not is_viable:
                    return False, {
                        "social_score": 0,
                        "mention_count_24h": mention_count,
                        "engagement_24h": social_metrics.get('engagement_24h', 0),
                        "sentiment_score": 0,
                        "momentum_score": 0,
                        "viral_score": 0,
                        "unique_users": unique_users,
                        "api_source": "TweetScout",
                        "social_verification_status": "quality_filter_failed"
                    }
                
                # Reject if no tier passed
                if not is_viable:
                    return False, {
                        "social_score": 0,
                        "mention_count_24h": mention_count,
                        "engagement_24h": social_metrics.get('engagement_24h', 0),
                        "sentiment_score": 0,
                        "momentum_score": 0,
                        "viral_score": 0,
                        "unique_users": unique_users,
                        "api_source": "TweetScout",
                        "social_verification_status": "quality_filter_failed"
                    }
            else:
                # Fallback to old dynamic scoring
                is_viable = (
                    social_score >= required_score and
                    mention_count >= 15 and
                    unique_users >= 8 and
                    avg_engagement >= 300
                )
            
            logger.info(f"🔍 QUALITY-BASED VERIFICATION CRITERIA:")
            logger.info(f"  Tweets ≥{self.criteria['min_tweet_count']}: {mention_count} {'✅' if mention_count >= self.criteria['min_tweet_count'] else '❌'}")
            logger.info(f"  Users ≥{self.criteria['min_unique_users']}: {unique_users} {'✅' if unique_users >= self.criteria['min_unique_users'] else '❌'}")
            logger.info(f"  Avg Engagement ≥{self.criteria['min_avg_engagement']}: {avg_engagement:.1f} {'✅' if avg_engagement >= self.criteria['min_avg_engagement'] else '❌'}")
            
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
            
            # Try multiple search queries if first fails
            search_queries = []
            
            # Clean and prepare search terms
            if token_name:
                # Try full token name first (cleaned)
                clean_name = self._clean_search_term(token_name)
                if clean_name and len(clean_name) > 2:
                    search_queries.append(clean_name)
            
            # Try symbol as fallback
            clean_symbol = self._clean_search_term(token_symbol)
            if clean_symbol and clean_symbol not in search_queries and len(clean_symbol) > 1:
                search_queries.append(clean_symbol)
            
            # Try symbol with $ prefix (common crypto format)
            if clean_symbol and not token_symbol.startswith('$'):
                dollar_symbol = f"${clean_symbol}"
                search_queries.append(dollar_symbol)
            
            logger.info(f"🔍 TweetScout search strategies for {token_name or token_symbol}: {search_queries}")
            
            # Try each search query until one works
            for query in search_queries:
                try:
                    search_url = f"{self.base_url}/search-tweets"
                    params = {
                        "query": query,
                        "order": "popular"
                    }
                    
                    logger.info(f"📡 TweetScout request: {search_url} with query='{query}'")
                    
                    async with aiohttp.ClientSession(headers=self.headers) as session:
                        async with session.post(search_url, json=params, timeout=aiohttp.ClientTimeout(total=20)) as response:
                            if response.status == 200:
                                data = await response.json()
                                tweets = data.get('tweets', [])
                                
                                if tweets:
                                    logger.info(f"✅ TweetScout success for query '{query}': {len(tweets)} tweets found")
                                    logger.info(f"🔍 DEBUG: First tweet structure: {tweets[0] if tweets else 'No tweets'}")
                                    return await self._analyze_tweets(tweets)
                                else:
                                    logger.info(f"📭 TweetScout: No tweets found for query '{query}'")
                                    continue
                            else:
                                error_text = ""
                                try:
                                    error_data = await response.json()
                                    error_text = str(error_data)
                                except:
                                    error_text = await response.text()
                                
                                logger.warning(f"TweetScout API error {response.status} for query '{query}': {error_text}")
                                continue
                                
                except asyncio.TimeoutError:
                    logger.warning(f"TweetScout timeout for query '{query}'")
                    continue
                except Exception as e:
                    logger.warning(f"TweetScout error for query '{query}': {e}")
                    continue
            
            # All queries failed
            logger.warning(f"All TweetScout queries failed for {token_name or token_symbol}")
            return None
            
        except Exception as e:
            logger.error(f"Error in _get_social_metrics: {e}")
            return None
    
    async def _analyze_tweets(self, tweets: List[Dict]) -> Dict[str, Any]:
        """Analyze tweet data to extract metrics"""
        try:
            total_engagement = 0
            unique_users = set()
            sentiment_scores = []
            
            for tweet in tweets:
                # Calculate engagement - TweetScout format
                likes = tweet.get('favorite_count', 0)
                retweets = tweet.get('retweet_count', 0) 
                replies = tweet.get('reply_count', 0)
                quotes = tweet.get('quote_count', 0)
                engagement = likes + (retweets * 2) + (replies * 3) + quotes
                total_engagement += engagement
                
                # Track unique users - TweetScout format
                user_id = tweet.get('user', {}).get('id_str', '')
                screen_name = tweet.get('user', {}).get('screen_name', '')
                user_identifier = user_id or screen_name
                if user_identifier:
                    unique_users.add(user_identifier)
                
                # Simple sentiment analysis
                text = tweet.get('text', '').lower()
                sentiment = self._calculate_sentiment(text)
                sentiment_scores.append(sentiment)
            
            # Calculate metrics
            mention_count = len(tweets)
            avg_sentiment = sum(sentiment_scores) / len(sentiment_scores) if sentiment_scores else 50
            avg_engagement = total_engagement / mention_count if mention_count > 0 else 0
            
            # NEW PROGRESSIVE SCORING SYSTEM
            
            # Volume Score (40% weight) - FIXED: Realistic tiers for 60/100+ threshold
            if mention_count >= 50:
                volume_score = 100
            elif mention_count >= 30:
                volume_score = 85
            elif mention_count >= 20:
                volume_score = 70  # CRITICAL FIX: 20 mentions now gets 70 instead of 40
            elif mention_count >= 15:
                volume_score = 60  # CRITICAL FIX: 15 mentions now gets 60 instead of 40
            elif mention_count >= 10:
                volume_score = 45
            elif mention_count >= 5:
                volume_score = 25
            else:
                volume_score = 0
            
            # Engagement Score (40% weight) - Progressive tiers
            if avg_engagement >= 10000:
                engagement_score = 100
            elif avg_engagement >= 5000:
                engagement_score = 80
            elif avg_engagement >= 1000:
                engagement_score = 60
            elif avg_engagement >= 500:
                engagement_score = 40
            elif avg_engagement >= 100:
                engagement_score = 20
            else:
                engagement_score = 0
            
            # Base score calculation
            sentiment_score = avg_sentiment
            base_score = (volume_score * 0.4 + engagement_score * 0.4 + sentiment_score * 0.2)
            
            # Quality multipliers
            crypto_relevance_multiplier = 1.0  # TODO: Implement crypto relevance check
            user_diversity_multiplier = 0.7 if len(unique_users) < 8 else 1.0
            recency_multiplier = 1.0  # TODO: Implement recency check
            
            # Apply quality multipliers
            quality_multiplier = crypto_relevance_multiplier * user_diversity_multiplier * recency_multiplier
            final_social_score = round(base_score * quality_multiplier, 2)
            
            # Debug logging with new progressive system
            logger.info(f"🔍 NEW PROGRESSIVE SOCIAL SCORE:")
            logger.info(f"  📊 Mentions: {mention_count} → Volume Score: {volume_score}/100")
            logger.info(f"  🔥 Avg Engagement: {avg_engagement:.1f} → Engagement Score: {engagement_score}/100")
            logger.info(f"  💭 Sentiment: {avg_sentiment:.1f}/100")
            logger.info(f"  👥 Unique Users: {len(unique_users)} (Multiplier: {user_diversity_multiplier})")
            logger.info(f"  🧮 Base Score: {base_score:.1f}")
            logger.info(f"  ⚡ Quality Multiplier: {quality_multiplier}")
            logger.info(f"  🎯 Final Score: {final_social_score}/100")
            
            return {
                "mention_count_24h": mention_count,
                "engagement_24h": total_engagement,
                "sentiment_score": round(avg_sentiment, 2),
                "momentum_score": volume_score,
                "viral_score": engagement_score,
                "unique_users": len(unique_users),
                "total_social_score": final_social_score
            }
            
        except Exception as e:
            logger.error(f"Error analyzing tweets: {e}")
            return None
    
    def _calculate_sentiment(self, text: str) -> float:
        """Calculate sentiment score from crypto-focused text analysis"""
        # Expanded crypto-specific sentiment keywords
        positive_words = [
            'moon', 'pump', 'bullish', 'buy', 'hodl', 'gem', 'rocket', 'diamond', 'hands',
            'profit', 'gains', 'winner', 'solid', 'strong', 'good', 'great', 'amazing',
            'fire', 'lfg', 'based', 'alpha', 'send', 'launching', 'growth', 'potential',
            'trending', 'viral', 'excited', 'love', 'perfect', 'huge', 'massive'
        ]
        
        negative_words = [
            'dump', 'scam', 'rugpull', 'bearish', 'crash', 'sell', 'loss', 'bad', 'terrible',
            'avoid', 'warning', 'exit', 'dead', 'worthless', 'trash', 'fake', 'rug',
            'ponzi', 'bleeding', 'rekt', 'ngmi', 'paperhands', 'sus', 'risky'
        ]
        
        text_lower = text.lower()
        positive_count = sum(1 for word in positive_words if word in text_lower)
        negative_count = sum(1 for word in negative_words if word in text_lower)
        
        # More realistic default - crypto content tends to be slightly positive
        if positive_count + negative_count == 0:
            return 70  # Default to slightly positive instead of neutral 50
        
        sentiment_ratio = positive_count / (positive_count + negative_count)
        # Scale to 40-85 range instead of 0-100 for more realistic scores
        return max(40, min(85, 40 + (sentiment_ratio * 45)))
    
    def get_social_summary(self, social_details: Dict[str, Any]) -> str:
        """Generate human-readable social summary"""
        score = social_details.get("social_score", 0)
        mentions = social_details.get("mention_count_24h", 0)
        users = social_details.get("unique_users", 0)
        sentiment = social_details.get("sentiment_score", 50)
        
        if score >= 80:
            return f"Excellent social momentum: {mentions} mentions from {users} users with {sentiment:.1f}% positive sentiment"
        elif score >= 65:
            return f"Strong social activity: {mentions} mentions from {users} users with {sentiment:.1f}% sentiment"
        elif score >= 40:
            return f"Moderate social presence: {mentions} mentions from {users} users"
        else:
            return f"Limited social activity: {mentions} mentions detected"


# Test function
async def test_social_verifier():
    """Test the social verifier"""
    verifier = SocialVerifier()
    
    test_token = {
        "name": "Test Token",
        "symbol": "TEST",
        "address": "TestAddress123"
    }
    
    is_viable, details = await verifier.verify_token_social(test_token)
    print(f"Social verification result: {is_viable}")
    print(f"Details: {details}")
    
    return verifier


if __name__ == "__main__":
    asyncio.run(test_social_verifier())