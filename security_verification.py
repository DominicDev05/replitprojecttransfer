"""
Security Verification Module

This module performs security checks on tokens to identify potential issues:
1. Rug pull risk assessment
2. Contract code analysis
3. Ownership analysis
4. Liquidity lock status
5. Honeypot detection

This is the second stage of verification after token filtering.
"""

import asyncio
import logging
import random
import time
from typing import Dict, List, Any

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("security_verification")

# Import API modules
try:
    from birdeye_api import check_token_safety
except ImportError:
    logger.warning("BirdEye API module not found, using simulated safety checks")
    
    async def check_token_safety(token_address):
        """
        Simulated token safety check for testing
        """
        # In a real implementation, this would call the BirdEye API
        # For now, we'll simulate responses for testing
        await asyncio.sleep(0.1)  # Simulate API call delay
        
        # Generate varying results for testing
        risk_score = random.randint(10, 80)
        liquidity_locked = random.choice([True, False, None])
        is_honeypot = random.choices([True, False], weights=[10, 90])[0]
        
        return {
            "token_address": token_address,
            "risk_score": risk_score,
            "risk_level": 1 if risk_score < 20 else (2 if risk_score < 40 else (3 if risk_score < 60 else (4 if risk_score < 80 else 5))),
            "is_honeypot": is_honeypot,
            "liquidity_locked": liquidity_locked,
            "contract_verified": random.choice([True, False]),
            "has_many_holders": random.choice([True, False]),
            "ownership_renounced": random.choice([True, False, None]),
            "issues_found": random.randint(0, 5)
        }

# Security verification thresholds
MAX_RISK_LEVEL = 3  # Maximum acceptable risk level (1-5)
MAX_RISK_SCORE = 60  # Maximum acceptable risk score (0-100)
REQUIRE_LIQUIDITY_LOCK = False  # Require liquidity to be locked
MAX_ISSUES = 2  # Maximum number of issues allowed

# Statistics for tracking verification performance
verification_stats = {
    "tokens_verified": 0,
    "tokens_passed": 0,
    "tokens_rejected": 0,
    "rejection_reasons": {
        "high_risk_score": 0,
        "high_risk_level": 0,
        "is_honeypot": 0,
        "liquidity_not_locked": 0,
        "too_many_issues": 0
    }
}

async def verify_token_security(token_address: str) -> Dict[str, Any]:
    """
    Verify token security using various API checks
    
    Args:
        token_address: Solana token address
        
    Returns:
        Dictionary with verification results and status
    """
    global verification_stats
    verification_stats["tokens_verified"] += 1
    
    # Get safety data from BirdEye API
    safety_data = await check_token_safety(token_address)
    
    # Initialize result dictionary
    result = {
        "token_address": token_address,
        "passed": True,
        "risk_score": safety_data.get("risk_score", 100),
        "risk_level": safety_data.get("risk_level", 5),
        "is_honeypot": safety_data.get("is_honeypot", False),
        "liquidity_locked": safety_data.get("liquidity_locked", False),
        "contract_verified": safety_data.get("contract_verified", False),
        "has_many_holders": safety_data.get("has_many_holders", False),
        "ownership_renounced": safety_data.get("ownership_renounced", False),
        "issues_found": safety_data.get("issues_found", 0),
        "rejection_reason": None
    }
    
    # Check risk score
    if result["risk_score"] > MAX_RISK_SCORE:
        result["passed"] = False
        result["rejection_reason"] = f"Risk score too high: {result['risk_score']} > {MAX_RISK_SCORE}"
        verification_stats["tokens_rejected"] += 1
        verification_stats["rejection_reasons"]["high_risk_score"] += 1
        return result
    
    # Check risk level
    if result["risk_level"] > MAX_RISK_LEVEL:
        result["passed"] = False
        result["rejection_reason"] = f"Risk level too high: {result['risk_level']} > {MAX_RISK_LEVEL}"
        verification_stats["tokens_rejected"] += 1
        verification_stats["rejection_reasons"]["high_risk_level"] += 1
        return result
    
    # Check if it's a honeypot
    if result["is_honeypot"]:
        result["passed"] = False
        result["rejection_reason"] = "Token is a potential honeypot"
        verification_stats["tokens_rejected"] += 1
        verification_stats["rejection_reasons"]["is_honeypot"] += 1
        return result
    
    # Check liquidity lock if required
    if REQUIRE_LIQUIDITY_LOCK and not result["liquidity_locked"]:
        result["passed"] = False
        result["rejection_reason"] = "Liquidity not locked"
        verification_stats["tokens_rejected"] += 1
        verification_stats["rejection_reasons"]["liquidity_not_locked"] += 1
        return result
    
    # Check number of issues
    if result["issues_found"] > MAX_ISSUES:
        result["passed"] = False
        result["rejection_reason"] = f"Too many issues: {result['issues_found']} > {MAX_ISSUES}"
        verification_stats["tokens_rejected"] += 1
        verification_stats["rejection_reasons"]["too_many_issues"] += 1
        return result
    
    # Token passed all security checks
    verification_stats["tokens_passed"] += 1
    return result

