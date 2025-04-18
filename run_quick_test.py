"""
Quick Pipeline Test

This script runs a shorter version of the full pipeline test that completes within Replit's timeout.
It still tests all three phases but limits the number of tokens to process.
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
logger = logging.getLogger("quick_pipeline_test")

# Make sure output directories exist
os.makedirs("test_results", exist_ok=True)

async def run_test():
    """Run a quick test of the full pipeline"""
    from enhanced_dexscreener_discovery import discover_tokens
    from token_filter import filter_tokens, get_filter_stats, reset_filter_stats
    from security_verification import verify_batch_tokens, get_verification_stats, reset_verification_stats
    
    # Record start time
    start_time = time.time()
    
    # Test results dictionary
    results = {
        "test_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "phases": {
            "discovery": {
                "tokens_found": 0,
                "time_taken": 0
            },
            "filtering": {
                "tokens_input": 0,
                "tokens_passed": 0,
                "rejection_reasons": {},
                "time_taken": 0 
            },
            "security": {
                "tokens_input": 0,
                "tokens_passed": 0,
                "rejection_reasons": {},
                "time_taken": 0
            }
        },
        "sample_tokens": []
    }
    
    logger.info("Starting quick pipeline test")
    logger.info("=" * 50)
    
    try:
        # Save intermediate results immediately to verify file writing works
        results_file = "test_results/quick_test_running.json"
        with open(results_file, "w") as f:
            json.dump({"status": "running"}, f, indent=2)
        
        # Phase 1: Discovery - very limited for quick test
        logger.info("Phase 1: Discovery (limited to 5 tokens)")
        discovery_start = time.time()
        
        # Use a limited number for faster results
        tokens = await discover_tokens(max_tokens=5, max_age_hours=48)
        discovery_time = time.time() - discovery_start
        
        # Update results
        results["phases"]["discovery"]["tokens_found"] = len(tokens)
        results["phases"]["discovery"]["time_taken"] = discovery_time
        
        logger.info(f"Found {len(tokens)} tokens in {discovery_time:.2f} seconds")
        
        # Save discovery results immediately
        with open(results_file, "w") as f:
            json.dump({"status": "discovery_completed", "results": results}, f, indent=2)
        
        # Save sample tokens
        if tokens:
            # Display sample tokens
            logger.info("\nSample tokens:")
            for i, token in enumerate(tokens[:3]):
                logger.info(f"  {i+1}. {token.get('symbol', 'Unknown')} - {token.get('address', 'No address')}")
                logger.info(f"     Age: {token.get('age_hours', 'Unknown')} hours")
                logger.info(f"     Market Cap: ${token.get('market_cap', 0):.2f}")
                logger.info(f"     Volume 24h: ${token.get('volume_24h', 0):.2f}")
                logger.info(f"     Liquidity: ${token.get('liquidity', 0):.2f}")
                
                # Save token data
                results["sample_tokens"].append({
                    "symbol": token.get("symbol", "Unknown"),
                    "address": token.get("address", "No address"),
                    "age_hours": token.get("age_hours", "Unknown"),
                    "market_cap": token.get("market_cap", 0),
                    "volume_24h": token.get("volume_24h", 0),
                    "liquidity": token.get("liquidity", 0)
                })
        
        with open("test_results/discovered_tokens_quick.json", "w") as f:
            json.dump(tokens, f, indent=2)
        
        # Phase 2: Filtering
        logger.info("\nPhase 2: Filtering")
        reset_filter_stats()
        filter_start = time.time()
        filtered_tokens = filter_tokens(tokens)
        filter_time = time.time() - filter_start
        
        # Get filter stats
        filter_stats = get_filter_stats()
        
        # Update results
        results["phases"]["filtering"]["tokens_input"] = len(tokens)
        results["phases"]["filtering"]["tokens_passed"] = len(filtered_tokens)
        results["phases"]["filtering"]["rejection_reasons"] = filter_stats["rejection_reasons"]
        results["phases"]["filtering"]["time_taken"] = filter_time
        
        # Calculate pass rate
        pass_rate = len(filtered_tokens) / len(tokens) * 100 if tokens else 0
        
        logger.info(f"Filtered {len(tokens)} tokens: {len(filtered_tokens)} passed, " + 
                    f"{len(tokens) - len(filtered_tokens)} rejected " +
                    f"({pass_rate:.1f}% pass rate)")
        
        # Save filtering results immediately
        with open(results_file, "w") as f:
            json.dump({"status": "filtering_completed", "results": results}, f, indent=2)
        
        # Log rejection reasons
        logger.info("Rejection reasons:")
        for reason, count in sorted(filter_stats["rejection_reasons"].items(), key=lambda x: x[1], reverse=True):
            if count > 0:
                logger.info(f"  - {reason}: {count}")
        
        # Save filtered tokens
        with open("test_results/filtered_tokens_quick.json", "w") as f:
            json.dump(filtered_tokens, f, indent=2)
        
        # Phase 3: Security Verification (very limited)
        logger.info("\nPhase 3: Security Verification")
        
        if not filtered_tokens:
            logger.info("No tokens to verify (all were filtered out)")
            
            # If no filtered tokens, use the first 2 from discovered for testing
            verification_tokens = tokens[:2] if tokens else []
        else:
            # Use filtered tokens (limited to 2 for quick test)
            verification_tokens = filtered_tokens[:2]
        
        if verification_tokens:
            reset_verification_stats()
            
            # Extract token addresses
            token_addresses = [token["address"] for token in verification_tokens]
            
            # Verify tokens
            verification_start = time.time()
            verification_results = await verify_batch_tokens(token_addresses)
            verification_time = time.time() - verification_start
            
            # Count verified tokens
            verified_tokens = []
            for token in verification_tokens:
                address = token["address"]
                if address in verification_results and verification_results[address]["passed"]:
                    verified_tokens.append(token)
            
            # Get verification stats
            verification_stats = get_verification_stats()
            
            # Update results
            results["phases"]["security"]["tokens_input"] = len(token_addresses)
            results["phases"]["security"]["tokens_passed"] = len(verified_tokens)
            results["phases"]["security"]["rejection_reasons"] = verification_stats["rejection_reasons"]
            results["phases"]["security"]["time_taken"] = verification_time
            
            # Calculate security pass rate
            security_pass_rate = len(verified_tokens) / len(token_addresses) * 100 if token_addresses else 0
            
            logger.info(f"Verified {len(token_addresses)} tokens: {len(verified_tokens)} passed, " + 
                        f"{len(token_addresses) - len(verified_tokens)} rejected " +
                        f"({security_pass_rate:.1f}% pass rate)")
            
            # Log verification reasons
            logger.info("Verification rejection reasons:")
            for reason, count in sorted(verification_stats["rejection_reasons"].items(), key=lambda x: x[1], reverse=True):
                if count > 0:
                    logger.info(f"  - {reason}: {count}")
            
            # Save verified tokens
            with open("test_results/verified_tokens_quick.json", "w") as f:
                json.dump(verified_tokens, f, indent=2)
        else:
            results["phases"]["security"]["tokens_input"] = 0
            results["phases"]["security"]["tokens_passed"] = 0
            results["phases"]["security"]["time_taken"] = 0
        
        # Calculate total time
        total_time = time.time() - start_time
        results["total_time"] = total_time
        
        # Display summary
        logger.info("\nPipeline Test Summary:")
        logger.info(f"Total time: {total_time:.2f} seconds")
        logger.info(f"Discovery: {results['phases']['discovery']['tokens_found']} tokens in {results['phases']['discovery']['time_taken']:.2f}s")
        logger.info(f"Filtering: {results['phases']['filtering']['tokens_passed']}/{results['phases']['filtering']['tokens_input']} tokens in {results['phases']['filtering']['time_taken']:.2f}s")
        logger.info(f"Security: {results['phases']['security']['tokens_passed']}/{results['phases']['security']['tokens_input']} tokens in {results['phases']['security']['time_taken']:.2f}s")
        
    except Exception as e:
        logger.error(f"Error during test: {e}", exc_info=True)
        results["error"] = str(e)
    
    # Save final results regardless of success or failure
    final_result_file = "test_results/quick_test_results.json"
    with open(final_result_file, "w") as f:
        json.dump(results, f, indent=2)
    logger.info(f"Results saved to {final_result_file}")
    
    logger.info("=" * 50)
    
    return results

if __name__ == "__main__":
    asyncio.run(run_test())