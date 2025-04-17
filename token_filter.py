"""
Token Filter Module

This module filters tokens based on criteria like age, market cap, volume, etc.
to identify potential memecoin opportunities worth verifying further.
"""

import os
import json
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Filtering criteria (default values, can be overridden)
DEFAULT_CRITERIA = {
    # Age-related criteria
    "max_age_hours": 48,        # Maximum token age in hours
    
    # Market cap criteria
    "min_market_cap_usd": 50000,    # Minimum market cap in USD
    "max_market_cap_usd": 500000,   # Maximum market cap in USD (to find early memecoins)
    
    # Volume criteria
    "min_volume_24h_usd": 500000,   # Minimum 24h trading volume in USD
    
    # Liquidity criteria
    "min_liquidity_usd": 25000,     # Minimum liquidity in USD
    "max_liquidity_usd": 300000,    # Maximum liquidity in USD
    
    # Holder criteria
    "min_holders": 5,              # Minimum number of token holders
    "max_top_holder_percentage": 35.0,  # Maximum percentage held by top holder
}

# Filter statistics
filter_stats = {
    "processed_tokens": 0,
    "passed_tokens": 0,
    "rejected_tokens": 0,
    "rejection_reasons": {
        "age": 0,
        "market_cap_low": 0,
        "market_cap_high": 0,
        "volume_low": 0,
        "liquidity_low": 0,
        "liquidity_high": 0,
        "missing_data": 0
    },
    "last_run": None
}

