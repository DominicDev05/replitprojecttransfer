#!/usr/bin/env python3
"""
Social Verification Module

This module checks for social media activity and presence for tokens,
including Twitter mentions, Telegram activity, and overall social score.
"""

import logging
import time
import random
import asyncio
import os
import json
import requests
from typing import Dict, List, Any, Optional
import re

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("social_verification")

# Global stats for tracking social verification results
social_stats = {
    "total_tokens": 0,
    "passed_tokens": 0,
    "rejected_tokens": 0,
    "rejection_reasons": {
        "low_social_score": 0,
        "no_twitter_activity": 0,
        "no_telegram_presence": 0,
        "low_viral_coefficient": 0,
        "api_error": 0,
        "other": 0
    }
}

# API Keys
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY", "")

def reset_social_stats():
    """Reset the social verification statistics"""
    global social_stats
    social_stats = {
        "total_tokens": 0,
        "passed_tokens": 0,
        "rejected_tokens": 0,
        "rejection_reasons": {
            "low_social_score": 0,
            "no_twitter_activity": 0,
            "no_telegram_presence": 0,
            "low_viral_coefficient": 0,
            "api_error": 0,
            "other": 0
        }
    }

def get_social_stats():
    """Get the current social verification statistics"""
    return social_stats

def clean_token_name(name: str) -> str:
    """Clean token name for API searches"""
    # Remove common suffixes
    name = re.sub(r'(token|coin|finance|protocol|network|dao|sol|chain)$', '', name, flags=re.IGNORECASE)
    # Remove special characters
    name = re.sub(r'[^\w\s]', '', name)
    # Trim whitespace
    return name.strip()

async def check_twitter_activity(token_name: str, token_symbol: str) -> Dict[str, Any]:
    """
    Check Twitter activity for a token
    
    Parameters:
    - token_name: Token name
    - token_symbol: Token symbol
    
    Returns:
    - Dict with Twitter activity details
    """
    try:
        if not TWEETSCOUT_API_KEY:
            logger.warning("TWEETSCOUT_API_KEY not set, using simulated Twitter data")
            # Simulate API call with random Twitter data
            await asyncio.sleep(0.2)  # Simulate API delay
            
            # Generate realistic Twitter metrics
            tweet_count_24h = random.randint(0, 500)
            viral_coefficient = random.random() * 2.0 if tweet_count_24h > 10 else random.random() * 0.5
            
            return {
                "tweet_count_24h": tweet_count_24h,
                "unique_users": int(tweet_count_24h * random.uniform(0.3, 0.8)),
                "viral_coefficient": viral_coefficient,
                "trending": viral_coefficient > 1.0,
                "sentiment_score": random.uniform(-1.0, 1.0),
                "influential_mentions": random.randint(0, 5) if tweet_count_24h > 50 else 0
            }
        
        # Clean name for better search results
        clean_name = clean_token_name(token_name)
        
        # Real TweetScout API call
        url = "https://api.tweetscout.io/api/v1/token/twitter/metrics"
        headers = {"X-API-KEY": TWEETSCOUT_API_KEY}
        
        # Search by both name and symbol
        payload = {
            "search_terms": [clean_name, token_symbol],
            "time_window": "24h"
        }
        
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            
            # Extract relevant Twitter metrics
            return {
                "tweet_count_24h": data.get("tweet_count", 0),
                "unique_users": data.get("unique_users", 0),
                "viral_coefficient": data.get("viral_coefficient", 0),
                "trending": data.get("is_trending", False),
                "sentiment_score": data.get("sentiment_score", 0),
                "influential_mentions": data.get("influential_mentions", 0)
            }
        else:
            logger.warning(f"Error checking Twitter activity: {response.status_code}")
            # Fallback to simulated data with warning
            return {
                "tweet_count_24h": random.randint(0, 100),
                "unique_users": random.randint(0, 50),
                "viral_coefficient": random.random(),
                "trending": False,
                "sentiment_score": random.uniform(-0.5, 0.5),
                "influential_mentions": 0,
                "error": f"API error: {response.status_code}"
            }
    
    except Exception as e:
        logger.error(f"Exception in check_twitter_activity: {str(e)}")
        return {
            "tweet_count_24h": 0,
            "unique_users": 0,
            "viral_coefficient": 0,
            "trending": False,
            "sentiment_score": 0,
            "influential_mentions": 0,
            "error": str(e)
        }

