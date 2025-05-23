#!/usr/bin/env python3
"""
Test All Social Verification Systems
This script will test each social verification system to see which ones work.
"""

import asyncio
import sys
import os
import json
import traceback
from typing import Dict, Any

# Test token data
TEST_TOKEN = {
    "name": "Solana",
    "symbol": "SOL",
    "address": "So11111111111111111111111111111111111111112",
    "security": {"score": 85},
    "market_cap": 50000000,
    "age_hours": 12,
    "liquidity": 5000
}

async def test_current_social_verification():
    """Test the current social_verification.py system"""
    try:
        print("\n🧪 Testing Current Social Verification System...")
        
        from social_verification import SocialVerifier
        verifier = SocialVerifier()
        
        is_viable, details = await verifier.verify_token_social(TEST_TOKEN)
        
        print(f"✅ Current System Result: {is_viable}")
        print(f"   Details: {details}")
        print(f"   Summary: {verifier.get_social_summary(details)}")
        
        return True, "Current system working"
        
    except Exception as e:
        print(f"❌ Current System Failed: {e}")
        traceback.print_exc()
        return False, str(e)

async def test_working_social_verification():
    """Test the working social verification system I just created"""
    try:
        print("\n🧪 Testing Working TweetScout Social Verification...")
        
        from social_verification_working import TweetScoutSocialVerifier
        verifier = TweetScoutSocialVerifier()
        
        is_viable, details = await verifier.verify_token_social(TEST_TOKEN)
        
        print(f"✅ Working TweetScout Result: {is_viable}")
        print(f"   Details: {details}")
        print(f"   Summary: {verifier.get_social_summary(details)}")
        
        return True, "Working TweetScout system functional"
        
    except Exception as e:
        print(f"❌ Working TweetScout Failed: {e}")
        traceback.print_exc()
        return False, str(e)

async def test_original_social_verification():
    """Test the original solana_token_discovery social verification"""
    try:
        print("\n🧪 Testing Original Social Verification System...")
        
        # Add the path to import from the original system
        sys.path.insert(0, 'solana_token_discovery')
        
        from solana_token_discovery.verification.social import SocialVerification
        verifier = SocialVerification()
        
        # This system uses a different method structure
        accepted, rejected = await verifier.verify_tokens()
        
        print(f"✅ Original System Result: Accepted={len(accepted)}, Rejected={len(rejected)}")
        
        return True, "Original system working"
        
    except Exception as e:
        print(f"❌ Original System Failed: {e}")
        traceback.print_exc()
        return False, str(e)

async def test_tweetscout_api_directly():
    """Test TweetScout API directly"""
    try:
        print("\n🧪 Testing TweetScout API Directly...")
        
        import requests
        
        api_key = os.getenv("TWEETSCOUT_API_KEY")
        if not api_key:
            return False, "No TWEETSCOUT_API_KEY found"
        
        headers = {
            "X-API-KEY": api_key,
            "Content-Type": "application/json"
        }
        
        # Test API call
        url = "https://api.tweetscout.io/v2/tweets/search"
        params = {"query": "$SOL", "count": 10}
        
        response = requests.get(url, headers=headers, params=params, timeout=30)
        
        print(f"✅ TweetScout API Response: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"   Data keys: {list(data.keys())}")
            return True, f"API working, status: {response.status_code}"
        else:
            print(f"   Error: {response.text}")
            return False, f"API error: {response.status_code} - {response.text}"
        
    except Exception as e:
        print(f"❌ TweetScout API Direct Test Failed: {e}")
        return False, str(e)

async def test_check_api_credentials():
    """Check what API credentials are available"""
    print("\n🔑 Checking Available API Credentials...")
    
    credentials = {
        "TWEETSCOUT_API_KEY": os.getenv("TWEETSCOUT_API_KEY"),
        "SOLANA_TRACKER_API_KEY": os.getenv("SOLANA_TRACKER_API_KEY"),
        "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY")
    }
    
    for key, value in credentials.items():
        if value:
            print(f"✅ {key}: Available (length: {len(value)})")
        else:
            print(f"❌ {key}: Not found")
    
    return credentials

async def main():
    """Run all social verification tests"""
    print("🚀 Testing All Social Verification Systems\n")
    print("=" * 60)
    
    # Check credentials first
    credentials = await test_check_api_credentials()
    
    results = {}
    
    # Test each system
    tests = [
        ("TweetScout API Direct", test_tweetscout_api_directly),
        ("Current Social System", test_current_social_verification),
        ("Working TweetScout System", test_working_social_verification),
        ("Original Social System", test_original_social_verification)
    ]
    
    for test_name, test_func in tests:
        try:
            success, message = await test_func()
            results[test_name] = {"success": success, "message": message}
        except Exception as e:
            results[test_name] = {"success": False, "message": f"Test crashed: {e}"}
    
    # Print summary
    print("\n" + "=" * 60)
    print("📊 TEST RESULTS SUMMARY")
    print("=" * 60)
    
    for test_name, result in results.items():
        status = "✅ WORKING" if result["success"] else "❌ FAILED"
        print(f"{status} {test_name}")
        print(f"   {result['message']}")
    
    # Recommendations
    print("\n🎯 RECOMMENDATIONS:")
    
    working_systems = [name for name, result in results.items() if result["success"]]
    
    if working_systems:
        print(f"✅ Working systems found: {', '.join(working_systems)}")
        print("   → Use the best working system for your pipeline")
    else:
        print("❌ No working systems found")
        if not credentials.get("TWEETSCOUT_API_KEY"):
            print("   → Need to provide TWEETSCOUT_API_KEY")
        else:
            print("   → May need to check API credentials or endpoints")

if __name__ == "__main__":
    asyncio.run(main())