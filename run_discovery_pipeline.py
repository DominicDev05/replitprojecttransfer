"""
Discovery Pipeline Runner

This script runs the memecoin discovery pipeline:
1. Discover new tokens using DexScreener
2. Filter tokens based on criteria
3. Verify token security
"""

import asyncio
import json
import logging
import os
import time
from datetime import datetime
from typing import Dict, List, Any

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("discovery_pipeline")

# Make sure data directory exists
os.makedirs("data", exist_ok=True)

# Import pipeline modules
from enhanced_dexscreener_discovery import discover_tokens
from token_filter import filter_tokens, get_filter_stats
from security_verification import verify_batch_tokens

# Pipeline metrics
pipeline_metrics = {
    "start_time": None,
    "end_time": None,
    "discovery": {
        "tokens_found": 0,
        "tokens_per_minute": 0,
        "elapsed_seconds": 0
    },
    "filtering": {
        "tokens_in": 0,
        "tokens_out": 0,
        "pass_rate": 0,
        "elapsed_seconds": 0,
        "rejection_reasons": {}
    },
    "security": {
        "tokens_in": 0,
        "tokens_passed": 0,
        "tokens_failed": 0,
        "pass_rate": 0,
        "elapsed_seconds": 0
    }
}

def save_metrics():
    """Save pipeline metrics to file"""
    metrics_file = "data/pipeline_metrics.json"
    try:
        with open(metrics_file, "w") as f:
            json.dump(pipeline_metrics, f, indent=2)
        logger.info(f"Saved pipeline metrics to {metrics_file}")
    except Exception as e:
        logger.error(f"Error saving metrics: {str(e)}")

async def run_discovery(max_tokens=100, max_age_hours=48):
    """Run token discovery"""
    logger.info(f"Starting token discovery (max: {max_tokens}, max age: {max_age_hours}h)")
    
    start_time = time.time()
    discovered_tokens = await discover_tokens(max_tokens=max_tokens, max_age_hours=max_age_hours)
    elapsed_time = time.time() - start_time
    
    # Save to file
    discovery_file = "data/discovered_tokens.json"
    try:
        with open(discovery_file, "w") as f:
            json.dump(discovered_tokens, f, indent=2)
        logger.info(f"Saved {len(discovered_tokens)} discovered tokens to {discovery_file}")
    except Exception as e:
        logger.error(f"Error saving discovered tokens: {str(e)}")
    
    # Update metrics
    tokens_per_minute = len(discovered_tokens) / (elapsed_time / 60) if elapsed_time > 0 else 0
    pipeline_metrics["discovery"] = {
        "tokens_found": len(discovered_tokens),
        "tokens_per_minute": round(tokens_per_minute, 1),
        "elapsed_seconds": round(elapsed_time, 2)
    }
    
    logger.info(f"Discovery completed: {len(discovered_tokens)} tokens in {elapsed_time:.2f}s ({tokens_per_minute:.1f} tokens/min)")
    
    return discovered_tokens

def run_filtering(tokens):
    """Run token filtering"""
    logger.info(f"Starting token filtering with {len(tokens)} tokens")
    
    start_time = time.time()
    filtered_tokens = filter_tokens(tokens)
    elapsed_time = time.time() - start_time
    
    # Save to file
    filtered_file = "data/filtered_tokens.json"
    try:
        with open(filtered_file, "w") as f:
            json.dump(filtered_tokens, f, indent=2)
        logger.info(f"Saved {len(filtered_tokens)} filtered tokens to {filtered_file}")
    except Exception as e:
        logger.error(f"Error saving filtered tokens: {str(e)}")
    
    # Get filter stats
    stats = get_filter_stats()
    
    # Update metrics
    pass_rate = len(filtered_tokens) / len(tokens) if tokens else 0
    pipeline_metrics["filtering"] = {
        "tokens_in": len(tokens),
        "tokens_out": len(filtered_tokens),
        "pass_rate": round(pass_rate * 100),
        "elapsed_seconds": round(elapsed_time, 2),
        "rejection_reasons": stats["rejection_reasons"]
    }
    
    logger.info(f"Filtering completed: {len(filtered_tokens)}/{len(tokens)} tokens passed ({pass_rate:.1%})")
    
    return filtered_tokens

