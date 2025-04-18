"""
Enhanced TweetScout API Client

This module provides a more robust implementation of the TweetScout API client
with support for multiple alternative endpoints and fallback mechanisms.
"""

import os
import logging
import aiohttp
import json
import time
import asyncio
from typing import Dict, List, Any, Tuple, Optional
from datetime import datetime, timedelta

from api_cache import ApiCache, cacheable_api_call

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# API Key from environment
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY")

# Constants
API_NAME = "tweetscout"
DEFAULT_TIMEOUT = 10.0  # seconds
MAX_RETRIES = 3

class EnhancedTweetScoutClient:
    """
    Enhanced TweetScout API client with multiple endpoint options and fallback mechanisms
    """
    
    def __init__(self, api_key: str = TWEETSCOUT_API_KEY):
        """Initialize the client with API key"""
        self.api_key = api_key
        self.session = None
        
        # List of base URLs to try
        self.base_urls = [
            "https://api.tweetscout.io/v1",      # Primary 
            "https://api.tweetscout.io/api/v1",   # Alternative format
            "https://tweetscout.io/api/v1",       # Alternative domain structure
            "https://api.tweetscout.com/v1",      # Alternative TLD
            "https://api.tweetscout.com/api/v1",  # Alternative TLD + format
            "https://tweetscout.com/api/v1"       # Alternative TLD + structure
        ]
        
        # Working base URL cache to avoid trying failed ones repeatedly
        self.working_base_url = None
        
        # API cache
        self.api_cache = ApiCache()
        
    async def __aenter__(self):
        """Create session on enter"""
        self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=DEFAULT_TIMEOUT))
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Close session on exit"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def _make_request(self, path: str, method: str = "GET", 
                          params: Dict = None, headers: Dict = None, 
                          data: Dict = None) -> Dict:
        """
        Make request to TweetScout API with multiple base URL options
        
        Parameters:
        - path: API endpoint path
        - method: HTTP method
        - params: Query parameters
        - headers: HTTP headers
        - data: Request body
        
        Returns:
        - API response
        """
        # Set up default headers
        if not headers:
            headers = {
                "Content-Type": "application/json"
            }
            
        # Add authentication
        if "Authorization" not in headers and self.api_key:
            # Try different auth formats
            auth_headers = [
                {"Authorization": f"Bearer {self.api_key}"},  # Bearer format
                {"x-api-key": self.api_key},                 # x-api-key format
                {"api-key": self.api_key},                   # api-key format
                {"apikey": self.api_key}                     # apikey format
            ]
        else:
            auth_headers = [headers]  # Just use the provided headers
            
        # If we have a working base URL, try it first
        if self.working_base_url:
            for auth_header in auth_headers:
                # Merge with existing headers
                request_headers = {**headers, **auth_header}
                
                success, response = await self._try_request(
                    url=f"{self.working_base_url}{path}",
                    method=method,
                    params=params,
                    headers=request_headers,
                    data=data
                )
                
                if success:
                    return response
        
        # If no working base URL or it failed, try all combinations
        for base_url in self.base_urls:
            for auth_header in auth_headers:
                # Merge with existing headers
                request_headers = {**headers, **auth_header}
                
                success, response = await self._try_request(
                    url=f"{base_url}{path}",
                    method=method,
                    params=params,
                    headers=request_headers,
                    data=data
                )
                
                if success:
                    # Cache this working base URL and auth format
                    self.working_base_url = base_url
                    # Add the working auth header to the default headers
                    headers.update(auth_header)
                    return response
        
        # If all options failed
        logger.error(f"All API options failed for {path}")
        return {"error": "All API options failed"}
    
    async def _try_request(self, url: str, method: str, params: Dict, 
                          headers: Dict, data: Dict) -> Tuple[bool, Dict]:
        """
        Try a single request with retry logic
        
        Parameters:
        - url: Request URL
        - method: HTTP method
        - params: Query parameters
        - headers: HTTP headers
        - data: Request body
        
        Returns:
        - Tuple of (success, response)
        """
        if not self.session:
            self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=DEFAULT_TIMEOUT))
            
        # Try the request with retries
        for attempt in range(MAX_RETRIES):
            try:
                async with self.session.request(
                    method=method,
                    url=url,
                    params=params,
                    headers=headers,
                    json=data,
                    timeout=DEFAULT_TIMEOUT
                ) as response:
                    # Get response text
                    text = await response.text()
                    
                    # Try to parse as JSON
                    try:
                        data = json.loads(text)
                    except:
                        data = {"text": text}
                        
                    # Check if the request was successful
                    if response.status < 400:
                        if isinstance(data, dict) and not data.get("error"):
                            return True, data
                        
                    # Check for rate limiting
                    if response.status == 429:
                        wait_time = min(2 ** attempt, 10)  # Exponential backoff
                        logger.warning(f"Rate limited, retrying in {wait_time} seconds...")
                        await asyncio.sleep(wait_time)
                        continue
                        
                    logger.warning(f"Request failed: {url} - Status: {response.status} - Response: {text[:200]}")
                    return False, {"error": f"HTTP {response.status}", "response": text[:200]}
                    
            except Exception as e:
                logger.warning(f"Request exception: {url} - {str(e)}")
                
                # Only retry for network-related errors
                if isinstance(e, (aiohttp.ClientError, asyncio.TimeoutError)):
                    wait_time = min(2 ** attempt, 5)
                    await asyncio.sleep(wait_time)
                    continue
                
                return False, {"error": str(e)}
                
        # If all retries failed
        return False, {"error": "Max retries exceeded"}
    
    async def search_social_mentions(self, token_symbol: str, token_name: str = "", 
                                   days: int = 2) -> Dict:
        """
        Search for mentions of a token on social platforms
        
        Parameters:
        - token_symbol: Token symbol (e.g., "BRRR")
        - token_name: Full token name (e.g., "Bitcoin Printer")
        - days: Number of days to look back
        
        Returns:
        - Social mentions data
        """
        # Create cache key
        cache_key = f"social_search_{token_symbol}_{token_name}_{days}"
        
        # Build search terms (both symbol and full name)
        search_terms = [token_symbol]
        if token_name and token_name != token_symbol:
            # Add full name and variations
            search_terms.append(token_name)
            
            # Add name without spaces for hashtags
            no_spaces = token_name.replace(" ", "")
            if no_spaces != token_name:
                search_terms.append(no_spaces)
        
        # Prepare search query
        query = " OR ".join([f'"{term}"' for term in search_terms])
        
        # Calculate time range
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        # Format dates for API
        start_str = start_date.strftime("%Y-%m-%d")
        end_str = end_date.strftime("%Y-%m-%d")
        
        # Define the API call function
        async def _api_call():
            # Try the search endpoint first
            response = await self._make_request(
                path="/search",
                params={
                    "query": query,
                    "start_date": start_str,
                    "end_date": end_str,
                    "platform": "all",
                    "limit": 100,
                    "sort": "engagement"
                }
            )
            
            # Check for errors
            if "error" in response:
                logger.warning(f"Search API error: {response.get('error')}")
                
                # Try an alternative mentions endpoint
                response = await self._make_request(
                    path="/mentions",
                    params={
                        "term": token_symbol,
                        "start_date": start_str,
                        "end_date": end_str,
                        "limit": 100
                    }
                )
                
                if "error" in response:
                    logger.warning(f"Mentions API error: {response.get('error')}")
                    return {
                        "error": response.get("error"),
                        "search_terms": search_terms,
                        "total_mentions": 0,
                        "highest_engagement": 0
                    }
                    
            # Process the results
            results = []
            
            # Different API versions return different response formats
            # Try to extract results from various formats
            if "results" in response and isinstance(response["results"], list):
                results = response["results"]
            elif "data" in response and isinstance(response["data"], list):
                results = response["data"]
            elif "mentions" in response and isinstance(response["mentions"], list):
                results = response["mentions"]
            elif isinstance(response, list):
                results = response
                
            # If no results found
            if not results:
                return {
                    "search_terms": search_terms,
                    "total_mentions": 0,
                    "highest_engagement": 0,
                    "raw_data": response
                }
                
            # Process the results
            processed = {
                "search_terms": search_terms,
                "total_mentions": len(results),
                "highest_engagement": 0,
                "viral_posts": [],
                "influential_accounts": [],
                "engagement_over_time": {},
                "raw_data": response
            }
            
            # Process each result/post
            for post in results:
                # Extract engagement (different APIs use different field names)
                engagement = (
                    post.get("engagement", 0) or 
                    post.get("engagements", 0) or 
                    post.get("likes", 0) or 
                    post.get("retweets", 0) or 
                    post.get("favorites", 0) or 
                    0
                )
                
                # Track highest engagement
                if engagement > processed["highest_engagement"]:
                    processed["highest_engagement"] = engagement
                
                # Identify viral posts (engagement > 1000)
                if engagement > 1000:
                    processed["viral_posts"].append({
                        "id": post.get("id") or "",
                        "platform": post.get("platform", "twitter"),
                        "url": post.get("url") or post.get("link") or "",
                        "text": (post.get("text", "") or post.get("content", ""))[:100] + "...",
                        "engagement": engagement,
                        "created_at": post.get("created_at") or post.get("date") or ""
                    })
                
                # Track influential accounts
                author = post.get("author", {})
                if isinstance(author, dict):
                    follower_count = (
                        author.get("followers", 0) or 
                        author.get("follower_count", 0) or 
                        author.get("followersCount", 0) or 
                        0
                    )
                    
                    if follower_count > 10000:
                        # Check if author already in list
                        author_exists = False
                        for a in processed["influential_accounts"]:
                            if a.get("id") == author.get("id"):
                                author_exists = True
                                break
                        
                        if not author_exists:
                            processed["influential_accounts"].append({
                                "id": author.get("id") or "",
                                "username": author.get("username") or author.get("screen_name") or "",
                                "followers": follower_count,
                                "platform": post.get("platform", "twitter")
                            })
                
                # Track engagement over time
                created_at = post.get("created_at") or post.get("date") or ""
                # Parse date from various formats
                post_date = ""
                
                if isinstance(created_at, str):
                    # For ISO format dates (2025-04-18T12:34:56Z)
                    if "T" in created_at:
                        post_date = created_at.split("T")[0]
                    # For YYYY-MM-DD format
                    elif "-" in created_at and len(created_at) >= 10:
                        post_date = created_at[:10]
                        
                if post_date:
                    if post_date not in processed["engagement_over_time"]:
                        processed["engagement_over_time"][post_date] = {
                            "posts": 0,
                            "total_engagement": 0
                        }
                    
                    processed["engagement_over_time"][post_date]["posts"] += 1
                    processed["engagement_over_time"][post_date]["total_engagement"] += engagement
            
            return processed
        
        # Use cached API call if available
        return await cacheable_api_call(cache_key, _api_call)
    
    async def get_trending_analysis(self, token_symbol: str) -> Dict:
        """
        Analyze if a token is trending on social media
        
        Parameters:
        - token_symbol: Token symbol
        
        Returns:
        - Trending analysis results
        """
        # Create cache key
        cache_key = f"trending_analysis_{token_symbol}"
        
        # Define the API call function
        async def _api_call():
            # Try the trending endpoint
            response = await self._make_request(
                path="/trending",
                params={
                    "term": token_symbol,
                    "platform": "all"
                }
            )
            
            # Check for errors
            if "error" in response:
                logger.warning(f"Trending API error: {response.get('error')}")
                
                # Try alternative trends endpoint
                response = await self._make_request(
                    path="/trends",
                    params={
                        "query": token_symbol
                    }
                )
                
                if "error" in response:
                    logger.warning(f"Trends API error: {response.get('error')}")
                    return {
                        "is_trending": False,
                        "trend_score": 0,
                        "error": response.get("error")
                    }
            
            # Process the response
            is_trending = False
            trend_score = 0
            trend_position = 0
            trend_change_24h = 0
            
            # Different API versions have different response formats
            # Try to extract trending info from various formats
            if "is_trending" in response:
                is_trending = response.get("is_trending", False)
            elif "trending" in response:
                is_trending = response.get("trending", False)
                
            # Extract trend score
            if "trend_score" in response:
                trend_score = response.get("trend_score", 0)
            elif "score" in response:
                trend_score = response.get("score", 0)
            elif "value" in response:
                trend_score = response.get("value", 0)
                
            # Extract position
            if "position" in response:
                trend_position = response.get("position", 0)
            elif "rank" in response:
                trend_position = response.get("rank", 0)
                
            # Extract change
            if "change_24h" in response:
                trend_change_24h = response.get("change_24h", 0)
            elif "change" in response:
                trend_change_24h = response.get("change", 0)
                
            return {
                "is_trending": is_trending,
                "trend_score": trend_score,
                "trend_position": trend_position,
                "trend_change_24h": trend_change_24h,
                "raw_data": response
            }
        
        # Use cached API call if available
        return await cacheable_api_call(cache_key, _api_call)

# Convenience functions for using the client

async def search_social_mentions(token_symbol: str, token_name: str = "", days: int = 2) -> Dict:
    """
    Search for mentions of a token on social platforms
    
    Parameters:
    - token_symbol: Token symbol (e.g., "BRRR")
    - token_name: Full token name (e.g., "Bitcoin Printer")
    - days: Number of days to look back
    
    Returns:
    - Social mentions data
    """
    async with EnhancedTweetScoutClient() as client:
        return await client.search_social_mentions(token_symbol, token_name, days)
        
async def get_trending_analysis(token_symbol: str) -> Dict:
    """
    Analyze if a token is trending on social media
    
    Parameters:
    - token_symbol: Token symbol
    
    Returns:
    - Trending analysis results
    """
    async with EnhancedTweetScoutClient() as client:
        return await client.get_trending_analysis(token_symbol)