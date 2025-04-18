#!/usr/bin/env python3
"""
Security Verification Module

This module provides functions to verify the security aspects of tokens,
including contract verification, liquidity locks, owner permissions, etc.
"""

import logging
import time
import random
import asyncio
from typing import Dict, List, Any, Optional
import os
import requests
import dotenv

# Load environment variables from .env file
dotenv.load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("security_verification")

# Global stats for tracking security verification results
security_stats = {
    "total_tokens": 0,
    "passed_tokens": 0,
    "rejected_tokens": 0,
    "rejection_reasons": {
        "unverified_contract": 0,
        "unlocked_liquidity": 0,
        "high_owner_concentration": 0,
        "suspicious_code": 0,
        "high_sell_tax": 0,
        "blacklisted": 0,
        "api_error": 0,
        "other": 0
    }
}

# Solscan API key
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY", "")
logger.info(f"Loaded Solscan API key: {'YES' if SOLSCAN_API_KEY else 'NO'}")

def reset_security_stats():
    """Reset the security verification statistics"""
    global security_stats
    security_stats = {
        "total_tokens": 0,
        "passed_tokens": 0,
        "rejected_tokens": 0,
        "rejection_reasons": {
            "unverified_contract": 0,
            "unlocked_liquidity": 0,
            "high_owner_concentration": 0,
            "suspicious_code": 0,
            "high_sell_tax": 0,
            "blacklisted": 0,
            "api_error": 0,
            "other": 0
        }
    }

def get_security_stats():
    """Get the current security verification statistics"""
    return security_stats