async def run_security_verification(tokens):
    """Run security verification"""
    logger.info(f"Starting security verification with {len(tokens)} tokens")
    
    if not tokens:
        logger.warning("No tokens to verify")
        pipeline_metrics["security"] = {
            "tokens_in": 0,
            "tokens_passed": 0,
            "tokens_failed": 0,
            "pass_rate": 0,
            "elapsed_seconds": 0
        }
        return []
    
    start_time = time.time()
    
    # Extract token addresses
    token_addresses = [token["address"] for token in tokens]
    
    # Run verification
    verification_results = await verify_batch_tokens(token_addresses)
    elapsed_time = time.time() - start_time
    
    # Process results - create list of verified tokens
    verified_tokens = []
    passed_count = 0
    failed_count = 0
    
    for token in tokens:
        address = token["address"]
        if address in verification_results and verification_results[address]["passed"]:
            # Add verification results to token
            token["security_verified"] = True
            token["security_score"] = verification_results[address]["safety_score"]
            token["mint_disabled"] = verification_results[address]["mint_disabled"]
            token["liquidity_locked"] = verification_results[address]["liquidity_locked"]
            token["security_issues"] = verification_results[address]["issues"]
            
            verified_tokens.append(token)
            passed_count += 1
        else:
            failed_count += 1
            if address in verification_results:
                logger.info(f"Token {token.get('symbol', 'unknown')} failed security: {', '.join(verification_results[address]['issues'])}")
    
    # Save to file
    verified_file = "data/verified_tokens.json"
    try:
        with open(verified_file, "w") as f:
            json.dump(verified_tokens, f, indent=2)
        logger.info(f"Saved {len(verified_tokens)} verified tokens to {verified_file}")
    except Exception as e:
        logger.error(f"Error saving verified tokens: {str(e)}")
    
    # Save raw verification results
    results_file = "data/verification_results.json"
    try:
        with open(results_file, "w") as f:
            json.dump(verification_results, f, indent=2)
        logger.info(f"Saved verification results to {results_file}")
    except Exception as e:
        logger.error(f"Error saving verification results: {str(e)}")
    
    # Update metrics
    pass_rate = passed_count / len(tokens) if tokens else 0
    pipeline_metrics["security"] = {
        "tokens_in": len(tokens),
        "tokens_passed": passed_count,
        "tokens_failed": failed_count,
        "pass_rate": round(pass_rate * 100),
        "elapsed_seconds": round(elapsed_time, 2)
    }
    
    logger.info(f"Security verification completed: {passed_count}/{len(tokens)} tokens passed ({pass_rate:.1%})")
    
    return verified_tokens

async def run_pipeline():
    """Run the complete pipeline"""
    logger.info("Starting memecoin discovery pipeline...")
    
    # Record start time
    pipeline_metrics["start_time"] = datetime.now().isoformat()
    
    # Stage 1: Discovery
    discovered_tokens = await run_discovery(max_tokens=100, max_age_hours=48)
    
    # Stage 2: Filtering
    filtered_tokens = run_filtering(discovered_tokens)
    
    # Stage 3: Security Verification
    verified_tokens = await run_security_verification(filtered_tokens)
    
    # Record end time
    pipeline_metrics["end_time"] = datetime.now().isoformat()
    
    # Save final metrics
    save_metrics()
    
    # Print summary
    print("\n==========================================")
    print("PIPELINE EXECUTION SUMMARY")
    print("==========================================")
    print(f"Discovery: {len(discovered_tokens)} tokens found")
    print(f"  Rate: {pipeline_metrics['discovery']['tokens_per_minute']} tokens/minute")
    print(f"  Time: {pipeline_metrics['discovery']['elapsed_seconds']:.2f} seconds")
    print()
    print(f"Filtering: {len(filtered_tokens)}/{len(discovered_tokens)} tokens passed ({pipeline_metrics['filtering']['pass_rate']}%)")
    print(f"  Time: {pipeline_metrics['filtering']['elapsed_seconds']:.2f} seconds")
    print(f"  Top rejection reasons:")
    for reason, count in sorted(pipeline_metrics["filtering"]["rejection_reasons"].items(), key=lambda x: x[1], reverse=True)[:3]:
        if count > 0:
            print(f"    - {reason}: {count}")
    print()
    print(f"Security: {pipeline_metrics['security']['tokens_passed']}/{pipeline_metrics['security']['tokens_in']} tokens passed ({pipeline_metrics['security']['pass_rate']}%)")
    print(f"  Time: {pipeline_metrics['security']['elapsed_seconds']:.2f} seconds")
    print("\nVerified tokens:")
    for i, token in enumerate(verified_tokens[:5]):  # Show up to 5 tokens
        print(f"  - {token['symbol']} ({token['address'][:8]}...)")
    if len(verified_tokens) > 5:
        print(f"  - ...and {len(verified_tokens) - 5} more")
    print("==========================================")
    
    return {
        "discovered": len(discovered_tokens),
        "filtered": len(filtered_tokens),
        "verified": len(verified_tokens),
        "metrics": pipeline_metrics
    }

if __name__ == "__main__":
    asyncio.run(run_pipeline())