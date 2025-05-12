"""
Run Security Verification

This script runs security verification checks on tokens that have passed the initial filtering stage.
"""

import asyncio
import json
import logging
import os
import time
from typing import List, Dict, Any

# Import the security verification module
try:
    from security_adapter import verify_batch_tokens
    # Legacy function for backward compatibility
    from security_verification import verify_token_security
    logger.info("Security verification adapter loaded successfully")
except ImportError as e:
    logger.error(f"Failed to import security verification: {str(e)}")
    raise

# Import token filtering module if available
try:
    from token_filter import filter_tokens
    has_filter = True
except ImportError:
    has_filter = False
    logging.warning("Token filter module not available - will process all input tokens")

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("security_verification_runner")

# Path to save verification results
VERIFICATION_RESULTS_PATH = "data/security_verification_results.json"
os.makedirs(os.path.dirname(VERIFICATION_RESULTS_PATH), exist_ok=True)

def load_filtered_tokens() -> List[Dict[str, Any]]:
    """
    Load tokens that have passed the initial filtering stage
    
    Returns:
        List of filtered token data
    """
    # In a production system, this would load from a database
    # For this example, we'll load from a JSON file
    try:
        filtered_tokens_path = "data/filtered_tokens.json"
        if os.path.exists(filtered_tokens_path):
            with open(filtered_tokens_path, "r") as f:
                tokens = json.load(f)
                logger.info(f"Loaded {len(tokens)} filtered tokens from file")
                return tokens
    except Exception as e:
        logger.error(f"Error loading filtered tokens: {str(e)}")
    
    # If no tokens found, return sample tokens for testing
    logger.warning("No filtered tokens found - using sample tokens")
    return [
        {
            "address": "So11111111111111111111111111111111111111112",
            "name": "Wrapped SOL",
            "symbol": "wSOL",
            "age_hours": 24,
            "market_cap": 100000,
            "liquidity": 50000
        },
        {
            "address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
            "name": "USD Coin",
            "symbol": "USDC",
            "age_hours": 36,
            "market_cap": 200000,
            "liquidity": 80000
        },
        {
            "address": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
            "name": "Bonk",
            "symbol": "BONK",
            "age_hours": 12,
            "market_cap": 75000,
            "liquidity": 30000
        }
    ]

def save_verification_results(results: Dict[str, Dict[str, Any]]):
    """
    Save security verification results to file
    
    Args:
        results: Dictionary mapping token addresses to verification results
    """
    try:
        with open(VERIFICATION_RESULTS_PATH, "w") as f:
            json.dump(results, f, indent=2)
        logger.info(f"Saved verification results to {VERIFICATION_RESULTS_PATH}")
    except Exception as e:
        logger.error(f"Error saving verification results: {str(e)}")

async def run_verification():
    """Run the security verification process"""
    start_time = time.time()
    
    # Load tokens to verify
    tokens = load_filtered_tokens()
    if not tokens:
        logger.error("No tokens to verify")
        return
    
    # Get token addresses
    token_addresses = [token["address"] for token in tokens]
    logger.info(f"Verifying {len(token_addresses)} tokens")
    
    # Run security verification
    try:
        verification_results = await verify_batch_tokens(token_addresses)
        
        # Process results
        passed_tokens = 0
        failed_tokens = 0
        for address, result in verification_results.items():
            if result["passed"]:
                passed_tokens += 1
                logger.info(f"Token {address} PASSED security verification")
            else:
                failed_tokens += 1
                logger.warning(f"Token {address} FAILED security verification: {', '.join(result['issues'])}")
        
        # Save results
        save_verification_results(verification_results)
        
        # Log summary
        elapsed_time = time.time() - start_time
        logger.info(f"Security verification completed in {elapsed_time:.2f} seconds")
        logger.info(f"Results: {passed_tokens} passed, {failed_tokens} failed")
        
        print(f"Security verification completed:")
        print(f"  - {len(token_addresses)} tokens verified")
        print(f"  - {passed_tokens} passed ({passed_tokens/len(token_addresses)*100:.1f}%)")
        print(f"  - {failed_tokens} failed ({failed_tokens/len(token_addresses)*100:.1f}%)")
        print(f"  - Verification time: {elapsed_time:.2f} seconds")
        
    except Exception as e:
        logger.error(f"Error in security verification: {str(e)}", exc_info=True)
        print(f"Error in security verification: {str(e)}")

async def run_full_pipeline():
    """Run the full pipeline: filtering + security verification"""
    if not has_filter:
        logger.warning("Token filter module not available - running security verification only")
        await run_verification()
        return
    
    start_time = time.time()
    
    # Load tokens to process
    # In a production system, this would load from a token discovery module or database
    # For this example, we'll use sample tokens
    discovered_tokens = [
        # Sample tokens for testing
        {
            "address": "So11111111111111111111111111111111111111112",
            "name": "Wrapped SOL",
            "symbol": "wSOL",
            "age_hours": 24,
            "market_cap": 100000,
            "liquidity": 50000
        },
        {
            "address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
            "name": "USD Coin",
            "symbol": "USDC",
            "age_hours": 36,
            "market_cap": 200000,
            "liquidity": 80000
        },
        # More tokens would be here in a real system
    ]
    
    logger.info(f"Processing {len(discovered_tokens)} discovered tokens")
    
    # 1. Run token filtering
    filtered_tokens = filter_tokens(discovered_tokens)
    logger.info(f"Filtering passed {len(filtered_tokens)} tokens, rejected {len(discovered_tokens) - len(filtered_tokens)}")
    
    # Save filtered tokens
    filtered_tokens_path = "data/filtered_tokens.json"
    try:
        os.makedirs(os.path.dirname(filtered_tokens_path), exist_ok=True)
        with open(filtered_tokens_path, "w") as f:
            json.dump(filtered_tokens, f, indent=2)
        logger.info(f"Saved {len(filtered_tokens)} filtered tokens to {filtered_tokens_path}")
    except Exception as e:
        logger.error(f"Error saving filtered tokens: {str(e)}")
    
    # 2. Run security verification on filtered tokens
    token_addresses = [token["address"] for token in filtered_tokens]
    verification_results = await verify_batch_tokens(token_addresses)
    
    # Process verification results
    passed_tokens = 0
    failed_tokens = 0
    for address, result in verification_results.items():
        if result["passed"]:
            passed_tokens += 1
        else:
            failed_tokens += 1
    
    # Save verification results
    save_verification_results(verification_results)
    
    # Log summary
    elapsed_time = time.time() - start_time
    logger.info(f"Full pipeline completed in {elapsed_time:.2f} seconds")
    logger.info(f"Filtering: {len(filtered_tokens)}/{len(discovered_tokens)} passed ({len(filtered_tokens)/len(discovered_tokens)*100:.1f}%)")
    if token_addresses:
        logger.info(f"Security: {passed_tokens}/{len(token_addresses)} passed ({passed_tokens/len(token_addresses)*100:.1f}%)")
    
    print(f"Pipeline execution completed:")
    print(f"  - {len(discovered_tokens)} tokens discovered")
    print(f"  - {len(filtered_tokens)} passed filtering ({len(filtered_tokens)/len(discovered_tokens)*100:.1f}%)")
    if token_addresses:
        print(f"  - {passed_tokens} passed security ({passed_tokens/len(token_addresses)*100:.1f}%)")
    print(f"  - Execution time: {elapsed_time:.2f} seconds")

if __name__ == "__main__":
    if has_filter:
        print("Running full pipeline: filtering + security verification")
        asyncio.run(run_full_pipeline())
    else:
        print("Running security verification only")
        asyncio.run(run_verification())