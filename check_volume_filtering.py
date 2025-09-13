#!/usr/bin/env python3
"""
Check Volume Filtering and Rate Limiting Issues
"""

import os
import requests
import time
import json
from datetime import datetime

def test_volume_filtering():
    """Test if 5-minute volume filtering is working correctly"""
    
    url = "https://data.solanatracker.io/search"
    headers = {
        'x-api-key': os.environ.get("SOLANA_TRACKER_API_KEY", ""),
        'Accept': 'application/json'
    }
    
    timestamp_72h_ago = int((time.time() - (72 * 3600)) * 1000)
    timestamp_45min_ago = int((time.time() - (45 * 60)) * 1000)
    
    # Test with 2K volume requirement
    params = {
        "minMarketCap": 30000,
        "maxMarketCap": 200000,
        "minVolume_5m": 2000,
        "minCreatedAt": timestamp_72h_ago,
        "maxCreatedAt": timestamp_45min_ago,
        "sort": "volume_5m:desc",
        "limit": 20
    }
    
    print("Testing 5-minute volume filtering...")
    print(f"Parameters: minVolume_5m = 2000")
    print()
    
    try:
        response = requests.get(url, headers=headers, params=params, timeout=30)
        
        if response.status_code == 200:
            data = response.json()
            tokens = data.get('data', [])
            
            print(f"API returned {len(tokens)} tokens")
            print("\nVolume analysis:")
            
            volume_violations = 0
            for i, token in enumerate(tokens):
                name = token.get('name', 'Unknown')
                volume_5m = token.get('volume_5m', 0)
                market_cap = token.get('marketCapUsd', 0)
                
                status = "✅ PASS" if volume_5m >= 2000 else "❌ FAIL"
                if volume_5m < 2000:
                    volume_violations += 1
                
                print(f"  {i+1:2d}. {name[:20]:20s} | Volume: ${volume_5m:8,.0f} | MC: ${market_cap:8,.0f} | {status}")
            
            print(f"\nVolume filter violations: {volume_violations}/{len(tokens)} tokens")
            
            if volume_violations == 0:
                print("✅ Volume filtering is working correctly")
            else:
                print("❌ Volume filtering is NOT working - API ignoring minVolume_5m parameter")
                
        elif response.status_code == 429:
            print("❌ RATE LIMITED: Too many requests")
            return "rate_limited"
        else:
            print(f"API Error: {response.status_code} - {response.text}")
            return "api_error"
            
    except Exception as e:
        print(f"Request failed: {e}")
        return "request_failed"
    
    return "success"

def test_token_limit():
    """Test how many tokens are available without limit"""
    
    url = "https://data.solanatracker.io/search"
    headers = {
        'x-api-key': os.environ.get("SOLANA_TRACKER_API_KEY", ""),
        'Accept': 'application/json'
    }
    
    timestamp_72h_ago = int((time.time() - (72 * 3600)) * 1000)
    timestamp_45min_ago = int((time.time() - (45 * 60)) * 1000)
    
    # Test without limit
    params = {
        "minMarketCap": 30000,
        "maxMarketCap": 200000,
        "minVolume_5m": 2000,
        "minCreatedAt": timestamp_72h_ago,
        "maxCreatedAt": timestamp_45min_ago,
        "sort": "volume_5m:desc"
        # No limit parameter
    }
    
    print("\nTesting total available tokens (no limit)...")
    
    try:
        # Wait 3 seconds to avoid rate limit
        time.sleep(3)
        
        response = requests.get(url, headers=headers, params=params, timeout=30)
        
        if response.status_code == 200:
            data = response.json()
            tokens = data.get('data', [])
            
            print(f"Total tokens available: {len(tokens)}")
            
            if len(tokens) > 20:
                print(f"✅ More than 20 tokens available - we are limiting ourselves")
            else:
                print(f"ℹ️  Only {len(tokens)} tokens meet criteria in 45min-72h window")
                
        elif response.status_code == 429:
            print("❌ RATE LIMITED: Cannot test without limit due to rate limiting")
            return "rate_limited"
        else:
            print(f"API Error: {response.status_code}")
            
    except Exception as e:
        print(f"Request failed: {e}")

if __name__ == "__main__":
    result = test_volume_filtering()
    
    if result != "rate_limited":
        test_token_limit()
    else:
        print("\nSkipping additional tests due to rate limiting")
        print("RECOMMENDATION: Implement request throttling with delays between API calls")