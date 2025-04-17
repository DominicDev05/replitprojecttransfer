"""
TweetScout API Client

Client for interacting with the TweetScout API to get social sentiment data.
"""

import time
from typing import Dict, List, Optional, Any, Tuple, Union
from datetime import datetime, timedelta

from solana_token_discovery.api.base import BaseAPIClient, APIError
from solana_token_discovery.config.settings import settings
from solana_token_discovery.utils.logger import Logger
from solana_token_discovery.utils.ratelimit import rate_limited

logger = Logger("api.tweetscout")

class TweetScoutAPIClient(BaseAPIClient):
    """Client for the TweetScout API"""
    
    API_NAME = "tweetscout"
    BASE_URL = "https://api.tweetscout.io"
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the TweetScout API client.
        
        Args:
            api_key: TweetScout API key (defaults to settings)
        """
        # Use the API key from settings if not provided
        if api_key is None:
            api_key = settings.api.tweetscout_key
        
        super().__init__(api_key=api_key, base_url=self.BASE_URL)
        self.logger = Logger("api.tweetscout")
        
        self.logger.info(f"Initialized TweetScout API client")
    
    def get_headers(self) -> Dict[str, str]:
        """Get headers for TweetScout API requests"""
        headers = super().get_headers()
        
        # TweetScout uses X-API-KEY header for authentication
        if self.api_key:
            headers['X-API-KEY'] = self.api_key
            # Remove the default Bearer auth if added by the parent class
            headers.pop('Authorization', None)
        
        return headers
    
    @rate_limited("tweetscout", None)
    def search_token_mentions(self, token_symbol: str, days: int = 1) -> Dict[str, Any]:
        """
        Search for token mentions on Twitter.
        
        Args:
            token_symbol: Token symbol (e.g., 'SOL', 'BTC', 'ETH')
            days: Number of days to look back
            
        Returns:
            Token mention data from Twitter
        """
        path = "/v1/twitter/search"
        params = {
            "query": f"${token_symbol}",  # Add $ prefix for cashtag
            "days": days
        }
        
        try:
            response = self.request_with_retry("GET", path, params=params)
            
            # Check if the response contains data
            if 'data' not in response:
                self.logger.warning(
                    f"Invalid token mentions response",
                    token_symbol=token_symbol,
                    response=response
                )
                raise APIError(f"Invalid TweetScout token mentions response", response=response)
            
            return response
        except Exception as e:
            self.logger.error(
                f"Error searching token mentions",
                token_symbol=token_symbol,
                error=str(e)
            )
            raise
    
    @rate_limited("tweetscout", None)
    def get_trending_tokens(self, timeframe: str = "24h", limit: int = 10) -> Dict[str, Any]:
        """
        Get trending tokens on Twitter.
        
        Args:
            timeframe: Time frame for trending tokens (1h, 6h, 24h, 7d)
            limit: Maximum number of tokens to return
            
        Returns:
            Trending token data from Twitter
        """
        path = "/v1/twitter/trending"
        params = {
            "timeframe": timeframe,
            "limit": limit
        }
        
        try:
            response = self.request_with_retry("GET", path, params=params)
            
            # Check if the response contains data
            if 'data' not in response:
                self.logger.warning(
                    f"Invalid trending tokens response",
                    timeframe=timeframe,
                    response=response
                )
                raise APIError(f"Invalid TweetScout trending tokens response", response=response)
            
            return response
        except Exception as e:
            self.logger.error(
                f"Error getting trending tokens",
                timeframe=timeframe,
                error=str(e)
            )
            raise
    
    @rate_limited("tweetscout", None)
    def get_token_sentiment(self, token_symbol: str, days: int = 1) -> Dict[str, Any]:
        """
        Get sentiment analysis for a token.
        
        Args:
            token_symbol: Token symbol (e.g., 'SOL', 'BTC', 'ETH')
            days: Number of days to look back
            
        Returns:
            Token sentiment data from Twitter
        """
        path = "/v1/twitter/sentiment"
        params = {
            "query": f"${token_symbol}",  # Add $ prefix for cashtag
            "days": days
        }
        
        try:
            response = self.request_with_retry("GET", path, params=params)
            
            # Check if the response contains data
            if 'data' not in response:
                self.logger.warning(
                    f"Invalid token sentiment response",
                    token_symbol=token_symbol,
                    response=response
                )
                raise APIError(f"Invalid TweetScout token sentiment response", response=response)
            
            return response
        except Exception as e:
            self.logger.error(
                f"Error getting token sentiment",
                token_symbol=token_symbol,
                error=str(e)
            )
            raise
    
    @rate_limited("tweetscout", None)
    def get_token_influencers(self, token_symbol: str, days: int = 7) -> Dict[str, Any]:
        """
        Get influencers talking about a token.
        
        Args:
            token_symbol: Token symbol (e.g., 'SOL', 'BTC', 'ETH')
            days: Number of days to look back
            
        Returns:
            Token influencer data from Twitter
        """
        path = "/v1/twitter/influencers"
        params = {
            "query": f"${token_symbol}",  # Add $ prefix for cashtag
            "days": days
        }
        
        try:
            response = self.request_with_retry("GET", path, params=params)
            
            # Check if the response contains data
            if 'data' not in response:
                self.logger.warning(
                    f"Invalid token influencers response",
                    token_symbol=token_symbol,
                    response=response
                )
                raise APIError(f"Invalid TweetScout token influencers response", response=response)
            
            return response
        except Exception as e:
            self.logger.error(
                f"Error getting token influencers",
                token_symbol=token_symbol,
                error=str(e)
            )
            raise
    
    @rate_limited("tweetscout", None)
    def get_token_virality(self, token_symbol: str, days: int = 1) -> Dict[str, Any]:
        """
        Get virality metrics for a token.
        
        Args:
            token_symbol: Token symbol (e.g., 'SOL', 'BTC', 'ETH')
            days: Number of days to look back
            
        Returns:
            Token virality data from Twitter
        """
        path = "/v1/twitter/virality"
        params = {
            "query": f"${token_symbol}",  # Add $ prefix for cashtag
            "days": days
        }
        
        try:
            response = self.request_with_retry("GET", path, params=params)
            
            # Check if the response contains data
            if 'data' not in response:
                self.logger.warning(
                    f"Invalid token virality response",
                    token_symbol=token_symbol,
                    response=response
                )
                raise APIError(f"Invalid TweetScout token virality response", response=response)
            
            return response
        except Exception as e:
            self.logger.error(
                f"Error getting token virality",
                token_symbol=token_symbol,
                error=str(e)
            )
            raise
    
    def calculate_social_score(self, token_symbol: str) -> Dict[str, Any]:
        """
        Calculate a comprehensive social score for a token by combining data
        from multiple endpoints.
        
        Args:
            token_symbol: Token symbol (e.g., 'SOL', 'BTC', 'ETH')
            
        Returns:
            Comprehensive social score metrics
        """
        try:
            # Get mentions data (volume and engagement)
            mentions_data = self.search_token_mentions(token_symbol, days=1)
            
            # Get sentiment data
            sentiment_data = self.get_token_sentiment(token_symbol, days=1)
            
            # Get influencer data
            influencer_data = self.get_token_influencers(token_symbol, days=7)
            
            # Get virality data
            virality_data = self.get_token_virality(token_symbol, days=1)
            
            # Extract metrics
            mentions = mentions_data['data'].get('count', 0)
            engagement = mentions_data['data'].get('engagement', 0)
            sentiment = sentiment_data['data'].get('sentiment', 0)
            influencer_count = len(influencer_data['data'].get('influencers', []))
            virality_score = virality_data['data'].get('score', 0)
            
            # Calculate momentum (change in mentions over time)
            today_mentions = mentions
            yesterday_mentions = 0
            hourly_data = mentions_data['data'].get('hourly', [])
            
            if hourly_data:
                # Get mentions from 24-48 hours ago
                yesterday_hours = hourly_data[-48:-24] if len(hourly_data) >= 48 else []
                yesterday_mentions = sum(hour.get('count', 0) for hour in yesterday_hours)
            
            # Calculate momentum percentage
            momentum = 0
            if yesterday_mentions > 0:
                momentum = ((today_mentions - yesterday_mentions) / yesterday_mentions) * 100
            
            # Calculate social score components
            volume_score = self._calculate_volume_score(mentions)
            engagement_score = self._calculate_engagement_score(engagement)
            sentiment_score = self._calculate_sentiment_score(sentiment)
            influencer_score = self._calculate_influencer_score(influencer_count)
            momentum_score = self._calculate_momentum_score(momentum)
            viral_score = self._calculate_viral_score(virality_score)
            
            # Calculate total social score (0-100)
            total_score = (
                volume_score * 0.3 +
                engagement_score * 0.2 +
                sentiment_score * 0.1 +
                influencer_score * 0.15 +
                momentum_score * 0.15 +
                viral_score * 0.1
            )
            
            # Compile social metrics
            metrics = {
                "token_symbol": token_symbol,
                "timestamp": int(time.time()),
                "mention_count_24h": mentions,
                "engagement_24h": engagement,
                "sentiment": sentiment,
                "influencer_count": influencer_count,
                "virality_score": virality_score,
                "momentum_percentage": momentum,
                "volume_score": volume_score,
                "engagement_score": engagement_score,
                "sentiment_score": sentiment_score,
                "influencer_score": influencer_score,
                "momentum_score": momentum_score,
                "viral_score": viral_score,
                "total_social_score": total_score
            }
            
            return metrics
        except Exception as e:
            self.logger.error(
                f"Error calculating social score",
                token_symbol=token_symbol,
                error=str(e)
            )
            raise
    
    def _calculate_volume_score(self, mentions: int) -> float:
        """
        Calculate a score for mention volume.
        
        Args:
            mentions: Number of mentions in the last 24 hours
            
        Returns:
            Volume score (0-100)
        """
        # Scoring tiers
        if mentions >= 10000:
            return 100.0
        elif mentions >= 5000:
            return 90.0
        elif mentions >= 1000:
            return 80.0
        elif mentions >= 500:
            return 70.0
        elif mentions >= 100:
            return 60.0
        elif mentions >= 50:
            return 50.0
        elif mentions >= 20:
            return 40.0
        elif mentions >= 10:
            return 30.0
        elif mentions >= 5:
            return 20.0
        elif mentions > 0:
            return 10.0
        else:
            return 0.0
    
    def _calculate_engagement_score(self, engagement: int) -> float:
        """
        Calculate a score for engagement.
        
        Args:
            engagement: Engagement count in the last 24 hours
            
        Returns:
            Engagement score (0-100)
        """
        # Scoring tiers
        if engagement >= 100000:
            return 100.0
        elif engagement >= 50000:
            return 90.0
        elif engagement >= 10000:
            return 80.0
        elif engagement >= 5000:
            return 70.0
        elif engagement >= 1000:
            return 60.0
        elif engagement >= 500:
            return 50.0
        elif engagement >= 100:
            return 40.0
        elif engagement >= 50:
            return 30.0
        elif engagement >= 10:
            return 20.0
        elif engagement > 0:
            return 10.0
        else:
            return 0.0
    
    def _calculate_sentiment_score(self, sentiment: float) -> float:
        """
        Calculate a score for sentiment.
        
        Args:
            sentiment: Sentiment value (-1.0 to 1.0)
            
        Returns:
            Sentiment score (0-100)
        """
        # Convert -1 to +1 scale to 0-100 scale
        # We want to reward positive sentiment and penalize negative sentiment
        return (sentiment + 1) * 50
    
    def _calculate_influencer_score(self, influencer_count: int) -> float:
        """
        Calculate a score for influencer mentions.
        
        Args:
            influencer_count: Number of influencers mentioning the token
            
        Returns:
            Influencer score (0-100)
        """
        # Scoring tiers
        if influencer_count >= 50:
            return 100.0
        elif influencer_count >= 25:
            return 90.0
        elif influencer_count >= 10:
            return 80.0
        elif influencer_count >= 5:
            return 70.0
        elif influencer_count >= 3:
            return 60.0
        elif influencer_count >= 2:
            return 50.0
        elif influencer_count >= 1:
            return 40.0
        else:
            return 0.0
    
    def _calculate_momentum_score(self, momentum_percentage: float) -> float:
        """
        Calculate a score for momentum.
        
        Args:
            momentum_percentage: Percentage change in mentions
            
        Returns:
            Momentum score (0-100)
        """
        # Scoring tiers
        if momentum_percentage >= 1000:
            return 100.0
        elif momentum_percentage >= 500:
            return 90.0
        elif momentum_percentage >= 200:
            return 80.0
        elif momentum_percentage >= 100:
            return 70.0
        elif momentum_percentage >= 50:
            return 60.0
        elif momentum_percentage >= 20:
            return 50.0
        elif momentum_percentage >= 0:
            return 40.0
        elif momentum_percentage >= -20:
            return 30.0
        elif momentum_percentage >= -50:
            return 20.0
        else:
            return 10.0
    
    def _calculate_viral_score(self, virality_score: float) -> float:
        """
        Calculate a score for virality.
        
        Args:
            virality_score: Virality score from API
            
        Returns:
            Viral score (0-100)
        """
        # TweetScout virality score is already normalized to 0-100
        return virality_score