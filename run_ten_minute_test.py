#!/usr/bin/env python3
"""
Ten-Minute Pipeline Test

This script runs the token discovery pipeline for ten minutes and collects metrics.
"""

import os
import time
import logging
import json
import asyncio
import signal
import sys
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("ten_minute_test.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("ten_minute_test")

# Import pipeline components
try:
    from enhanced_dexscreener_discovery import discover_tokens
    from token_filter import filter_tokens
    from security_verification import verify_batch_tokens
    from social_verification import verify_batch_social_signals
    logger.info("Successfully imported all pipeline components")
except Exception as e:
    logger.error(f"Error importing pipeline components: {e}")
    sys.exit(1)

# Create directories
os.makedirs("data", exist_ok=True)
os.makedirs("logs", exist_ok=True)
os.makedirs("test_results", exist_ok=True)

# Pipeline metrics
metrics = {
    "start_time": datetime.now().isoformat(),
    "end_time": None,
    "iterations": 0,
    "discoveries": {
        "total": 0,
        "unique_tokens": set(),
        "unique_count": 0,
        "tokens_per_minute": 0
    },
    "filtering": {
        "total_input": 0,
        "total_passed": 0,
        "pass_rate": 0,
        "unique_passed": set(),
        "unique_passed_count": 0,
        "rejection_reasons": {}
    },
    "security": {
        "total_input": 0,
        "total_passed": 0,
        "pass_rate": 0,
        "unique_passed": set(),
        "unique_passed_count": 0,
        "rejection_reasons": {}
    },
    "social": {
        "total_input": 0,
        "total_passed": 0,
        "pass_rate": 0,
        "unique_passed": set(),
        "unique_passed_count": 0
    },
    "latest": {
        "discovered": 0,
        "filtered": 0,
        "security_verified": 0,
        "social_verified": 0
    },
    "api_errors": {
        "discovery": 0,
        "filtering": 0,
        "security": 0,
        "social": 0
    }
}

def save_metrics(filename="ten_minute_metrics.json"):
    """Save metrics to file"""
    # Create a copy of metrics that's JSON serializable
    serializable_metrics = metrics.copy()
    
    # Convert sets to lists
    serializable_metrics["discoveries"]["unique_tokens"] = list(metrics["discoveries"]["unique_tokens"])
    serializable_metrics["filtering"]["unique_passed"] = list(metrics["filtering"]["unique_passed"])
    serializable_metrics["security"]["unique_passed"] = list(metrics["security"]["unique_passed"])
    serializable_metrics["social"]["unique_passed"] = list(metrics["social"]["unique_passed"])
    
    try:
        with open(f"test_results/{filename}", "w") as f:
            json.dump(serializable_metrics, f, indent=2)
        logger.info(f"Saved metrics to test_results/{filename}")
    except Exception as e:
        logger.error(f"Error saving metrics: {e}")

def save_current_metrics():
    """Save current metrics (for real-time monitoring)"""
    # Track latest counts for real-time monitoring
    metrics["latest"] = {
        "discovered": len(latest_discovered) if "latest_discovered" in globals() else 0,
        "filtered": len(latest_filtered) if "latest_filtered" in globals() else 0,
        "security_verified": len(latest_verified) if "latest_verified" in globals() else 0,
        "social_verified": len(latest_social_verified) if "latest_social_verified" in globals() else 0
    }
    save_metrics("current_metrics.json")

async def run_pipeline_for_ten_minutes():
    """Run the pipeline for ten minutes and collect metrics"""
    global latest_discovered, latest_filtered, latest_verified, latest_social_verified
    
    logger.info("Starting ten-minute pipeline test")
    
    # Set end time (10 minutes)
    end_time = datetime.now() + timedelta(minutes=10)
    logger.info(f"Test will run until: {end_time.isoformat()}")
    
    try:
        iteration = 1
        while datetime.now() < end_time:
            iteration_start = time.time()
            logger.info(f"Starting iteration #{iteration}")
            
            try:
                # Stage 1: Discovery
                logger.info("Stage 1: Token Discovery")
                discovered_tokens = await discover_tokens(max_tokens=100, max_age_hours=48)
                logger.info(f"Discovered {len(discovered_tokens)} tokens")
                
                # Update metrics
                metrics["discoveries"]["total"] += len(discovered_tokens)
                for token in discovered_tokens:
                    metrics["discoveries"]["unique_tokens"].add(token["address"])
                metrics["discoveries"]["unique_count"] = len(metrics["discoveries"]["unique_tokens"])
                
                # Calculate tokens per minute
                elapsed_minutes = (datetime.now() - datetime.fromisoformat(metrics["start_time"])).total_seconds() / 60
                if elapsed_minutes > 0:
                    metrics["discoveries"]["tokens_per_minute"] = metrics["discoveries"]["total"] / elapsed_minutes
                
                # Store latest discovered tokens
                latest_discovered = discovered_tokens
                
                # Stage 2: Filtering
                logger.info("Stage 2: Token Filtering")
                filtered_tokens = filter_tokens(discovered_tokens)
                logger.info(f"Filtered to {len(filtered_tokens)} tokens")
                
                # Update metrics
                metrics["filtering"]["total_input"] += len(discovered_tokens)
                metrics["filtering"]["total_passed"] += len(filtered_tokens)
                for token in filtered_tokens:
                    metrics["filtering"]["unique_passed"].add(token["address"])
                metrics["filtering"]["unique_passed_count"] = len(metrics["filtering"]["unique_passed"])
                
                # Calculate filtering pass rate
                if metrics["filtering"]["total_input"] > 0:
                    metrics["filtering"]["pass_rate"] = (
                        metrics["filtering"]["total_passed"] / metrics["filtering"]["total_input"] * 100
                    )
                
                # Store latest filtered tokens
                latest_filtered = filtered_tokens
                
                # Stage 3: Security verification
                if filtered_tokens:
                    logger.info("Stage 3: Security Verification")
                    token_addresses = [token["address"] for token in filtered_tokens]
                    verification_results = await verify_batch_tokens(token_addresses)
                    
                    # Count verified tokens
                    verified_tokens = []
                    for token in filtered_tokens:
                        address = token["address"]
                        if address in verification_results and verification_results[address]["passed"]:
                            token["security_verified"] = True
                            verified_tokens.append(token)
                    
                    logger.info(f"Verified {len(verified_tokens)} tokens as safe")
                    
                    # Update metrics
                    metrics["security"]["total_input"] += len(filtered_tokens)
                    metrics["security"]["total_passed"] += len(verified_tokens)
                    for token in verified_tokens:
                        metrics["security"]["unique_passed"].add(token["address"])
                    metrics["security"]["unique_passed_count"] = len(metrics["security"]["unique_passed"])
                    
                    # Calculate security verification pass rate
                    if metrics["security"]["total_input"] > 0:
                        metrics["security"]["pass_rate"] = (
                            metrics["security"]["total_passed"] / metrics["security"]["total_input"] * 100
                        )
                    
                    # Store latest security verified tokens
                    latest_verified = verified_tokens
                    
                    # Stage 4: Social verification
                    if verified_tokens:
                        logger.info("Stage 4: Social Verification")
                        social_results = await verify_batch_social_signals(verified_tokens)
                        
                        # Count socially verified tokens
                        social_verified_tokens = []
                        for token in verified_tokens:
                            address = token["address"]
                            if address in social_results and social_results[address]["passed"]:
                                token["social_verified"] = True
                                token["social_score"] = social_results[address].get("score", 0)
                                social_verified_tokens.append(token)
                        
                        logger.info(f"Socially verified {len(social_verified_tokens)} tokens")
                        
                        # Update metrics
                        metrics["social"]["total_input"] += len(verified_tokens)
                        metrics["social"]["total_passed"] += len(social_verified_tokens)
                        for token in social_verified_tokens:
                            metrics["social"]["unique_passed"].add(token["address"])
                        metrics["social"]["unique_passed_count"] = len(metrics["social"]["unique_passed"])
                        
                        # Calculate social verification pass rate
                        if metrics["social"]["total_input"] > 0:
                            metrics["social"]["pass_rate"] = (
                                metrics["social"]["total_passed"] / metrics["social"]["total_input"] * 100
                            )
                        
                        # Store latest socially verified tokens
                        latest_social_verified = social_verified_tokens
                    else:
                        logger.info("Stage 4: Social Verification skipped (no tokens passed security)")
                        latest_social_verified = []
                else:
                    logger.info("Stages 3-4: Skipped (no tokens to verify)")
                    latest_verified = []
                    latest_social_verified = []
                
                # Update iteration count
                metrics["iterations"] = iteration
                
                # Save current metrics
                save_current_metrics()
                
                # Log completion time
                iteration_time = time.time() - iteration_start
                logger.info(f"Iteration completed in {iteration_time:.2f} seconds")
                
                # Increment iteration counter
                iteration += 1
                
                # Wait before next iteration (to avoid API rate limits)
                # Use shorter wait for 10-minute test (30 seconds vs 60)
                wait_time = 30
                logger.info(f"Waiting {wait_time} seconds before next iteration...")
                await asyncio.sleep(wait_time)
                
            except Exception as e:
                logger.error(f"Error in pipeline iteration: {e}", exc_info=True)
                metrics["api_errors"]["discovery"] += 1
                logger.info("Waiting 15 seconds before retrying...")
                await asyncio.sleep(15)
            
            # Check if we've hit the time limit
            if datetime.now() >= end_time:
                logger.info("Ten-minute time limit reached")
                break
                
    except Exception as e:
        logger.error(f"Fatal error in pipeline: {e}", exc_info=True)
    finally:
        # Record end time
        metrics["end_time"] = datetime.now().isoformat()
        
        # Save final metrics
        save_metrics()
        
        logger.info("Ten-minute test completed")
        
        # Log summary
        logger.info("-" * 80)
        logger.info("TEST SUMMARY")
        logger.info("-" * 80)
        logger.info(f"Total iterations: {metrics['iterations']}")
        logger.info(f"Total tokens discovered: {metrics['discoveries']['total']} ({metrics['discoveries']['unique_count']} unique)")
        logger.info(f"Tokens passing filters: {metrics['filtering']['total_passed']} ({metrics['filtering']['unique_passed_count']} unique)")
        logger.info(f"Tokens passing security: {metrics['security']['total_passed']} ({metrics['security']['unique_passed_count']} unique)")
        logger.info(f"Tokens passing social: {metrics['social']['total_passed']} ({metrics['social']['unique_passed_count']} unique)")
        logger.info(f"Filter pass rate: {metrics['filtering']['pass_rate']:.1f}%")
        logger.info(f"Security pass rate: {metrics['security']['pass_rate']:.1f}%")
        logger.info(f"Social pass rate: {metrics['social']['pass_rate']:.1f}%")
        logger.info("-" * 80)

def signal_handler(sig, frame):
    """Handle signals (e.g., SIGINT, SIGTERM)"""
    logger.info(f"Received signal {sig}, shutting down...")
    
    # Record end time
    metrics["end_time"] = datetime.now().isoformat()
    
    # Save metrics
    save_metrics("interrupted_metrics.json")
    
    logger.info("Test interrupted. Partial metrics saved.")
    sys.exit(0)

if __name__ == "__main__":
    # Create required directories
    os.makedirs("data", exist_ok=True)
    os.makedirs("logs", exist_ok=True)
    os.makedirs("test_results", exist_ok=True)
    
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        logger.info("=" * 80)
        logger.info("STARTING TEN-MINUTE PIPELINE TEST")
        logger.info("=" * 80)
        
        # Start the pipeline
        asyncio.run(run_pipeline_for_ten_minutes())
    except KeyboardInterrupt:
        logger.info("Test stopped by user")
    except Exception as e:
        logger.error(f"Unhandled exception: {e}", exc_info=True)
    finally:
        # Make sure metrics are saved
        if "metrics" in globals() and not metrics.get("end_time"):
            metrics["end_time"] = datetime.now().isoformat()
            save_metrics("final_metrics.json")