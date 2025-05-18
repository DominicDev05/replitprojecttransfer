import asyncio
import logging
import os
import sys
import json
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

# Add parent directory to path so we can import our modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from enhanced_social_verification import EnhancedSocialVerifier

async def test_engagement_tracking():
    """
    Test the engagement history tracking functionality in EnhancedSocialVerifier.
    """
    # Create social verifier
    verifier = EnhancedSocialVerifier()
    await verifier.ensure_session()
    
    try:
        # Test token with simulated rising engagement over time
        token_address = "47CsNM9ySEK4RMZDQij5vDJ7hnHR9D8M25q7yfPppump"  # Woolly token
        token_symbol = "Woolly"
        token_name = "New X Crypto Account"
        
        # Generate three data points with increasing engagement to simulate a rising trend
        print(f"Testing engagement tracking for {token_symbol} ({token_address})")
        
        # First data point (older)
        twitter_data_1 = {
            "total_mentions": 10,
            "unique_accounts": 5,
            "followers_count": 1000,
            "total_likes": 50,
            "total_retweets": 20,
            "total_replies": 5,
            "engagement_rate": 7.5
        }
        
        # Second data point (more recent)
        twitter_data_2 = {
            "total_mentions": 15,
            "unique_accounts": 7,
            "followers_count": 1200,
            "total_likes": 75,
            "total_retweets": 30,
            "total_replies": 8,
            "engagement_rate": 9.0
        }
        
        # Third data point (newest - with significant increase)
        twitter_data_3 = {
            "total_mentions": 25,
            "unique_accounts": 12,
            "followers_count": 1800,
            "total_likes": 150,
            "total_retweets": 60,
            "total_replies": 15,
            "engagement_rate": 15.0
        }
        
        # Save the data points with timestamps offset to simulate time passing
        print("Storing historical engagement data...")
        
        # Clear any existing history for this token
        if token_address in verifier.engagement_history:
            del verifier.engagement_history[token_address]
        
        # Add first data point (oldest)
        verifier._update_engagement_history(token_address, twitter_data_1)
        print(f"Added first data point: {twitter_data_1['total_mentions']} mentions, {twitter_data_1['total_likes']} likes")
        
        # Add second data point
        verifier._update_engagement_history(token_address, twitter_data_2)
        print(f"Added second data point: {twitter_data_2['total_mentions']} mentions, {twitter_data_2['total_likes']} likes")
        
        # Add third data point (newest)
        verifier._update_engagement_history(token_address, twitter_data_3)
        print(f"Added third data point: {twitter_data_3['total_mentions']} mentions, {twitter_data_3['total_likes']} likes")
        
        # Check if the history was saved correctly
        if token_address in verifier.engagement_history:
            history = verifier.engagement_history[token_address]
            print(f"Engagement history has {len(history)} data points")
            
            # Detect trend based on the stored data
            trend_data = verifier._detect_engagement_trend(token_address)
            print("\nTrend detection results:")
            print(f"Mentions growth: {trend_data['mentions_growth']}%")
            print(f"Engagement growth: {trend_data['engagement_growth']}%")
            print(f"Followers growth: {trend_data['followers_growth']}%")
            print(f"Trend score: {trend_data['trend_score']}/100")
            print(f"Is trending: {trend_data['is_trending']}")
            
            # Calculate social score with trending boost
            twitter_data = twitter_data_3.copy()
            twitter_data.update({
                "mentions_growth": trend_data.get("mentions_growth", 0),
                "engagement_growth": trend_data.get("engagement_growth", 0),
                "followers_growth": trend_data.get("followers_growth", 0),
                "is_trending": trend_data.get("is_trending", False),
                "trend_score": trend_data.get("trend_score", 0)
            })
            
            social_score = verifier._calculate_social_score(twitter_data, token_address)
            print(f"\nFinal social score with trend data: {social_score}/100")
            
            # Verify token with trend data
            token = {
                "symbol": token_symbol,
                "name": token_name,
                "address": token_address
            }
            
            verification_result = await verifier._verify_token_social(token)
            print("\nVerification result:")
            print(f"Passed: {verification_result['passed']}")
            print(f"Score: {verification_result['score']}")
            if verification_result['failure_reason']:
                print(f"Failure reason: {verification_result['failure_reason']}")
            
            # Print the trending data  
            if 'trending' in verification_result and verification_result['trending']:
                trend_data = verification_result['trending']
                print("\nTrending data in verification result:")
                print(f"Mentions growth: {trend_data.get('mentions_growth', 0)}%")
                print(f"Engagement growth: {trend_data.get('engagement_growth', 0)}%") 
                print(f"Followers growth: {trend_data.get('followers_growth', 0)}%")
                print(f"Trend score: {trend_data.get('trend_score', 0)}/100")
                print(f"Is trending: {trend_data.get('is_trending', False)}")
        else:
            print("Error: Token address not found in engagement history")
        
    finally:
        await verifier.close()

if __name__ == "__main__":
    asyncio.run(test_engagement_tracking())