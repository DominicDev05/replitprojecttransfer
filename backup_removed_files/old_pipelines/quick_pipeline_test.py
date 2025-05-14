"""
Quick Pipeline Test

This script tests all three pipeline phases with real token discovery (limited version).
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
logger = logging.getLogger("quick_pipeline_test")

# Make sure output directories exist
os.makedirs("test_results", exist_ok=True)

async def run_test():
    """Run a quick pipeline test with all three phases"""
    from enhanced_dexscreener_discovery import discover_tokens
    from token_filter import filter_tokens, get_filter_stats, reset_filter_stats
    from security_verification import verify_batch_tokens, get_verification_stats, reset_verification_stats
    
    # Start test
    logger.info("Starting quick pipeline test (all phases)")
    logger.info("=" * 50)
    test_start_time = time.time()
    
    # Dictionary to store test results
    test_results = {
        "start_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "duration": 0,
        "discovery": {
            "tokens_found": 0,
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
        }
    }
    
    # Stage 1: Discovery phase
    logger.info("Stage 1: Discovery Phase")
    discovery_start = time.time()
    discovered_tokens = await discover_tokens(max_tokens=20, max_age_hours=48)
    discovery_time = time.time() - discovery_start
    
    # Update test results
    test_results["discovery"]["tokens_found"] = len(discovered_tokens)
    test_results["discovery"]["time_taken"] = discovery_time
    
    logger.info(f"Discovery completed in {discovery_time:.2f} seconds")
    logger.info(f"Found {len(discovered_tokens)} tokens")
    
    # Display token examples
    if discovered_tokens:
        logger.info("\nToken examples:")
        for i, token in enumerate(discovered_tokens[:3]):
            logger.info(f"  {i+1}. {token.get('symbol', 'Unknown')} - {token.get('address', 'No address')}")
            logger.info(f"     Age: {token.get('age_hours', 'Unknown')} hours")
            logger.info(f"     Market Cap: ${token.get('market_cap', 0):.2f}")
            logger.info(f"     Volume 24h: ${token.get('volume_24h', 0):.2f}")
            logger.info(f"     Liquidity: ${token.get('liquidity', 0):.2f}")
    
    # Stage 2: Filtering phase
    logger.info("\nStage 2: Filtering Phase")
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
    
    logger.info("Rejection reasons:")
    for reason, count in sorted(filter_stats["rejection_reasons"].items(), key=lambda x: x[1], reverse=True):
        if count > 0:
            logger.info(f"  - {reason}: {count}")
    
    # Display filtered tokens
    if filtered_tokens:
        logger.info("\nTokens that passed filtering:")
        for i, token in enumerate(filtered_tokens[:3]):
            logger.info(f"  {i+1}. {token.get('symbol', 'Unknown')} - {token.get('address', 'No address')}")
            logger.info(f"     Market Cap: ${token.get('market_cap', 0):.2f}")
            logger.info(f"     Volume 24h: ${token.get('volume_24h', 0):.2f}")
            logger.info(f"     Liquidity: ${token.get('liquidity', 0):.2f}")
    
    # Stage 3: Security verification phase
    logger.info("\nStage 3: Security Verification Phase")
    
    if not filtered_tokens:
        logger.info("No tokens to verify (all were filtered out)")
        test_results["verification"]["tokens_input"] = 0
        test_results["verification"]["tokens_passed"] = 0
        test_results["verification"]["pass_rate"] = 0
        test_results["verification"]["time_taken"] = 0
    else:
        reset_verification_stats()
        verification_start = time.time()
        
        # Extract token addresses (limit to 5 for quick testing)
        token_addresses = [token["address"] for token in filtered_tokens[:5]]
        
        # Verify tokens
        verification_results = await verify_batch_tokens(token_addresses)
        verification_time = time.time() - verification_start
        
        # Count verified tokens
        verified_tokens = []
        for token in filtered_tokens[:5]:
            address = token["address"]
            if address in verification_results and verification_results[address]["passed"]:
                verified_tokens.append(token)
        
        # Get verification stats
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
        
        logger.info("Rejection reasons:")
        for reason, count in sorted(verification_stats["rejection_reasons"].items(), key=lambda x: x[1], reverse=True):
            if count > 0:
                logger.info(f"  - {reason}: {count}")
    
    # Complete test results
    test_duration = time.time() - test_start_time
    test_results["duration"] = test_duration
    
    # Display test summary
    logger.info("\nTest Summary:")
    logger.info(f"Total test time: {test_duration:.2f} seconds")
    logger.info(f"Discovery: {test_results['discovery']['tokens_found']} tokens found in {test_results['discovery']['time_taken']:.2f}s")
    logger.info(f"Filtering: {test_results['filtering']['tokens_passed']}/{test_results['filtering']['tokens_input']} passed ({test_results['filtering']['pass_rate']:.1f}%) in {test_results['filtering']['time_taken']:.2f}s")
    logger.info(f"Security: {test_results['verification']['tokens_passed']}/{test_results['verification']['tokens_input']} passed ({test_results['verification']['pass_rate']:.1f}%) in {test_results['verification']['time_taken']:.2f}s")
    logger.info("=" * 50)
    
    # Save test results
    result_file = f"test_results/quick_pipeline_test_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(result_file, "w") as f:
        json.dump(test_results, f, indent=2)
    logger.info(f"Test results saved to {result_file}")
    
    return test_results

if __name__ == "__main__":
    asyncio.run(run_test())