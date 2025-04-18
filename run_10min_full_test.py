"""
10-Minute Full Pipeline Test

This script runs all pipeline stages for 10 minutes, focused on real token discovery.
Results are saved to a file for later analysis.
"""

import asyncio
import time
import logging
import json
import os
from datetime import datetime
import sys

# Configure logging to both file and console
os.makedirs("logs", exist_ok=True)
os.makedirs("test_results", exist_ok=True)

# Setup file handler
file_handler = logging.FileHandler(f"logs/full_pipeline_test_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
file_handler.setLevel(logging.INFO)
file_formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
file_handler.setFormatter(file_formatter)

# Setup console handler
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.INFO)
console_formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
console_handler.setFormatter(console_formatter)

# Configure root logger
logging.basicConfig(level=logging.INFO, handlers=[file_handler, console_handler])
logger = logging.getLogger("full_pipeline_test")

async def run_test():
    """Run a 10-minute test of the full pipeline with real token discovery"""
    from enhanced_dexscreener_discovery import discover_tokens
    from token_filter import filter_tokens, get_filter_stats, reset_filter_stats
    from security_verification import verify_batch_tokens, get_verification_stats, reset_verification_stats
    
    # Start test
    logger.info("Starting 10-minute full pipeline test")
    logger.info("=" * 50)
    test_start_time = time.time()
    max_test_time = 10 * 60  # 10 minutes
    
    # Dictionary to store test results
    test_results = {
        "start_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "duration": 0,
        "discovery": {
            "tokens_found": 0,
            "discovery_rate": 0,
            "time_taken": 0,
            "sample_tokens": []
        },
        "filtering": {
            "tokens_input": 0,
            "tokens_passed": 0,
            "pass_rate": 0,
            "time_taken": 0,
            "rejection_reasons": {}
        },
        "security": {
            "tokens_input": 0,
            "tokens_passed": 0,
            "pass_rate": 0,
            "time_taken": 0,
            "rejection_reasons": {}
        }
    }
    
    # Periodically save the results
    def save_results(filename=None):
        if not filename:
            filename = f"test_results/full_pipeline_test_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        # Update time duration
        test_results["duration"] = time.time() - test_start_time
        
        with open(filename, "w") as f:
            json.dump(test_results, f, indent=2)
        logger.info(f"Saved test results to {filename}")
    
    try:
        # Phase 1: Discovery (run as long as possible within time limit)
        phase_time_limit = max_test_time * 0.6  # Allocate 60% of time to discovery
        discovery_batch_size = 50
        discovered_tokens = []
        
        discovery_start = time.time()
        logger.info(f"Phase 1: Token Discovery (time limit: {phase_time_limit:.1f}s)")
        
        # Multiple discovery batches until time limit
        while (time.time() - discovery_start) < phase_time_limit:
            time_remaining = phase_time_limit - (time.time() - discovery_start)
            logger.info(f"Discovery time remaining: {time_remaining:.1f}s")
            
            batch_start = time.time()
            batch_tokens = await discover_tokens(max_tokens=discovery_batch_size, max_age_hours=48)
            batch_time = time.time() - batch_start
            
            discovered_tokens.extend(batch_tokens)
            logger.info(f"Discovered batch of {len(batch_tokens)} tokens in {batch_time:.2f}s. Total: {len(discovered_tokens)}")
            
            # Save sample tokens (first 3 from first batch)
            if len(test_results["discovery"]["sample_tokens"]) < 3 and batch_tokens:
                for token in batch_tokens[:3]:
                    sample = {
                        "symbol": token.get("symbol", "Unknown"),
                        "address": token.get("address", "No address"),
                        "age_hours": token.get("age_hours", "Unknown"),
                        "market_cap": token.get("market_cap", 0),
                        "volume_24h": token.get("volume_24h", 0),
                        "liquidity": token.get("liquidity", 0)
                    }
                    test_results["discovery"]["sample_tokens"].append(sample)
                    logger.info(f"Sample token: {token.get('symbol', 'Unknown')} - {token.get('address', 'No address')}")
                    logger.info(f"  Age: {token.get('age_hours', 'Unknown')} hours")
                    logger.info(f"  Market Cap: ${token.get('market_cap', 0):.2f}")
                    logger.info(f"  Volume 24h: ${token.get('volume_24h', 0):.2f}")
                    logger.info(f"  Liquidity: ${token.get('liquidity', 0):.2f}")
            
            # Don't overwhelm the API
            if time_remaining > 5:  # Only sleep if we have time to spare
                await asyncio.sleep(1)
        
        # Calculate discovery metrics
        discovery_time = time.time() - discovery_start
        discovery_rate = len(discovered_tokens) / (discovery_time / 60) if discovery_time > 0 else 0
        
        # Update test results
        test_results["discovery"]["tokens_found"] = len(discovered_tokens)
        test_results["discovery"]["time_taken"] = discovery_time
        test_results["discovery"]["discovery_rate"] = discovery_rate
        
        logger.info(f"Discovery phase completed in {discovery_time:.2f}s")
        logger.info(f"Found {len(discovered_tokens)} tokens ({discovery_rate:.1f} tokens/minute)")
        
        # Save tokens to file
        discovered_tokens_file = f"test_results/full_test_discovered_tokens_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(discovered_tokens_file, "w") as f:
            json.dump(discovered_tokens, f, indent=2)
        logger.info(f"Saved {len(discovered_tokens)} discovered tokens to {discovered_tokens_file}")
        
        # Save intermediate results
        save_results()
        
        # Phase 2: Filtering
        filtering_start = time.time()
        logger.info("Phase 2: Token Filtering")
        
        reset_filter_stats()
        filtered_tokens = filter_tokens(discovered_tokens)
        filtering_time = time.time() - filtering_start
        
        # Get filter stats
        filter_stats = get_filter_stats()
        
        # Update test results
        test_results["filtering"]["tokens_input"] = len(discovered_tokens)
        test_results["filtering"]["tokens_passed"] = len(filtered_tokens)
        test_results["filtering"]["pass_rate"] = len(filtered_tokens) / len(discovered_tokens) * 100 if discovered_tokens else 0
        test_results["filtering"]["time_taken"] = filtering_time
        test_results["filtering"]["rejection_reasons"] = filter_stats["rejection_reasons"]
        
        logger.info(f"Filtering completed in {filtering_time:.2f}s")
        logger.info(f"Filtered {len(discovered_tokens)} tokens: {len(filtered_tokens)} passed, " + 
                    f"{len(discovered_tokens) - len(filtered_tokens)} rejected " +
                    f"({test_results['filtering']['pass_rate']:.1f}% pass rate)")
        
        # Log rejection reasons
        logger.info("Filtering rejection reasons:")
        for reason, count in sorted(filter_stats["rejection_reasons"].items(), key=lambda x: x[1], reverse=True):
            if count > 0:
                logger.info(f"  - {reason}: {count}")
        
        # Save filtered tokens
        if filtered_tokens:
            # Log passed tokens
            logger.info(f"Tokens that passed filtering (showing first 5 of {len(filtered_tokens)}):")
            for i, token in enumerate(filtered_tokens[:5]):
                logger.info(f"  {i+1}. {token.get('symbol', 'Unknown')} - {token.get('address', 'No address')}")
                logger.info(f"     Market Cap: ${token.get('market_cap', 0):.2f}")
                logger.info(f"     Volume 24h: ${token.get('volume_24h', 0):.2f}")
                logger.info(f"     Liquidity: ${token.get('liquidity', 0):.2f}")
            
            # Save to file
            filtered_tokens_file = f"test_results/full_test_filtered_tokens_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(filtered_tokens_file, "w") as f:
                json.dump(filtered_tokens, f, indent=2)
            logger.info(f"Saved {len(filtered_tokens)} filtered tokens to {filtered_tokens_file}")
        
        # Save intermediate results
        save_results()
        
        # Phase 3: Security Verification
        logger.info("Phase 3: Security Verification")
        
        if not filtered_tokens:
            logger.info("No tokens to verify (all were filtered out)")
            test_results["security"]["tokens_input"] = 0
            test_results["security"]["tokens_passed"] = 0
            test_results["security"]["pass_rate"] = 0
            test_results["security"]["time_taken"] = 0
        else:
            # Limit to reasonable batch size for verification
            verification_batch_size = min(20, len(filtered_tokens))
            verification_tokens = filtered_tokens[:verification_batch_size]
            
            reset_verification_stats()
            verification_start = time.time()
            
            # Extract token addresses
            token_addresses = [token["address"] for token in verification_tokens]
            
            # Verify tokens
            verification_results = await verify_batch_tokens(token_addresses)
            verification_time = time.time() - verification_start
            
            # Count verified tokens
            verified_tokens = []
            for token in verification_tokens:
                address = token["address"]
                if address in verification_results and verification_results[address]["passed"]:
                    token_with_security = token.copy()
                    token_with_security["security"] = verification_results[address]
                    verified_tokens.append(token_with_security)
            
            # Get verification stats
            verification_stats = get_verification_stats()
            
            # Update test results
            test_results["security"]["tokens_input"] = len(token_addresses)
            test_results["security"]["tokens_passed"] = len(verified_tokens)
            test_results["security"]["pass_rate"] = len(verified_tokens) / len(token_addresses) * 100 if token_addresses else 0
            test_results["security"]["time_taken"] = verification_time
            test_results["security"]["rejection_reasons"] = verification_stats["rejection_reasons"]
            
            logger.info(f"Security verification completed in {verification_time:.2f}s")
            logger.info(f"Verified {len(token_addresses)} tokens: {len(verified_tokens)} passed, " + 
                        f"{len(token_addresses) - len(verified_tokens)} rejected " +
                        f"({test_results['security']['pass_rate']:.1f}% pass rate)")
            
            # Log verification reasons
            logger.info("Verification rejection reasons:")
            for reason, count in sorted(verification_stats["rejection_reasons"].items(), key=lambda x: x[1], reverse=True):
                if count > 0:
                    logger.info(f"  - {reason}: {count}")
            
            # Save verified tokens
            if verified_tokens:
                logger.info(f"Tokens that passed security verification (showing first 5 of {len(verified_tokens)}):")
                for i, token in enumerate(verified_tokens[:5]):
                    logger.info(f"  {i+1}. {token.get('symbol', 'Unknown')} - {token.get('address', 'No address')}")
                    logger.info(f"     Market Cap: ${token.get('market_cap', 0):.2f}")
                    logger.info(f"     Risk Level: {token.get('security', {}).get('risk_level', 'Unknown')}/5")
                    logger.info(f"     Risk Score: {token.get('security', {}).get('risk_score', 'Unknown')}/100")
                
                # Save to file
                verified_tokens_file = f"test_results/full_test_verified_tokens_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                with open(verified_tokens_file, "w") as f:
                    json.dump(verified_tokens, f, indent=2)
                logger.info(f"Saved {len(verified_tokens)} verified tokens to {verified_tokens_file}")
        
        # Complete test results
        test_duration = time.time() - test_start_time
        test_results["duration"] = test_duration
        
        # Display test summary
        logger.info("\nTest Summary:")
        logger.info(f"Total test time: {test_duration:.2f}s")
        logger.info(f"Discovery: {test_results['discovery']['tokens_found']} tokens found in {test_results['discovery']['time_taken']:.2f}s ({test_results['discovery']['discovery_rate']:.1f} tokens/minute)")
        logger.info(f"Filtering: {test_results['filtering']['tokens_passed']}/{test_results['filtering']['tokens_input']} passed ({test_results['filtering']['pass_rate']:.1f}%) in {test_results['filtering']['time_taken']:.2f}s")
        logger.info(f"Security: {test_results['security']['tokens_passed']}/{test_results['security']['tokens_input']} passed ({test_results['security']['pass_rate']:.1f}%) in {test_results['security']['time_taken']:.2f}s")
        
    except Exception as e:
        logger.error(f"Error during test: {e}", exc_info=True)
        test_results["error"] = str(e)
    finally:
        # Ensure results are saved
        final_result_file = f"test_results/full_pipeline_test_final_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        save_results(final_result_file)
        logger.info("=" * 50)
        logger.info(f"Test completed. Final results saved to {final_result_file}")
        
        return test_results

if __name__ == "__main__":
    asyncio.run(run_test())