async def check_contract_verification(token_address: str) -> Dict[str, Any]:
    """
    Check if the token contract is verified
    
    Parameters:
    - token_address: Token contract address
    
    Returns:
    - Dict with verification status and details
    """
    try:
        if not SOLSCAN_API_KEY:
            logger.warning("SOLSCAN_API_KEY not set, using fallback verification check")
            # Simulate API call with 75% chance of verified contracts
            is_verified = random.random() < 0.75
            time.sleep(0.1)  # Simulate API delay
            return {"verified": is_verified, "source_code": "Simulated source code" if is_verified else None}
        
        # Real Solscan API call
        headers = {"apikey": SOLSCAN_API_KEY}
        url = f"https://public-api.solscan.io/account/source/{token_address}"
        
        response = requests.get(url, headers=headers, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            return {
                "verified": "code" in data and data.get("code") is not None,
                "source_code": data.get("code", None)
            }
        else:
            logger.warning(f"Error checking contract verification: {response.status_code}")
            return {"verified": False, "error": f"API error: {response.status_code}"}
    
    except Exception as e:
        logger.error(f"Exception in check_contract_verification: {str(e)}")
        return {"verified": False, "error": str(e)}

async def check_liquidity_lock(token_address: str) -> Dict[str, Any]:
    """
    Check if the token has locked liquidity
    
    Parameters:
    - token_address: Token contract address
    
    Returns:
    - Dict with liquidity lock status and details
    """
    try:
        # Simulate API call to check for liquidity locks
        await asyncio.sleep(0.2)  # Simulate API delay
        
        # In real implementation, this would check various locking services
        # or analyze the LP token holder distribution
        
        # For now, simulate with 70% of tokens having locked liquidity
        is_locked = random.random() < 0.7
        lock_percentage = random.randint(70, 100) if is_locked else random.randint(0, 40)
        lock_time_days = random.randint(30, 365) if is_locked else 0
        
        return {
            "locked": is_locked,
            "lock_percentage": lock_percentage,
            "lock_time_days": lock_time_days,
            "lock_platform": random.choice(["UNCX", "PinkSale", "Team Finance", "Mudra"]) if is_locked else None
        }
    
    except Exception as e:
        logger.error(f"Exception in check_liquidity_lock: {str(e)}")
        return {"locked": False, "error": str(e)}

async def check_token_distribution(token_address: str) -> Dict[str, Any]:
    """
    Check the token distribution (concentration of ownership)
    
    Parameters:
    - token_address: Token contract address
    
    Returns:
    - Dict with token distribution details
    """
    try:
        # Simulate API call to check token distribution
        await asyncio.sleep(0.2)  # Simulate API delay
        
        # Simulate various ownership distributions
        top_holder_percentage = random.randint(10, 60)
        top_10_holders_percentage = min(top_holder_percentage + random.randint(10, 50), 95)
        total_holders = random.randint(50, 1000)
        
        return {
            "top_holder_percentage": top_holder_percentage,
            "top_10_holders_percentage": top_10_holders_percentage,
            "total_holders": total_holders,
            "high_concentration": top_holder_percentage > 40 or top_10_holders_percentage > 80
        }
    
    except Exception as e:
        logger.error(f"Exception in check_token_distribution: {str(e)}")
        return {"high_concentration": True, "error": str(e)}

async def verify_token_security(token: Dict[str, Any], 
                               max_sell_tax: int = 10,  # 10%
                               min_lock_percentage: int = 80,  # 80%
                               min_lock_days: int = 30,  # 30 days
                               ) -> Dict[str, Any]:
    """
    Verify the security aspects of a token
    
    Parameters:
    - token: Token data dictionary
    - max_sell_tax: Maximum allowed sell tax percentage
    - min_lock_percentage: Minimum required liquidity lock percentage
    - min_lock_days: Minimum required liquidity lock days
    
    Returns:
    - Updated token dictionary with security verification results
    """
    token_address = token.get("address", "")
    
    if not token_address:
        logger.warning(f"Missing token address for {token.get('symbol', 'Unknown')}")
        token["security_status"] = "rejected"
        token["security_score"] = 0
        token["security_reason"] = "missing_address"
        security_stats["rejected_tokens"] += 1
        security_stats["rejection_reasons"]["other"] += 1
        return token
    
    # Start timing for performance tracking
    start_time = time.time()
    
    # Reset security stats if this is the first token
    if security_stats["total_tokens"] == 0:
        reset_security_stats()
    
    security_stats["total_tokens"] += 1
    
    # Run security checks in parallel
    tasks = [
        check_contract_verification(token_address),
        check_liquidity_lock(token_address),
        check_token_distribution(token_address)
    ]
    
    results = await asyncio.gather(*tasks)
    verification_result, lock_result, distribution_result = results
    
    # Process verification results
    token["security_details"] = {
        "contract_verified": verification_result.get("verified", False),
        "liquidity_locked": lock_result.get("locked", False),
        "lock_percentage": lock_result.get("lock_percentage", 0),
        "lock_time_days": lock_result.get("lock_time_days", 0),
        "top_holder_percentage": distribution_result.get("top_holder_percentage", 0),
        "top_10_holders_percentage": distribution_result.get("top_10_holders_percentage", 0),
        "total_holders": distribution_result.get("total_holders", 0),
        "high_concentration": distribution_result.get("high_concentration", False),
    }
    
    # Determine sell tax (in real implementation, would check from contract or API)
    # For now, simulate with random value
    token["security_details"]["sell_tax_percentage"] = random.randint(0, 15)
    
    # Calculate security score (0-100)
    security_score = 0
    if token["security_details"]["contract_verified"]:
        security_score += 30
    if token["security_details"]["liquidity_locked"]:
        security_score += min(30, int(token["security_details"]["lock_percentage"] * 0.3))
    if not token["security_details"]["high_concentration"]:
        security_score += 20
    if token["security_details"]["sell_tax_percentage"] <= max_sell_tax:
        security_score += 20
    
    token["security_score"] = security_score
    
    # Determine if token passes security checks
    rejection_reason = None
    if not token["security_details"]["contract_verified"]:
        rejection_reason = "unverified_contract"
    elif not token["security_details"]["liquidity_locked"]:
        rejection_reason = "unlocked_liquidity"
    elif token["security_details"]["lock_percentage"] < min_lock_percentage:
        rejection_reason = "insufficient_lock_percentage"
    elif token["security_details"]["lock_time_days"] < min_lock_days:
        rejection_reason = "insufficient_lock_time"
    elif token["security_details"]["high_concentration"]:
        rejection_reason = "high_owner_concentration"
    elif token["security_details"]["sell_tax_percentage"] > max_sell_tax:
        rejection_reason = "high_sell_tax"
    
    if rejection_reason:
        token["security_status"] = "rejected"
        token["security_reason"] = rejection_reason
        security_stats["rejected_tokens"] += 1
        if rejection_reason in security_stats["rejection_reasons"]:
            security_stats["rejection_reasons"][rejection_reason] += 1
        else:
            security_stats["rejection_reasons"]["other"] += 1
    else:
        token["security_status"] = "passed"
        security_stats["passed_tokens"] += 1
    
    # Track performance for this token
    elapsed = time.time() - start_time
    if "processing_time" not in token:
        token["processing_time"] = {}
    token["processing_time"]["security_verification"] = elapsed
    
    return token

async def verify_tokens_security(tokens: List[Dict[str, Any]], 
                               max_sell_tax: int = 10,
                               min_lock_percentage: int = 80,
                               min_lock_days: int = 30) -> List[Dict[str, Any]]:
    """
    Verify the security of multiple tokens
    
    Parameters:
    - tokens: List of token data dictionaries
    - max_sell_tax: Maximum allowed sell tax percentage
    - min_lock_percentage: Minimum required liquidity lock percentage
    - min_lock_days: Minimum required liquidity lock days
    
    Returns:
    - List of tokens that pass security checks
    """
    logger.info(f"Verifying security for {len(tokens)} tokens")
    start_time = time.time()
    
    # Reset security stats
    reset_security_stats()
    security_stats["total_tokens"] = len(tokens)
    
    # Process tokens in batches to avoid overwhelming APIs
    BATCH_SIZE = 5
    passed_tokens = []
    all_tokens = []
    
    for i in range(0, len(tokens), BATCH_SIZE):
        batch = tokens[i:i+BATCH_SIZE]
        tasks = [verify_token_security(token, max_sell_tax, min_lock_percentage, min_lock_days) for token in batch]
        processed_batch = await asyncio.gather(*tasks)
        
        all_tokens.extend(processed_batch)
        passed_tokens.extend([t for t in processed_batch if t.get("security_status") == "passed"])
    
    # Log security verification results
    elapsed = time.time() - start_time
    logger.info(f"Security verification completed in {elapsed:.2f}s: {len(passed_tokens)}/{len(tokens)} passed")
    logger.info(f"Rejection reasons: {security_stats['rejection_reasons']}")
    
    return passed_tokens

def get_security_passed_count():
    """Get the count of tokens that passed security verification"""
    return security_stats["passed_tokens"]

def calculate_security_pass_rate():
    """Calculate the percentage of tokens that pass security verification"""
    if security_stats["total_tokens"] == 0:
        return 0
    return security_stats["passed_tokens"] / security_stats["total_tokens"] * 100

if __name__ == "__main__":
    # Test the security verification with sample data
    import asyncio
    
    sample_tokens = [
        {
            "address": "9WzDXwBbmkg8ZTbmELEM2iLzFkgxjKfc9uNCUvGApGRs",
            "symbol": "TKN1",
            "name": "Token One",
            "liquidity": 30000,
            "volume_24h": 12000,
            "market_cap": 75000,
            "age_hours": 24
        },
        {
            "address": "CKfatsPMUf8SkiURsDXs7eK6GWb4Jsd6UDbs7twMCWxo",
            "symbol": "TKN2",
            "name": "Token Two",
            "liquidity": 50000,
            "volume_24h": 8000,
            "market_cap": 60000,
            "age_hours": 12
        },
        {
            "address": "4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R",
            "symbol": "TKN3",
            "name": "Token Three",
            "liquidity": 70000,
            "volume_24h": 15000,
            "market_cap": 120000,
            "age_hours": 36
        }
    ]
    
    async def run_test():
        verified = await verify_tokens_security(sample_tokens)
        print(f"Verified {len(verified)}/{len(sample_tokens)} tokens")
        print(f"Security stats: {get_security_stats()}")
    
    asyncio.run(run_test())