"""
Simplified Pipeline Runner - Forever Mode

This script runs the token discovery and analysis pipeline in a continuous loop
with proper error handling. It's designed for maximum reliability in a 24/7 operation.
"""

import asyncio
import logging
import time
import json
import os
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("pipeline_forever.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("pipeline_forever")

# Import pipeline components
from enhanced_dexscreener_discovery import discover_tokens
from token_filter import filter_tokens
from security_verification import verify_batch_tokens

# Stats tracking
stats = {
    "start_time": datetime.now().isoformat(),
    "iterations": 0,
    "tokens_discovered": 0,
    "tokens_filtered": 0,
    "tokens_verified": 0,
    "last_run": None
}

# Make sure we have a place to save data
os.makedirs("data", exist_ok=True)

async def run_iteration():
    """Run a single complete iteration of the pipeline"""
    global stats
    
    try:
        # Stage 1: Discovery
        logger.info("Stage 1: Discovering tokens...")
        discovered_tokens = await discover_tokens(max_tokens=100, max_age_hours=48)
        logger.info(f"Discovered {len(discovered_tokens)} tokens")
        stats["tokens_discovered"] += len(discovered_tokens)
        
        # Save discovered tokens
        with open("data/latest_discovered.json", "w") as f:
            json.dump(discovered_tokens, f, indent=2)
        
        # Stage 2: Filtering
        logger.info("Stage 2: Filtering tokens...")
        filtered_tokens = filter_tokens(discovered_tokens)
        logger.info(f"Filtered to {len(filtered_tokens)} tokens")
        stats["tokens_filtered"] += len(filtered_tokens)
        
        # Save filtered tokens
        with open("data/latest_filtered.json", "w") as f:
            json.dump(filtered_tokens, f, indent=2)
        
        # Stage 3: Security verification
        if filtered_tokens:
            logger.info("Stage 3: Verifying token security...")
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
            stats["tokens_verified"] += verified_count
            
            # Save verified tokens
            with open("data/latest_verified.json", "w") as f:
                json.dump(verified_tokens, f, indent=2)
        else:
            logger.info("Stage 3: Skipped (no tokens to verify)")
        
        # Update stats
        stats["iterations"] += 1
        stats["last_run"] = datetime.now().isoformat()
        
        # Save stats
        with open("data/pipeline_stats.json", "w") as f:
            json.dump(stats, f, indent=2)
        
        return True
    
    except Exception as e:
        logger.error(f"Pipeline iteration failed: {e}", exc_info=True)
        return False

async def main():
    """Main pipeline loop - run forever"""
    logger.info("=" * 50)
    logger.info("STARTING PIPELINE - FOREVER MODE")
    logger.info("=" * 50)
    
    while True:
        try:
            logger.info(f"Starting iteration #{stats['iterations'] + 1}")
            success = await run_iteration()
            
            if success:
                logger.info("Iteration completed successfully")
            else:
                logger.warning("Iteration failed, will retry after delay")
            
            # Sleep between iterations to avoid API rate limits
            sleep_time = 60  # 1 minute between iterations
            logger.info(f"Waiting {sleep_time} seconds before next iteration...")
            await asyncio.sleep(sleep_time)
            
        except Exception as e:
            logger.error(f"Unexpected error in main loop: {e}", exc_info=True)
            logger.info("Waiting 60 seconds before retrying...")
            await asyncio.sleep(60)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Pipeline stopped by keyboard interrupt")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)