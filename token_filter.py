#!/usr/bin/env python3
"""
Token Filter Module

This module provides functions and a TokenFilter class to filter discovered tokens based on
various criteria such as market cap, volume, liquidity, and age.

This module now uses only DexScreener data for token filtering, avoiding dependencies on external
APIs for market cap resolution. This ensures more consistent filtering even when some APIs are
unavailable.
"""

import logging
import asyncio
from typing import Dict, List, Any, Optional
import time

# Import safe conversion utilities
try:
    from utils.conversion import safe_int, safe_float, convert_market_cap
    logger = logging.getLogger("token_filter")
    logger.info("Using safe conversion utilities from utils.conversion")
except ImportError:
    # Configure logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger("token_filter")
    logger.warning("utils.conversion module not found. Using inline fallback functions.")
    
    # Fallback conversion functions
    def safe_int(value, default=0):
        """Safely convert a value to int with fallback"""
        if value is None:
            return default
        try:
            return int(float(str(value).replace(',', '')))
        except (ValueError, TypeError):
            return default
            
    def safe_float(value, default=0.0):
        """Safely convert a value to float with fallback"""
        if value is None:
            return default
        try:
            return float(str(value).replace(',', ''))
        except (ValueError, TypeError):
            return default
            
    def convert_market_cap(market_cap, default=0):
        """Convert market cap with various formats to integer"""
        if market_cap is None:
            return default
        
        if isinstance(market_cap, (int, float)):
            return int(market_cap)
            
        if not isinstance(market_cap, str):
            try:
                return safe_int(market_cap)
            except (ValueError, TypeError):
                return default
                
        # Handle string formats
        market_cap = market_cap.strip().lower()
        
        # Handle currency symbol prefixes
        for symbol in ('$', '€', '£', '¥'):
            if market_cap.startswith(symbol):
                market_cap = market_cap[len(symbol):]
                
        # Remove spaces and commas
        market_cap = market_cap.replace(' ', '').replace(',', '')
        
        # Handle K, M, B, T suffixes
        multipliers = {
            'k': 1_000,
            'm': 1_000_000,
            'b': 1_000_000_000,
            't': 1_000_000_000_000
        }
        
        for suffix, multiplier in multipliers.items():
            if market_cap.endswith(suffix):
                try:
                    return int(float(market_cap[:-1]) * multiplier)
                except (ValueError, TypeError):
                    return default
                    
        # Regular numeric conversion
        try:
            return int(float(market_cap))
        except (ValueError, TypeError):
            return default

# Global stats for tracking filtering results
filter_stats = {
    "total_tokens": 0,
    "passed_tokens": 0,
    "rejected_tokens": 0,
    "rejection_reasons": {
        "zero_market_cap": 0,
        "market_cap_too_low": 0,
        "market_cap_too_high": 0,
        "volume_too_low": 0,
        "liquidity_too_low": 0,
        "age_too_high": 0,
        "missing_data": 0,
        "test_token": 0,
        "other": 0
    }
}

