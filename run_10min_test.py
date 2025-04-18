"""
10-Minute Pipeline Test

This script runs the memecoin discovery pipeline repeatedly for 10 minutes,
then provides a summary of the results.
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
        logging.FileHandler("test_10min.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("10min_test")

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

async def run_single_iteration():
    """Run a single iteration of the pipeline"""
    run_metrics = {
        "start_time": datetime.datetime.now().isoformat(),
        "end_time": None,
        "discovery": {},
        "filtering": {},
        "security": {}
    }
    
    try:
        # Stage 1: Discovery
        discovered_tokens = await run_discovery(max_tokens=100, max_age_hours=48)
        run_metrics["discovery"] = {
            "tokens_found": len(discovered_tokens),
            "elapsed_seconds": test_summary["discovery"]["avg_elapsed_seconds"]
        }
        
        # Stage 2: Filtering
        filtered_tokens = run_filtering(discovered_tokens)
        run_metrics["filtering"] = {
            "tokens_in": len(discovered_tokens),
            "tokens_out": len(filtered_tokens),
            "elapsed_seconds": test_summary["filtering"]["avg_elapsed_seconds"]
        }
        
        # Stage 3: Security Verification
        verified_tokens = await run_security_verification(filtered_tokens)
        run_metrics["security"] = {
            "tokens_in": len(filtered_tokens),
            "tokens_passed": len(verified_tokens),
            "tokens_failed": len(filtered_tokens) - len(verified_tokens),
            "elapsed_seconds": test_summary["security"]["avg_elapsed_seconds"]
        }
        
        # Update metrics for this run
        run_metrics["end_time"] = datetime.datetime.now().isoformat()
        
        return {
            "success": True,
            "metrics": run_metrics,
            "discovered": len(discovered_tokens),
            "filtered": len(filtered_tokens),
            "verified": len(verified_tokens)
        }
    
    except Exception as e:
        logger.error(f"Error in pipeline: {str(e)}", exc_info=True)
        test_summary["errors"].append(str(e))
        
        return {
            "success": False,
            "error": str(e)
        }

async def run_test(duration_minutes=10):
    """Run the test for specified duration"""
    logger.info(f"Starting 10-minute test ({duration_minutes} minutes)...")
    
    # Record start time
    start_time = time.time()
    test_summary["start_time"] = datetime.datetime.now().isoformat()
    
    # Lists to store metrics from each run
    discovery_tokens = []
    discovery_times = []
    filtering_in = []
    filtering_out = []
    filtering_times = []
    security_in = []
    security_passed = []
    security_failed = []
    security_times = []
    
    # Run iterations until time is up
    run_results = []
    run_number = 0
    
    while time.time() - start_time < duration_minutes * 60:
        run_number += 1
        logger.info(f"Starting run #{run_number}")
        
        # Track run start time
        run_start = time.time()
        
        # Run pipeline
        result = await run_single_iteration()
        run_results.append(result)
        
        if result["success"]:
            # Log success
            elapsed = time.time() - run_start
            logger.info(f"Run #{run_number} completed in {elapsed:.2f}s")
            logger.info(f"  Found: {result['discovered']} tokens")
            logger.info(f"  Filtered: {result['filtered']}/{result['discovered']} passed filtering")
            if result["filtered"] > 0:
                logger.info(f"  Verified: {result['verified']}/{result['filtered']} passed security")
            
            # Update tracking lists
            discovery_tokens.append(result["discovered"])
            discovery_times.append(result["metrics"]["discovery"]["elapsed_seconds"])
            
            filtering_in.append(result["discovered"])
            filtering_out.append(result["filtered"])
            filtering_times.append(result["metrics"]["filtering"]["elapsed_seconds"])
            
            security_in.append(result["filtered"])
            security_passed.append(result["verified"])
            security_failed.append(result["filtered"] - result["verified"])
            security_times.append(result["metrics"]["security"]["elapsed_seconds"])
            
            test_summary["runs_completed"] += 1
        else:
            # Log error
            logger.error(f"Run #{run_number} failed: {result['error']}")
    
    # Calculate end time and duration
    test_summary["end_time"] = datetime.datetime.now().isoformat()
    test_summary["duration_seconds"] = time.time() - start_time
    
    # Calculate aggregate metrics
    if test_summary["runs_completed"] > 0:
        # Discovery metrics
        test_summary["discovery"]["total_tokens"] = sum(discovery_tokens)
        test_summary["discovery"]["tokens_per_minute"] = (
            sum(discovery_tokens) / (test_summary["duration_seconds"] / 60)
        )
        test_summary["discovery"]["avg_elapsed_seconds"] = sum(discovery_times) / len(discovery_times) if discovery_times else 0
        
        # Filtering metrics
        test_summary["filtering"]["total_in"] = sum(filtering_in)
        test_summary["filtering"]["total_out"] = sum(filtering_out)
        test_summary["filtering"]["avg_pass_rate"] = (
            sum(filtering_out) / sum(filtering_in) * 100 if sum(filtering_in) > 0 else 0
        )
        test_summary["filtering"]["avg_elapsed_seconds"] = sum(filtering_times) / len(filtering_times) if filtering_times else 0
        
        # Combine rejection reasons from all runs
        for result in run_results:
            if result["success"] and "rejection_reasons" in result["metrics"]["filtering"]:
                for reason, count in result["metrics"]["filtering"]["rejection_reasons"].items():
                    if reason not in test_summary["filtering"]["rejection_reasons"]:
                        test_summary["filtering"]["rejection_reasons"][reason] = 0
                    test_summary["filtering"]["rejection_reasons"][reason] += count
        
        # Security metrics
        test_summary["security"]["total_in"] = sum(security_in)
        test_summary["security"]["total_passed"] = sum(security_passed)
        test_summary["security"]["total_failed"] = sum(security_failed)
        test_summary["security"]["avg_pass_rate"] = (
            sum(security_passed) / sum(security_in) * 100 if sum(security_in) > 0 else 0
        )
        test_summary["security"]["avg_elapsed_seconds"] = sum(security_times) / len(security_times) if security_times else 0
    
    # Save results
    try:
        with open("test_results/10min_test_summary.json", "w") as f:
            json.dump(test_summary, f, indent=2)
        logger.info("Saved test summary to test_results/10min_test_summary.json")
        
        with open("test_results/10min_test_runs.json", "w") as f:
            json.dump(run_results, f, indent=2)
        logger.info("Saved run results to test_results/10min_test_runs.json")
    except Exception as e:
        logger.error(f"Error saving test results: {str(e)}")
    
    # Print summary
    print("\n==========================================")
    print("10-MINUTE TEST SUMMARY")
    print("==========================================")
    print(f"Test duration: {test_summary['duration_seconds']:.2f} seconds")
    print(f"Runs completed: {test_summary['runs_completed']}")
    print()
    
    if test_summary["runs_completed"] > 0:
        print(f"Discovery: {test_summary['discovery']['total_tokens']} total tokens found")
        print(f"  Rate: {test_summary['discovery']['tokens_per_minute']:.1f} tokens/minute")
        print(f"  Avg time: {test_summary['discovery']['avg_elapsed_seconds']:.2f} seconds")
        print()
        print(f"Filtering: {test_summary['filtering']['total_out']}/{test_summary['filtering']['total_in']} tokens passed ({test_summary['filtering']['avg_pass_rate']:.1f}%)")
        print(f"  Avg time: {test_summary['filtering']['avg_elapsed_seconds']:.2f} seconds")
        
        print("  Top rejection reasons:")
        for reason, count in sorted(test_summary["filtering"]["rejection_reasons"].items(), key=lambda x: x[1], reverse=True)[:5]:
            if count > 0:
                print(f"    - {reason}: {count}")
        
        print()
        print(f"Security: {test_summary['security']['total_passed']}/{test_summary['security']['total_in']} tokens passed ({test_summary['security']['avg_pass_rate']:.1f}%)")
        print(f"  Avg time: {test_summary['security']['avg_elapsed_seconds']:.2f} seconds")
        
    if test_summary["errors"]:
        print("\nErrors encountered:")
        for error in test_summary["errors"][:5]:  # Show first 5 errors
            print(f"  - {error}")
        if len(test_summary["errors"]) > 5:
            print(f"  - ...and {len(test_summary['errors']) - 5} more")
    
    print("==========================================")
    
    return test_summary

if __name__ == "__main__":
    asyncio.run(run_test(10))  # Run for 10 minutes