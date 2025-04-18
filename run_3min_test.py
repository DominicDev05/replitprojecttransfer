"""
3-Minute Pipeline Test

This script runs a shortened version of the pipeline test to validate real-world performance.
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
logger = logging.getLogger("pipeline_3min_test")

# Make sure output directories exist
os.makedirs("test_results", exist_ok=True)

async def run_test():
    """Run a 3-minute test of the pipeline with real token discovery"""
    from enhanced_dexscreener_discovery import discover_tokens
    from token_filter import filter_tokens, get_filter_stats, reset_filter_stats
    from security_verification import verify_batch_tokens
    
    # Start test
    logger.info("Starting 3-minute pipeline test")
    logger.info("=" * 50)
    test_start_time = time.time()
    max_test_time = 3 * 60  # 3 minutes
    
    # Dictionary to store test results
    test_results = {
        "start_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "duration": 0,
        "discovery": {
            "tokens_found": 0,
            "discovery_rate": 0,
            "time_taken": 0
        },
        "filtering": {
            "tokens_input": 0,
            "tokens_passed": 0,
            "pass_rate": 0,
            "time_taken": 0,
            "rejection_reasons": {}
        },
        "verification": {
            "tokens_input": 0,
            "tokens_passed": 0,
            "pass_rate": 0,
            "time_taken": 0,
            "rejection_reasons": {}
        },
        "sample_tokens": []
    }
    
    # Discovery phase
    time_remaining = max_test_time - (time.time() - test_start_time)
    logger.info(f"Time remaining: {time_remaining:.2f} seconds")
    logger.info("Starting token discovery...")
    
    discovery_start = time.time()
    discovered_tokens = await discover_tokens(max_tokens=40, max_age_hours=48)
    discovery_time = time.time() - discovery_start
    
    # Update test results
    test_results["discovery"]["tokens_found"] = len(discovered_tokens)
    test_results["discovery"]["time_taken"] = discovery_time
    test_results["discovery"]["discovery_rate"] = len(discovered_tokens) / (discovery_time / 60) if discovery_time > 0 else 0
    
    logger.info(f"Discovery completed in {discovery_time:.2f} seconds")
    logger.info(f"Found {len(discovered_tokens)} tokens ({test_results['discovery']['discovery_rate']:.1f} tokens/minute)")
    
    # Store sample discovered tokens
    if discovered_tokens:
        for i, token in enumerate(discovered_tokens[:3]):
            test_results["sample_tokens"].append({
                "symbol": token.get("symbol", "Unknown"),
                "address": token.get("address", "No address"),
                "age_hours": token.get("age_hours", "Unknown"),
                "market_cap": token.get("market_cap", 0),
                "volume_24h": token.get("volume_24h", 0),
                "liquidity": token.get("liquidity", 0)
            })
            logger.info(f"  {i+1}. {token.get('symbol', 'Unknown')} - {token.get('address', 'No address')}")
            logger.info(f"     Age: {token.get('age_hours', 'Unknown')} hours")
            logger.info(f"     Market Cap: ${token.get('market_cap', 0):.2f}")
            logger.info(f"     Volume 24h: ${token.get('volume_24h', 0):.2f}")
            logger.info(f"     Liquidity: ${token.get('liquidity', 0):.2f}")
    
    # Filtering phase
    time_remaining = max_test_time - (time.time() - test_start_time)
    logger.info(f"Time remaining: {time_remaining:.2f} seconds")
    logger.info("Filtering tokens...")
    
    reset_filter_stats()
    filtering_start = time.time()
    filtered_tokens = filter_tokens(discovered_tokens)
    filtering_time = time.time() - filtering_start
    
    # Get filter stats
    filter_stats = get_filter_stats()
    
    # Update test results
    test_results["filtering"]["tokens_input"] = len(discovered_tokens)
    test_results["filtering"]["tokens_passed"] = len(filtered_tokens)
    test_results["filtering"]["pass_rate"] = len(filtered_tokens) / len(discovered_tokens) * 100 if discovered_tokens else 0
    test_results["filtering"]["time_taken"] = filtering_time
    test_results["filtering"]["rejection_reasons"] = filter_stats["rejection_reasons"]
    
    logger.info(f"Filtering completed in {filtering_time:.2f} seconds")
    logger.info(f"Filtered {len(discovered_tokens)} tokens: {len(filtered_tokens)} passed, " + 
                f"{len(discovered_tokens) - len(filtered_tokens)} rejected " +
                f"({test_results['filtering']['pass_rate']:.1f}% pass rate)")
    
    logger.info("Filtering rejection reasons:")
    for reason, count in sorted(filter_stats["rejection_reasons"].items(), key=lambda x: x[1], reverse=True):
        if count > 0:
            logger.info(f"  - {reason}: {count}")
    
    # Show filtered tokens
    if filtered_tokens:
        logger.info("Tokens that passed filtering:")
        for i, token in enumerate(filtered_tokens[:5]):  # Show up to 5 tokens
            logger.info(f"  {i+1}. {token.get('symbol', 'Unknown')} - {token.get('address', 'No address')}")
            logger.info(f"     Market Cap: ${token.get('market_cap', 0):.2f}")
            logger.info(f"     Volume 24h: ${token.get('volume_24h', 0):.2f}")
            logger.info(f"     Liquidity: ${token.get('liquidity', 0):.2f}")
    
    # Security verification phase
    time_remaining = max_test_time - (time.time() - test_start_time)
    logger.info(f"Time remaining: {time_remaining:.2f} seconds")
    logger.info("Running security verification...")
    
    if not filtered_tokens:
        logger.info("No tokens to verify (all were filtered out)")
        test_results["verification"]["tokens_input"] = 0
        test_results["verification"]["tokens_passed"] = 0
        test_results["verification"]["pass_rate"] = 0
        test_results["verification"]["time_taken"] = 0
    else:
        verification_start = time.time()
        
        # Extract token addresses (limit to 10 for quick testing)
        token_addresses = [token["address"] for token in filtered_tokens[:10]]
        
        # Verify tokens
        verification_results = await verify_batch_tokens(token_addresses)
        verification_time = time.time() - verification_start
        
        # Count verified tokens
        verified_tokens = []
        for token in filtered_tokens[:10]:
            address = token["address"]
            if address in verification_results and verification_results[address]["passed"]:
                token_with_security = token.copy()
                token_with_security["security"] = verification_results[address]
                verified_tokens.append(token_with_security)
        
        # Get verification stats
        from security_verification import get_verification_stats
        verification_stats = get_verification_stats()
        
        # Update test results
        test_results["verification"]["tokens_input"] = len(token_addresses)
        test_results["verification"]["tokens_passed"] = len(verified_tokens)
        test_results["verification"]["pass_rate"] = len(verified_tokens) / len(token_addresses) * 100 if token_addresses else 0
        test_results["verification"]["time_taken"] = verification_time
        test_results["verification"]["rejection_reasons"] = verification_stats["rejection_reasons"]
        
        logger.info(f"Security verification completed in {verification_time:.2f} seconds")
        logger.info(f"Verified {len(token_addresses)} tokens: {len(verified_tokens)} passed, " + 
                    f"{len(token_addresses) - len(verified_tokens)} rejected " +
                    f"({test_results['verification']['pass_rate']:.1f}% pass rate)")
        
        logger.info("Verification rejection reasons:")
        for reason, count in sorted(verification_stats["rejection_reasons"].items(), key=lambda x: x[1], reverse=True):
            if count > 0:
                logger.info(f"  - {reason}: {count}")
        
        # Show verified tokens
        if verified_tokens:
            logger.info("Tokens that passed security verification:")
            for i, token in enumerate(verified_tokens):
                logger.info(f"  {i+1}. {token['symbol']} - {token['address']}")
                logger.info(f"     Market Cap: ${token['market_cap']:.2f}")
                logger.info(f"     Risk Level: {token['security']['risk_level']}/5")
                logger.info(f"     Risk Score: {token['security']['risk_score']}/100")
    
    # Complete test results
    test_duration = time.time() - test_start_time
    test_results["duration"] = test_duration
    logger.info(f"Test completed in {test_duration:.2f} seconds")
    logger.info("=" * 50)
    
    # Save test results
    result_file = f"test_results/pipeline_3min_test_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(result_file, "w") as f:
        json.dump(test_results, f, indent=2)
    logger.info(f"Test results saved to {result_file}")
    
    return test_results

if __name__ == "__main__":
    asyncio.run(run_test())