def filter_tokens(tokens: List[Dict[str, Any]], criteria: Dict[str, Any] = None) -> List[Dict[str, Any]]:
    """
    Filter tokens based on criteria
    
    Parameters:
    - tokens: List of tokens to filter
    - criteria: Filtering criteria (default: DEFAULT_CRITERIA)
    
    Returns:
    - List of filtered tokens
    """
    global filter_stats
    
    # Reset stats
    filter_stats = {
        "processed_tokens": 0,
        "passed_tokens": 0,
        "rejected_tokens": 0,
        "rejection_reasons": {
            "age": 0,
            "market_cap_low": 0,
            "market_cap_high": 0,
            "volume_low": 0,
            "liquidity_low": 0,
            "liquidity_high": 0,
            "missing_data": 0
        },
        "last_run": datetime.utcnow().isoformat()
    }
    
    # Use default criteria if none provided
    criteria = criteria or DEFAULT_CRITERIA
    
    logger.info(f"Filtering {len(tokens)} tokens")
    filter_stats["processed_tokens"] = len(tokens)
    
    filtered_tokens = []
    
    for token in tokens:
        # Apply each filter and track rejection reasons
        
        # Age check
        if 'creation_time' in token or 'created_at' in token:
            creation_time_value = token.get('creation_time') or token.get('created_at')
            try:
                # Handle different timestamp formats:
                # 1. ISO 8601 string format (2025-01-01T00:00:00.000Z or 2025-01-01T00:00:00)
                # 2. Unix timestamp in milliseconds (integer)
                # 3. Unix timestamp in seconds (float)
                
                if isinstance(creation_time_value, str):
                    # String timestamp - ISO format
                    if 'Z' in creation_time_value:
                        creation_time = datetime.fromisoformat(creation_time_value.replace('Z', '+00:00'))
                    else:
                        creation_time = datetime.fromisoformat(creation_time_value)
                elif isinstance(creation_time_value, (int, float)):
                    # Numeric timestamp - convert from milliseconds to datetime
                    if creation_time_value > 10000000000:  # Large value indicates milliseconds
                        creation_time = datetime.fromtimestamp(creation_time_value / 1000.0)
                    else:  # Seconds
                        creation_time = datetime.fromtimestamp(creation_time_value)
                else:
                    # Unknown format
                    logger.warning(f"Unknown timestamp format for {token.get('symbol', 'Unknown')}: {type(creation_time_value)}")
                    filter_stats["rejection_reasons"]["missing_data"] += 1
                    filter_stats["rejected_tokens"] += 1
                    continue
                
                age_hours = (datetime.utcnow() - creation_time).total_seconds() / 3600
                if age_hours > criteria['max_age_hours']:
                    filter_stats["rejection_reasons"]["age"] += 1
                    filter_stats["rejected_tokens"] += 1
                    logger.info(f"Rejected {token.get('symbol', 'Unknown')}: age {age_hours:.1f}h > {criteria['max_age_hours']}h")
                    continue
                
                # Store formatted creation time for downstream use
                token['creation_time_formatted'] = creation_time.isoformat()
                
            except Exception as e:
                logger.warning(f"Token age check failed: {e} for {token.get('symbol', 'Unknown')}")
                filter_stats["rejection_reasons"]["missing_data"] += 1
                filter_stats["rejected_tokens"] += 1
                continue
        else:
            logger.warning(f"Token age check failed: missing creation time data for {token.get('symbol', 'Unknown')}")
            filter_stats["rejection_reasons"]["missing_data"] += 1
            filter_stats["rejected_tokens"] += 1
            continue
        
        # Market cap check
        if 'market_cap' in token and token['market_cap'] is not None:
            market_cap = token['market_cap']
            if market_cap < criteria['min_market_cap_usd']:
                filter_stats["rejection_reasons"]["market_cap_low"] += 1
                filter_stats["rejected_tokens"] += 1
                logger.info(f"Rejected {token.get('symbol', 'Unknown')}: market cap ${market_cap:,.0f} < ${criteria['min_market_cap_usd']:,.0f}")
                continue
            if market_cap > criteria['max_market_cap_usd']:
                filter_stats["rejection_reasons"]["market_cap_high"] += 1
                filter_stats["rejected_tokens"] += 1
                logger.info(f"Rejected {token.get('symbol', 'Unknown')}: market cap ${market_cap:,.0f} > ${criteria['max_market_cap_usd']:,.0f}")
                continue
        else:
            logger.warning(f"Missing market cap data for {token.get('symbol', 'Unknown')}")
            filter_stats["rejection_reasons"]["missing_data"] += 1
            filter_stats["rejected_tokens"] += 1
            continue
        
        # Volume check
        if 'volume_24h' in token and token['volume_24h'] is not None:
            volume_24h = token['volume_24h']
            if volume_24h < criteria['min_volume_24h_usd']:
                filter_stats["rejection_reasons"]["volume_low"] += 1
                filter_stats["rejected_tokens"] += 1
                logger.info(f"Rejected {token.get('symbol', 'Unknown')}: 24h volume ${volume_24h:,.0f} < ${criteria['min_volume_24h_usd']:,.0f}")
                continue
        else:
            logger.warning(f"Missing volume data for {token.get('symbol', 'Unknown')}")
            filter_stats["rejection_reasons"]["missing_data"] += 1
            filter_stats["rejected_tokens"] += 1
            continue
        
        # Liquidity check
        if 'liquidity_usd' in token and token['liquidity_usd'] is not None:
            liquidity = token['liquidity_usd']
            if liquidity < criteria['min_liquidity_usd']:
                filter_stats["rejection_reasons"]["liquidity_low"] += 1
                filter_stats["rejected_tokens"] += 1
                logger.info(f"Rejected {token.get('symbol', 'Unknown')}: liquidity ${liquidity:,.0f} < ${criteria['min_liquidity_usd']:,.0f}")
                continue
            if liquidity > criteria['max_liquidity_usd']:
                filter_stats["rejection_reasons"]["liquidity_high"] += 1
                filter_stats["rejected_tokens"] += 1
                logger.info(f"Rejected {token.get('symbol', 'Unknown')}: liquidity ${liquidity:,.0f} > ${criteria['max_liquidity_usd']:,.0f}")
                continue
        else:
            logger.warning(f"Missing liquidity data for {token.get('symbol', 'Unknown')}")
            filter_stats["rejection_reasons"]["missing_data"] += 1
            filter_stats["rejected_tokens"] += 1
            continue
        
        # If token passed all checks, add to filtered list
        filtered_tokens.append(token)
        filter_stats["passed_tokens"] += 1
        logger.info(f"Token {token.get('symbol', 'Unknown')} passed all filters")
    
    logger.info(f"Filtering results: {filter_stats['passed_tokens']} passed, {filter_stats['rejected_tokens']} rejected")
    logger.info(f"Rejection reasons: {filter_stats['rejection_reasons']}")
    
    return filtered_tokens

