"""
Complete Discovery Pipeline

This module integrates all the pipeline stages:
1. Token Discovery
2. Filtering
3. Security Verification
4. Social Verification

The complete pipeline can be run once or in continuous mode.
"""

import asyncio
import time
import logging
import json
import os
from datetime import datetime
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("discovery_pipeline")

# Make sure output directories exist
os.makedirs("data", exist_ok=True)

async def run_pipeline_once(
    max_tokens: int = 50,
    max_age_hours: int = 48,
    save_results: bool = True
):
    """
    Run the complete pipeline once
    
    Parameters:
    - max_tokens: Maximum tokens to discover
    - max_age_hours: Maximum token age in hours
    - save_results: Whether to save results to files
    
    Returns:
    - dict: Pipeline results
    """
    from enhanced_dexscreener_discovery import discover_tokens
    from token_filter import filter_tokens, get_filter_stats, reset_filter_stats
    from security_verification import verify_batch_tokens, get_verification_stats as get_security_stats, reset_verification_stats as reset_security_stats
    from social_verification import verify_batch_social_signals, get_verification_stats as get_social_stats, reset_verification_stats as reset_social_stats
    
    # Record start time
    start_time = time.time()
    
    # Pipeline results
    results = {
        "run_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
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
            },
            "social": {
                "tokens_input": 0,
                "tokens_passed": 0,
                "rejection_reasons": {},
                "time_taken": 0
            }
        },
        "final_signals": [],
        "total_time": 0
    }
    
    logger.info("Starting complete discovery pipeline")
    logger.info("=" * 50)
    
    try:
        # Phase 1: Discovery
        logger.info(f"Phase 1: Discovery (max tokens: {max_tokens}, max age: {max_age_hours}h)")
        discovery_start = time.time()
        
        tokens = await discover_tokens(max_tokens=max_tokens, max_age_hours=max_age_hours)
        discovery_time = time.time() - discovery_start
        
        # Update results
        results["phases"]["discovery"]["tokens_found"] = len(tokens)
        results["phases"]["discovery"]["time_taken"] = discovery_time
        
        logger.info(f"Found {len(tokens)} tokens in {discovery_time:.2f} seconds")
        
        # Save discovered tokens
        if save_results:
            discovered_file = f"data/discovered_tokens_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(discovered_file, "w") as f:
                json.dump(tokens, f, indent=2)
            logger.info(f"Saved discovered tokens to {discovered_file}")
        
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
        filter_pass_rate = len(filtered_tokens) / len(tokens) * 100 if tokens else 0
        
        logger.info(f"Filtered {len(tokens)} tokens: {len(filtered_tokens)} passed, " + 
                    f"{len(tokens) - len(filtered_tokens)} rejected " +
                    f"({filter_pass_rate:.1f}% pass rate)")
        
        # Log rejection reasons
        logger.info("Filtering rejection reasons:")
        for reason, count in sorted(filter_stats["rejection_reasons"].items(), key=lambda x: x[1], reverse=True):
            if count > 0:
                logger.info(f"  - {reason}: {count}")
        
        # Save filtered tokens
        if save_results and filtered_tokens:
            filtered_file = f"data/filtered_tokens_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(filtered_file, "w") as f:
                json.dump(filtered_tokens, f, indent=2)
            logger.info(f"Saved filtered tokens to {filtered_file}")
        
        # Phase 3: Security Verification
        logger.info("\nPhase 3: Security Verification")
        
        if not filtered_tokens:
            logger.info("No tokens to verify (all were filtered out)")
            results["phases"]["security"]["tokens_input"] = 0
            results["phases"]["security"]["tokens_passed"] = 0
            results["phases"]["security"]["time_taken"] = 0
            security_verified_tokens = []
        else:
            reset_security_stats()
            security_start = time.time()
            
            # Extract token addresses
            token_addresses = [token["address"] for token in filtered_tokens]
            
            # Verify tokens
            security_results = await verify_batch_tokens(token_addresses)
            security_time = time.time() - security_start
            
            # Count verified tokens
            security_verified_tokens = []
            for token in filtered_tokens:
                address = token["address"]
                if address in security_results and security_results[address]["passed"]:
                    # Add security results to token data
                    token_with_security = token.copy()
                    token_with_security["security"] = security_results[address]
                    security_verified_tokens.append(token_with_security)
            
            # Get security stats
            security_stats = get_security_stats()
            
            # Update results
            results["phases"]["security"]["tokens_input"] = len(token_addresses)
            results["phases"]["security"]["tokens_passed"] = len(security_verified_tokens)
            results["phases"]["security"]["rejection_reasons"] = security_stats["rejection_reasons"]
            results["phases"]["security"]["time_taken"] = security_time
            
            # Calculate security pass rate
            security_pass_rate = len(security_verified_tokens) / len(token_addresses) * 100 if token_addresses else 0
            
            logger.info(f"Security verified {len(token_addresses)} tokens: {len(security_verified_tokens)} passed, " + 
                        f"{len(token_addresses) - len(security_verified_tokens)} rejected " +
                        f"({security_pass_rate:.1f}% pass rate)")
            
            # Log rejection reasons
            logger.info("Security rejection reasons:")
            for reason, count in sorted(security_stats["rejection_reasons"].items(), key=lambda x: x[1], reverse=True):
                if count > 0:
                    logger.info(f"  - {reason}: {count}")
            
            # Save security verified tokens
            if save_results and security_verified_tokens:
                security_file = f"data/security_verified_tokens_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                with open(security_file, "w") as f:
                    json.dump(security_verified_tokens, f, indent=2)
                logger.info(f"Saved security verified tokens to {security_file}")
        
        # Phase 4: Social Verification
        logger.info("\nPhase 4: Social Verification")
        
        if not security_verified_tokens:
            logger.info("No tokens to verify social signals (all were rejected in security)")
            results["phases"]["social"]["tokens_input"] = 0
            results["phases"]["social"]["tokens_passed"] = 0
            results["phases"]["social"]["time_taken"] = 0
            social_verified_tokens = []
        else:
            reset_social_stats()
            social_start = time.time()
            
            # Verify social signals
            social_results = await verify_batch_social_signals(security_verified_tokens)
            social_time = time.time() - social_start
            
            # Count tokens that passed social verification
            social_verified_tokens = []
            for token in security_verified_tokens:
                address = token["address"]
                if address in social_results and social_results[address]["passed"]:
                    # Add social results to token data
                    token_with_social = token.copy()
                    token_with_social["social"] = social_results[address]
                    social_verified_tokens.append(token_with_social)
            
            # Get social stats
            social_stats = get_social_stats()
            
            # Update results
            results["phases"]["social"]["tokens_input"] = len(security_verified_tokens)
            results["phases"]["social"]["tokens_passed"] = len(social_verified_tokens)
            results["phases"]["social"]["rejection_reasons"] = social_stats["rejection_reasons"]
            results["phases"]["social"]["time_taken"] = social_time
            
            # Calculate social pass rate
            social_pass_rate = len(social_verified_tokens) / len(security_verified_tokens) * 100 if security_verified_tokens else 0
            
            logger.info(f"Social verified {len(security_verified_tokens)} tokens: {len(social_verified_tokens)} passed, " + 
                        f"{len(security_verified_tokens) - len(social_verified_tokens)} rejected " +
                        f"({social_pass_rate:.1f}% pass rate)")
            
            # Log rejection reasons
            logger.info("Social rejection reasons:")
            for reason, count in sorted(social_stats["rejection_reasons"].items(), key=lambda x: x[1], reverse=True):
                if count > 0:
                    logger.info(f"  - {reason}: {count}")
            
            # Save social verified tokens
            if save_results and social_verified_tokens:
                social_file = f"data/social_verified_tokens_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                with open(social_file, "w") as f:
                    json.dump(social_verified_tokens, f, indent=2)
                logger.info(f"Saved social verified tokens to {social_file}")
        
        # Final tokens (passed all verification)
        results["final_signals"] = [
            {
                "symbol": token.get("symbol", ""),
                "name": token.get("name", ""),
                "address": token.get("address", ""),
                "market_cap": token.get("market_cap", 0),
                "volume_24h": token.get("volume_24h", 0),
                "price_usd": token.get("price_usd", 0),
                "security_score": token.get("security", {}).get("risk_score", 0),
                "social_score": token.get("social", {}).get("score", 0),
                "discovery_time": token.get("discovery_time", "")
            }
            for token in social_verified_tokens
        ]
        
        # Calculate total time
        total_time = time.time() - start_time
        results["total_time"] = total_time
        
        # Display summary
        logger.info("\nPipeline Summary:")
        logger.info(f"Total time: {total_time:.2f} seconds")
        logger.info(f"Discovery: {results['phases']['discovery']['tokens_found']} tokens found")
        logger.info(f"Filtering: {results['phases']['filtering']['tokens_passed']}/{results['phases']['filtering']['tokens_input']} passed")
        logger.info(f"Security: {results['phases']['security']['tokens_passed']}/{results['phases']['security']['tokens_input']} passed")
        logger.info(f"Social: {results['phases']['social']['tokens_passed']}/{results['phases']['social']['tokens_input']} passed")
        logger.info(f"Final signals: {len(results['final_signals'])} tokens")
        
        # Show final signals
        if results["final_signals"]:
            logger.info("\nFinal Token Signals:")
            for i, token in enumerate(results["final_signals"]):
                logger.info(f"  {i+1}. {token['symbol']} - {token['address']}")
                logger.info(f"     Market Cap: ${token['market_cap']:.2f}")
                logger.info(f"     Price: ${token['price_usd']:.6f}")
                logger.info(f"     Security Score: {100 - token['security_score']}/100")
                logger.info(f"     Social Score: {token['social_score']}/100")
        
        # Save final pipeline results
        if save_results:
            pipeline_file = f"data/pipeline_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(pipeline_file, "w") as f:
                json.dump(results, f, indent=2)
            logger.info(f"\nSaved pipeline results to {pipeline_file}")
    
    except Exception as e:
        logger.error(f"Error running pipeline: {e}", exc_info=True)
        results["error"] = str(e)
        
        # Save error results
        if save_results:
            error_file = f"data/pipeline_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(error_file, "w") as f:
                json.dump(results, f, indent=2)
            logger.error(f"Saved error details to {error_file}")
    
    logger.info("=" * 50)
    
    return results

