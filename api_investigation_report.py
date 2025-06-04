#!/usr/bin/env python3
"""
Solana Tracker API Investigation Report

This script investigates the API filtering capabilities and documents
the findings for server-side volume filtering.
"""

import os
import json
import requests
import time
from typing import Dict, List, Any

def investigate_api_parameters():
    """
    Comprehensive investigation of Solana Tracker API parameters
    """
    api_key = os.getenv("SOLANA_TRACKER_API_KEY")
    if not api_key:
        print("ERROR: SOLANA_TRACKER_API_KEY not found")
        return
    
    headers = {"x-api-key": api_key, "Accept": "application/json"}
    base_url = "https://data.solanatracker.io"
    
    print("SOLANA TRACKER API INVESTIGATION REPORT")
    print("=" * 60)
    
    # Test 1: Volume parameter effectiveness
    print("\n1. VOLUME PARAMETER TESTING")
    print("-" * 30)
    
    volume_tests = [
        {"minVolume1h": 50000, "description": "High 1h volume threshold"},
        {"minVolume1h": 1, "description": "Low 1h volume threshold"},
        {"minVolumeUsd1h": 50000, "description": "High USD 1h volume"},
        {"minVolume24h": 100000, "description": "High 24h volume"},
    ]
    
    for test in volume_tests:
        try:
            response = requests.get(
                f"{base_url}/search",
                headers=headers,
                params={**test, "limit": 5},
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                tokens = data.get("data", [])
                
                # Check actual volumes in response
                volumes = []
                for token in tokens[:3]:
                    vol1h = token.get("volume1h", 0)
                    volUsd1h = token.get("volumeUsd1h", 0)
                    volumes.append({"vol1h": vol1h, "volUsd1h": volUsd1h})
                
                param_name = list(test.keys())[0]
                param_value = list(test.values())[0]
                
                print(f"{param_name}={param_value}: {len(tokens)} tokens")
                print(f"  Sample volumes: {volumes}")
                
                # Check if filtering actually worked
                effective = all(
                    token.get("volume1h", 0) >= param_value or 
                    token.get("volumeUsd1h", 0) >= param_value
                    for token in tokens
                    if param_name.startswith("minVolume")
                )
                print(f"  Filtering effective: {effective}")
                
            else:
                print(f"{test['description']}: HTTP {response.status_code}")
                
        except Exception as e:
            print(f"{test['description']}: Error - {e}")
        
        time.sleep(1)  # Rate limiting
    
    # Test 2: Alternative endpoints
    print("\n2. ALTERNATIVE ENDPOINTS")
    print("-" * 30)
    
    endpoints = [
        "/search",
        "/tokens/trending", 
        "/tokens/recent",
        "/volume/top",
        "/api/v1/search",
        "/api/v2/search"
    ]
    
    for endpoint in endpoints:
        try:
            response = requests.get(
                f"{base_url}{endpoint}",
                headers=headers,
                params={"limit": 1},
                timeout=8
            )
            
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, dict) and "data" in data:
                    print(f"✅ {endpoint}: Returns structured data")
                elif isinstance(data, list):
                    print(f"✅ {endpoint}: Returns array data")
                else:
                    print(f"⚠️ {endpoint}: Unknown format")
            else:
                print(f"❌ {endpoint}: HTTP {response.status_code}")
                
        except Exception as e:
            print(f"❌ {endpoint}: Error")
        
        time.sleep(0.5)
    
    # Test 3: Parameter combinations
    print("\n3. PARAMETER COMBINATION TESTING")
    print("-" * 30)
    
    combination_tests = [
        {
            "params": {"minVolume1h": 10000, "minLiquidity": 20000},
            "description": "Volume + Liquidity filter"
        },
        {
            "params": {"minMarketCap": 10000, "maxMarketCap": 50000, "minVolume1h": 5000},
            "description": "Market cap range + Volume"
        },
        {
            "params": {"sort": "volume1h", "order": "desc", "limit": 10},
            "description": "Sort by volume descending"
        }
    ]
    
    for test in combination_tests:
        try:
            response = requests.get(
                f"{base_url}/search",
                headers=headers,
                params=test["params"],
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                tokens = data.get("data", [])
                print(f"{test['description']}: {len(tokens)} tokens")
                
                if tokens:
                    sample = tokens[0]
                    vol_data = {
                        "volume1h": sample.get("volume1h", 0),
                        "volumeUsd1h": sample.get("volumeUsd1h", 0),
                        "marketCap": sample.get("marketCapUsd", 0)
                    }
                    print(f"  Sample data: {vol_data}")
            else:
                print(f"{test['description']}: HTTP {response.status_code}")
                
        except Exception as e:
            print(f"{test['description']}: Error")
        
        time.sleep(1)

def generate_recommendations():
    """
    Generate recommendations based on investigation results
    """
    print("\n4. RECOMMENDATIONS")
    print("-" * 30)
    
    recommendations = [
        "1. The minVolume1h parameter is accepted but not enforced by the API",
        "2. Local volume filtering is currently necessary for accurate results",
        "3. Consider using smaller batch sizes (20-50 tokens) to reduce waste",
        "4. Implement early termination when no volume tokens are found",
        "5. Cache recent API responses to avoid redundant requests",
        "6. Consider alternative APIs or direct blockchain querying for volume data",
        "7. File a support ticket with Solana Tracker about volume filtering"
    ]
    
    for rec in recommendations:
        print(rec)
    
    print("\n5. IMMEDIATE ACTIONS")
    print("-" * 30)
    print("✅ Implement batch-based discovery with reduced request size")
    print("✅ Add intelligent caching for failed discovery attempts") 
    print("✅ Implement volume validation with early termination")
    print("⏳ Consider migrating to alternative data sources if available")

if __name__ == "__main__":
    investigate_api_parameters()
    generate_recommendations()