#!/usr/bin/env python3
"""
Debug Solana Tracker API Filtering

This script tests different parameter combinations to identify why filtering isn't working.
"""

import os
import requests
import time
import json
from typing import Dict, List, Any

def test_api_parameters():
    """Test different parameter combinations to find working filters"""
    
    url = "https://data.solanatracker.io/search"
    headers = {
        'x-api-key': os.environ.get("SOLANA_TRACKER_API_KEY", ""),
        'Accept': 'application/json'
    }
    
    # Calculate timestamps
    current_time = int(time.time())
    timestamp_72h_ago = int((current_time - (72 * 3600)) * 1000)
    timestamp_45min_ago = int((current_time - (45 * 60)) * 1000)
    
    print(f"Testing Solana Tracker API at: {url}")
    print(f"Current time: {current_time}")
    print(f"72h ago: {timestamp_72h_ago}")
    print(f"45min ago: {timestamp_45min_ago}")
    print("=" * 60)
    
    # Test different parameter formats
    test_cases = [
        {
            "name": "Original camelCase",
            "params": {
                "minMarketCap": 30000,
                "maxMarketCap": 200000,
                "minVolume_5m": 5000,
                "minCreatedAt": timestamp_72h_ago,
                "maxCreatedAt": timestamp_45min_ago,
                "sort": "volume_5m:desc",
                "limit": 10
            }
        },
        {
            "name": "snake_case format",
            "params": {
                "min_market_cap": 30000,
                "max_market_cap": 200000,
                "min_volume_5m": 5000,
                "min_created_at": timestamp_72h_ago,
                "max_created_at": timestamp_45min_ago,
                "sort": "volume_5m:desc",
                "limit": 10
            }
        },
        {
            "name": "Alternative volume param",
            "params": {
                "minMarketCap": 30000,
                "maxMarketCap": 200000,
                "minVolume5m": 5000,
                "minCreatedAt": timestamp_72h_ago,
                "maxCreatedAt": timestamp_45min_ago,
                "sort": "volume_5m:desc",
                "limit": 10
            }
        },
        {
            "name": "Only market cap filter",
            "params": {
                "minMarketCap": 30000,
                "maxMarketCap": 200000,
                "sort": "volume_5m:desc",
                "limit": 10
            }
        },
        {
            "name": "Only volume filter",
            "params": {
                "minVolume_5m": 5000,
                "sort": "volume_5m:desc",
                "limit": 10
            }
        },
        {
            "name": "No filters (baseline)",
            "params": {
                "sort": "volume_5m:desc",
                "limit": 10
            }
        }
    ]
    
    for test_case in test_cases:
        print(f"\n🧪 Testing: {test_case['name']}")
        print(f"Parameters: {json.dumps(test_case['params'], indent=2)}")
        
        try:
            response = requests.get(url, headers=headers, params=test_case['params'], timeout=30)
            
            print(f"Status Code: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                tokens = data.get('data', [])
                
                print(f"Tokens returned: {len(tokens)}")
                
                if tokens:
                    print("\nFirst 3 tokens:")
                    for i, token in enumerate(tokens[:3]):
                        market_cap = token.get('marketCapUsd', 0)
                        volume_5m = token.get('volume_5m', 0)
                        name = token.get('name', 'Unknown')
                        created_at = token.get('createdAt', 0)
                        
                        print(f"  {i+1}. {name}")
                        print(f"     MarketCap: ${market_cap:,.0f}")
                        print(f"     Volume5m: ${volume_5m:,.0f}")
                        print(f"     CreatedAt: {created_at}")
                        
                        # Check if filters are working
                        violations = []
                        if market_cap < 30000 or market_cap > 200000:
                            violations.append(f"MarketCap ${market_cap:,.0f} outside range")
                        if volume_5m < 5000:
                            violations.append(f"Volume ${volume_5m:,.0f} below 5K")
                        
                        if violations:
                            print(f"     ❌ FILTER VIOLATIONS: {', '.join(violations)}")
                        else:
                            print(f"     ✅ PASSES ALL FILTERS")
                        print()
                
                # Count violations
                violations = 0
                for token in tokens:
                    market_cap = token.get('marketCapUsd', 0)
                    volume_5m = token.get('volume_5m', 0)
                    
                    if market_cap < 30000 or market_cap > 200000 or volume_5m < 5000:
                        violations += 1
                
                print(f"Filter violations: {violations}/{len(tokens)} tokens")
                
            else:
                print(f"Error: {response.text}")
                
        except Exception as e:
            print(f"Exception: {e}")
        
        print("-" * 60)

def test_api_documentation():
    """Test if API documentation endpoint exists"""
    base_url = "https://data.solanatracker.io"
    
    endpoints_to_test = [
        "/docs",
        "/api-docs", 
        "/swagger",
        "/openapi.json",
        "/health",
        "/status"
    ]
    
    print("Testing API documentation endpoints:")
    
    for endpoint in endpoints_to_test:
        try:
            response = requests.get(f"{base_url}{endpoint}", timeout=10)
            print(f"{endpoint}: {response.status_code}")
            
            if response.status_code == 200:
                content_type = response.headers.get('content-type', '')
                if 'json' in content_type:
                    print(f"  JSON response available")
                elif 'html' in content_type:
                    print(f"  HTML documentation available")
                    
        except Exception as e:
            print(f"{endpoint}: Error - {e}")

if __name__ == "__main__":
    print("🔍 Debugging Solana Tracker API Filtering Issues")
    print("=" * 60)
    
    test_api_documentation()
    print("\n" + "=" * 60)
    test_api_parameters()