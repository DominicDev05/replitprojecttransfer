"""
Quick Pipeline Test

This script runs a single iteration of the pipeline and reports the results.
"""

import asyncio
import time
import logging
import json
import os
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("quick_test")

# Make sure output directories exist
os.makedirs("test_results", exist_ok=True)

async def run_test():
    """Run a quick test of the pipeline"""
    from enhanced_dexscreener_discovery import discover_tokens
    from token_filter import filter_tokens
    from security_verification import verify_batch_tokens
    
    logger.info("Starting quick pipeline test")
    logger.info("=" * 50)
    start_time = time.time()
    
    # Discovery phase
    logger.info("Stage 1: Token Discovery")
    discovery_start = time.time()
    discovered_tokens = await discover_tokens(max_tokens=20, max_age_hours=48)
    discovery_time = time.time() - discovery_start
    
    logger.info(f"Discovery completed in {discovery_time:.2f}s")
    logger.info(f"Found {len(discovered_tokens)} tokens")
    
    # Quick report of discovered tokens
    if discovered_tokens:
        logger.info("\nToken examples:")
        for i, token in enumerate(discovered_tokens[:3]):
            logger.info(f"  {i+1}. {token.get('symbol', 'Unknown')} - {token.get('address', 'No address')}")
            logger.info(f"     Age: {token.get('age_hours', 'Unknown')} hours")
            logger.info(f"     Market Cap: ${token.get('market_cap', 0):.2f}")
            logger.info(f"     Volume 24h: ${token.get('volume_24h', 0):.2f}")
            logger.info(f"     Liquidity: ${token.get('liquidity', 0):.2f}")
    
    # Filtering phase
    logger.info("\nStage 2: Token Filtering")
    filter_start = time.time()
    filtered_tokens = filter_tokens(discovered_tokens)
    filter_time = time.time() - filter_start
    
    logger.info(f"Filtering completed in {filter_time:.2f}s")
    if discovered_tokens:
        pass_rate = len(filtered_tokens) / len(discovered_tokens) * 100
        logger.info(f"Passed {len(filtered_tokens)}/{len(discovered_tokens)} tokens ({pass_rate:.1f}%)")
    
    # Get filter stats
    from token_filter import get_filter_stats
    stats = get_filter_stats()
    logger.info("Rejection reasons:")
    for reason, count in sorted(stats["rejection_reasons"].items(), key=lambda x: x[1], reverse=True):
        if count > 0:
            logger.info(f"  - {reason}: {count}")
    
    # Security verification phase
    logger.info("\nStage 3: Security Verification")
    if not filtered_tokens:
        logger.info("No tokens to verify (all were filtered out)")
    else:
        security_start = time.time()
        token_addresses = [token["address"] for token in filtered_tokens]
        verification_results = await verify_batch_tokens(token_addresses)
        security_time = time.time() - security_start
        
        # Count verified tokens
        verified_count = 0
        for token in filtered_tokens:
            address = token["address"]
            if address in verification_results and verification_results[address]["passed"]:
                verified_count += 1
        
        if filtered_tokens:
            security_pass_rate = verified_count / len(filtered_tokens) * 100
            logger.info(f"Security completed in {security_time:.2f}s")
            logger.info(f"Passed {verified_count}/{len(filtered_tokens)} tokens ({security_pass_rate:.1f}%)")
    
    # Calculate total time
    total_time = time.time() - start_time
    logger.info("\nTotal test time: {:.2f}s".format(total_time))
    logger.info("=" * 50)
    
    # Return results
    return {
        "total_time": total_time,
        "discovery": {
            "time": discovery_time,
            "tokens": len(discovered_tokens)
        },
        "filtering": {
            "time": filter_time,
            "input": len(discovered_tokens),
            "passed": len(filtered_tokens),
            "pass_rate": len(filtered_tokens) / max(1, len(discovered_tokens)) * 100
        },
        "security": {
            "time": security_time if filtered_tokens else 0,
            "input": len(filtered_tokens),
            "passed": verified_count if filtered_tokens else 0,
            "pass_rate": verified_count / max(1, len(filtered_tokens)) * 100 if filtered_tokens else 0
        }
    }

if __name__ == "__main__":
    results = asyncio.run(run_test())
    
    # Save results to file
    with open("test_results/quick_test_results.json", "w") as f:
        json.dump(results, f, indent=2)