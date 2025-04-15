import logging
import aiohttp
import json
import random
from datetime import datetime, timedelta
from config import TWEETSCOUT_API_KEY

logger = logging.getLogger(__name__)

# Cache for simulated data
social_data_cache = {}

async def check_social_score(token_name, token_symbol):
    """
    Check social media metrics using TweetScout API
    
    Parameters:
    - token_name: The name of the token
    - token_symbol: The symbol of the token
    
    Returns:
    - dict: A dictionary containing social metrics
    """
    try:
        # For search, combine name and symbol
        search_term = f"{token_name} OR {token_symbol}"
        
        url = "https://api.tweetscout.io/api/v1/search"
        headers = {
            "Authorization": f"Bearer {TWEETSCOUT_API_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "query": search_term,
            "days": 1  # Last 24 hours
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, json=payload) as response:
                if response.status != 200:
                    logger.error(f"TweetScout API error: {response.status} - {await response.text()}")
                    return {"social_score": 0, "is_trending": False}
                
                data = await response.json()
                
                # Extract relevant metrics
                tweet_count = data.get('total_tweets', 0)
                trending_score = data.get('trending_score', 0)
                viral_tweets = len(data.get('viral_tweets', []))
                influencer_tweets = len(data.get('influencer_tweets', []))
                
                # Calculate social score (0-100)
                # This is a simple calculation, can be improved
                social_score = min(100, (
                    (tweet_count / 100) * 30 +  # 30% weight for tweet count
                    (trending_score / 10) * 30 +  # 30% weight for trending score
                    (viral_tweets * 5) +  # 5 points per viral tweet
                    (influencer_tweets * 10)  # 10 points per influencer tweet
                ))
                
                is_trending = trending_score > 5 or viral_tweets > 0
                has_viral_tweets = viral_tweets > 0
                has_influencer_tweets = influencer_tweets > 0
                
                # Calculate price hype correlation if available
                price_hype_correlation = data.get('price_hype_correlation', 0)
                
                return {
                    "social_score": social_score,
                    "is_trending": is_trending,
                    "has_viral_tweets": has_viral_tweets,
                    "has_influencer_tweets": has_influencer_tweets,
                    "tweet_count": tweet_count,
                    "trending_score": trending_score,
                    "viral_tweets": viral_tweets,
                    "influencer_tweets": influencer_tweets,
                    "price_hype_correlation": price_hype_correlation
                }
                
    except Exception as e:
        logger.error(f"Error checking social score: {e}", exc_info=True)
        return {"social_score": 0, "is_trending": False}

async def get_token_social_trends(token_name, token_symbol, days=7):
    """
    Get social media trend data for a token
    
    Parameters:
    - token_name: The name of the token
    - token_symbol: The symbol of the token
    - days: Number of days to look back
    
    Returns:
    - dict: A dictionary containing social trend data
    """
    try:
        # For search, combine name and symbol
        search_term = f"{token_name} OR {token_symbol}"
        
        url = "https://api.tweetscout.io/api/v1/trends"
        headers = {
            "Authorization": f"Bearer {TWEETSCOUT_API_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "query": search_term,
            "days": days
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, json=payload) as response:
                if response.status != 200:
                    logger.error(f"TweetScout API error: {response.status} - {await response.text()}")
                    return None
                
                data = await response.json()
                return data
                
    except Exception as e:
        logger.error(f"Error getting token social trends: {e}", exc_info=True)
        return None
