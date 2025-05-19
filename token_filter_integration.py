"""
Token Filter Integration

This module integrates the enhanced token filter monitoring with the existing
token discovery pipeline to identify exactly why potential tokens are being
excluded from discovery.
"""

import os
import json
import logging
from typing import Dict, List, Any, Optional, Set

from enhanced_token_filter_monitoring import (
    log_token_processing,
    log_filter_pass,
    save_filter_stats,
    get_filter_summary
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("filter_integration.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("filter_integration")

def analyze_token_rejection(token: Dict[str, Any]) -> Optional[str]:
    """
    Analyze why a token was rejected.
    
    Args:
        token: Token data
        
    Returns:
        Reason for rejection or None if token should be accepted
    """
    # Define filter criteria
    min_market_cap = 40000
    max_market_cap = 10000000
    min_volume_5m = 2000
    max_age_hours = 72
    
    # Extract token data
    market_cap = token.get("marketCap", 0)
    volume_5m = token.get("volume_5m", 0)
    age_hours = token.get("age_hours", 0)
    
    # Check market cap
    if market_cap < min_market_cap:
        return f"market_cap_too_low: ${market_cap} < ${min_market_cap}"
    if market_cap > max_market_cap:
        return f"market_cap_too_high: ${market_cap} > ${max_market_cap}"
    
    # Check volume
    if volume_5m < min_volume_5m:
        return f"volume_too_low: ${volume_5m} < ${min_volume_5m}"
    
    # Check age
    if age_hours > max_age_hours:
        return f"token_too_old: {age_hours}h > {max_age_hours}h"
    
    return None

def log_token_filter_decision(token: Dict[str, Any]) -> bool:
    """
    Log token filter decision and return whether token should be included.
    
    Args:
        token: Token data
        
    Returns:
        True if token should be included, False otherwise
    """
    # Extract token identifier
    token_symbol = token.get("symbol", "UNKNOWN")
    token_address = token.get("address", "UNKNOWN")
    token_name = token.get("name", "")
    
    # Analyze token
    reason = analyze_token_rejection(token)
    
    # Log decision
    if reason:
        logger.info(f"Rejected token {token_symbol} ({token_address}): {reason}")
        log_token_processing(token, False, reason)
        return False
    else:
        logger.info(f"Accepted token {token_symbol} ({token_address})")
        log_token_processing(token, True)
        return True

def analyze_pipeline_filters():
    """Analyze pipeline filter effectiveness"""
    # Get filter summary
    summary = get_filter_summary()
    
    # Print analysis
    logger.info("=== Token Filter Analysis ===")
    logger.info(f"Total tokens processed: {summary['total_tokens']}")
    logger.info(f"Tokens included: {summary['included_tokens']} ({summary['include_rate']:.1f}%)")
    logger.info(f"Tokens excluded: {summary['excluded_tokens']} ({summary['exclude_rate']:.1f}%)")
    
    # Log top exclusion reasons
    logger.info("Top exclusion reasons:")
    for reason, count in summary.get("top_exclusion_reasons", []):
        logger.info(f"  - {reason}: {count} tokens")
    
    # Analyze filter passes
    logger.info("Filter pass effectiveness:")
    for filter_name, stats in summary.get("filter_passes", {}).items():
        total = stats.get("total_processed", 0)
        passed = stats.get("total_passed", 0)
        filtered = stats.get("total_filtered", 0)
        
        if total > 0:
            pass_rate = (passed / total) * 100
            filter_rate = (filtered / total) * 100
            logger.info(f"  - {filter_name}: {passed}/{total} passed ({pass_rate:.1f}%), "
                       f"{filtered} filtered ({filter_rate:.1f}%)")

def patch_optimized_dex_discovery():
    """
    Patch the optimized_dex_discovery module to track token filtering.
    
    This is a utility function to help integrate token filter monitoring
    into the existing system. It inserts logging code into the key filtering
    functions.
    """
    try:
        import optimized_dex_discovery
        
        # Original function
        original_filter_tokens = optimized_dex_discovery.filter_tokens
        
        # Patched function
        def patched_filter_tokens(tokens, criteria):
            # Log before filtering
            tokens_before = len(tokens)
            
            # Call original function
            filtered_tokens = original_filter_tokens(tokens, criteria)
            
            # Log after filtering
            tokens_after = len(filtered_tokens)
            log_filter_pass("dex_filter_tokens", tokens_before, tokens_after)
            
            # Log individual token decisions for recently filtered tokens
            for token in tokens:
                if token not in filtered_tokens:
                    log_token_filter_decision(token)
            
            return filtered_tokens
        
        # Apply patch
        optimized_dex_discovery.filter_tokens = patched_filter_tokens
        logger.info("Successfully patched optimized_dex_discovery.filter_tokens")
        
    except Exception as e:
        logger.error(f"Error patching optimized_dex_discovery: {e}")

def create_filter_monitoring_report():
    """Create a filter monitoring report"""
    # Analyze filter effectiveness
    analyze_pipeline_filters()
    
    # Save filter stats
    save_filter_stats()
    
    logger.info("Created filter monitoring report")

if __name__ == "__main__":
    try:
        # Patch modules
        patch_optimized_dex_discovery()
        
        # Create initial report
        create_filter_monitoring_report()
        
        logger.info("Token filter integration complete")
    except Exception as e:
        logger.error(f"Error in token filter integration: {e}")