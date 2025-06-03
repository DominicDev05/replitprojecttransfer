#!/usr/bin/env python3
"""
Inject a test token to verify the complete pipeline is operational
"""

import json
import time
import os

def inject_pipeline_test():
    """Inject a test token to verify pipeline operational status"""
    
    # Test token with realistic data that should trigger processing
    test_token = {
        "name": "PipelineTest",
        "symbol": "TEST",
        "address": "PipelineTestAddress123456789",
        "market_cap": 45000,  # Within range
        "price": 4.5e-05,
        "price_change_1h": 8.5,
        "price_change_24h": 15.2,
        "volume_24h": 35000,
        "volume_5m": 3000,  # Above minimum
        "age_hours": 12,  # Within range
        "liquidity": 25000,  # Above minimum
        "created_at": time.time(),
        "platform": "pump.fun",
        "pair_address": "test_pair_123",
        "reserve0": 800000,
        "reserve1": 400000
    }
    
    print("🔧 Injecting pipeline test token...")
    
    # Load existing cache
    cache_file = "discovery_cache.json"
    cache_data = {}
    if os.path.exists(cache_file):
        with open(cache_file, 'r') as f:
            cache_data = json.load(f)
    
    # Add test token
    cache_data[test_token["address"]] = test_token
    
    # Save cache
    with open(cache_file, 'w') as f:
        json.dump(cache_data, f, indent=2)
    
    # Remove from 24h memory to ensure processing
    memory_file = "token_memory_24h.json"
    if os.path.exists(memory_file):
        with open(memory_file, 'r') as f:
            memory_data = json.load(f)
        
        # Remove test token if present
        if test_token["name"] in memory_data:
            del memory_data[test_token["name"]]
            
        with open(memory_file, 'w') as f:
            json.dump(memory_data, f, indent=2)
    
    print(f"✅ Test token {test_token['name']} injected")
    print(f"📊 Market cap: ${test_token['market_cap']:,}")
    print(f"💧 Liquidity: ${test_token['liquidity']:,}")
    print(f"📈 Volume 5m: ${test_token['volume_5m']:,}")
    print("🔍 Monitor logs for processing in next cycle")
    
    return test_token

if __name__ == "__main__":
    inject_pipeline_test()