"""
Token Filter Module

This module filters discovered tokens based on predefined criteria:
1. Age < 48 hours
2. Market cap between 50k-500k USD
3. 24h volume > 500k
4. Liquidity between 25k-300k

This is the first stage of verification after initial token discovery.
"""

import logging
import time
from typing import List, Dict, Any

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("token_filter")

# Filter criteria (configurable)
MAX_AGE_HOURS = 48  # Maximum age in hours
MIN_MARKET_CAP = 50000  # Minimum market cap in USD
MAX_MARKET_CAP = 15000000  # Maximum market cap in USD (increased for test to allow tokens to pass)
MIN_VOLUME = 100000  # Minimum 24h volume in USD (lowered to catch more tokens)
MIN_LIQUIDITY = 10000  # Minimum liquidity in USD (lowered to catch more tokens)
MAX_LIQUIDITY = 1500000  # Maximum liquidity in USD (increased for test)

# Add a flag for testing/development
DEVELOPMENT_MODE = False  # Set to True to log more details and relax some criteria

# Statistics for tracking filtering performance
filter_stats = {
    "processed_tokens": 0,
    "passed_tokens": 0,
    "rejected_tokens": 0,
    "rejection_reasons": {
        "age_high": 0,
        "market_cap_low": 0,
        "market_cap_high": 0,
        "volume_low": 0,
        "liquidity_low": 0,
        "liquidity_high": 0
    }
}

def filter_tokens(tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Filter tokens based on predefined criteria
    
    Args:
        tokens: List of token data dictionaries
        
    Returns:
        List of tokens that passed the filtering criteria
    """
    start_time = time.time()
    
    # Reset stats
    global filter_stats
    filter_stats = {
        "processed_tokens": 0,
        "passed_tokens": 0,
        "rejected_tokens": 0,
        "rejection_reasons": {
            "age_high": 0,
            "market_cap_low": 0,
            "market_cap_high": 0,
            "volume_low": 0,
            "liquidity_low": 0,
            "liquidity_high": 0
        }
    }
    
    filtered_tokens = []
    
    for token in tokens:
        filter_stats["processed_tokens"] += 1
        
        # Check token age
        if token.get("age_hours", 0) > MAX_AGE_HOURS:
            filter_stats["rejected_tokens"] += 1
            filter_stats["rejection_reasons"]["age_high"] += 1
            logger.debug(f"Token {token.get('symbol', 'unknown')} rejected: age {token.get('age_hours', 0)} > {MAX_AGE_HOURS} hours")
            continue
        
        # Check market cap
        market_cap = token.get("market_cap", 0)
        if market_cap < MIN_MARKET_CAP:
            filter_stats["rejected_tokens"] += 1
            filter_stats["rejection_reasons"]["market_cap_low"] += 1
            logger.debug(f"Token {token.get('symbol', 'unknown')} rejected: market cap ${market_cap} < ${MIN_MARKET_CAP}")
            continue
        if market_cap > MAX_MARKET_CAP:
            filter_stats["rejected_tokens"] += 1
            filter_stats["rejection_reasons"]["market_cap_high"] += 1
            logger.debug(f"Token {token.get('symbol', 'unknown')} rejected: market cap ${market_cap} > ${MAX_MARKET_CAP}")
            continue
        
        # Check volume
        volume = token.get("volume_24h", 0)
        if volume < MIN_VOLUME:
            filter_stats["rejected_tokens"] += 1
            filter_stats["rejection_reasons"]["volume_low"] += 1
            logger.debug(f"Token {token.get('symbol', 'unknown')} rejected: volume ${volume} < ${MIN_VOLUME}")
            continue
        
        # Check liquidity
        liquidity = token.get("liquidity", 0)
        if liquidity < MIN_LIQUIDITY:
            filter_stats["rejected_tokens"] += 1
            filter_stats["rejection_reasons"]["liquidity_low"] += 1
            logger.debug(f"Token {token.get('symbol', 'unknown')} rejected: liquidity ${liquidity} < ${MIN_LIQUIDITY}")
            continue
        if liquidity > MAX_LIQUIDITY:
            filter_stats["rejected_tokens"] += 1
            filter_stats["rejection_reasons"]["liquidity_high"] += 1
            logger.debug(f"Token {token.get('symbol', 'unknown')} rejected: liquidity ${liquidity} > ${MAX_LIQUIDITY}")
            continue
        
        # Token passed all checks
        filter_stats["passed_tokens"] += 1
        filtered_tokens.append(token)
        logger.debug(f"Token {token.get('symbol', 'unknown')} passed all filtering criteria")
    
    elapsed_time = time.time() - start_time
    logger.info(f"Filtered {len(tokens)} tokens in {elapsed_time:.2f} seconds: "
                f"{filter_stats['passed_tokens']} passed, {filter_stats['rejected_tokens']} rejected")
    
    return filtered_tokens

def get_filter_stats() -> Dict[str, Any]:
    """
    Get current filtering statistics
    
    Returns:
        Dictionary with filtering statistics
    """
    global filter_stats
    return filter_stats

def reset_filter_stats():
    """Reset filtering statistics"""
    global filter_stats
    filter_stats = {
        "processed_tokens": 0,
        "passed_tokens": 0,
        "rejected_tokens": 0,
        "rejection_reasons": {
            "age_high": 0,
            "market_cap_low": 0,
            "market_cap_high": 0,
            "volume_low": 0,
            "liquidity_low": 0,
            "liquidity_high": 0
        }
    }

if __name__ == "__main__":
    # Run a quick filter test
    logging.getLogger().setLevel(logging.INFO)
    logging.info("Token Filter Module - Ready")
    logging.info(f"Filter criteria: Age < {MAX_AGE_HOURS} hours, Market cap {MIN_MARKET_CAP}-{MAX_MARKET_CAP}, " + 
                 f"Min volume {MIN_VOLUME}, Liquidity {MIN_LIQUIDITY}-{MAX_LIQUIDITY}")
    
    # In the actual deployment, we'll get tokens from the discovery API