async def verify_batch_tokens(token_addresses: List[str]) -> Dict[str, Dict[str, Any]]:
    """
    Verify a batch of tokens for security issues
    
    Args:
        token_addresses: List of Solana token addresses
        
    Returns:
        Dictionary mapping token addresses to their verification results
    """
    # Reset verification stats
    global verification_stats
    verification_stats = {
        "tokens_verified": 0,
        "tokens_passed": 0,
        "tokens_rejected": 0,
        "rejection_reasons": {
            "high_risk_score": 0,
            "high_risk_level": 0,
            "is_honeypot": 0,
            "liquidity_not_locked": 0,
            "too_many_issues": 0
        }
    }
    
    start_time = time.time()
    
    # Create tasks for all token verifications
    tasks = [verify_token_security(address) for address in token_addresses]
    results = await asyncio.gather(*tasks)
    
    # Convert to dictionary keyed by token address
    result_dict = {result["token_address"]: result for result in results}
    
    elapsed_time = time.time() - start_time
    logger.info(f"Verified {len(token_addresses)} tokens in {elapsed_time:.2f} seconds: "
                f"{verification_stats['tokens_passed']} passed, {verification_stats['tokens_rejected']} rejected")
    
    if verification_stats["tokens_rejected"] > 0:
        logger.info("Rejection reasons:")
        for reason, count in verification_stats["rejection_reasons"].items():
            if count > 0:
                logger.info(f"  - {reason}: {count}")
    
    return result_dict

def get_verification_stats() -> Dict[str, Any]:
    """
    Get current verification statistics
    
    Returns:
        Dictionary with verification statistics
    """
    global verification_stats
    return verification_stats

def reset_verification_stats():
    """Reset verification statistics"""
    global verification_stats
    verification_stats = {
        "tokens_verified": 0,
        "tokens_passed": 0,
        "tokens_rejected": 0,
        "rejection_reasons": {
            "high_risk_score": 0,
            "high_risk_level": 0,
            "is_honeypot": 0,
            "liquidity_not_locked": 0,
            "too_many_issues": 0
        }
    }

if __name__ == "__main__":
    # Run a quick verification test
    logging.getLogger().setLevel(logging.INFO)
    logger.info("Security Verification Module - Ready")
    
    async def run_test():
        # Test addresses
        test_addresses = [
            "BQX1cjcRHXmrqNtoFWwmE5bZj7RPneTmqXB979b2pump",  # Italianrot
            "FtUEW73K6vEYHfbkfpdBZfWpxgQar2HipGdbutEhpump",  # titcoin
            "UbESBaztbkxJRWxPcfDeK8Fft15igTbrv3sed1bsegM"   # GCATS
        ]
        
        # Verify test tokens
        results = await verify_batch_tokens(test_addresses)
        
        # Show results
        logger.info("\nTest results:")
        for address, result in results.items():
            status = "PASSED" if result["passed"] else "REJECTED"
            reason = f" - {result['rejection_reason']}" if not result["passed"] else ""
            logger.info(f"{address}: {status}{reason}")
            logger.info(f"  Risk Level: {result['risk_level']}/5, Score: {result['risk_score']}/100")
            logger.info(f"  Honeypot: {result['is_honeypot']}, Liquidity Locked: {result['liquidity_locked']}")
            logger.info(f"  Issues Found: {result['issues_found']}")
    
    asyncio.run(run_test())