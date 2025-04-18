"""
Test Social Verification Module

This script tests the social verification module to ensure it correctly identifies 
tokens with significant social media hype.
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
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("social_verification_test")

# Make sure output directories exist
os.makedirs("test_results", exist_ok=True)

async def run_test():
    """Run a test of the social verification module"""
    from social_verification import verify_social_signals, verify_batch_social_signals
    
    # Record start time
    start_time = time.time()
    
    # Test results dictionary
    results = {
        "test_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "tokens_tested": 0,
        "tokens_passed": 0,
        "tokens_failed": 0,
        "test_duration": 0,
        "token_results": []
    }
    
    # Sample token data from our previous test
    test_tokens = [
        {
            "symbol": "Italianrot",
            "name": "Italian Brainrot",
            "address": "BQX1cjcRHXmrqNtoFWwmE5bZj7RPneTmqXB979b2pump"
        },
        {
            "symbol": "BRRR",
            "name": "Bitcoin Printer",
            "address": "7dGEYMPsAVxJY3qQJaCHwLPkCCx9SSE52H4k1wF617uE"
        },
        {
            "symbol": "GCATS",
            "name": "GORECATS",
            "address": "UbESBaztbkxJRWxPcfDeK8Fft15igTbrv3sed1bsegM"
        },
        {
            "symbol": "TIME",
            "name": "Manipulated Time",
            "address": "13TVvChoA7S2qdB7GhP8sDret3aPBetBjvWHtL3Ymeme"
        }
    ]
    
    logger.info("Starting social verification test")
    logger.info("=" * 50)
    
    try:
        # Verify social signals for all tokens
        logger.info(f"Testing social verification for {len(test_tokens)} tokens")
        verification_start = time.time()
        
        # Process tokens in batch
        verification_results = await verify_batch_social_signals(test_tokens)
        verification_time = time.time() - verification_start
        
        # Count results
        passed_tokens = []
        failed_tokens = []
        
        for token in test_tokens:
            token_address = token.get("address")
            result = verification_results.get(token_address)
            
            if result:
                token_result = {
                    "symbol": token.get("symbol"),
                    "name": token.get("name"),
                    "address": token_address,
                    "passed": result.get("passed", False),
                    "social_score": result.get("score", 0),
                    "has_viral_content": result.get("has_viral_content", False),
                    "is_trending": result.get("is_trending", False),
                    "has_price_correlation": result.get("has_price_correlation", False)
                }
                
                results["token_results"].append(token_result)
                
                if result.get("passed", False):
                    passed_tokens.append(token)
                else:
                    failed_tokens.append(token)
        
        # Update test results
        results["tokens_tested"] = len(test_tokens)
        results["tokens_passed"] = len(passed_tokens)
        results["tokens_failed"] = len(failed_tokens)
        results["test_duration"] = verification_time
        
        # Display results
        logger.info(f"Social verification completed in {verification_time:.2f} seconds")
        logger.info(f"Tested {len(test_tokens)} tokens: {len(passed_tokens)} passed, {len(failed_tokens)} failed")
        
        # Log each token's results
        logger.info("\nToken Results:")
        for token_result in results["token_results"]:
            logger.info(f"  {token_result['symbol']} ({token_result['address'][:8]}...): {'PASSED' if token_result['passed'] else 'FAILED'}")
            logger.info(f"    Social Score: {token_result['social_score']}/100")
            logger.info(f"    Has Viral Content: {token_result['has_viral_content']}")
            logger.info(f"    Is Trending: {token_result['is_trending']}")
            logger.info(f"    Has Price Correlation: {token_result['has_price_correlation']}")
        
        # Save results
        result_file = "test_results/social_verification_test.json"
        with open(result_file, "w") as f:
            json.dump(results, f, indent=2)
        logger.info(f"\nResults saved to {result_file}")
    
    except Exception as e:
        logger.error(f"Error during test: {e}", exc_info=True)
        results["error"] = str(e)
        
        # Save results even if there's an error
        error_file = "test_results/social_verification_error.json"
        with open(error_file, "w") as f:
            json.dump(results, f, indent=2)
        logger.info(f"Error results saved to {error_file}")
    
    logger.info("=" * 50)
    
    return results

if __name__ == "__main__":
    asyncio.run(run_test())