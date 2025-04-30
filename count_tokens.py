#!/usr/bin/env python3
import json

try:
    with open('discovered_tokens_20250430_094034.json', 'r') as f:
        data = json.load(f)
        print(f'Token count: {len(data)}')
        print("First 3 tokens:")
        for i, token in enumerate(data[:3]):
            print(f"  * {token.get('symbol', 'N/A')}: {token.get('address', 'N/A')}")
except Exception as e:
    print(f"Error: {e}")