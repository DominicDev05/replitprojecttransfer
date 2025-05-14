#!/usr/bin/env python3
"""
Check Token Filters

This script analyzes how many tokens pass through each filter stage.
"""

import os
import json
import time
from datetime import datetime, timedelta

# Load latest tokens
latest_tokens_file = "data/latest_tokens.json"
with open(latest_tokens_file, "r") as f:
    data = json.load(f)
    tokens = data.get("tokens", [])

print(f"Total tokens in latest file: {len(tokens)}")

# Define our filter stages
cutoff_time = time.time() - (48 * 3600)  # 48 hours ago
memecoin_keywords = [
    "pepe", "doge", "shib", "cat", "dog", "moon", "ai", "elon", "based", 
    "meme", "wojak", "chad", "inu", "coin", "sol", "solana", "trump", "biden"
]

# Function to check if token matches memecoin keywords
def matches_keywords(token, keywords):
    name = token.get("name", "").lower()
    symbol = token.get("symbol", "").lower()
    
    return any(kw.lower() in name or kw.lower() in symbol for kw in keywords)

# Filter 1: Tokens that have creation time
tokens_with_creation = [t for t in tokens if 'created_at' in t]
print(f"Tokens with creation time: {len(tokens_with_creation)}")

# Filter 2: Tokens that are less than 48h old
new_tokens = [t for t in tokens_with_creation if float(t['created_at']) / 1000 > cutoff_time]
print(f"Tokens less than 48h old: {len(new_tokens)}")

# Filter 3: Tokens that match memecoin keywords
keyword_tokens = [t for t in tokens if matches_keywords(t, memecoin_keywords)]
print(f"Tokens matching memecoin keywords: {len(keyword_tokens)}")

# Filter 4: New tokens that match memecoin keywords
new_keyword_tokens = [t for t in new_tokens if matches_keywords(t, memecoin_keywords)]
print(f"New tokens (<48h) matching memecoin keywords: {len(new_keyword_tokens)}")

# Further analysis
if new_keyword_tokens:
    print("\nSample of new memecoin tokens:")
    for i, token in enumerate(new_keyword_tokens[:5]):
        created_at = datetime.fromtimestamp(float(token['created_at']) / 1000)
        age_hours = (datetime.now() - created_at).total_seconds() / 3600
        print(f"{i+1}. {token.get('name')} ({token.get('symbol')}) - Age: {age_hours:.1f} hours")
else:
    # If no new tokens, check tokens without creation time that match keywords
    tokens_without_creation = [t for t in tokens if 'created_at' not in t and matches_keywords(t, memecoin_keywords)]
    print(f"\nTokens without creation time but matching keywords: {len(tokens_without_creation)}")
    
    if tokens_without_creation:
        print("\nSample of tokens without creation time:")
        for i, token in enumerate(tokens_without_creation[:5]):
            print(f"{i+1}. {token.get('name')} ({token.get('symbol')})")