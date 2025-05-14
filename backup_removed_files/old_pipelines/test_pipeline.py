"""
Simple Pipeline Tester

This script runs a single iteration of the pipeline stages for testing.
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
        logging.FileHandler("test_pipeline.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("test_pipeline")

# Import pipeline functions
from enhanced_dexscreener_discovery import discover_tokens
from token_filter import filter_tokens
from security_verification import verify_batch_tokens

async def run_test_pipeline():
    """Run a single iteration of the pipeline for testing"""
    
    # Stage 1: Discovery
    logger.info("Stage 1: Discovery")
    start_time = time.time()
    discovered_tokens = await discover_tokens(max_tokens=50, max_age_hours=48)
    discovery_time = time.time() - start_time
    
    logger.info(f"Found {len(discovered_tokens)} tokens in {discovery_time:.2f}s")
    
    # Stage 2: Filtering
    logger.info("Stage 2: Filtering")
    start_time = time.time()
    filtered_tokens = filter_tokens(discovered_tokens)
    filter_time = time.time() - start_time
    
    logger.info(f"Filtered to {len(filtered_tokens)} tokens in {filter_time:.2f}s")
    
    # Stage 3: Security verification
    logger.info("Stage 3: Security Verification")
    if not filtered_tokens:
        logger.info("No tokens to verify")
    else:
        start_time = time.time()
        token_addresses = [token["address"] for token in filtered_tokens]
        verification_results = await verify_batch_tokens(token_addresses)
        security_time = time.time() - start_time
        
        # Count verified tokens
        verified_count = 0
        for token in filtered_tokens:
            address = token["address"]
            if address in verification_results and verification_results[address]["passed"]:
                verified_count += 1
        
        logger.info(f"Verified {verified_count}/{len(filtered_tokens)} tokens as safe in {security_time:.2f}s")
    
    logger.info("Test pipeline complete")

if __name__ == "__main__":
    asyncio.run(run_test_pipeline())