"""
Discovery Pipeline Worker

This script runs the token discovery pipeline continuously using proper
error handling and retry mechanisms. It's designed to be run as a Replit
workflow for 24/7 operation.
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
        logging.FileHandler("discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("discovery_pipeline")

# Import pipeline components
from enhanced_dexscreener_discovery import discover_tokens
from token_filter import filter_tokens
from security_verification import verify_batch_tokens
from social_verification import verify_batch_social_signals

# Create directories
os.makedirs("data", exist_ok=True)

# Pipeline stats
pipeline_stats = {
    "start_time": datetime.now().isoformat(),
    "iterations": 0,
    "discoveries": {
        "total": 0,
        "per_minute": 0
    },
    "filtered": {
        "total_input": 0,
        "total_passed": 0,
        "pass_rate": 0
    },
    "verified": {
        "total_input": 0,
        "total_passed": 0,
        "pass_rate": 0
    },
    "social_verified": {
        "total_input": 0,
        "total_passed": 0,
        "pass_rate": 0
    },
    "last_run": None
}

def save_stats():
    """Save current pipeline stats to file"""
    try:
        with open("data/discovery_stats.json", "w") as f:
            json.dump(pipeline_stats, f, indent=2)
    except Exception as e:
        logger.error(f"Failed to save stats: {e}")

async def run_pipeline():
    """Run the discovery pipeline continuously"""
    global pipeline_stats
    
    logger.info("Starting discovery pipeline")
    
    try:
        while True:
            logger.info(f"Starting iteration #{pipeline_stats['iterations'] + 1}")
            iteration_start = time.time()
            
            try:
                # Stage 1: Discovery
                logger.info("Stage 1: Token Discovery")
                discovered_tokens = await discover_tokens(max_tokens=100, max_age_hours=48)
                logger.info(f"Discovered {len(discovered_tokens)} tokens")
                pipeline_stats["discoveries"]["total"] += len(discovered_tokens)
                
                # Save discovered tokens
                with open("data/latest_discovered.json", "w") as f:
                    json.dump(discovered_tokens, f, indent=2)
                
                # Stage 2: Filtering
                logger.info("Stage 2: Token Filtering")
                filtered_tokens = filter_tokens(discovered_tokens)
                logger.info(f"Filtered to {len(filtered_tokens)} tokens")
                pipeline_stats["filtered"]["total_input"] += len(discovered_tokens)
                pipeline_stats["filtered"]["total_passed"] += len(filtered_tokens)
                
                # Calculate filtering pass rate
                if pipeline_stats["filtered"]["total_input"] > 0:
                    pipeline_stats["filtered"]["pass_rate"] = (
                        pipeline_stats["filtered"]["total_passed"] / 
                        pipeline_stats["filtered"]["total_input"] * 100
                    )
                
                # Save filtered tokens
                with open("data/latest_filtered.json", "w") as f:
                    json.dump(filtered_tokens, f, indent=2)
                
                # Stage 3: Security verification
                if filtered_tokens:
                    logger.info("Stage 3: Security Verification")
                    token_addresses = [token["address"] for token in filtered_tokens]
                    verification_results = await verify_batch_tokens(token_addresses)
                    
                    # Count verified tokens
                    verified_count = 0
                    verified_tokens = []
                    for token in filtered_tokens:
                        address = token["address"]
                        if address in verification_results and verification_results[address]["passed"]:
                            verified_count += 1
                            token["security_verified"] = True
                            verified_tokens.append(token)
                    
                    logger.info(f"Verified {verified_count} tokens as safe")
                    pipeline_stats["verified"]["total_input"] += len(filtered_tokens)
                    pipeline_stats["verified"]["total_passed"] += verified_count
                    
                    # Calculate verification pass rate
                    if pipeline_stats["verified"]["total_input"] > 0:
                        pipeline_stats["verified"]["pass_rate"] = (
                            pipeline_stats["verified"]["total_passed"] / 
                            pipeline_stats["verified"]["total_input"] * 100
                        )
                    
                    # Save verified tokens
                    with open("data/latest_verified.json", "w") as f:
                        json.dump(verified_tokens, f, indent=2)
                    
                    # Stage 4: Social verification (only if we have tokens that passed security)
                    if verified_tokens:
                        logger.info("Stage 4: Social Verification")
                        social_results = await verify_batch_social_signals(verified_tokens)
                        
                        # Count socially verified tokens
                        social_verified_count = 0
                        social_verified_tokens = []
                        for token in verified_tokens:
                            address = token["address"]
                            if address in social_results and social_results[address]["passed"]:
                                social_verified_count += 1
                                token["social_verified"] = True
                                token["social_score"] = social_results[address].get("score", 0)
                                social_verified_tokens.append(token)
                        
                        logger.info(f"Socially verified {social_verified_count} tokens with good signals")
                        pipeline_stats["social_verified"]["total_input"] += len(verified_tokens)
                        pipeline_stats["social_verified"]["total_passed"] += social_verified_count
                        
                        # Calculate social verification pass rate
                        if pipeline_stats["social_verified"]["total_input"] > 0:
                            pipeline_stats["social_verified"]["pass_rate"] = (
                                pipeline_stats["social_verified"]["total_passed"] / 
                                pipeline_stats["social_verified"]["total_input"] * 100
                            )
                        
                        # Save socially verified tokens
                        with open("data/latest_social_verified.json", "w") as f:
                            json.dump(social_verified_tokens, f, indent=2)
                    else:
                        logger.info("Stage 4: Social Verification skipped (no tokens passed security verification)")
                else:
                    logger.info("Stages 3-4: Skipped (no tokens to verify)")
                
                # Update iteration count and timestamp
                pipeline_stats["iterations"] += 1
                pipeline_stats["last_run"] = datetime.now().isoformat()
                
                # Calculate discovery rate
                runtime_minutes = (datetime.now() - datetime.fromisoformat(pipeline_stats["start_time"])).total_seconds() / 60
                if runtime_minutes > 0:
                    pipeline_stats["discoveries"]["per_minute"] = pipeline_stats["discoveries"]["total"] / runtime_minutes
                
                # Save stats
                save_stats()
                
                # Log completion time
                iteration_time = time.time() - iteration_start
                logger.info(f"Iteration completed in {iteration_time:.2f} seconds")
                
                # Wait before next iteration (to avoid API rate limits)
                wait_time = 60  # 1 minute between iterations
                logger.info(f"Waiting {wait_time} seconds before next iteration...")
                await asyncio.sleep(wait_time)
                
            except Exception as e:
                logger.error(f"Error in pipeline iteration: {e}", exc_info=True)
                logger.info("Waiting 60 seconds before retrying...")
                await asyncio.sleep(60)
    except Exception as e:
        logger.error(f"Fatal error in pipeline: {e}", exc_info=True)

def write_pid_file():
    """Write the current process ID to a file"""
    try:
        with open("pipeline.pid", "w") as f:
            f.write(str(os.getpid()))
        logger.info(f"Wrote PID {os.getpid()} to pipeline.pid")
    except Exception as e:
        logger.error(f"Failed to write PID file: {e}")

def remove_pid_file():
    """Remove the PID file if it exists"""
    try:
        if os.path.exists("pipeline.pid"):
            os.remove("pipeline.pid")
            logger.info("Removed pipeline.pid file")
    except Exception as e:
        logger.error(f"Failed to remove PID file: {e}")

if __name__ == "__main__":
    # Create required directories
    os.makedirs("data", exist_ok=True)
    os.makedirs("logs", exist_ok=True)
    
    # Write PID file
    write_pid_file()
    
    try:
        logger.info("=" * 80)
        logger.info("STARTING 24/7 PIPELINE - THIS WILL RUN CONTINUOUSLY")
        logger.info("=" * 80)
        logger.info(f"Process ID: {os.getpid()}")
        logger.info(f"Start time: {datetime.now().isoformat()}")
        logger.info(f"Logs written to: {os.path.abspath('discovery.log')}")
        logger.info("-" * 80)
        
        # Start the pipeline
        asyncio.run(run_pipeline())
    except KeyboardInterrupt:
        logger.info("Pipeline stopped by user")
    except Exception as e:
        logger.error(f"Unhandled exception: {e}", exc_info=True)
    finally:
        # Always clean up
        remove_pid_file()
        logger.info("Pipeline process terminated")