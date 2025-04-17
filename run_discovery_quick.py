"""
Quick Discovery Pipeline Runner

This script runs the memecoin discovery pipeline with a smaller batch for testing:
1. Discover a small number of tokens using DexScreener
2. Filter tokens based on criteria
3. Verify token security
"""

import asyncio
import json
import logging
import os
import time
from datetime import datetime
from typing import Dict, List, Any

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("quick_discovery")

# Make sure data directory exists
os.makedirs("data", exist_ok=True)

# Import pipeline modules
from enhanced_dexscreener_discovery import discover_tokens
from token_filter import filter_tokens, get_filter_stats
from security_verification import verify_batch_tokens

async def run_quick_pipeline():
    """Run a quick pipeline with fewer tokens"""
    logger.info("Starting quick discovery pipeline...")
    
    # Stage 1: Discovery (limited to 20 tokens for speed)
    logger.info("Starting token discovery (limited to 20 tokens for speed)")
    start_time = time.time()
    discovered_tokens = await discover_tokens(max_tokens=20, max_age_hours=48)
    discovery_time = time.time() - start_time
    
    discovery_file = "data/quick_discovered_tokens.json"
    with open(discovery_file, "w") as f:
        json.dump(discovered_tokens, f, indent=2)
    logger.info(f"Saved {len(discovered_tokens)} discovered tokens to {discovery_file}")
    
    # Stage 2: Filtering
    logger.info(f"Filtering {len(discovered_tokens)} tokens")
    start_time = time.time()
    filtered_tokens = filter_tokens(discovered_tokens)
    filter_time = time.time() - start_time
    
    filtered_file = "data/quick_filtered_tokens.json"
    with open(filtered_file, "w") as f:
        json.dump(filtered_tokens, f, indent=2)
    logger.info(f"Saved {len(filtered_tokens)} filtered tokens to {filtered_file}")
    
    # Get filter stats
    stats = get_filter_stats()
    
    # Stage 3: Security Verification
    logger.info(f"Verifying {len(filtered_tokens)} tokens")
    start_time = time.time()
    
    # Extract token addresses
    token_addresses = [token["address"] for token in filtered_tokens]
    
    # Run verification with a short timeout
    verification_results = await verify_batch_tokens(token_addresses)
    security_time = time.time() - start_time
    
    # Process results
    verified_tokens = []
    passed_count = 0
    
    for token in filtered_tokens:
        address = token["address"]
        if address in verification_results and verification_results[address]["passed"]:
            # Add verification results to token
            token["security_verified"] = True
            token["security_score"] = verification_results[address]["safety_score"]
            token["mint_disabled"] = verification_results[address]["mint_disabled"]
            token["liquidity_locked"] = verification_results[address]["liquidity_locked"]
            token["security_issues"] = verification_results[address]["issues"]
            
            verified_tokens.append(token)
            passed_count += 1
    
    verified_file = "data/quick_verified_tokens.json"
    with open(verified_file, "w") as f:
        json.dump(verified_tokens, f, indent=2)
    logger.info(f"Saved {len(verified_tokens)} verified tokens to {verified_file}")
    
    # Print summary
    print("\n==========================================")
    print("QUICK PIPELINE EXECUTION SUMMARY")
    print("==========================================")
    print(f"Discovery: {len(discovered_tokens)} tokens found")
    print(f"  Time: {discovery_time:.2f} seconds")
    print()
    
    filter_pass_rate = len(filtered_tokens) / len(discovered_tokens) if discovered_tokens else 0
    print(f"Filtering: {len(filtered_tokens)}/{len(discovered_tokens)} tokens passed ({filter_pass_rate:.1%})")
    print(f"  Time: {filter_time:.2f} seconds")
    print(f"  Top rejection reasons:")
    for reason, count in sorted(stats["rejection_reasons"].items(), key=lambda x: x[1], reverse=True)[:3]:
        if count > 0:
            print(f"    - {reason}: {count}")
    print()
    
    security_pass_rate = passed_count / len(filtered_tokens) if filtered_tokens else 0
    print(f"Security: {passed_count}/{len(filtered_tokens)} tokens passed ({security_pass_rate:.1%})")
    print(f"  Time: {security_time:.2f} seconds")
    
    print("\nVerified tokens:")
    for token in verified_tokens:
        print(f"  - {token['symbol']} ({token['address'][:8]}...)")
        print(f"    Market Cap: ${token['market_cap']:.2f}")
        print(f"    Age: {token['age_hours']:.1f} hours")
        print(f"    Security Score: {token['security_score']}")
        print()
    
    print("==========================================")
    
    return {
        "discovered": len(discovered_tokens),
        "filtered": len(filtered_tokens),
        "verified": len(verified_tokens)
    }

if __name__ == "__main__":
    asyncio.run(run_quick_pipeline())