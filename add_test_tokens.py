#!/usr/bin/env python3
"""
Add Test Tokens

This script adds test tokens to the discovered tokens file
to ensure the pipeline processes them.
"""

import os
import json
import time
from datetime import datetime

# Create data directory
os.makedirs('data', exist_ok=True)

# Test tokens that meet our criteria
test_tokens = [
    {
        "address": "TESTabcdefghijklmnopqrstuvwxyz123456789",
        "name": "Test Token Alpha",
        "symbol": "TESTA",
        "price": 0.5,
        "volume_24h": 50000,
        "volume_1h": 2500,
        "volume_5m": 200,
        "liquidity_usd": 5000,
        "market_cap": 500000,
        "created_at": time.time() - 24*3600,  # 1 day old
        "age_hours": 24,
        "source": "TestData",
        "discovery_time": time.time()
    },
    {
        "address": "TESTbcdefghijklmnopqrstuvwxyz123456789",
        "name": "Test Token Beta",
        "symbol": "TESTB",
        "price": 0.1,
        "volume_24h": 100000,
        "volume_1h": 5000,
        "volume_5m": 400,
        "liquidity_usd": 10000,
        "market_cap": 1000000,
        "created_at": time.time() - 36*3600,  # 1.5 days old
        "age_hours": 36,
        "source": "TestData",
        "discovery_time": time.time()
    },
    {
        "address": "TESTcdefghijklmnopqrstuvwxyz123456789",
        "name": "Test Token Charlie",
        "symbol": "TESTC",
        "price": 0.01,
        "volume_24h": 200000,
        "volume_1h": 10000,
        "volume_5m": 800,
        "liquidity_usd": 20000,
        "market_cap": 2000000,
        "created_at": time.time() - 48*3600,  # 2 days old
        "age_hours": 48,
        "source": "TestData",
        "discovery_time": time.time()
    }
]

# Load existing discovered tokens
discovered_tokens = []
try:
    with open('data/discovered_tokens.json', 'r') as f:
        discovered_tokens = json.load(f)
    print(f"Loaded {len(discovered_tokens)} existing tokens")
except (FileNotFoundError, json.JSONDecodeError):
    print("No existing tokens file found, creating new one")

# Add test tokens if they don't already exist
added_count = 0
existing_addresses = {token.get('address', '') for token in discovered_tokens}

for test_token in test_tokens:
    if test_token['address'] not in existing_addresses:
        discovered_tokens.append(test_token)
        added_count += 1

print(f"Added {added_count} test tokens")

# Save updated discovered tokens
with open('data/discovered_tokens.json', 'w') as f:
    json.dump(discovered_tokens, f, indent=2)

print(f"Saved {len(discovered_tokens)} tokens to discovered_tokens.json")

# Now clear the processed tokens file to ensure the pipeline processes these tokens
processed_tokens = []
with open('data/processed_tokens.json', 'w') as f:
    json.dump(processed_tokens, f)

print("Cleared processed tokens file")

# Also clear the pipeline status file to reset the pipeline
pipeline_status = {
    "last_run": time.time(),
    "tokens_discovered": len(discovered_tokens),
    "tokens_processed": 0,
    "tokens_security_verified": 0,
    "tokens_social_verified": 0,
    "tokens_passed_decision": 0,
    "signals_generated": 0
}

with open('data/pipeline_connector_status.json', 'w') as f:
    json.dump(pipeline_status, f, indent=2)

print("Reset pipeline status")
print("\nThe pipeline should now process the test tokens. Start the pipeline connector to see them flow through all stages.")