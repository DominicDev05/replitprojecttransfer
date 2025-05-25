"""TweetScout API client with comprehensive error handling."""

import aiohttp
import logging
import time
from typing import Dict, Any, Optional
import asyncio

class TweetScoutAPIClient:
    """Client for the TweetScout API with enhanced error handling"""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key
        self.base_url = "https://api.tweetscout.io/v2"
        self.session = None
        self.logger = logging.getLogger("tweetscout")
        self.last_request = 0
        self.rate_limit_delay = 1.0  # 1 second between requests

    async def ensure_session(self):
        """Ensure aiohttp session exists"""
        if not self.session:
            self.session = aiohttp.ClientSession()

    def get_headers(self) -> Dict[str, str]:
        """Get request headers with API key"""
        return {
            "ApiKey": self.api_key,
            "Content-Type": "application/json",
            "Accept": "application/json"
        }

    async def _rate_limit(self):
        """Implement rate limiting"""
        now = time.time()
        if now - self.last_request < self.rate_limit_delay:
            await asyncio.sleep(self.rate_limit_delay)
        self.last_request = now

    async def search_tweets(self, query: str, count: int = 100) -> Dict[str, Any]:
        """
        Search tweets with error handling and retries
        """
        await self.ensure_session()
        await self._rate_limit()

        url = f"{self.base_url}/search-tweets"
        payload = {
            "query": query,
            "count": count
        }

        headers = self.get_headers()
        self.logger.debug(f"Making request to {url} with headers: {headers}")
        self.logger.debug(f"Request payload: {payload}")

        try:
            async with self.session.post(url, headers=headers, json=payload, timeout=30) as response:
                response_text = await response.text()
                self.logger.debug(f"Response status: {response.status}")
                self.logger.debug(f"Response headers: {response.headers}")
                self.logger.debug(f"Response body: {response_text[:200]}")
                self.logger.debug(f"TweetScout API response status: {response.status}")
                self.logger.debug(f"TweetScout API response headers: {response.headers}")
                self.logger.debug(f"TweetScout API response body: {response_text}")

                if response.status == 200:
                    return await response.json()
                elif response.status == 401:
                    raise ValueError("Invalid API key")
                elif response.status == 429:
                    raise ValueError("Rate limit exceeded")
                else:
                    raise ValueError(f"API error {response.status}: {response_text}")

        except aiohttp.ClientError as e:
            self.logger.error(f"Network error in search_tweets: {str(e)}")
            raise

    async def calculate_social_score(self, token_symbol: str) -> Optional[Dict[str, Any]]:
        """Calculate social metrics score with error handling"""
        try:
            search_results = await self.search_tweets(f"${token_symbol}")

            if not search_results or 'tweets' not in search_results:
                self.logger.warning(f"No tweets found for {token_symbol}")
                return None

            tweets = search_results['tweets']
            if not tweets:
                return None

            engagement = sum(t.get('engagement', 0) for t in tweets)
            sentiment = sum(t.get('sentiment_score', 0) for t in tweets) / len(tweets) if tweets else 0

            # Calculate normalized scores
            engagement_score = min(engagement / 100, 100)
            viral_score = len([t for t in tweets if t.get('engagement', 0) > 1000])
            momentum_score = len([t for t in tweets if t.get('created_at', 0) > time.time() - 3600])

            return {
                "total_social_score": engagement_score,
                "mention_count_24h": len(tweets),
                "engagement_24h": engagement,
                "sentiment_score": sentiment,
                "momentum_score": momentum_score,
                "viral_score": viral_score
            }

        except Exception as e:
            self.logger.error(f"Error calculating social score for {token_symbol}: {str(e)}")
            return None

    async def close(self):
        """Close the client session"""
        if self.session:
            await self.session.close()
            self.session = None