"""
Quick Pipeline Test

This script runs the memecoin discovery pipeline for a short duration to test functionality.
"""

import asyncio
import time
import datetime
import logging
import json
import os

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[
        logging.FileHandler("quick_test.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("quick_test")

# Import pipeline functions
from run_discovery_pipeline import run_discovery, run_filtering, run_security_verification

# Make sure data directory exists
os.makedirs("test_results", exist_ok=True)

# Test summary
test_summary = {
    "start_time": None,
    "end_time": None,
    "duration_seconds": 0,
    "runs_completed": 0,
    "discovery": {
        "total_tokens": 0,
        "tokens_per_minute": 0,
        "avg_elapsed_seconds": 0
    },
    "filtering": {
        "total_in": 0,
        "total_out": 0,
        "avg_pass_rate": 0,
        "avg_elapsed_seconds": 0,
        "rejection_reasons": {}
    },
    "security": {
        "total_in": 0,
        "total_passed": 0,
        "total_failed": 0,
        "avg_pass_rate": 0, 
        "avg_elapsed_seconds": 0
    },
    "errors": []
}

async def run_one_iteration():
    """Run one iteration of the pipeline and provide detailed logs"""
    logger.info("Starting quick test...")
    
    # Record start time
    start_time = time.time()
    test_summary["start_time"] = datetime.datetime.now().isoformat()
    
    logger.info("STAGE 1: Token Discovery")
    discovery_start = time.time()
    try:
        discovered_tokens = await run_discovery(max_tokens=100, max_age_hours=48)
        discovery_time = time.time() - discovery_start
        logger.info(f"Discovery completed in {discovery_time:.2f}s - Found {len(discovered_tokens)} tokens")
        
        # Log some sample tokens
        if discovered_tokens:
            logger.info("Sample tokens found:")
            for i, token in enumerate(discovered_tokens[:3]):
                logger.info(f"  {i+1}. {token.get('symbol', 'Unknown')} - {token.get('address', 'No address')}")
                logger.info(f"     Age: {token.get('age_hours', 'Unknown')} hours")
                logger.info(f"     Market Cap: ${token.get('market_cap', 0):,.2f}")
                logger.info(f"     Liquidity: ${token.get('liquidity', 0):,.2f}")
        
        test_summary["discovery"]["total_tokens"] = len(discovered_tokens)
        test_summary["discovery"]["avg_elapsed_seconds"] = discovery_time
        test_summary["discovery"]["tokens_per_minute"] = len(discovered_tokens) / (discovery_time / 60) if discovery_time > 0 else 0
    except Exception as e:
        logger.error(f"Error in discovery stage: {str(e)}", exc_info=True)
        test_summary["errors"].append(f"Discovery error: {str(e)}")
        return
    
    logger.info("\nSTAGE 2: Token Filtering")
    filtering_start = time.time()
    try:
        filtered_tokens = run_filtering(discovered_tokens)
        filtering_time = time.time() - filtering_start
        pass_rate = len(filtered_tokens) / len(discovered_tokens) * 100 if discovered_tokens else 0
        logger.info(f"Filtering completed in {filtering_time:.2f}s - {len(filtered_tokens)}/{len(discovered_tokens)} passed ({pass_rate:.1f}%)")
        
        # Get filter stats
        from token_filter import get_filter_stats
        stats = get_filter_stats()
        
        # Log rejection reasons
        if stats["rejection_reasons"]:
            logger.info("Rejection reasons:")
            for reason, count in sorted(stats["rejection_reasons"].items(), key=lambda x: x[1], reverse=True):
                if count > 0:
                    logger.info(f"  - {reason}: {count}")
        
        # Log some sample filtered tokens
        if filtered_tokens:
            logger.info("Sample filtered tokens:")
            for i, token in enumerate(filtered_tokens[:3]):
                logger.info(f"  {i+1}. {token.get('symbol', 'Unknown')} - {token.get('address', 'No address')}")
                logger.info(f"     Age: {token.get('age_hours', 'Unknown')} hours")
                logger.info(f"     Market Cap: ${token.get('market_cap', 0):,.2f}")
                logger.info(f"     Liquidity: ${token.get('liquidity', 0):,.2f}")
        
        test_summary["filtering"]["total_in"] = len(discovered_tokens)
        test_summary["filtering"]["total_out"] = len(filtered_tokens)
        test_summary["filtering"]["avg_elapsed_seconds"] = filtering_time
        test_summary["filtering"]["avg_pass_rate"] = pass_rate
        test_summary["filtering"]["rejection_reasons"] = stats["rejection_reasons"]
    except Exception as e:
        logger.error(f"Error in filtering stage: {str(e)}", exc_info=True)
        test_summary["errors"].append(f"Filtering error: {str(e)}")
        return
    
    logger.info("\nSTAGE 3: Security Verification")
    security_start = time.time()
    try:
        verified_tokens = await run_security_verification(filtered_tokens)
        security_time = time.time() - security_start
        security_pass_rate = len(verified_tokens) / len(filtered_tokens) * 100 if filtered_tokens else 0
        logger.info(f"Security verification completed in {security_time:.2f}s - {len(verified_tokens)}/{len(filtered_tokens)} passed ({security_pass_rate:.1f}%)")
        
        # Log some sample verified tokens
        if verified_tokens:
            logger.info("Sample verified tokens:")
            for i, token in enumerate(verified_tokens[:3]):
                logger.info(f"  {i+1}. {token.get('symbol', 'Unknown')} - {token.get('address', 'No address')}")
                logger.info(f"     Age: {token.get('age_hours', 'Unknown')} hours")
                logger.info(f"     Market Cap: ${token.get('market_cap', 0):,.2f}")
                logger.info(f"     Security Score: {token.get('security_score', 0)}")
                logger.info(f"     Mint Disabled: {token.get('mint_disabled', False)}")
        
        test_summary["security"]["total_in"] = len(filtered_tokens)
        test_summary["security"]["total_passed"] = len(verified_tokens)
        test_summary["security"]["total_failed"] = len(filtered_tokens) - len(verified_tokens)
        test_summary["security"]["avg_elapsed_seconds"] = security_time
        test_summary["security"]["avg_pass_rate"] = security_pass_rate
    except Exception as e:
        logger.error(f"Error in security verification stage: {str(e)}", exc_info=True)
        test_summary["errors"].append(f"Security verification error: {str(e)}")
        return
    
    # Record overall stats
    test_summary["end_time"] = datetime.datetime.now().isoformat()
    test_summary["duration_seconds"] = time.time() - start_time
    test_summary["runs_completed"] = 1
    
    # Save results
    try:
        with open("test_results/quick_test_summary.json", "w") as f:
            json.dump(test_summary, f, indent=2)
        logger.info("Saved test summary to test_results/quick_test_summary.json")
    except Exception as e:
        logger.error(f"Error saving test results: {str(e)}")
    
    # Print summary
    print("\n==========================================")
    print("QUICK TEST SUMMARY")
    print("==========================================")
    print(f"Test duration: {test_summary['duration_seconds']:.2f} seconds")
    print()
    print(f"Discovery: {test_summary['discovery']['total_tokens']} tokens found")
    print(f"  Rate: {test_summary['discovery']['tokens_per_minute']:.1f} tokens/minute")
    print(f"  Time: {test_summary['discovery']['avg_elapsed_seconds']:.2f} seconds")
    print()
    print(f"Filtering: {test_summary['filtering']['total_out']}/{test_summary['filtering']['total_in']} tokens passed ({test_summary['filtering']['avg_pass_rate']:.1f}%)")
    print(f"  Time: {test_summary['filtering']['avg_elapsed_seconds']:.2f} seconds")
    
    print("  Top rejection reasons:")
    for reason, count in sorted(test_summary["filtering"]["rejection_reasons"].items(), key=lambda x: x[1], reverse=True)[:5]:
        if count > 0:
            print(f"    - {reason}: {count}")
    
    print()
    print(f"Security: {test_summary['security']['total_passed']}/{test_summary['security']['total_in']} tokens passed ({test_summary['security']['avg_pass_rate']:.1f}%)")
    print(f"  Time: {test_summary['security']['avg_elapsed_seconds']:.2f} seconds")
    
    if test_summary["errors"]:
        print("\nErrors encountered:")
        for error in test_summary["errors"]:
            print(f"  - {error}")
    
    print("==========================================")
    
    return test_summary

if __name__ == "__main__":
    asyncio.run(run_one_iteration())