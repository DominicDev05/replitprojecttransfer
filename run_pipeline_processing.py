#!/usr/bin/env python3
"""
Pipeline Processing Script

This script processes discovered tokens through the full pipeline:
1. Filtering
2. Security verification with Helius API
3. Social verification
"""

import asyncio
import json
import logging
import os
import sys
import time
from typing import List, Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("pipeline_processing.log")
    ]
)
logger = logging.getLogger("pipeline_processing")

async def process_pipeline():
    """Process discovered tokens through the full pipeline"""
    try:
        logger.info("Starting full pipeline processing")
        
        # Make sure data directory exists
        os.makedirs("data", exist_ok=True)
        
        # Load discovered tokens
        try:
            with open("data/latest_discovered.json", "r") as f:
                tokens = json.load(f)
        except FileNotFoundError:
            try:
                # Fallback to the main discovered tokens file
                with open("discovered_tokens.json", "r") as f:
                    tokens = json.load(f)
                    
                    # Also save to data directory
                    with open("data/latest_discovered.json", "w") as f:
                        json.dump(tokens, f, indent=2)
            except FileNotFoundError:
                logger.error("No discovered tokens file found")
                return
            
        if not tokens:
            logger.warning("No tokens to process")
            return
            
        logger.info(f"Loaded {len(tokens)} tokens for processing")
            
        # Import pipeline components
        try:
            from token_filter import filter_tokens
        except ImportError:
            logger.error("Could not import token_filter module")
            return
            
        try:
            from security_verification import verify_batch_tokens
        except ImportError:
            logger.error("Could not import security_verification module")
            return
            
        try:
            from social_verification import verify_batch_social_signals
        except ImportError:
            logger.error("Could not import social_verification module")
            return
        
        # Step 1: Apply filters
        logger.info(f"Applying filters to {len(tokens)} discovered tokens")
        filtered_tokens = filter_tokens(tokens)
        logger.info(f"Filter passed: {len(filtered_tokens)}/{len(tokens)} tokens")
        with open("data/latest_filtered.json", "w") as f:
            json.dump(filtered_tokens, f, indent=2)
        
        if not filtered_tokens:
            logger.warning("No tokens passed filtering")
            with open("data/latest_verified.json", "w") as f:
                json.dump([], f, indent=2)
            with open("data/latest_social_verified.json", "w") as f:
                json.dump([], f, indent=2)
            _update_stats(len(tokens), 0, 0, 0)
            return
        
        # Step 2: Security verification with Helius API
        logger.info(f"Performing security verification on {len(filtered_tokens)} tokens")
        token_addresses = [t["address"] for t in filtered_tokens if "address" in t]
        security_results = await verify_batch_tokens(token_addresses)
        
        # Extract tokens that passed security verification
        security_verified = []
        for token in filtered_tokens:
            if token.get("address") in security_results and security_results[token.get("address")].get("passed", False):
                # Add security data to token
                security_data = security_results[token.get("address")]
                token["security_score"] = security_data.get("security_score", 0)
                token["risk_level"] = security_data.get("details", {}).get("risk_level", 5)
                security_verified.append(token)
        
        logger.info(f"Security verification passed: {len(security_verified)}/{len(filtered_tokens)} tokens")
        with open("data/latest_verified.json", "w") as f:
            json.dump(security_verified, f, indent=2)
        
        if not security_verified:
            logger.warning("No tokens passed security verification")
            with open("data/latest_social_verified.json", "w") as f:
                json.dump([], f, indent=2)
            _update_stats(len(tokens), len(filtered_tokens), 0, 0)
            return
        
        # Step 3: Social verification
        logger.info(f"Performing social verification on {len(security_verified)} tokens")
        social_results = await verify_batch_social_signals(security_verified)
        
        # Extract tokens that passed social verification
        social_verified = []
        for token in security_verified:
            if token.get("address") in social_results and social_results[token.get("address")].get("passed", False):
                social_data = social_results[token.get("address")]
                # Add social data to token
                token["social_score"] = social_data.get("score", 0)
                token["twitter_score"] = social_data.get("twitter_score", 0)
                token["telegram_score"] = social_data.get("telegram_score", 0)
                social_verified.append(token)
        
        logger.info(f"Social verification passed: {len(social_verified)}/{len(security_verified)} tokens")
        with open("data/latest_social_verified.json", "w") as f:
            json.dump(social_verified, f, indent=2)
        
        # Update discovery stats
        _update_stats(len(tokens), len(filtered_tokens), len(security_verified), len(social_verified))
        
        logger.info("Full pipeline processing completed successfully")
        
        # Log a summary of successful tokens
        _log_successful_tokens(social_verified)
        
    except Exception as e:
        logger.error(f"Error during pipeline processing: {e}")
        logger.exception("Details:")

def _update_stats(discovered_count, filtered_count, security_verified_count, social_verified_count):
    """Update discovery stats"""
    stats = {
        "timestamp": int(time.time()),
        "discoveries": {
            "total": discovered_count,
            "latest": discovered_count
        },
        "filtered": {
            "total_passed": filtered_count,
            "pass_rate": round(filtered_count / discovered_count * 100) if discovered_count else 0,
        },
        "verified": {
            "total_passed": security_verified_count,
            "pass_rate": round(security_verified_count / filtered_count * 100) if filtered_count else 0,
        },
        "social_verified": {
            "total_passed": social_verified_count,
            "pass_rate": round(social_verified_count / security_verified_count * 100) if security_verified_count else 0,
        }
    }
    with open("data/discovery_stats.json", "w") as f:
        json.dump(stats, f, indent=2)
    
    logger.info(f"Updated stats: {stats}")

def _log_successful_tokens(tokens):
    """Log a summary of successful tokens"""
    if not tokens:
        return
        
    logger.info(f"\n=== {len(tokens)} Tokens Passed All Verification ===")
    for i, token in enumerate(tokens):
        symbol = token.get("symbol", "Unknown")
        name = token.get("name", "Unknown Token")
        market_cap = token.get("fdv", 0)
        security_score = token.get("security_score", 0)
        social_score = token.get("social_score", 0)
        
        logger.info(f"{i+1}. {symbol} - {name}")
        logger.info(f"   Market Cap: ${float(market_cap):,.2f}")
        logger.info(f"   Security Score: {security_score}/100")
        logger.info(f"   Social Score: {social_score}/100")
        
    logger.info("=============================================")

if __name__ == "__main__":
    asyncio.run(process_pipeline())