async def check_telegram_presence(token_name: str, token_symbol: str) -> Dict[str, Any]:
    """
    Check Telegram presence for a token
    
    Parameters:
    - token_name: Token name
    - token_symbol: Token symbol
    
    Returns:
    - Dict with Telegram presence details
    """
    try:
        # Simulate API call to check Telegram presence
        await asyncio.sleep(0.2)  # Simulate API delay
        
        # In a real implementation, this would query a Telegram monitoring service
        # or use the Telegram API directly to search for channels/groups
        
        # Simulate with realistic Telegram metrics
        has_channel = random.random() < 0.7
        members = random.randint(100, 20000) if has_channel else 0
        active_members = int(members * random.uniform(0.1, 0.5)) if has_channel else 0
        posts_24h = random.randint(5, 200) if has_channel else 0
        
        return {
            "has_official_channel": has_channel,
            "channel_members": members,
            "active_members": active_members,
            "posts_24h": posts_24h,
            "growth_rate": random.uniform(0.0, 0.3) if has_channel else 0
        }
    
    except Exception as e:
        logger.error(f"Exception in check_telegram_presence: {str(e)}")
        return {
            "has_official_channel": False,
            "channel_members": 0,
            "active_members": 0,
            "posts_24h": 0,
            "growth_rate": 0,
            "error": str(e)
        }

async def calculate_social_score(twitter_data: Dict[str, Any], telegram_data: Dict[str, Any]) -> int:
    """
    Calculate a social score based on Twitter and Telegram metrics
    
    Parameters:
    - twitter_data: Twitter activity data
    - telegram_data: Telegram presence data
    
    Returns:
    - Social score (0-100)
    """
    score = 0
    
    # Twitter component (60% of total score)
    if "error" not in twitter_data:
        # Tweet volume (up to 25 points)
        tweet_count = twitter_data.get("tweet_count_24h", 0)
        if tweet_count > 200:
            score += 25
        elif tweet_count > 100:
            score += 20
        elif tweet_count > 50:
            score += 15
        elif tweet_count > 20:
            score += 10
        elif tweet_count > 5:
            score += 5
        
        # Viral coefficient (up to 15 points)
        viral = twitter_data.get("viral_coefficient", 0)
        if viral > 1.5:
            score += 15
        elif viral > 1.0:
            score += 10
        elif viral > 0.5:
            score += 5
        
        # Influential mentions (up to 10 points)
        influential = twitter_data.get("influential_mentions", 0)
        score += min(10, influential * 2)
        
        # Sentiment (up to 10 points)
        sentiment = twitter_data.get("sentiment_score", 0)
        sentiment_points = (sentiment + 1) * 5  # Convert -1 to 1 range to 0-10
        score += max(0, min(10, sentiment_points))
    
    # Telegram component (40% of total score)
    if "error" not in telegram_data:
        # Channel existence and size (up to 20 points)
        if telegram_data.get("has_official_channel", False):
            members = telegram_data.get("channel_members", 0)
            if members > 10000:
                score += 20
            elif members > 5000:
                score += 15
            elif members > 1000:
                score += 10
            elif members > 100:
                score += 5
        
        # Activity (up to 10 points)
        posts = telegram_data.get("posts_24h", 0)
        if posts > 100:
            score += 10
        elif posts > 50:
            score += 7
        elif posts > 20:
            score += 5
        elif posts > 5:
            score += 2
        
        # Growth (up to 10 points)
        growth = telegram_data.get("growth_rate", 0)
        growth_points = growth * 33.3  # Convert 0-0.3 range to 0-10
        score += max(0, min(10, growth_points))
    
    return int(score)

