#!/usr/bin/env python3
"""
Test TweetScout Integration in Pipeline
"""

import asyncio
import requests
from social_verification import SocialVerifier

async def test_tweetscout_integration():
    """Test TweetScout integration in the pipeline"""
    print("🧪 Testing TweetScout Integration in Pipeline...")
    
    # Test 1: Direct API call
    print("\n1. Testing direct TweetScout API call...")
    
    headers = {
        "Authorization": "Bearer 4d96907e-5221-474a-ad3a-4fd8053e1c0e",
        "Accept": "application/json",
        "Content-Type": "application/json"
    }
    
    try:
        url = "https://api.tweetscout.io/v2/search-tweets"
        payload = {
            "query": "$SOL",
            "count": 10
        }
        
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        print(f"   API Response: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            tweets = data.get('tweets', [])
            print(f"   ✅ Found {len(tweets)} tweets")
            if tweets:
                print(f"   Sample tweet: {tweets[0].get('full_text', '')[:100]}...")
        else:
            print(f"   ❌ API Error: {response.text}")
            
    except Exception as e:
        print(f"   ❌ Direct API test failed: {e}")
    
    # Test 2: Social Verifier class
    print("\n2. Testing Social Verifier integration...")
    
    try:
        verifier = SocialVerifier()
        
        # Test with a real token
        test_token = {
            "name": "Solana",
            "symbol": "SOL", 
            "address": "So11111111111111111111111111111111111111112",
            "security": {"score": 85},
            "market_cap": 50000000,
            "age_hours": 12,
            "liquidity": 5000
        }
        
        is_viable, details = await verifier.verify_token_social(test_token)
        
        print(f"   Social verification result: {is_viable}")
        print(f"   Social score: {details.get('social_score', 0)}/100")
        print(f"   Tweet count: {details.get('mention_count_24h', 0)}")
        print(f"   Engagement: {details.get('engagement_24h', 0)}")
        print(f"   Sentiment: {details.get('sentiment_score', 0)}")
        
        if details.get('mention_count_24h', 0) > 0:
            print("   ✅ TweetScout API working - real Twitter data retrieved!")
        else:
            print("   ⚠️ No Twitter data found - may need to check query format")
            
    except Exception as e:
        print(f"   ❌ Social Verifier test failed: {e}")
    
    # Test 3: Check if pipeline is using TweetScout
    print("\n3. Testing pipeline integration...")
    
    # Test with a popular token that should have social activity
    popular_tokens = [
        {"name": "Bitcoin", "symbol": "BTC", "security": {"score": 90}},
        {"name": "Ethereum", "symbol": "ETH", "security": {"score": 88}},
        {"name": "Bonk", "symbol": "BONK", "security": {"score": 75}}
    ]
    
    for token in popular_tokens:
        try:
            is_viable, details = await verifier.verify_token_social(token)
            tweet_count = details.get('mention_count_24h', 0)
            
            if tweet_count > 0:
                print(f"   ✅ {token['symbol']}: {tweet_count} tweets found")
                break
            else:
                print(f"   ⚠️ {token['symbol']}: No tweets found")
                
        except Exception as e:
            print(f"   ❌ {token['symbol']}: Error - {e}")

if __name__ == "__main__":
    asyncio.run(test_tweetscout_integration())