"""
24/7 Pipeline Runner

This is a simplified version of the continuous pipeline runner that focuses
on reliability and simplicity. It runs the pipeline in a continuous loop,
with proper error handling and logging.
"""

import asyncio
import logging
import time
import json
import os
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("pipeline_24_7.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("pipeline_24_7")

# Import pipeline components
from enhanced_dexscreener_discovery import discover_tokens
from token_filter import filter_tokens
from security_verification import verify_batch_tokens

# Create directories
os.makedirs("data", exist_ok=True)
os.makedirs("logs", exist_ok=True)

# Pipeline metrics
metrics = {
    "start_time": datetime.now().isoformat(),
    "iterations": 0,
    "discovery": {
        "total_tokens": 0,
        "tokens_per_minute": 0
    },
    "filtering": {
        "total_input": 0,
        "total_passed": 0,
        "pass_rate": 0
    },
    "security": {
        "total_input": 0, 
        "total_passed": 0,
        "pass_rate": 0
    },
    "last_run": None,
    "health": "running"
}

def save_metrics():
    """Save current metrics to a file"""
    try:
        with open("data/pipeline_metrics.json", "w") as f:
            json.dump(metrics, f, indent=2)
    except Exception as e:
        logger.error(f"Failed to save metrics: {e}")

async def run_single_iteration():
    """Run a single iteration of the pipeline"""
    global metrics
    
    iteration_start = time.time()
    
    # Stage 1: Discovery
    logger.info("Stage 1: Token Discovery")
    try:
        discovered_tokens = await discover_tokens(max_tokens=100, max_age_hours=48)
        logger.info(f"Found {len(discovered_tokens)} new tokens")
        metrics["discovery"]["total_tokens"] += len(discovered_tokens)
        
        # Save latest discovered tokens
        with open("data/latest_discovered.json", "w") as f:
            json.dump(discovered_tokens, f, indent=2)
    except Exception as e:
        logger.error(f"Discovery stage failed: {e}")
        return False
    
    # Stage 2: Filtering
    if not discovered_tokens:
        logger.info("No tokens to filter")
    else:
        logger.info("Stage 2: Token Filtering")
        try:
            filtered_tokens = filter_tokens(discovered_tokens)
            
            # Update metrics
            metrics["filtering"]["total_input"] += len(discovered_tokens)
            metrics["filtering"]["total_passed"] += len(filtered_tokens)
            
            if metrics["filtering"]["total_input"] > 0:
                metrics["filtering"]["pass_rate"] = (metrics["filtering"]["total_passed"] / 
                                                 metrics["filtering"]["total_input"] * 100)
            
            logger.info(f"Filtered {len(filtered_tokens)}/{len(discovered_tokens)} tokens passed")
            
            # Save filtered tokens
            with open("data/latest_filtered.json", "w") as f:
                json.dump(filtered_tokens, f, indent=2)
        except Exception as e:
            logger.error(f"Filtering stage failed: {e}")
            return False
    
        # Stage 3: Security Verification
        if not filtered_tokens:
            logger.info("No tokens to verify")
        else:
            logger.info("Stage 3: Security Verification")
            try:
                # Extract addresses
                token_addresses = [token["address"] for token in filtered_tokens]
                
                # Verify tokens
                verification_results = await verify_batch_tokens(token_addresses)
                
                # Count passed tokens
                passed_count = 0
                verified_tokens = []
                
                for token in filtered_tokens:
                    address = token["address"]
                    if address in verification_results and verification_results[address]["passed"]:
                        passed_count += 1
                        
                        # Add security info to token
                        token["security_verified"] = True
                        token["security_score"] = verification_results[address]["safety_score"]
                        verified_tokens.append(token)
                
                # Update metrics
                metrics["security"]["total_input"] += len(filtered_tokens)
                metrics["security"]["total_passed"] += passed_count
                
                if metrics["security"]["total_input"] > 0:
                    metrics["security"]["pass_rate"] = (metrics["security"]["total_passed"] / 
                                                     metrics["security"]["total_input"] * 100)
                
                logger.info(f"Security check: {passed_count}/{len(filtered_tokens)} tokens passed")
                
                # Save verified tokens
                with open("data/latest_verified.json", "w") as f:
                    json.dump(verified_tokens, f, indent=2)
            except Exception as e:
                logger.error(f"Security verification stage failed: {e}")
                return False
    
    # Update iteration metrics
    metrics["iterations"] += 1
    metrics["last_run"] = datetime.now().isoformat()
    
    # Calculate tokens per minute
    running_time = (datetime.now() - datetime.fromisoformat(metrics["start_time"])).total_seconds() / 60
    if running_time > 0:
        metrics["discovery"]["tokens_per_minute"] = metrics["discovery"]["total_tokens"] / running_time
    
    # Save metrics
    save_metrics()
    
    # Log completion
    iteration_time = time.time() - iteration_start
    logger.info(f"Pipeline iteration #{metrics['iterations']} completed in {iteration_time:.2f}s")
    
    return True

async def run_pipeline():
    """Run the pipeline continuously"""
    logger.info("=" * 50)
    logger.info("STARTING 24/7 PIPELINE")
    logger.info("=" * 50)
    
    # Record start time
    metrics["start_time"] = datetime.now().isoformat()
    metrics["health"] = "running"
    save_metrics()
    
    try:
        while True:
            # Run one iteration
            success = await run_single_iteration()
            
            if not success:
                logger.warning("Pipeline iteration failed, will retry in 60 seconds")
                metrics["health"] = "degraded"
            else:
                metrics["health"] = "running"
            
            save_metrics()
            
            # Wait before next run to prevent API rate limiting
            logger.info("Waiting 60 seconds before next run...")
            await asyncio.sleep(60)
    except Exception as e:
        logger.error(f"Pipeline crashed: {e}", exc_info=True)
        metrics["health"] = "crashed"
        save_metrics()
    finally:
        logger.info("Pipeline stopped")
        metrics["health"] = "stopped"
        save_metrics()

if __name__ == "__main__":
    try:
        # Run the pipeline
        asyncio.run(run_pipeline())
    except KeyboardInterrupt:
        print("Pipeline stopped by user")
    except Exception as e:
        print(f"Pipeline crashed: {e}")