def get_filter_stats() -> Dict[str, Any]:
    """Get the latest filter statistics"""
    return filter_stats

def save_filtered_tokens(tokens: List[Dict[str, Any]], directory: str = "data") -> str:
    """
    Save filtered tokens to a file
    
    Parameters:
    - tokens: List of filtered tokens
    - directory: Directory to save file in
    
    Returns:
    - Filename where tokens were saved
    """
    # Create directory if it doesn't exist
    os.makedirs(directory, exist_ok=True)
    
    # Generate filename
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"{directory}/filtered_tokens_{timestamp}.json"
    
    # Save to file
    with open(filename, "w") as f:
        json.dump({
            "timestamp": datetime.utcnow().isoformat(),
            "count": len(tokens),
            "tokens": tokens,
            "filter_stats": filter_stats
        }, f, indent=2)
    
    logger.info(f"Saved {len(tokens)} filtered tokens to {filename}")
    return filename

if __name__ == "__main__":
    # Test filter with sample data
    import argparse
    
    parser = argparse.ArgumentParser(description="Filter tokens")
    parser.add_argument("input_file", help="JSON file with tokens to filter")
    parser.add_argument("--max-age", type=int, default=DEFAULT_CRITERIA["max_age_hours"], help="Maximum token age in hours")
    parser.add_argument("--min-mcap", type=int, default=DEFAULT_CRITERIA["min_market_cap_usd"], help="Minimum market cap in USD")
    parser.add_argument("--max-mcap", type=int, default=DEFAULT_CRITERIA["max_market_cap_usd"], help="Maximum market cap in USD")
    parser.add_argument("--min-volume", type=int, default=DEFAULT_CRITERIA["min_volume_24h_usd"], help="Minimum 24h volume in USD")
    parser.add_argument("--min-liq", type=int, default=DEFAULT_CRITERIA["min_liquidity_usd"], help="Minimum liquidity in USD")
    parser.add_argument("--max-liq", type=int, default=DEFAULT_CRITERIA["max_liquidity_usd"], help="Maximum liquidity in USD")
    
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
    
    # Create custom criteria from args
    criteria = {
        "max_age_hours": args.max_age,
        "min_market_cap_usd": args.min_mcap,
        "max_market_cap_usd": args.max_mcap,
        "min_volume_24h_usd": args.min_volume,
        "min_liquidity_usd": args.min_liq,
        "max_liquidity_usd": args.max_liq,
        "min_holders": DEFAULT_CRITERIA["min_holders"],
        "max_top_holder_percentage": DEFAULT_CRITERIA["max_top_holder_percentage"]
    }
    
    # Run filtering
    filtered_tokens = filter_tokens(tokens, criteria)
    output_file = save_filtered_tokens(filtered_tokens)
    
    # Print summary
    print(f"\nFiltering Summary:")
    print(f"Processed: {filter_stats['processed_tokens']} tokens")
    print(f"Passed: {filter_stats['passed_tokens']} tokens ({filter_stats['passed_tokens']/filter_stats['processed_tokens']*100:.1f}%)")
    print(f"Rejected: {filter_stats['rejected_tokens']} tokens")
    print(f"\nRejection Reasons:")
    for reason, count in filter_stats["rejection_reasons"].items():
        if count > 0:
            print(f"  {reason}: {count} tokens")
    
    print(f"\nFiltered tokens saved to: {output_file}")