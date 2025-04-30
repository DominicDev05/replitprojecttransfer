"""
Test Improved Token Discovery

This script tests our improved token discovery system to verify it properly discovers new tokens
with each run and doesn't rediscover the same tokens repeatedly.
"""

import os
import json
import asyncio
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("discovery_test")

# Import our improved discovery system
from improved_token_discovery import ImprovedTokenDiscovery, test_discovery

async def run_multiple_discovery_tests(num_runs=3, tokens_per_run=10):
    """
    Run multiple token discovery tests and analyze the results
    
    Parameters:
        num_runs: Number of discovery runs to perform
        tokens_per_run: Maximum tokens to discover per run
    """
    logger.info(f"Starting {num_runs} discovery test runs with {tokens_per_run} tokens per run")
    
    # Track discovery results across runs
    all_token_addresses = set()
    run_results = []
    
    # Create data directory if it doesn't exist
    os.makedirs("data", exist_ok=True)
    
    # Run discovery multiple times
    for i in range(num_runs):
        logger.info(f"\n===== Discovery Run {i+1}/{num_runs} =====")
        
        # Create discovery system for this run
        discovery = ImprovedTokenDiscovery()
        
        # Run discovery
        start_time = datetime.now()
        new_tokens = await discovery.discover_tokens(max_tokens=tokens_per_run)
        end_time = datetime.now()
        
        # Gather addresses from this run
        run_addresses = set(token.get('address') for token in new_tokens)
        
        # Calculate overlap with previous runs
        overlap = run_addresses.intersection(all_token_addresses)
        new_addresses = run_addresses - all_token_addresses
        
        # Update total address set
        all_token_addresses.update(run_addresses)
        
        # Record run statistics
        run_stats = {
            "run_number": i+1,
            "tokens_found": len(new_tokens),
            "unique_tokens": len(new_addresses),
            "overlap_tokens": len(overlap),
            "elapsed_seconds": (end_time - start_time).total_seconds(),
            "timestamp": datetime.now().isoformat()
        }
        run_results.append(run_stats)
        
        # Display run summary
        logger.info(f"Run {i+1} Summary:")
        logger.info(f"- Total tokens found: {len(new_tokens)}")
        logger.info(f"- New unique tokens: {len(new_addresses)}")
        logger.info(f"- Overlapping tokens: {len(overlap)}")
        logger.info(f"- Elapsed time: {run_stats['elapsed_seconds']:.2f} seconds")
        
        # Display a few example tokens
        if new_tokens:
            logger.info("\nExample tokens from this run:")
            for i, token in enumerate(new_tokens[:3]):
                logger.info(f"[{i+1}] {token.get('name')} ({token.get('symbol')})")
                logger.info(f"    Address: {token.get('address')}")
                logger.info(f"    Price: {token.get('price')}, Market Cap: {token.get('fdv')}")
        
        # Add a delay between runs to avoid API rate limits
        if i < num_runs - 1:
            delay = 5
            logger.info(f"Waiting {delay} seconds before next run...")
            await asyncio.sleep(delay)
    
    # Generate final report
    logger.info("\n===== Final Report =====")
    logger.info(f"Completed {num_runs} discovery runs")
    logger.info(f"Total unique tokens found: {len(all_token_addresses)}")
    
    # Calculate average new tokens per run (excluding first run)
    if num_runs > 1:
        avg_new_tokens = sum(run["unique_tokens"] for run in run_results[1:]) / (num_runs - 1)
        logger.info(f"Average new tokens per run (excluding first run): {avg_new_tokens:.2f}")
    
    # Save report
    report = {
        "timestamp": datetime.now().isoformat(),
        "total_runs": num_runs,
        "total_unique_tokens": len(all_token_addresses),
        "run_results": run_results
    }
    
    report_path = "data/discovery_test_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    
    logger.info(f"Test report saved to {report_path}")
    
    return report

async def main():
    """Main entry point"""
    # Run multiple discovery tests
    await run_multiple_discovery_tests(num_runs=3, tokens_per_run=10)

if __name__ == "__main__":
    asyncio.run(main())