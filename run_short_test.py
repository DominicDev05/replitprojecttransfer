"""
Short Pipeline Test (1 minute)

This script runs a short version of the pipeline test to verify all phases.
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
logger = logging.getLogger("short_pipeline_test")

# Make sure output directories exist
os.makedirs("test_results", exist_ok=True)

async def run_test():
    """Run a short test of the pipeline with real token discovery"""
    from enhanced_dexscreener_discovery import discover_tokens
    from token_filter import filter_tokens, get_filter_stats, reset_filter_stats
    from security_verification import verify_batch_tokens, get_verification_stats, reset_verification_stats
    
    # Record start time
    start_time = time.time()
    
    # Test results dictionary
    results = {
        "test_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "phases": {
            "discovery": {
                "tokens_found": 0,
                "time_taken": 0
            },
            "filtering": {
                "tokens_input": 0,
                "tokens_passed": 0,
                "rejection_reasons": {},
                "time_taken": 0 
            },
            "security": {
                "tokens_input": 0,
                "tokens_passed": 0,
                "rejection_reasons": {},
                "time_taken": 0
            }
        },
        "sample_tokens": []
    }
    
    logger.info("Starting short pipeline test")
    logger.info("=" * 50)
    
    # Phase 1: Discovery
    logger.info("Phase 1: Discovery")
    discovery_start = time.time()
    tokens = await discover_tokens(max_tokens=15, max_age_hours=48)
    discovery_time = time.time() - discovery_start
    
    # Update results
    results["phases"]["discovery"]["tokens_found"] = len(tokens)
    results["phases"]["discovery"]["time_taken"] = discovery_time
    
    logger.info(f"Found {len(tokens)} tokens in {discovery_time:.2f} seconds")
    
    # Save sample tokens
    if tokens:
        # Display sample tokens
        logger.info("\nSample tokens:")
        for i, token in enumerate(tokens[:3]):
            logger.info(f"  {i+1}. {token.get('symbol', 'Unknown')} - {token.get('address', 'No address')}")
            logger.info(f"     Age: {token.get('age_hours', 'Unknown')} hours")
            logger.info(f"     Market Cap: ${token.get('market_cap', 0):.2f}")
            logger.info(f"     Volume 24h: ${token.get('volume_24h', 0):.2f}")
            logger.info(f"     Liquidity: ${token.get('liquidity', 0):.2f}")
            
            # Save token data
            results["sample_tokens"].append({
                "symbol": token.get("symbol", "Unknown"),
                "address": token.get("address", "No address"),
                "age_hours": token.get("age_hours", "Unknown"),
                "market_cap": token.get("market_cap", 0),
                "volume_24h": token.get("volume_24h", 0),
                "liquidity": token.get("liquidity", 0)
            })
    
    # Phase 2: Filtering
    logger.info("\nPhase 2: Filtering")
    reset_filter_stats()
    filter_start = time.time()
    filtered_tokens = filter_tokens(tokens)
    filter_time = time.time() - filter_start
    
    # Get filter stats
    filter_stats = get_filter_stats()
    
    # Update results
    results["phases"]["filtering"]["tokens_input"] = len(tokens)
    results["phases"]["filtering"]["tokens_passed"] = len(filtered_tokens)
    results["phases"]["filtering"]["rejection_reasons"] = filter_stats["rejection_reasons"]
    results["phases"]["filtering"]["time_taken"] = filter_time
    
    # Calculate pass rate
    pass_rate = len(filtered_tokens) / len(tokens) * 100 if tokens else 0
    
    logger.info(f"Filtered {len(tokens)} tokens: {len(filtered_tokens)} passed, " + 
                f"{len(tokens) - len(filtered_tokens)} rejected " +
                f"({pass_rate:.1f}% pass rate)")
    
    # Log rejection reasons
    logger.info("Rejection reasons:")
    for reason, count in sorted(filter_stats["rejection_reasons"].items(), key=lambda x: x[1], reverse=True):
        if count > 0:
            logger.info(f"  - {reason}: {count}")
    
    # Phase 3: Security Verification
    logger.info("\nPhase 3: Security Verification")
    
    if not filtered_tokens:
        logger.info("No tokens to verify (all were filtered out)")
    else:
        # Limit to 5 tokens for quick testing
        verification_tokens = filtered_tokens[:5]
        reset_verification_stats()
        
        # Extract token addresses
        token_addresses = [token["address"] for token in verification_tokens]
        
        # Verify tokens
        verification_start = time.time()
        verification_results = await verify_batch_tokens(token_addresses)
        verification_time = time.time() - verification_start
        
        # Count verified tokens
        verified_tokens = []
        for token in verification_tokens:
            address = token["address"]
            if address in verification_results and verification_results[address]["passed"]:
                verified_tokens.append(token)
        
        # Get verification stats
        verification_stats = get_verification_stats()
        
        # Update results
        results["phases"]["security"]["tokens_input"] = len(token_addresses)
        results["phases"]["security"]["tokens_passed"] = len(verified_tokens)
        results["phases"]["security"]["rejection_reasons"] = verification_stats["rejection_reasons"]
        results["phases"]["security"]["time_taken"] = verification_time
        
        # Calculate security pass rate
        security_pass_rate = len(verified_tokens) / len(token_addresses) * 100 if token_addresses else 0
        
        logger.info(f"Verified {len(token_addresses)} tokens: {len(verified_tokens)} passed, " + 
                    f"{len(token_addresses) - len(verified_tokens)} rejected " +
                    f"({security_pass_rate:.1f}% pass rate)")
        
        # Log verification reasons
        logger.info("Verification rejection reasons:")
        for reason, count in sorted(verification_stats["rejection_reasons"].items(), key=lambda x: x[1], reverse=True):
            if count > 0:
                logger.info(f"  - {reason}: {count}")
    
    # Calculate total time
    total_time = time.time() - start_time
    results["total_time"] = total_time
    
    # Display summary
    logger.info("\nPipeline Test Summary:")
    logger.info(f"Total time: {total_time:.2f} seconds")
    logger.info(f"Discovery: {results['phases']['discovery']['tokens_found']} tokens in {results['phases']['discovery']['time_taken']:.2f}s")
    logger.info(f"Filtering: {results['phases']['filtering']['tokens_passed']}/{results['phases']['filtering']['tokens_input']} tokens in {results['phases']['filtering']['time_taken']:.2f}s")
    logger.info(f"Security: {results['phases']['security']['tokens_passed']}/{results['phases']['security']['tokens_input']} tokens in {results['phases']['security']['time_taken']:.2f}s")
    
    # Save results
    result_file = "test_results/short_pipeline_test_results.json"
    with open(result_file, "w") as f:
        json.dump(results, f, indent=2)
    logger.info(f"Results saved to {result_file}")
    
    logger.info("=" * 50)
    
    return results

if __name__ == "__main__":
    asyncio.run(run_test())