async def run_continuous_pipeline(
    interval_minutes: int = 30,
    max_tokens: int = 50,
    max_age_hours: int = 48
):
    """
    Run the pipeline continuously at specified intervals
    
    Parameters:
    - interval_minutes: Interval between pipeline runs in minutes
    - max_tokens: Maximum tokens to discover per run
    - max_age_hours: Maximum token age in hours
    """
    logger.info(f"Starting continuous pipeline (interval: {interval_minutes} minutes)")
    
    run_count = 0
    
    try:
        while True:
            run_count += 1
            logger.info(f"\nPipeline Run #{run_count}")
            logger.info(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            
            # Run the pipeline once
            await run_pipeline_once(max_tokens, max_age_hours)
            
            # Wait for the next interval
            logger.info(f"Waiting {interval_minutes} minutes until next run...")
            await asyncio.sleep(interval_minutes * 60)
    
    except KeyboardInterrupt:
        logger.info("Pipeline stopped by user")
    except Exception as e:
        logger.error(f"Continuous pipeline error: {e}", exc_info=True)

async def run_test():
    """Run a test of the complete pipeline with minimal tokens"""
    # Run with smaller limits for quick testing
    return await run_pipeline_once(max_tokens=10, max_age_hours=48)

if __name__ == "__main__":
    # Check if "continuous" argument is provided
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "continuous":
        # Run in continuous mode
        asyncio.run(run_continuous_pipeline())
    else:
        # Run once
        asyncio.run(run_test())