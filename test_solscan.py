#!/usr/bin/env python3
"""
Test Solscan API Integration

This script tests the Solscan API for contract verification.
"""

import os
import requests
import json
import dotenv

# Load environment variables
dotenv.load_dotenv()

# Solscan API key
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY", "")
print(f"Solscan API key loaded: {'YES' if SOLSCAN_API_KEY else 'NO'}")
print(f"Key starts with: {SOLSCAN_API_KEY[:10]}...")

# Test with a known contract address (SOL token)
TOKEN_ADDRESS = "So11111111111111111111111111111111111111112"

# Set headers
headers = {"apikey": SOLSCAN_API_KEY}

# Test different endpoints first to verify API key validity
print("\nTesting Solscan API key validity...")
api_check_url = "https://public-api.solscan.io/market/token/list"
params = {"sortBy": "mc", "direction": "desc", "limit": 1, "offset": 0}

try:
    api_check_response = requests.get(api_check_url, params=params, headers=headers, timeout=10)
    print(f"API validity check status code: {api_check_response.status_code}")
    if api_check_response.status_code == 200:
        print("API key is valid!")
    else:
        print(f"API key validation error: {api_check_response.text}")
except Exception as e:
    print(f"API validation error: {str(e)}")

# Make the API call
url = f"https://public-api.solscan.io/account/source/{TOKEN_ADDRESS}"

try:
    print(f"Making API call to {url}")
    response = requests.get(url, headers=headers, timeout=10)
    print(f"Response status code: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        is_verified = "code" in data and data.get("code") is not None
        print(f"Contract verified: {is_verified}")
        if is_verified:
            # Just print a small sample of code
            code_sample = data.get("code", "")[:200] + "..."
            print(f"Code sample: {code_sample}")
    else:
        print(f"Error response: {response.text}")
        
    # Test contract token details endpoint
    token_url = f"https://public-api.solscan.io/token/meta?tokenAddress={TOKEN_ADDRESS}"
    token_response = requests.get(token_url, headers=headers, timeout=10)
    print(f"\nToken details API status code: {token_response.status_code}")
    
    if token_response.status_code == 200:
        token_data = token_response.json()
        print(f"Token name: {token_data.get('name')}")
        print(f"Token symbol: {token_data.get('symbol')}")
        print(f"Token decimals: {token_data.get('decimals')}")
    else:
        print(f"Token details error: {token_response.text}")
        
except Exception as e:
    print(f"Error: {str(e)}")