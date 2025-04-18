"""
10-Minute Pipeline Test with Background Process

This script runs the token discovery pipeline for a full 10 minutes and
provides detailed performance metrics.
"""

import asyncio
import time
import datetime
import logging
import json
import os
import sys
import signal
from threading import Thread
from queue import Queue, Empty

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[
        logging.FileHandler("pipeline_10min_test.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("pipeline_test")

# Import pipeline modules
from enhanced_dexscreener_discovery import discover_tokens
from token_filter import filter_tokens, get_filter_stats
from security_verification import verify_batch_tokens

# Create data directory
os.makedirs("test_results", exist_ok=True)

# Test summary metrics
test_metrics = {
    "start_time": None,
    "end_time": None,
    "total_runtime_seconds": 0,
    "discovery": {
        "total_tokens_found": 0,
        "tokens_per_minute": 0,
        "avg_runtime_seconds": 0,
        "runs_completed": 0,
        "errors": 0
    },
    "filtering": {
        "total_input_tokens": 0,
        "total_passed_tokens": 0,
        "avg_pass_rate": 0,
        "avg_runtime_seconds": 0,
        "rejection_reasons": {}
    },
    "security": {
        "total_input_tokens": 0,
        "total_passed_tokens": 0,
        "total_failed_tokens": 0,
        "avg_pass_rate": 0,
        "avg_runtime_seconds": 0,
        "security_issues": {}
    },
    "runs": []
}

async def run_pipeline_iteration():
    """Run a single iteration of the pipeline and record metrics"""
    run_metrics = {
        "run_id": len(test_metrics["runs"]) + 1,
        "start_time": datetime.datetime.now().isoformat(),
        "end_time": None,
        "discovery": {
            "tokens_found": 0,
            "runtime_seconds": 0,
            "error": None
        },
        "filtering": {
            "input_tokens": 0,
            "passed_tokens": 0,
            "rejected_tokens": 0,
            "pass_rate": 0,
            "runtime_seconds": 0, 
            "rejection_reasons": {}
        },
        "security": {
            "input_tokens": 0,
            "passed_tokens": 0,
            "failed_tokens": 0,
            "pass_rate": 0,
            "runtime_seconds": 0
        }
    }
    
    # Stage 1: Discovery
    logger.info(f"Run #{run_metrics['run_id']} - Starting token discovery")
    stage_start = time.time()
    try:
        discovered_tokens = await discover_tokens(max_tokens=100, max_age_hours=48)
        runtime = time.time() - stage_start
        
        run_metrics["discovery"]["tokens_found"] = len(discovered_tokens)
        run_metrics["discovery"]["runtime_seconds"] = runtime
        
        logger.info(f"Run #{run_metrics['run_id']} - Discovery completed: Found {len(discovered_tokens)} tokens in {runtime:.2f}s")
        
        # Update global metrics
        test_metrics["discovery"]["total_tokens_found"] += len(discovered_tokens)
        test_metrics["discovery"]["runs_completed"] += 1
    except Exception as e:
        logger.error(f"Run #{run_metrics['run_id']} - Error in discovery stage: {str(e)}", exc_info=True)
        run_metrics["discovery"]["error"] = str(e)
        test_metrics["discovery"]["errors"] += 1
        return run_metrics
    
    # Stage 2: Filtering
    logger.info(f"Run #{run_metrics['run_id']} - Starting token filtering with {len(discovered_tokens)} tokens")
    stage_start = time.time()
    try:
        filtered_tokens = filter_tokens(discovered_tokens)
        runtime = time.time() - stage_start
        
        # Get rejection stats
        filter_stats = get_filter_stats()
        pass_rate = len(filtered_tokens) / len(discovered_tokens) * 100 if discovered_tokens else 0
        
        run_metrics["filtering"]["input_tokens"] = len(discovered_tokens)
        run_metrics["filtering"]["passed_tokens"] = len(filtered_tokens)
        run_metrics["filtering"]["rejected_tokens"] = len(discovered_tokens) - len(filtered_tokens)
        run_metrics["filtering"]["pass_rate"] = pass_rate
        run_metrics["filtering"]["runtime_seconds"] = runtime
        run_metrics["filtering"]["rejection_reasons"] = filter_stats["rejection_reasons"]
        
        logger.info(f"Run #{run_metrics['run_id']} - Filtering completed: {len(filtered_tokens)}/{len(discovered_tokens)} passed ({pass_rate:.1f}%) in {runtime:.2f}s")
        
        # Update global metrics
        test_metrics["filtering"]["total_input_tokens"] += len(discovered_tokens)
        test_metrics["filtering"]["total_passed_tokens"] += len(filtered_tokens)
        
        # Combine rejection reasons
        for reason, count in filter_stats["rejection_reasons"].items():
            if reason not in test_metrics["filtering"]["rejection_reasons"]:
                test_metrics["filtering"]["rejection_reasons"][reason] = 0
            test_metrics["filtering"]["rejection_reasons"][reason] += count
    except Exception as e:
        logger.error(f"Run #{run_metrics['run_id']} - Error in filtering stage: {str(e)}", exc_info=True)
        run_metrics["filtering"]["error"] = str(e)
        return run_metrics
    
    # Stage 3: Security Verification
    if not filtered_tokens:
        logger.info(f"Run #{run_metrics['run_id']} - Skipping security verification (no tokens to verify)")
        run_metrics["security"]["input_tokens"] = 0
        run_metrics["security"]["passed_tokens"] = 0
        run_metrics["security"]["failed_tokens"] = 0
        run_metrics["security"]["pass_rate"] = 0
        run_metrics["security"]["runtime_seconds"] = 0
    else:
        logger.info(f"Run #{run_metrics['run_id']} - Starting security verification with {len(filtered_tokens)} tokens")
        stage_start = time.time()
        try:
            # Extract token addresses
            token_addresses = [token["address"] for token in filtered_tokens]
            
            # Run security checks
            verification_results = await verify_batch_tokens(token_addresses)
            runtime = time.time() - stage_start
            
            # Count passed/failed tokens
            passed_tokens = 0
            failed_tokens = 0
            
            for token in filtered_tokens:
                address = token["address"]
                if address in verification_results and verification_results[address]["passed"]:
                    passed_tokens += 1
                else:
                    failed_tokens += 1
            
            pass_rate = passed_tokens / len(filtered_tokens) * 100 if filtered_tokens else 0
            
            run_metrics["security"]["input_tokens"] = len(filtered_tokens)
            run_metrics["security"]["passed_tokens"] = passed_tokens
            run_metrics["security"]["failed_tokens"] = failed_tokens
            run_metrics["security"]["pass_rate"] = pass_rate
            run_metrics["security"]["runtime_seconds"] = runtime
            
            logger.info(f"Run #{run_metrics['run_id']} - Security verification completed: {passed_tokens}/{len(filtered_tokens)} passed ({pass_rate:.1f}%) in {runtime:.2f}s")
            
            # Update global metrics
            test_metrics["security"]["total_input_tokens"] += len(filtered_tokens)
            test_metrics["security"]["total_passed_tokens"] += passed_tokens
            test_metrics["security"]["total_failed_tokens"] += failed_tokens
            
            # Extract and count security issues
            for address, result in verification_results.items():
                if not result["passed"]:
                    for issue in result["issues"]:
                        if issue not in test_metrics["security"]["security_issues"]:
                            test_metrics["security"]["security_issues"][issue] = 0
                        test_metrics["security"]["security_issues"][issue] += 1
        except Exception as e:
            logger.error(f"Run #{run_metrics['run_id']} - Error in security verification stage: {str(e)}", exc_info=True)
            run_metrics["security"]["error"] = str(e)
            return run_metrics
    
    run_metrics["end_time"] = datetime.datetime.now().isoformat()
    return run_metrics

async def run_test(duration_seconds=600):
    """Run the pipeline test for specified duration"""
    global test_metrics
    
    logger.info(f"Starting pipeline test for {duration_seconds} seconds (10 minutes)")
    test_metrics["start_time"] = datetime.datetime.now().isoformat()
    
    start_time = time.time()
    run_count = 0
    
    # Run until time is up
    while time.time() - start_time < duration_seconds:
        run_count += 1
        
        # Run one iteration
        logger.info(f"Starting pipeline run #{run_count}")
        run_metrics = await run_pipeline_iteration()
        
        # Add to runs list
        test_metrics["runs"].append(run_metrics)
        
        # Save intermediate results
        try:
            with open("test_results/pipeline_10min_metrics_partial.json", "w") as f:
                json.dump(test_metrics, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving intermediate results: {str(e)}")
        
        # Check if we're still within time limit
        elapsed = time.time() - start_time
        remaining = duration_seconds - elapsed
        
        if remaining <= 0:
            break
            
        logger.info(f"Run #{run_count} completed. Time elapsed: {elapsed:.2f}s. Time remaining: {remaining:.2f}s")
    
    # Calculate final metrics
    test_metrics["end_time"] = datetime.datetime.now().isoformat()
    test_metrics["total_runtime_seconds"] = time.time() - start_time
    
    # Discovery averages
    if test_metrics["discovery"]["runs_completed"] > 0:
        test_metrics["discovery"]["avg_runtime_seconds"] = sum(run["discovery"]["runtime_seconds"] 
                                                               for run in test_metrics["runs"] 
                                                               if run["discovery"]["error"] is None) / test_metrics["discovery"]["runs_completed"]
        
        test_metrics["discovery"]["tokens_per_minute"] = test_metrics["discovery"]["total_tokens_found"] / (test_metrics["total_runtime_seconds"] / 60)
    
    # Filtering averages
    if test_metrics["filtering"]["total_input_tokens"] > 0:
        test_metrics["filtering"]["avg_pass_rate"] = test_metrics["filtering"]["total_passed_tokens"] / test_metrics["filtering"]["total_input_tokens"] * 100
        test_metrics["filtering"]["avg_runtime_seconds"] = sum(run["filtering"]["runtime_seconds"] 
                                                              for run in test_metrics["runs"] 
                                                              if "error" not in run["filtering"]) / len(test_metrics["runs"])
    
    # Security averages
    if test_metrics["security"]["total_input_tokens"] > 0:
        test_metrics["security"]["avg_pass_rate"] = test_metrics["security"]["total_passed_tokens"] / test_metrics["security"]["total_input_tokens"] * 100
        test_metrics["security"]["avg_runtime_seconds"] = sum(run["security"]["runtime_seconds"] 
                                                             for run in test_metrics["runs"] 
                                                             if "error" not in run["security"]) / len(test_metrics["runs"])
    
    # Save final metrics
    try:
        with open("test_results/pipeline_10min_metrics.json", "w") as f:
            json.dump(test_metrics, f, indent=2)
        logger.info("Saved final metrics to test_results/pipeline_10min_metrics.json")
    except Exception as e:
        logger.error(f"Error saving final metrics: {str(e)}")
    
    # Print summary
    logger.info("")
    logger.info("=" * 50)
    logger.info("10-MINUTE PIPELINE TEST RESULTS")
    logger.info("=" * 50)
    logger.info(f"Test duration: {test_metrics['total_runtime_seconds']:.2f} seconds")
    logger.info(f"Completed runs: {len(test_metrics['runs'])}")
    logger.info("")
    logger.info("Discovery:")
    logger.info(f"  Total tokens found: {test_metrics['discovery']['total_tokens_found']}")
    logger.info(f"  Rate: {test_metrics['discovery']['tokens_per_minute']:.1f} tokens/minute")
    logger.info(f"  Avg runtime: {test_metrics['discovery']['avg_runtime_seconds']:.2f} seconds")
    logger.info(f"  Errors: {test_metrics['discovery']['errors']}")
    logger.info("")
    logger.info("Filtering:")
    logger.info(f"  {test_metrics['filtering']['total_passed_tokens']}/{test_metrics['filtering']['total_input_tokens']} tokens passed ({test_metrics['filtering']['avg_pass_rate']:.1f}%)")
    logger.info(f"  Avg runtime: {test_metrics['filtering']['avg_runtime_seconds']:.2f} seconds")
    logger.info("  Top rejection reasons:")
    for reason, count in sorted(test_metrics["filtering"]["rejection_reasons"].items(), key=lambda x: x[1], reverse=True)[:5]:
        if count > 0:
            logger.info(f"    - {reason}: {count}")
    logger.info("")
    logger.info("Security Verification:")
    logger.info(f"  {test_metrics['security']['total_passed_tokens']}/{test_metrics['security']['total_input_tokens']} tokens passed ({test_metrics['security']['avg_pass_rate']:.1f}%)")
    logger.info(f"  Avg runtime: {test_metrics['security']['avg_runtime_seconds']:.2f} seconds")
    logger.info("  Top security issues:")
    for issue, count in sorted(test_metrics["security"]["security_issues"].items(), key=lambda x: x[1], reverse=True)[:5]:
        if count > 0:
            logger.info(f"    - {issue}: {count}")
    logger.info("=" * 50)
    
    # Print per-run details
    logger.info("")
    logger.info("INDIVIDUAL RUN RESULTS")
    logger.info("=" * 50)
    for run in test_metrics["runs"]:
        run_id = run["run_id"]
        logger.info(f"Run #{run_id}:")
        if run["discovery"]["error"] is not None:
            logger.info(f"  Discovery: ERROR - {run['discovery']['error']}")
        else:
            logger.info(f"  Discovery: {run['discovery']['tokens_found']} tokens in {run['discovery']['runtime_seconds']:.2f}s")
        
        if "error" in run["filtering"]:
            logger.info(f"  Filtering: ERROR - {run['filtering']['error']}")
        else:
            logger.info(f"  Filtering: {run['filtering']['passed_tokens']}/{run['filtering']['input_tokens']} passed ({run['filtering']['pass_rate']:.1f}%) in {run['filtering']['runtime_seconds']:.2f}s")
        
        if "error" in run["security"]:
            logger.info(f"  Security: ERROR - {run['security']['error']}")
        else:
            logger.info(f"  Security: {run['security']['passed_tokens']}/{run['security']['input_tokens']} passed ({run['security']['pass_rate']:.1f}%) in {run['security']['runtime_seconds']:.2f}s")
        
        logger.info("")
    
    logger.info("=" * 50)
    logger.info("Test completed.")
    logger.info("=" * 50)
    
    return test_metrics

def run_test_in_background():
    """Run the test in a separate process that won't be affected by the timeout"""
    os.system(f"nohup python -c \"import asyncio; from run_10min_pipeline_test import run_test; asyncio.run(run_test(600))\" > test_output.log 2>&1 &")
    print("10-minute test started in background. Check pipeline_10min_test.log for progress.")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--background":
        run_test_in_background()
    else:
        asyncio.run(run_test(600))  # Run for 10 minutes (600 seconds)