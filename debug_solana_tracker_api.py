#!/usr/bin/env python3
"""
Debug Solana Tracker API Volume Filtering
=========================================

This script investigates the actual API response structure and parameter names
to fix the volume filtering issue.
"""

import os
import requests
import json
from typing import Dict, Any

def test_api_parameters():
    """Test different parameter combinations to find correct volume filtering"""
    
    api_key = os.getenv("SOLANA_TRACKER_API_KEY")
    base_url = "https://data.solanatracker.io"
    
    headers = {
        "x-api-key": api_key,
        "Accept": "application/json"
    }
    
    print("=" * 60)
    print("DEBUGGING SOLANA TRACKER API VOLUME FILTERING")
    print("=" * 60)
    
    # Test 1: Basic API call to see response structure
    print("\n1. Testing basic API response structure...")
    try:
        response = requests.get(f"{base_url}/search", headers=headers, params={"limit": 3}, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if data:
                token = data[0]
                print(f"Sample token fields: {list(token.keys())}")
                
                # Look for volume-related fields
                volume_fields = [k for k in token.keys() if 'vol' in k.lower() or 'volume' in k.lower()]
                print(f"Volume-related fields: {volume_fields}")
                
                # Print sample volume values
                for field in volume_fields:
                    print(f"  {field}: {token.get(field)}")
            else:
                print("No tokens returned")
        else:
            print(f"API error: {response.status_code}")
    except Exception as e:
        print(f"Error: {e}")
    
    # Test 2: Try different volume parameter names
    print("\n2. Testing different volume parameter names...")
    
    volume_params = [
        "minVolume",
        "min_volume", 
        "minVolume5m",
        "min_volume_5m",
        "volume5m",
        "volume_5min",
        "minVol",
        "min_vol"
    ]
    
    for param in volume_params:
        try:
            params = {param: 1000, "limit": 1}
            response = requests.get(f"{base_url}/search", headers=headers, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                print(f"✅ {param}: {len(data)} tokens returned")
                if data:
                    # Check if volume filtering worked
                    token = data[0]
                    vol_fields = [k for k in token.keys() if 'vol' in k.lower()]
                    for vf in vol_fields:
                        vol_val = token.get(vf, 0)
                        if isinstance(vol_val, (int, float)) and vol_val >= 1000:
                            print(f"   ✅ Volume check: {vf} = {vol_val}")
                        elif isinstance(vol_val, (int, float)):
                            print(f"   ❌ Volume check: {vf} = {vol_val} < 1000")
            else:
                print(f"❌ {param}: HTTP {response.status_code}")
                
        except Exception as e:
            print(f"❌ {param}: Error - {e}")
    
    # Test 3: Check current system parameters
    print("\n3. Testing current system parameters...")
    current_params = {
        "minMarketCap": 8000,
        "maxMarketCap": 75000,
        "minLiquidity": 15000,
        "minVolume": 1000,  # Current parameter
        "limit": 5
    }
    
    try:
        response = requests.get(f"{base_url}/search", headers=headers, params=current_params, timeout=10)
        if response.status_code == 200:
            data = response.json()
            print(f"Current system returns {len(data)} tokens")
            
            for i, token in enumerate(data[:3]):
                symbol = token.get('symbol', 'Unknown')
                # Find volume fields and their values
                vol_info = {}
                for k, v in token.items():
                    if 'vol' in k.lower() and isinstance(v, (int, float)):
                        vol_info[k] = v
                
                print(f"  Token {i+1}: {symbol}")
                for vf, vv in vol_info.items():
                    print(f"    {vf}: {vv}")
                
        else:
            print(f"Current system error: HTTP {response.status_code}")
            print(f"Response: {response.text}")
            
    except Exception as e:
        print(f"Current system error: {e}")

if __name__ == "__main__":
    test_api_parameters()