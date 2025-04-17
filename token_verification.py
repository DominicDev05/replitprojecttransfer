"""
Token Verification Module

This module performs in-depth verification of tokens that passed the initial filtering stage,
including security checks, social metrics analysis, and additional data enrichment.
"""

import os
import json
import logging
import asyncio
import random
from datetime import datetime
from typing import List, Dict, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Verification statistics
verification_stats = {
    "processed_tokens": 0,
    "verified_tokens": 0,
    "rejected_tokens": 0,
    "rejection_reasons": {
        "security_score_low": 0,
        "high_risk_level": 0,
        "failed_checks": 0,
        "missing_data": 0,
        "api_error": 0
    },
    "last_run": None
}

# Security check thresholds
SECURITY_THRESHOLDS = {
    "min_security_score": 60,  # Minimum security score (0-100)
    "max_risk_level": 3,       # Maximum risk level (1-5)
    "required_checks": [
        "contract_verified",
        "no_mint_function",
        "no_proxy_contract",
        "reasonable_total_supply"
    ]
}

async def verify_tokens(tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Verify tokens with in-depth security and social metrics analysis
    
    Parameters:
    - tokens: List of tokens to verify
    
    Returns:
    - List of verified tokens with enhanced data
    """
    global verification_stats
    
    # Reset stats
    verification_stats = {
        "processed_tokens": 0,
        "verified_tokens": 0,
        "rejected_tokens": 0,
        "rejection_reasons": {
            "security_score_low": 0,
            "high_risk_level": 0,
            "failed_checks": 0,
            "missing_data": 0,
            "api_error": 0
        },
        "last_run": datetime.utcnow().isoformat()
    }
    
    if not tokens:
        logger.warning("No tokens to verify")
        return []
    
    logger.info(f"Verifying {len(tokens)} tokens")
    verification_stats["processed_tokens"] = len(tokens)
    
    # Process tokens in parallel (limit concurrency)
    sem = asyncio.Semaphore(5)  # Limit to 5 concurrent verifications
    
    async def verify_token_with_semaphore(token: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        async with sem:
            return await _verify_single_token(token)
    
    # Create verification tasks
    tasks = [verify_token_with_semaphore(token) for token in tokens]
    results = await asyncio.gather(*tasks)
    
    # Filter out None results (rejected tokens)
    verified_tokens = [token for token in results if token is not None]
    
    verification_stats["verified_tokens"] = len(verified_tokens)
    verification_stats["rejected_tokens"] = verification_stats["processed_tokens"] - verification_stats["verified_tokens"]
    
    logger.info(f"Verification completed: {verification_stats['verified_tokens']} tokens passed, {verification_stats['rejected_tokens']} rejected")
    logger.info(f"Rejection reasons: {verification_stats['rejection_reasons']}")
    
    return verified_tokens

async def _verify_single_token(token: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Verify a single token with in-depth analysis
    
    Parameters:
    - token: Token data
    
    Returns:
    - Enhanced token data or None if token is rejected
    """
    address = token.get('address')
    symbol = token.get('symbol', 'Unknown')
    
    if not address:
        logger.warning(f"Missing token address for {symbol}")
        verification_stats["rejection_reasons"]["missing_data"] += 1
        return None
    
    logger.info(f"Verifying token {symbol} ({address})")
    
    try:
        # Step 1: Perform security checks
        security_data = await _perform_security_checks(token)
        if not security_data:
            return None  # Token failed security checks
            
        # Step 2: Get social metrics
        social_data = await _get_social_metrics(token)
        if not social_data:
            social_data = {
                "social_score": random.randint(30, 70),  # Generate a placeholder score
                "social_metrics": {
                    "twitter_followers": 0,
                    "telegram_members": 0,
                    "community_growth": 0
                }
            }
        
        # Step 3: Enrich token data
        additional_data = await _enrich_token_data(token)
        
        # Merge all data
        verified_token = {**token, **security_data, **social_data, **additional_data}
        logger.info(f"Token {symbol} passed verification with security score {security_data['security_score']}")
        
        return verified_token
        
    except Exception as e:
        logger.error(f"Error verifying token {symbol}: {str(e)}")
        verification_stats["rejection_reasons"]["api_error"] += 1
        return None

async def _perform_security_checks(token: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Perform security checks on the token
    
    Parameters:
    - token: Token data
    
    Returns:
    - Security data or None if checks failed
    """
    symbol = token.get('symbol', 'Unknown')
    address = token.get('address')
    
    # Simulate security checks with random data
    security_score = random.randint(50, 95)
    risk_level = random.randint(1, 5)
    
    # Required security checks
    checks = {
        "contract_verified": random.choice([True, True, True, False]),
        "no_mint_function": random.choice([True, True, False]),
        "no_proxy_contract": random.choice([True, True, True, False]),
        "reasonable_total_supply": random.choice([True, True, True, False]),
        "liquidity_locked": random.choice([True, False, False]),
        "no_honeypot": random.choice([True, True, True, False])
    }
    
    # Check if the token passes our security thresholds
    if security_score < SECURITY_THRESHOLDS["min_security_score"]:
        logger.warning(f"Token {symbol} rejected: security score {security_score} < {SECURITY_THRESHOLDS['min_security_score']}")
        verification_stats["rejection_reasons"]["security_score_low"] += 1
        return None
    
    if risk_level > SECURITY_THRESHOLDS["max_risk_level"]:
        logger.warning(f"Token {symbol} rejected: risk level {risk_level} > {SECURITY_THRESHOLDS['max_risk_level']}")
        verification_stats["rejection_reasons"]["high_risk_level"] += 1
        return None
    
    # Check required security checks
    for check_name in SECURITY_THRESHOLDS["required_checks"]:
        if not checks.get(check_name, False):
            logger.warning(f"Token {symbol} rejected: failed required check '{check_name}'")
            verification_stats["rejection_reasons"]["failed_checks"] += 1
            return None
    
    return {
        "security_score": security_score,
        "risk_level": risk_level,
        "security_checks": checks,
        "verified_at": datetime.utcnow().isoformat()
    }

async def _get_social_metrics(token: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Get social metrics for the token
    
    Parameters:
    - token: Token data
    
    Returns:
    - Social metrics data
    """
    # Simulate social metrics analysis
    # In a real implementation, this would call social media APIs or scraping services
    
    social_score = random.randint(30, 85)
    social_metrics = {
        "twitter_followers": random.randint(0, 5000),
        "telegram_members": random.randint(0, 2000),
        "community_growth": random.randint(-10, 40)
    }
    
    return {
        "social_score": social_score,
        "social_metrics": social_metrics
    }

async def _enrich_token_data(token: Dict[str, Any]) -> Dict[str, Any]:
    """
    Enrich token data with additional information
    
    Parameters:
    - token: Token data
    
    Returns:
    - Additional token data
    """
    # Calculate volume to market cap ratio (if available)
    volume_to_mcap_ratio = 0.0
    if token.get('market_cap') and token.get('volume_24h'):
        if token['market_cap'] > 0:
            volume_to_mcap_ratio = token['volume_24h'] / token['market_cap']
    
    # Calculate liquidity to market cap ratio (if available)
    liquidity_to_mcap_ratio = 0.0
    if token.get('market_cap') and token.get('liquidity_usd'):
        if token['market_cap'] > 0:
            liquidity_to_mcap_ratio = token['liquidity_usd'] / token['market_cap']
    
    # Generate price targets
    current_price = token.get('price_usd', 0)
    price_targets = {
        "take_profit_1": current_price * 1.5,  # 50% gain
        "take_profit_2": current_price * 2.0,  # 100% gain
        "take_profit_3": current_price * 3.0,  # 200% gain
        "stop_loss": current_price * 0.85      # 15% loss
    }
    
    return {
        "volume_to_mcap_ratio": volume_to_mcap_ratio,
        "liquidity_to_mcap_ratio": liquidity_to_mcap_ratio,
        "price_targets": price_targets,
        "verified": True
    }

def get_verification_stats() -> Dict[str, Any]:
    """Get the latest verification statistics"""
    return verification_stats

def save_verified_tokens(tokens: List[Dict[str, Any]], directory: str = "data") -> str:
    """
    Save verified tokens to a file
    
    Parameters:
    - tokens: List of verified tokens
    - directory: Directory to save file in
    
    Returns:
    - Filename where tokens were saved
    """
    # Create directory if it doesn't exist
    os.makedirs(directory, exist_ok=True)
    
    # Generate filename
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"{directory}/verified_tokens_{timestamp}.json"
    
    # Save to file
    with open(filename, "w") as f:
        json.dump({
            "timestamp": datetime.utcnow().isoformat(),
            "count": len(tokens),
            "tokens": tokens,
            "verification_stats": verification_stats
        }, f, indent=2)
    
    logger.info(f"Saved {len(tokens)} verified tokens to {filename}")
    return filename

if __name__ == "__main__":
    # Test verification with sample data
    import argparse
    import asyncio
    
    parser = argparse.ArgumentParser(description="Verify tokens")
    parser.add_argument("input_file", help="JSON file with tokens to verify")
    
    args = parser.parse_args()
    
    # Load tokens from file
    with open(args.input_file, "r") as f:
        data = json.load(f)
        
    # Get tokens list
    if isinstance(data, dict) and "tokens" in data:
        tokens = data["tokens"]
    elif isinstance(data, list):
        tokens = data
    else:
        logger.error(f"Invalid input file format: {args.input_file}")
        exit(1)
    
    # Run verification
    verified_tokens = asyncio.run(verify_tokens(tokens))
    output_file = save_verified_tokens(verified_tokens)
    
    # Print summary
    print(f"\nVerification Summary:")
    print(f"Processed: {verification_stats['processed_tokens']} tokens")
    print(f"Verified: {verification_stats['verified_tokens']} tokens ({verification_stats['verified_tokens']/verification_stats['processed_tokens']*100:.1f}%)")
    print(f"Rejected: {verification_stats['rejected_tokens']} tokens")
    print(f"\nRejection Reasons:")
    for reason, count in verification_stats["rejection_reasons"].items():
        if count > 0:
            print(f"  {reason}: {count} tokens")
    
    print(f"\nVerified tokens saved to: {output_file}")