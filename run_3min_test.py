"""
3-Minute Pipeline Test

This script runs the token discovery pipeline for 3 minutes to test performance.
"""

import asyncio
import time
import logging
import json
import os
from datetime import datetime

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("test_3min")

# Import pipeline functions
from enhanced_dexscreener_discovery import discover_tokens
from token_filter import filter_tokens
from security_verification import verify_batch_tokens

async def run_full_pipeline_test(duration_minutes=3):
    """Run the pipeline test for the specified duration"""
    
    # Initialize metrics
    metrics = {
        "start_time": datetime.now().isoformat(),
        "end_time": None,
        "duration_seconds": 0,
        "runs_completed": 0,
        "discovery": {
            "total_tokens": 0,
            "tokens_per_minute": 0,
        },
        "filtering": {
            "total_input": 0,
            "total_passed": 0,
            "pass_rate": 0,
            "rejection_reasons": {}
        },
        "security": {
            "total_input": 0,
            "total_passed": 0,
            "pass_rate": 0,
        }
    }
    
    # Create results directory
    os.makedirs("test_results", exist_ok=True)
    
    logger.info(f"Starting {duration_minutes}-minute pipeline test...")
    start_time = time.time()
    run_count = 0
    
    # Run until time is up
    while time.time() - start_time < duration_minutes * 60:
        run_count += 1
        logger.info(f"Starting run #{run_count}")
        
        # Stage 1: Discovery
        logger.info("Stage 1: Token Discovery")
        discovery_start = time.time()
        discovered_tokens = await discover_tokens(max_tokens=100, max_age_hours=48)
        discovery_time = time.time() - discovery_start
        
        logger.info(f"Found {len(discovered_tokens)} tokens in {discovery_time:.2f}s")
        metrics["discovery"]["total_tokens"] += len(discovered_tokens)
        
        # Stage 2: Filtering
        logger.info("Stage 2: Token Filtering")
        filter_start = time.time()
        filtered_tokens = filter_tokens(discovered_tokens)
        filter_time = time.time() - filter_start
        
        logger.info(f"Filtered: {len(filtered_tokens)}/{len(discovered_tokens)} tokens passed in {filter_time:.2f}s")
        metrics["filtering"]["total_input"] += len(discovered_tokens)
        metrics["filtering"]["total_passed"] += len(filtered_tokens)
        
        # Get rejection reasons
        from token_filter import get_filter_stats
        stats = get_filter_stats()
        
        # Update rejection counts
        for reason, count in stats["rejection_reasons"].items():
            if reason not in metrics["filtering"]["rejection_reasons"]:
                metrics["filtering"]["rejection_reasons"][reason] = 0
            metrics["filtering"]["rejection_reasons"][reason] += count
        
        # Stage 3: Security Verification
        if not filtered_tokens:
            logger.info("Stage 3: Security Verification (skipped - no tokens)")
        else:
            logger.info("Stage 3: Security Verification")
            security_start = time.time()
            
            # Extract token addresses
            token_addresses = [token["address"] for token in filtered_tokens]
            
            # Run verification
            verification_results = await verify_batch_tokens(token_addresses)
            security_time = time.time() - security_start
            
            # Count passed tokens
            passed_tokens = 0
            for token in filtered_tokens:
                address = token["address"]
                if address in verification_results and verification_results[address]["passed"]:
                    passed_tokens += 1
            
            logger.info(f"Security: {passed_tokens}/{len(filtered_tokens)} tokens passed in {security_time:.2f}s")
            metrics["security"]["total_input"] += len(filtered_tokens)
            metrics["security"]["total_passed"] += passed_tokens
        
        metrics["runs_completed"] += 1
        
        # Save intermediate results
        elapsed = time.time() - start_time
        remaining = duration_minutes * 60 - elapsed
        logger.info(f"Run #{run_count} completed. Time elapsed: {elapsed:.2f}s. Time remaining: {remaining:.2f}s")
        
        # Save current metrics
        metrics["duration_seconds"] = elapsed
        
        try:
            with open("test_results/pipeline_3min_metrics.json", "w") as f:
                json.dump(metrics, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving metrics: {str(e)}")
    
    # Calculate final metrics
    metrics["end_time"] = datetime.now().isoformat()
    metrics["duration_seconds"] = time.time() - start_time
    
    # Calculate rates
    if metrics["duration_seconds"] > 0:
        metrics["discovery"]["tokens_per_minute"] = metrics["discovery"]["total_tokens"] / (metrics["duration_seconds"] / 60)
    
    if metrics["filtering"]["total_input"] > 0:
        metrics["filtering"]["pass_rate"] = metrics["filtering"]["total_passed"] / metrics["filtering"]["total_input"] * 100
    
    if metrics["security"]["total_input"] > 0:
        metrics["security"]["pass_rate"] = metrics["security"]["total_passed"] / metrics["security"]["total_input"] * 100
    
    # Save final metrics
    try:
        with open("test_results/pipeline_3min_metrics.json", "w") as f:
            json.dump(metrics, f, indent=2)
    except Exception as e:
        logger.error(f"Error saving metrics: {str(e)}")
    
    # Print summary
    logger.info("\n" + "="*50)
    logger.info("TEST SUMMARY")
    logger.info("="*50)
    logger.info(f"Test duration: {metrics['duration_seconds']:.2f} seconds")
    logger.info(f"Completed runs: {metrics['runs_completed']}")
    logger.info("")
    logger.info(f"Discovery total: {metrics['discovery']['total_tokens']} tokens")
    logger.info(f"  Rate: {metrics['discovery']['tokens_per_minute']:.1f} tokens/minute")
    logger.info("")
    logger.info(f"Filtering: {metrics['filtering']['total_passed']}/{metrics['filtering']['total_input']} tokens passed ({metrics['filtering']['pass_rate']:.1f}%)")
    logger.info("  Top rejection reasons:")
    for reason, count in sorted(metrics["filtering"]["rejection_reasons"].items(), key=lambda x: x[1], reverse=True)[:5]:
        if count > 0:
            logger.info(f"    - {reason}: {count}")
    logger.info("")
    logger.info(f"Security: {metrics['security']['total_passed']}/{metrics['security']['total_input']} tokens passed ({metrics['security']['pass_rate']:.1f}%)")
    logger.info("="*50)
    
    return metrics

if __name__ == "__main__":
    asyncio.run(run_full_pipeline_test(3))