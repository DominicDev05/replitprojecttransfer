"""
10-Minute Pipeline Test

This script runs the token discovery pipeline for exactly 10 minutes,
then prints a comprehensive summary of the results.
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
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("pipeline_10min_test.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("pipeline_10min_test")

# Import pipeline components
from enhanced_dexscreener_discovery import discover_tokens
from token_filter import filter_tokens
from security_verification import verify_batch_tokens

# Make sure output directories exist
os.makedirs("test_results", exist_ok=True)

# Test metrics
metrics = {
    "start_time": datetime.now().isoformat(),
    "end_time": None,
    "duration_seconds": 0,
    "iterations_completed": 0,
    "discovery": {
        "total_tokens": 0,
        "tokens_per_minute": 0,
        "runtime_seconds": 0
    },
    "filtering": {
        "total_input": 0,
        "total_passed": 0,
        "pass_rate": 0,
        "rejection_reasons": {},
        "runtime_seconds": 0
    },
    "security": {
        "total_input": 0,
        "total_passed": 0, 
        "pass_rate": 0,
        "runtime_seconds": 0
    }
}

async def run_pipeline_iteration():
    """Run a single iteration of the pipeline"""
    iteration_start = time.time()
    
    # Stage 1: Discovery
    logger.info("Starting token discovery...")
    discovery_start = time.time()
    discovered_tokens = await discover_tokens(max_tokens=100, max_age_hours=48)
    discovery_time = time.time() - discovery_start
    
    logger.info(f"Discovery found {len(discovered_tokens)} tokens in {discovery_time:.2f}s")
    metrics["discovery"]["total_tokens"] += len(discovered_tokens)
    metrics["discovery"]["runtime_seconds"] += discovery_time
    
    # Stage 2: Filtering
    logger.info("Starting token filtering...")
    filter_start = time.time()
    filtered_tokens = filter_tokens(discovered_tokens)
    filter_time = time.time() - filter_start
    
    logger.info(f"Filtering: {len(filtered_tokens)}/{len(discovered_tokens)} tokens passed in {filter_time:.2f}s")
    metrics["filtering"]["total_input"] += len(discovered_tokens)
    metrics["filtering"]["total_passed"] += len(filtered_tokens)
    metrics["filtering"]["runtime_seconds"] += filter_time
    
    # Get rejection reasons
    from token_filter import get_filter_stats
    filter_stats = get_filter_stats()
    
    # Update rejection reasons
    for reason, count in filter_stats["rejection_reasons"].items():
        if reason not in metrics["filtering"]["rejection_reasons"]:
            metrics["filtering"]["rejection_reasons"][reason] = 0
        metrics["filtering"]["rejection_reasons"][reason] += count
    
    # Stage 3: Security Verification
    logger.info("Starting security verification...")
    security_start = time.time()
    
    if not filtered_tokens:
        logger.info("No tokens to verify security")
        security_time = 0
    else:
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
    
    metrics["security"]["runtime_seconds"] += security_time
    
    # Calculate iteration time
    iteration_time = time.time() - iteration_start
    logger.info(f"Iteration completed in {iteration_time:.2f}s")
    
    metrics["iterations_completed"] += 1
    
    return iteration_time

async def run_test(duration_minutes=10):
    """Run the pipeline test for the specified duration"""
    logger.info(f"Starting {duration_minutes}-minute pipeline test")
    logger.info("=" * 50)
    
    start_time = time.time()
    end_time = start_time + (duration_minutes * 60)
    
    while time.time() < end_time:
        remaining = end_time - time.time()
        logger.info(f"Time remaining: {remaining:.2f} seconds")
        
        # Run an iteration
        iteration_time = await run_pipeline_iteration()
        
        # If we still have time, wait a bit to avoid API rate limits
        if time.time() + 10 < end_time:  # If we have at least 10 seconds left
            wait_time = min(30, remaining / 2)  # Maximum 30s wait, or half the remaining time
            logger.info(f"Waiting {wait_time:.2f} seconds before next iteration...")
            await asyncio.sleep(wait_time)
        else:
            logger.info("Not enough time for another iteration")
            break
    
    # Calculate final metrics
    metrics["end_time"] = datetime.now().isoformat()
    metrics["duration_seconds"] = time.time() - start_time
    
    # Calculate rates
    if metrics["duration_seconds"] > 0:
        minutes_run = metrics["duration_seconds"] / 60
        metrics["discovery"]["tokens_per_minute"] = metrics["discovery"]["total_tokens"] / minutes_run
    
    if metrics["filtering"]["total_input"] > 0:
        metrics["filtering"]["pass_rate"] = metrics["filtering"]["total_passed"] / metrics["filtering"]["total_input"] * 100
    
    if metrics["security"]["total_input"] > 0:
        metrics["security"]["pass_rate"] = metrics["security"]["total_passed"] / metrics["security"]["total_input"] * 100
    
    # Save complete results
    with open("test_results/pipeline_10min_results.json", "w") as f:
        json.dump(metrics, f, indent=2)
    
    # Print summary
    logger.info("=" * 50)
    logger.info("TEST COMPLETED")
    logger.info("=" * 50)
    logger.info(f"Duration: {metrics['duration_seconds']:.2f} seconds")
    logger.info(f"Iterations completed: {metrics['iterations_completed']}")
    logger.info("")
    logger.info(f"Discovery: {metrics['discovery']['total_tokens']} tokens found")
    logger.info(f"  Rate: {metrics['discovery']['tokens_per_minute']:.2f} tokens/minute")
    logger.info(f"  Avg time: {metrics['discovery']['runtime_seconds'] / max(1, metrics['iterations_completed']):.2f}s per iteration")
    logger.info("")
    logger.info(f"Filtering: {metrics['filtering']['total_passed']}/{metrics['filtering']['total_input']} tokens passed ({metrics['filtering']['pass_rate']:.2f}%)")
    logger.info(f"  Avg time: {metrics['filtering']['runtime_seconds'] / max(1, metrics['iterations_completed']):.2f}s per iteration")
    logger.info("  Top rejection reasons:")
    for reason, count in sorted(metrics["filtering"]["rejection_reasons"].items(), key=lambda x: x[1], reverse=True)[:5]:
        if count > 0:
            logger.info(f"    - {reason}: {count}")
    logger.info("")
    logger.info(f"Security: {metrics['security']['total_passed']}/{metrics['security']['total_input']} tokens passed ({metrics['security']['pass_rate']:.2f}%)")
    logger.info(f"  Avg time: {metrics['security']['runtime_seconds'] / max(1, metrics['iterations_completed']):.2f}s per iteration")
    logger.info("=" * 50)
    
    return metrics

if __name__ == "__main__":
    asyncio.run(run_test(10))