class TokenFilter:
    """
    Class for filtering tokens based on various criteria like market cap,
    volume, liquidity, and age.
    """
    def __init__(self):
        self.stats = {
            "total_tokens": 0,
            "passed_tokens": 0,
            "rejected_tokens": 0,
            "rejection_reasons": {
                "zero_market_cap": 0,
                "market_cap_too_low": 0,
                "market_cap_too_high": 0,
                "volume_too_low": 0,
                "liquidity_too_low": 0,
                "liquidity_too_high": 0,
                "age_too_high": 0,
                "missing_data": 0,
                "test_token": 0,
                "other": 0
            }
        }
    
    def reset_stats(self):
        """Reset the filter statistics"""
        self.stats = {
            "total_tokens": 0,
            "passed_tokens": 0,
            "rejected_tokens": 0,
            "rejection_reasons": {
                "zero_market_cap": 0,
                "market_cap_too_low": 0,
                "market_cap_too_high": 0,
                "volume_too_low": 0,
                "liquidity_too_low": 0,
                "liquidity_too_high": 0,
                "age_too_high": 0,
                "missing_data": 0,
                "test_token": 0,
                "other": 0
            }
        }
    
    def get_stats(self):
        """Get the current filter statistics"""
        return self.stats
    
    def filter_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Filter tokens based on specified criteria
        
        Parameters:
        - tokens: List of token data from discovery
        
        Returns:
        - List of tokens that pass all filters
        """
        # Reset instance-specific stats before filtering
        self.stats["total_tokens"] = len(tokens)
        self.stats["passed_tokens"] = 0
        self.stats["rejected_tokens"] = 0
        for reason in self.stats["rejection_reasons"]:
            self.stats["rejection_reasons"][reason] = 0
            
        # SUCCESS PATTERN FILTERS: Based on 37 winner analysis - 51.4% winners in $165K-$400K range
        filtered_tokens = filter_tokens(
            tokens,
            min_market_cap=165452,     # SUCCESS PATTERN: Q1 of all winners - optimal entry threshold
            max_market_cap=400216,     # SUCCESS PATTERN: Q3 of all winners - maximum success range
            min_volume=5000,           # REALISTIC THRESHOLD: 5K volume in 5 minutes for fresh tokens
            min_liquidity=60000,       # SUCCESS PATTERN: Higher liquidity = sustainable performance
            max_liquidity=300000,      # WINNER RANGE: Avoid over-hyped, focus on proven sweet spot
            max_age_hours=12           # OPTIMAL WINDOW: 2-12 hours = peak performance timeframe
        )
        
        # Update instance stats from global stats for consistency
        self.stats["passed_tokens"] = filter_stats["passed_tokens"]
        self.stats["rejected_tokens"] = filter_stats["rejected_tokens"]
        self.stats["rejection_reasons"] = filter_stats["rejection_reasons"].copy()
        
        return filtered_tokens

def reset_filter_stats():
    """Reset the filter statistics"""
    global filter_stats
    filter_stats = {
        "total_tokens": 0,
        "passed_tokens": 0,
        "rejected_tokens": 0,
        "rejection_reasons": {
            "zero_market_cap": 0,
            "market_cap_too_low": 0,
            "market_cap_too_high": 0,
            "volume_too_low": 0,
            "liquidity_too_low": 0,
            "liquidity_too_high": 0,
            "age_too_high": 0,
            "missing_data": 0,
            "test_token": 0,
            "other": 0
        }
    }

def get_filter_stats():
    """Get the current filter statistics"""
    return filter_stats

async def filter_tokens_async(
    tokens: List[Dict[str, Any]],
    min_market_cap: int = 165452,     # SUCCESS PATTERN: Q1 of winners - proven optimal entry
    max_market_cap: int = 400216,     # SUCCESS PATTERN: Q3 of winners - maximum success range
    min_volume: int = 5000,           # REALISTIC THRESHOLD: 5K volume in 5 minutes for fresh tokens
    min_liquidity: int = 60000,       # SUCCESS PATTERN: Higher liquidity = lower rug risk
    max_liquidity: int = 300000,      # WINNER CEILING: Avoid over-hyped, focus on sustainable growth
    max_age_hours: int = 12,          # OPTIMAL TIMING: 2-12 hour sweet spot from winner analysis
    exclude_test_tokens: bool = True,  # Exclude any test tokens
    add_timestamps: bool = True,       # Add verification timestamps to track recency
    resolve_missing_market_cap: bool = False  # No longer used - we only use DexScreener data
) -> List[Dict[str, Any]]:
    """
    Async version of filter_tokens that can fetch missing market cap data
    from alternative sources.
    
    Parameters:
    - tokens: List of token data from discovery
    - min_market_cap: Minimum market cap in USD
    - max_market_cap: Maximum market cap in USD
    - min_volume: Minimum 24h volume in USD
    - min_liquidity: Minimum liquidity in USD
    - max_age_hours: Maximum age in hours
    - exclude_test_tokens: Whether to exclude test tokens
    - add_timestamps: Whether to add verification timestamps
    - resolve_missing_market_cap: Whether to try to resolve missing market cap data
    
    Returns:
    - List of tokens that pass all filters
    """
    logger.info(f"Filtering {len(tokens)} tokens (async)")
    start_time = time.time()
    
    # Reset filter stats
    reset_filter_stats()
    filter_stats["total_tokens"] = len(tokens)
    
    passed_tokens = []
    resolver = None
    
    try:
        # We no longer use the market cap resolver - using DexScreener data only
        resolver = None
        
        for token in tokens:
            # Track token processing for optimized performance
            token_start_time = time.time()
            rejection_reason = None
            
            # Exclude test tokens if specified
            token_address = token.get("address", "")
            is_test_token = (
                "TestTok" in token_address or 
                token_address.startswith("Test") or 
                token.get("is_test_token", False) or
                (token.get("name", "").lower().startswith("test") and "perfecttest" in token.get("name", "").lower()) or
                (token.get("symbol", "").lower().startswith("test"))
            )
            
            if is_test_token:
                logger.info(f"Test token detected: {token_address}. {'Passing for testing' if not exclude_test_tokens else 'Excluding from production pipeline'}")
                
                if not exclude_test_tokens:
                    # For test runs specifically designed to use test tokens
                    passed_tokens.append(token)
                    token["filter_status"] = "passed"
                    filter_stats["passed_tokens"] += 1
                else:
                    # Production mode - exclude test tokens entirely
                    filter_stats["rejected_tokens"] += 1
                    filter_stats["rejection_reasons"]["test_token"] += 1
                    token["filter_status"] = "rejected"
                    token["rejection_reason"] = "test_token"
                    
                # Track performance for this token
                token_elapsed = time.time() - token_start_time
                if "processing_time" not in token:
                    token["processing_time"] = {}
                token["processing_time"]["filtering"] = token_elapsed
                continue  # Skip to next token
            
            # Convert token data format from DexScreener to our expected format
            # Map fdv → market_cap
            if "fdv" in token and "market_cap" not in token:
                token["market_cap"] = token["fdv"]
                
            # Calculate age_hours from created_at timestamp (milliseconds since epoch)
            if "created_at" in token and "age_hours" not in token:
                created_at = token.get("created_at", 0) / 1000  # Convert ms to seconds
                current_time = time.time()
                age_seconds = max(0, current_time - created_at)
                token["age_hours"] = age_seconds / 3600
                
            # Check for required fields after mapping
            required_fields = ["address", "symbol", "name"]  # Relaxed minimum requirements
            core_metric_fields = ["liquidity", "volume_24h", "market_cap", "age_hours"]
            
            # First check for absolutely required fields
            missing_required = [field for field in required_fields if field not in token or token[field] is None]
            if missing_required:
                missing_fields = missing_required
            else:
                # For metrics fields, we'll try to handle them even if some are missing
                missing_fields = []
                # Log which metric fields are missing but don't immediately reject
                missing_metrics = [field for field in core_metric_fields if field not in token or token[field] is None]
                if missing_metrics:
                    logger.debug(f"Token {token.get('symbol', 'UNKNOWN')} missing metric fields: {missing_metrics}")
            
            # Use DexScreener data only - use fdv as market cap if available
            if "fdv" in token and ("market_cap" not in token or token["market_cap"] == 0):
                token["market_cap"] = token["fdv"]
                logger.info(f"Using FDV as market cap for {token.get('symbol', 'Unknown')}: ${token['market_cap']}")
            
            # If priceUsd is available from DexScreener, we can calculate market cap
            if ("market_cap" not in token or token["market_cap"] == 0) and "priceUsd" in token and "totalSupply" in token:
                try:
                    price = float(token.get("priceUsd", 0))
                    supply = float(token.get("totalSupply", 0))
                    if price > 0 and supply > 0:
                        token["market_cap"] = price * supply
                        logger.info(f"Calculated market cap from DexScreener price & supply for {token.get('symbol', 'Unknown')}: ${token['market_cap']}")
                except (ValueError, TypeError):
                    logger.warning(f"Failed to calculate market cap from price & supply for {token.get('symbol', 'Unknown')}")
                    
            # Skip external API market cap resolution
            # We will only use data from DexScreener
            
            # Extract key metrics with safer defaults and type conversion
            try:
                market_cap = float(token.get("market_cap", 0))
            except (ValueError, TypeError):
                market_cap = 0
                
            try:
                volume_24h = float(token.get("volume_24h", 0))
            except (ValueError, TypeError):
                volume_24h = 0
                
            try:
                liquidity = float(token.get("liquidity", 0))
            except (ValueError, TypeError):
                liquidity = 0
            age_hours = token.get("age_hours", 999)
            top_holder_pct = token.get("top_holder_percentage", 0)
            
            # First check for missing fields
            if missing_fields:
                logger.info(f"Token {token.get('symbol', 'Unknown')} missing fields: {missing_fields}")
                rejection_reason = "missing_data"
            # Explicitly check for zero or None market cap as first priority
            # BUT allow very new tokens (< 12 hours old) to pass even with unknown market cap
            # This helps in environments with network constraints
            elif market_cap == 0 or market_cap is None:
                # Calculate age in hours to identify very new tokens
                age_hours = token.get("age_hours", 999)
                
                # For very new tokens under 12 hours, check other metrics first
                # Use safe comparison - ensure values are not None with explicit defaults
                volume_24h_safe = token.get("volume_24h", 0) or 0  # Convert None to 0
                liquidity_safe = token.get("liquidity", 0) or 0    # Convert None to 0
                
                if age_hours < 12 and (volume_24h_safe > 5000 or liquidity_safe > 10000):
                    logger.info(f"Allowing very new token {token.get('symbol', 'Unknown')} ({age_hours:.2f} hours old) to pass despite unknown market cap")
                    # Continue processing (no rejection reason)
                else:
                    logger.warning(f"Rejecting token {token.get('symbol', 'Unknown')} with zero/null market cap")
                    rejection_reason = "zero_market_cap"
            # Then check other criteria in order of importance - with safe null checks
            elif market_cap < min_market_cap if market_cap is not None else False:
                rejection_reason = "market_cap_too_low"
            elif market_cap > max_market_cap if market_cap is not None else False:
                rejection_reason = "market_cap_too_high"
            elif volume_24h < min_volume if volume_24h is not None else False:
                rejection_reason = "volume_too_low"
            elif liquidity < min_liquidity if liquidity is not None else False:
                rejection_reason = "liquidity_too_low"
            elif liquidity > max_liquidity if liquidity is not None else False:
                rejection_reason = "liquidity_too_high"
            elif age_hours > max_age_hours if age_hours is not None else False:
                rejection_reason = "age_too_high"
            elif top_holder_pct > 35 if top_holder_pct is not None else False:  # Add check for top holder percentage > 35%
                rejection_reason = "top_holder_too_high"
            
            # Process the result
            if rejection_reason:
                filter_stats["rejected_tokens"] += 1
                filter_stats["rejection_reasons"][rejection_reason] += 1
                
                # Add rejection reason to token data
                token["filter_status"] = "rejected"
                token["rejection_reason"] = rejection_reason
            else:
                filter_stats["passed_tokens"] += 1
                # Add verification timestamp
                token["filter_status"] = "passed"
                token["filter_timestamp"] = int(time.time())
                token["filter_datetime"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
                passed_tokens.append(token)
            
            # Track performance for this token
            token_elapsed = time.time() - token_start_time
            if "processing_time" not in token:
                token["processing_time"] = {}
            token["processing_time"]["filtering"] = token_elapsed
    
    finally:
        # No resolver to close now that we're using DexScreener data only
        pass
    
    # Log filter results
    elapsed = time.time() - start_time
    logger.info(f"Filtering completed in {elapsed:.2f}s: {filter_stats['passed_tokens']} passed, {filter_stats['rejected_tokens']} rejected")
    logger.info(f"Rejection reasons: {filter_stats['rejection_reasons']}")
    
    return passed_tokens

def filter_tokens(
    tokens: List[Dict[str, Any]],
    min_market_cap: int = 50000,      # $50K - Lower bound for discovery  
    max_market_cap: int = 10000000,   # $10M - Allow AI sweet spot range
    min_volume: int = 5000,           # $5K in 5 minutes - realistic for fresh tokens
    min_liquidity: int = 30000,       # $30K - Reduced minimum for early tokens
    max_liquidity: int = 5000000,     # $5M - AI learned high liquidity is profitable  
    max_age_hours: int = 72,          # 72 hours - Extended for AI evaluation
    exclude_test_tokens: bool = True,  # Exclude any test tokens
    add_timestamps: bool = True,       # Add verification timestamps to track recency
    resolve_missing_market_cap: bool = True  # Try to resolve missing market cap from alternative sources
) -> List[Dict[str, Any]]:
    """
    Filter tokens based on specified criteria.
    
    Parameters:
    - tokens: List of token data from discovery
    - min_market_cap: Minimum market cap in USD
    - max_market_cap: Maximum market cap in USD
    - min_volume: Minimum 24h volume in USD
    - min_liquidity: Minimum liquidity in USD
    - max_age_hours: Maximum age in hours
    - exclude_test_tokens: Whether to exclude test tokens
    - add_timestamps: Whether to add verification timestamps
    - resolve_missing_market_cap: Whether to try to resolve missing market cap data
    
    Returns:
    - List of tokens that pass all filters
    """
    # If we need to resolve market cap, use the async version with an event loop
    if resolve_missing_market_cap:
        logger.info(f"Using async filter with market cap resolution for {len(tokens)} tokens")
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            # If no event loop exists in this thread, create a new one
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
        try:
            passed_tokens = loop.run_until_complete(
                filter_tokens_async(
                    tokens, 
                    min_market_cap, 
                    max_market_cap, 
                    min_volume, 
                    min_liquidity, 
                    max_age_hours,
                    exclude_test_tokens,
                    add_timestamps,
                    resolve_missing_market_cap
                )
            )
            return passed_tokens
        except Exception as e:
            logger.error(f"Error in async token filtering: {e}")
            # Fall back to synchronous filtering without market cap resolution
            logger.warning("Falling back to synchronous filtering without market cap resolution")
            return filter_tokens(tokens, min_market_cap, max_market_cap, min_volume, min_liquidity, 
                               max_liquidity, max_age_hours, exclude_test_tokens, add_timestamps, False)
    
    # Traditional synchronous filtering without market cap resolution
    logger.info(f"Filtering {len(tokens)} tokens (sync)")
    start_time = time.time()
    
    # Reset filter stats
    reset_filter_stats()
    filter_stats["total_tokens"] = len(tokens)
    
    passed_tokens = []
    
    for token in tokens:
        # Track token processing for optimized performance
        token_start_time = time.time()
        rejection_reason = None
        
        # Exclude test tokens if specified
        token_address = token.get("address", "")
        is_test_token = (
            "TestTok" in token_address or 
            token_address.startswith("Test") or 
            token.get("is_test_token", False) or
            (token.get("name", "").lower().startswith("test") and "perfecttest" in token.get("name", "").lower()) or
            (token.get("symbol", "").lower().startswith("test"))
        )
        
        if is_test_token:
            logger.info(f"Test token detected: {token_address}. {'Passing for testing' if not exclude_test_tokens else 'Excluding from production pipeline'}")
            
            if not exclude_test_tokens:
                # For test runs specifically designed to use test tokens
                passed_tokens.append(token)
                token["filter_status"] = "passed"
                filter_stats["passed_tokens"] += 1
            else:
                # Production mode - exclude test tokens entirely
                filter_stats["rejected_tokens"] += 1
                filter_stats["rejection_reasons"]["test_token"] += 1
                token["filter_status"] = "rejected"
                token["rejection_reason"] = "test_token"
                
            # Track performance for this token
            token_elapsed = time.time() - token_start_time
            if "processing_time" not in token:
                token["processing_time"] = {}
            token["processing_time"]["filtering"] = token_elapsed
            continue  # Skip to next token
        
        # Convert token data format from DexScreener to our expected format
        # Map fdv → market_cap
        if "fdv" in token and "market_cap" not in token:
            token["market_cap"] = token["fdv"]
            
        # Calculate age_hours from created_at timestamp (milliseconds since epoch)
        if "created_at" in token and "age_hours" not in token:
            created_at = token.get("created_at", 0) / 1000  # Convert ms to seconds
            current_time = time.time()
            age_seconds = max(0, current_time - created_at)
            token["age_hours"] = age_seconds / 3600
            
        # Check for required fields after mapping
        required_fields = ["address", "symbol", "name"]  # Relaxed minimum requirements
        core_metric_fields = ["liquidity", "volume_24h", "market_cap", "age_hours"]
        
        # First check for absolutely required fields
        missing_required = [field for field in required_fields if field not in token or token[field] is None]
        if missing_required:
            missing_fields = missing_required
        else:
            # For metrics fields, we'll try to handle them even if some are missing
            missing_fields = []
            # Log which metric fields are missing but don't immediately reject
            missing_metrics = [field for field in core_metric_fields if field not in token or token[field] is None]
            if missing_metrics:
                logger.debug(f"Token {token.get('symbol', 'UNKNOWN')} missing metric fields: {missing_metrics}")
        
        # Extract key metrics with safer defaults and type conversion
        try:
            market_cap = float(token.get("market_cap", 0))
        except (ValueError, TypeError):
            market_cap = 0
            
        try:
            volume_24h = float(token.get("volume_24h", 0))
        except (ValueError, TypeError):
            volume_24h = 0
            
        try:
            liquidity = float(token.get("liquidity", 0))
        except (ValueError, TypeError):
            liquidity = 0
        age_hours = token.get("age_hours", 999)
        top_holder_pct = token.get("top_holder_percentage", 0)
        
        # First check for missing fields
        if missing_fields:
            logger.info(f"Token {token.get('symbol', 'Unknown')} missing fields: {missing_fields}")
            rejection_reason = "missing_data"
        # Explicitly check for zero or None market cap as first priority
        # BUT allow very new tokens (< 12 hours old) to pass even with unknown market cap
        # This helps in environments with network constraints
        elif market_cap == 0 or market_cap is None:
            # Calculate age in hours to identify very new tokens
            age_hours = token.get("age_hours", 999)
            
            # For very new tokens under 12 hours, check other metrics first
            if age_hours < 12 and (token.get("volume_24h", 0) > 5000 or token.get("liquidity", 0) > 10000):
                logger.info(f"Allowing very new token {token.get('symbol', 'Unknown')} ({age_hours:.2f} hours old) to pass despite unknown market cap")
                # Continue processing (no rejection reason)
            else:
                logger.warning(f"Rejecting token {token.get('symbol', 'Unknown')} with zero/null market cap")
                rejection_reason = "zero_market_cap"
        # Then check other criteria in order of importance - with safe null checks
        elif market_cap is not None and market_cap < min_market_cap:
            rejection_reason = "market_cap_too_low"
        elif market_cap is not None and market_cap > max_market_cap:
            rejection_reason = "market_cap_too_high"
        elif volume_24h is not None and volume_24h < min_volume:
            rejection_reason = "volume_too_low"
        elif liquidity is not None and liquidity < min_liquidity:
            rejection_reason = "liquidity_too_low"
        elif liquidity is not None and liquidity > max_liquidity:
            rejection_reason = "liquidity_too_high"
        elif age_hours is not None and age_hours > max_age_hours:
            rejection_reason = "age_too_high"
        elif top_holder_pct is not None and top_holder_pct > 35:  # Add check for top holder percentage > 35%
            rejection_reason = "top_holder_too_high"
        
        # Process the result
        if rejection_reason:
            filter_stats["rejected_tokens"] += 1
            filter_stats["rejection_reasons"][rejection_reason] += 1
            
            # Add rejection reason to token data
            token["filter_status"] = "rejected"
            token["rejection_reason"] = rejection_reason
        else:
            filter_stats["passed_tokens"] += 1
            # Add verification timestamp
            token["filter_status"] = "passed"
            token["filter_timestamp"] = int(time.time())
            token["filter_datetime"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            passed_tokens.append(token)
        
        # Track performance for this token
        token_elapsed = time.time() - token_start_time
        if "processing_time" not in token:
            token["processing_time"] = {}
        token["processing_time"]["filtering"] = token_elapsed
    
    # Log filter results
    elapsed = time.time() - start_time
    logger.info(f"Filtering completed in {elapsed:.2f}s: {filter_stats['passed_tokens']} passed, {filter_stats['rejected_tokens']} rejected")
    logger.info(f"Rejection reasons: {filter_stats['rejection_reasons']}")
    
    return passed_tokens

def get_filtered_token_count():
    """Get the count of tokens that passed filtering"""
    return filter_stats["passed_tokens"]

def calculate_filter_efficiency():
    """Calculate the efficiency of the filtering process"""
    if filter_stats["total_tokens"] == 0:
        return 0
    return filter_stats["passed_tokens"] / filter_stats["total_tokens"] * 100

if __name__ == "__main__":
    # Test the filter with sample data
    sample_tokens = [
        {
            "address": "token1",
            "symbol": "TKN1",
            "name": "Token One",
            "liquidity": 30000,
            "volume_24h": 12000,
            "market_cap": 75000,
            "age_hours": 24
        },
        {
            "address": "token2",
            "symbol": "TKN2",
            "name": "Token Two",
            "liquidity": 10000,  # Below min_liquidity
            "volume_24h": 8000,
            "market_cap": 60000,
            "age_hours": 12
        },
        {
            "address": "token3",
            "symbol": "TKN3",
            "name": "Token Three",
            "liquidity": 50000,
            "volume_24h": 3000,  # Below min_volume
            "market_cap": 120000,
            "age_hours": 36
        }
    ]
    
    filtered = filter_tokens(sample_tokens)
    print(f"Filtered {len(filtered)}/{len(sample_tokens)} tokens")
    print(f"Filter stats: {get_filter_stats()}")