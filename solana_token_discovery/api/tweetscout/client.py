"""Fixes the API key header format in the TweetScout client."""
"""
The code is modified by adding error handling, logging, and proper API methods to the TweetScout client.
"""
import time
from typing import Dict, List, Optional, Any, Tuple, Union
from datetime import datetime, timedelta

from solana_token_discovery.api.base import BaseAPIClient, APIError
from solana_token_discovery.config.settings import settings
from solana_token_discovery.utils.logger import Logger
from solana_token_discovery.utils.ratelimit import rate_limited
import aiohttp
import os
import logging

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
            headers['ApiKey'] = self.api_key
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

    async def _call_api(self, token_symbol: str) -> Dict[str, Any]:
        """Make API call to TweetScout"""
        if not self.session:
            self.session = aiohttp.ClientSession()

        url = f"{self.BASE_URL}/v2/search-tweets"
        payload = {
            "query": f"${token_symbol}",
            "count": 100
        }
        headers = {
            'ApiKey': self.api_key,
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }

        async with self.session.post(url, headers=headers, json=payload, timeout=30) as response:
            response_text = await response.text()
            self.logger.debug(f"TweetScout API response status: {response.status}")
            self.logger.debug(f"TweetScout API response headers: {response.headers}")
            self.logger.debug(f"TweetScout API response body: {response_text}")
            
            if response.status == 200:
                data = await response.json()
                tweets = data.get('tweets', [])

                if not tweets:
                    self.logger.warning(f"No tweets found for token {token_symbol}")
                    return None

                engagement = sum(t.get('engagement', 0) for t in tweets)
                sentiment = sum(t.get('sentiment_score', 0) for t in tweets) / len(tweets) if tweets else 0

                return {
                    "total_social_score": min(engagement / 100, 100),
                    "mention_count_24h": len(tweets),
                    "engagement_24h": engagement,
                    "sentiment_score": sentiment,
                    "momentum_score": len([t for t in tweets if t.get('created_at', 0) > time.time() - 3600]),
                    "viral_score": len([t for t in tweets if t.get('engagement', 0) > 1000])
                }
            else:
                logger.error(f"TweetScout API error {response.status}: {await response.text()}")
                return None

    async def calculate_social_score(self, token_symbol: str) -> Dict[str, Any]:
        """Calculate social metrics score for a token"""
        try:
            logger.info(f"Making TweetScout API call for {token_symbol}")
            result = await self._call_api(token_symbol)

            if not result:
                logger.error(f"TweetScout API returned empty result for {token_symbol}")
                return None

            logger.info(f"TweetScout API response for {token_symbol}: {result}")
            return result

        except Exception as e:
            logger.error(f"TweetScout API error for {token_symbol}: {str(e)}")
            return None

    async def close(self):
        """Close the client session"""
        if self.session:
            await self.session.close()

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
`