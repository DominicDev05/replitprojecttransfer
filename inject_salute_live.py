#!/usr/bin/env python3
"""
Inject SALUTE Token into Live Pipeline
This script injects SALUTE directly into the main discovery loop to verify the complete system
"""

import json
import logging
import time

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def inject_salute_into_memory():
    """Inject SALUTE token data into the discovery system memory"""
    
    # Create realistic SALUTE token data matching Solana Tracker format
    salute_token = {
        "name": "SALUTE",
        "symbol": "Sal", 
        "address": "SALUTEtokenAddress123456789",
        "market_cap": 21960,
        "price": 0.000021960,
        "price_change_1h": 5.2,
        "price_change_24h": 12.8,
        "volume_24h": 45000,
        "volume_5m": 2500,
        "age_hours": 6,
        "liquidity": 15000,
        "created_at": time.time() - (6 * 3600),  # 6 hours ago
        "platform": "pump.fun",
        "pair_address": "pair_address_123",
        "reserve0": 1000000,
        "reserve1": 500000
    }
    
    logger.info("Injecting SALUTE into discovery system...")
    
    # Load current discovery cache if it exists
    try:
        with open('discovered_tokens_cache.json', 'r') as f:
            discovered_tokens = json.load(f)
        logger.info(f"Loaded existing cache with {len(discovered_tokens)} tokens")
    except FileNotFoundError:
        discovered_tokens = {}
        logger.info("Creating new discovery cache")
    
    # Add SALUTE to the cache
    discovered_tokens[salute_token["address"]] = salute_token
    
    # Save updated cache
    with open('discovered_tokens_cache.json', 'w') as f:
        json.dump(discovered_tokens, f, indent=2)
    
    logger.info(f"✅ SALUTE injected into discovery cache")
    logger.info(f"📊 Token data: {salute_token}")
    
    # Clear SALUTE from 24h memory so it gets processed
    try:
        with open('token_memory_24h.json', 'r') as f:
            memory_data = json.load(f)
        
        if "SALUTE" in memory_data:
            del memory_data["SALUTE"]
            logger.info("Removed SALUTE from 24h memory")
        
        if salute_token["address"] in memory_data:
            del memory_data[salute_token["address"]]
            logger.info("Removed SALUTE address from 24h memory")
        
        with open('token_memory_24h.json', 'w') as f:
            json.dump(memory_data, f)
        
        logger.info("✅ SALUTE cleared from memory - will be processed in next cycle")
        
    except FileNotFoundError:
        logger.info("No existing memory file - SALUTE will be processed as new token")
    
    # Create a direct injection file for the main loop
    injection_data = {
        "inject_token": salute_token,
        "timestamp": time.time(),
        "reason": "Manual SALUTE pipeline verification"
    }
    
    with open('token_injection.json', 'w') as f:
        json.dump(injection_data, f, indent=2)
    
    logger.info("✅ Created injection file for main pipeline")
    logger.info("🔍 SALUTE will be processed in the next discovery cycle")
    logger.info("📊 Monitor logs for complete V2 conviction scoring")

if __name__ == "__main__":
    inject_salute_into_memory()