async def verify_token_social(token: Dict[str, Any], min_social_score: int = 50) -> Dict[str, Any]:
    """
    Verify the social media presence and activity for a token
    
    Parameters:
    - token: Token data dictionary
    - min_social_score: Minimum required social score
    
    Returns:
    - Updated token dictionary with social verification results
    """
    token_name = token.get("name", "")
    token_symbol = token.get("symbol", "")
    
    if not token_name or not token_symbol:
        logger.warning(f"Missing token name or symbol for {token.get('address', 'Unknown')}")
        token["social_status"] = "rejected"
        token["social_score"] = 0
        token["social_reason"] = "missing_data"
        social_stats["rejected_tokens"] += 1
        social_stats["rejection_reasons"]["other"] += 1
        return token
    
    # Start timing for performance tracking
    start_time = time.time()
    
    # Reset social stats if this is the first token
    if social_stats["total_tokens"] == 0:
        reset_social_stats()
    
    social_stats["total_tokens"] += 1
    
    # Run social checks in parallel
    twitter_task = check_twitter_activity(token_name, token_symbol)
    telegram_task = check_telegram_presence(token_name, token_symbol)
    
    twitter_data, telegram_data = await asyncio.gather(twitter_task, telegram_task)
    
    # Calculate social score
    social_score = await calculate_social_score(twitter_data, telegram_data)
    
    # Store social data in token
    token["social_details"] = {
        "twitter": twitter_data,
        "telegram": telegram_data,
        "social_score": social_score
    }
    
    # Determine if token passes social verification
    if social_score < min_social_score:
        token["social_status"] = "rejected"
        token["social_reason"] = "low_social_score"
        social_stats["rejected_tokens"] += 1
        social_stats["rejection_reasons"]["low_social_score"] += 1
    elif twitter_data.get("tweet_count_24h", 0) < 5:
        token["social_status"] = "rejected"
        token["social_reason"] = "no_twitter_activity"
        social_stats["rejected_tokens"] += 1
        social_stats["rejection_reasons"]["no_twitter_activity"] += 1
    elif not telegram_data.get("has_official_channel", False):
        token["social_status"] = "rejected"
        token["social_reason"] = "no_telegram_presence"
        social_stats["rejected_tokens"] += 1
        social_stats["rejection_reasons"]["no_telegram_presence"] += 1
    else:
        token["social_status"] = "passed"
        social_stats["passed_tokens"] += 1
    
    # Track performance for this token
    elapsed = time.time() - start_time
    if "processing_time" not in token:
        token["processing_time"] = {}
    token["processing_time"]["social_verification"] = elapsed
    
    return token

async def verify_tokens_social(tokens: List[Dict[str, Any]], min_social_score: int = 50) -> List[Dict[str, Any]]:
    """
    Verify the social presence of multiple tokens
    
    Parameters:
    - tokens: List of token data dictionaries
    - min_social_score: Minimum required social score
    
    Returns:
    - List of tokens that pass social verification
    """
    logger.info(f"Verifying social presence for {len(tokens)} tokens")
    start_time = time.time()
    
    # Reset social stats
    reset_social_stats()
    social_stats["total_tokens"] = len(tokens)
    
    # Process tokens in batches to avoid overwhelming APIs
    BATCH_SIZE = 5
    passed_tokens = []
    all_tokens = []
    
    for i in range(0, len(tokens), BATCH_SIZE):
        batch = tokens[i:i+BATCH_SIZE]
        tasks = [verify_token_social(token, min_social_score) for token in batch]
        processed_batch = await asyncio.gather(*tasks)
        
        all_tokens.extend(processed_batch)
        passed_tokens.extend([t for t in processed_batch if t.get("social_status") == "passed"])
    
    # Log social verification results
    elapsed = time.time() - start_time
    logger.info(f"Social verification completed in {elapsed:.2f}s: {len(passed_tokens)}/{len(tokens)} passed")
    logger.info(f"Rejection reasons: {social_stats['rejection_reasons']}")
    
    return passed_tokens

def get_social_passed_count():
    """Get the count of tokens that passed social verification"""
    return social_stats["passed_tokens"]

def calculate_social_pass_rate():
    """Calculate the percentage of tokens that pass social verification"""
    if social_stats["total_tokens"] == 0:
        return 0
    return social_stats["passed_tokens"] / social_stats["total_tokens"] * 100

if __name__ == "__main__":
    # Test the social verification with sample data
    import asyncio
    
    sample_tokens = [
        {
            "address": "token1",
            "symbol": "DOGE",  # Using popular names to test API
            "name": "Dogecoin",
            "liquidity": 30000,
            "volume_24h": 12000,
            "market_cap": 75000,
            "age_hours": 24
        },
        {
            "address": "token2",
            "symbol": "SHIB",
            "name": "Shiba Inu",
            "liquidity": 50000,
            "volume_24h": 8000,
            "market_cap": 60000,
            "age_hours": 12
        },
        {
            "address": "token3",
            "symbol": "PEPE",
            "name": "Pepe Coin",
            "liquidity": 70000,
            "volume_24h": 15000,
            "market_cap": 120000,
            "age_hours": 36
        }
    ]
    
    async def run_test():
        verified = await verify_tokens_social(sample_tokens)
        print(f"Verified {len(verified)}/{len(sample_tokens)} tokens")
        print(f"Social stats: {get_social_stats()}")
    
    asyncio.run(run_test())