"""
Token Filter Module

This module provides advanced filtering for tokens discovered in the pipeline.
It applies strict criteria to filter out tokens that don't meet investment requirements.
"""

import os
import json
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Define filtering criteria constants
# These can be adjusted as needed
MIN_MARKET_CAP = 50000        # $50k minimum market cap
MAX_MARKET_CAP = 500000       # $500k maximum market cap
MIN_VOLUME_24H = 500000       # $500k minimum 24h volume
MIN_LIQUIDITY = 25000         # $25k minimum liquidity
MAX_LIQUIDITY = 300000        # $300k maximum liquidity
MAX_AGE_HOURS = 48            # Maximum token age in hours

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

class TokenFilter:
    """
    Filters discovered tokens based on defined criteria
    """
    
    def __init__(self, 
                min_market_cap=MIN_MARKET_CAP,
                max_market_cap=MAX_MARKET_CAP,
                min_volume_24h=MIN_VOLUME_24H,
                min_liquidity=MIN_LIQUIDITY,
                max_liquidity=MAX_LIQUIDITY,
                max_age_hours=MAX_AGE_HOURS):
        """
        Initialize the token filter with specific criteria
        
        Parameters:
        - min_market_cap: Minimum market cap in USD
        - max_market_cap: Maximum market cap in USD
        - min_volume_24h: Minimum 24h trading volume in USD
        - min_liquidity: Minimum liquidity in USD
        - max_liquidity: Maximum liquidity in USD
        - max_age_hours: Maximum token age in hours
        """
        self.min_market_cap = min_market_cap
        self.max_market_cap = max_market_cap
        self.min_volume_24h = min_volume_24h
        self.min_liquidity = min_liquidity
        self.max_liquidity = max_liquidity
        self.max_age_hours = max_age_hours
        self.reset_stats()
        
    def reset_stats(self):
        """Reset filter statistics for a new run"""
        global filter_stats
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
        
    def filter_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Filter tokens based on defined criteria
        
        Parameters:
        - tokens: List of token data dictionaries
        
        Returns:
        - List of tokens that passed all filtering criteria
        """
        if not tokens:
            logger.warning("No tokens provided for filtering")
            return []
        
        self.reset_stats()
        passed_tokens = []
        
        logger.info(f"Filtering {len(tokens)} tokens")
        filter_stats["processed_tokens"] = len(tokens)
        
        for token in tokens:
            if self._passes_all_criteria(token):
                # Add filter stage metadata
                token["filter_status"] = "passed"
                token["filter_timestamp"] = datetime.utcnow().isoformat()
                
                passed_tokens.append(token)
                filter_stats["passed_tokens"] += 1
            else:
                filter_stats["rejected_tokens"] += 1
        
        # Log filter results
        logger.info(f"Filter results: {filter_stats['passed_tokens']} passed, {filter_stats['rejected_tokens']} rejected")
        logger.info(f"Rejection reasons: {filter_stats['rejection_reasons']}")
        
        return passed_tokens
    
    def _passes_all_criteria(self, token: Dict[str, Any]) -> bool:
        """
        Check if a token passes all filtering criteria
        
        Parameters:
        - token: Token data dictionary
        
        Returns:
        - True if the token passes all criteria, False otherwise
        """
        # Check token age
        if not self._check_token_age(token):
            filter_stats["rejection_reasons"]["age"] += 1
            return False
        
        # Check market cap
        market_cap = self._get_market_cap(token)
        if market_cap is None:
            filter_stats["rejection_reasons"]["missing_data"] += 1
            return False
        
        if market_cap < self.min_market_cap:
            filter_stats["rejection_reasons"]["market_cap_low"] += 1
            return False
        
        if market_cap > self.max_market_cap:
            filter_stats["rejection_reasons"]["market_cap_high"] += 1
            return False
        
        # Check 24h volume
        volume_24h = self._get_volume_24h(token)
        if volume_24h is None:
            filter_stats["rejection_reasons"]["missing_data"] += 1
            return False
        
        if volume_24h < self.min_volume_24h:
            filter_stats["rejection_reasons"]["volume_low"] += 1
            return False
        
        # Check liquidity
        liquidity = self._get_liquidity(token)
        if liquidity is None:
            filter_stats["rejection_reasons"]["missing_data"] += 1
            return False
        
        if liquidity < self.min_liquidity:
            filter_stats["rejection_reasons"]["liquidity_low"] += 1
            return False
        
        if liquidity > self.max_liquidity:
            filter_stats["rejection_reasons"]["liquidity_high"] += 1
            return False
        
        # All criteria passed
        return True
    
    def _check_token_age(self, token: Dict[str, Any]) -> bool:
        """
        Check if a token is less than the maximum allowed age
        
        Parameters:
        - token: Token data dictionary
        
        Returns:
        - True if the token is within age limit, False otherwise
        """
        # Get creation timestamp
        created_at = token.get("created_at")
        if not created_at:
            # Try alternate field names
            created_at = token.get("pairCreatedAt") or token.get("creation_time")
            
        if not created_at:
            logger.warning(f"Token age check failed: missing creation time data for {token.get('symbol', 'unknown')}")
            filter_stats["rejection_reasons"]["missing_data"] += 1
            return False
        
        # Convert timestamp to datetime
        try:
            # Handle millisecond timestamps
            if isinstance(created_at, (int, float)):
                if created_at > 1e12:  # Likely milliseconds
                    created_at = datetime.fromtimestamp(created_at / 1000.0)
                else:
                    created_at = datetime.fromtimestamp(created_at)
            else:
                created_at = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
        except (ValueError, TypeError) as e:
            logger.error(f"Error parsing creation time: {e}")
            filter_stats["rejection_reasons"]["missing_data"] += 1
            return False
            
        # Calculate age
        now = datetime.utcnow()
        age = now - created_at
        
        # Check if within age limit
        is_within_age_limit = age < timedelta(hours=self.max_age_hours)
        
        if not is_within_age_limit:
            logger.info(f"Token age check failed: {token.get('symbol', 'unknown')} is {age.total_seconds() / 3600:.1f} hours old")
            
        return is_within_age_limit
    
    def _get_market_cap(self, token: Dict[str, Any]) -> Optional[float]:
        """
        Get market cap from token data
        
        Parameters:
        - token: Token data dictionary
        
        Returns:
        - Market cap as float, or None if not available
        """
        # Direct field
        if "market_cap" in token and token["market_cap"]:
            return float(token["market_cap"])
        
        # Calculate from price and supply if available
        price = self._get_price(token)
        if price is None:
            return None
            
        supply = token.get("total_supply") or token.get("supply")
        if supply:
            try:
                return float(price) * float(supply)
            except (ValueError, TypeError):
                pass
        
        # For DexScreener data: approximate from liquidity
        liquidity = self._get_liquidity(token)
        if liquidity:
            # Rough estimate: liquidity * 2
            return liquidity * 2
        
        logger.warning(f"Missing market cap data for {token.get('symbol', 'unknown')}")
        return None
    
    def _get_volume_24h(self, token: Dict[str, Any]) -> Optional[float]:
        """
        Get 24h volume from token data
        
        Parameters:
        - token: Token data dictionary
        
        Returns:
        - 24h volume as float, or None if not available
        """
        # Check direct field
        if "volume_24h" in token and token["volume_24h"]:
            return float(token["volume_24h"])
        
        # Check nested volume data (DexScreener format)
        volume = token.get("volume", {})
        if isinstance(volume, dict) and "h24" in volume:
            return float(volume["h24"])
            
        logger.warning(f"Missing 24h volume data for {token.get('symbol', 'unknown')}")
        return None
    
    def _get_liquidity(self, token: Dict[str, Any]) -> Optional[float]:
        """
        Get liquidity from token data
        
        Parameters:
        - token: Token data dictionary
        
        Returns:
        - Liquidity as float, or None if not available
        """
        # Check direct field
        if "liquidity_usd" in token and token["liquidity_usd"]:
            return float(token["liquidity_usd"])
        
        # Check nested liquidity data (DexScreener format)
        liquidity = token.get("liquidity", {})
        if isinstance(liquidity, dict) and "usd" in liquidity:
            return float(liquidity["usd"])
            
        logger.warning(f"Missing liquidity data for {token.get('symbol', 'unknown')}")
        return None
    
    def _get_price(self, token: Dict[str, Any]) -> Optional[float]:
        """
        Get price from token data
        
        Parameters:
        - token: Token data dictionary
        
        Returns:
        - Price as float, or None if not available
        """
        # Check direct fields
        for field in ["price_usd", "price"]:
            if field in token and token[field]:
                try:
                    return float(token[field])
                except (ValueError, TypeError):
                    pass
        
        # Check nested price data
        if "baseToken" in token and isinstance(token["baseToken"], dict):
            base_token = token["baseToken"]
            if "price" in base_token:
                try:
                    return float(base_token["price"])
                except (ValueError, TypeError):
                    pass
        
        logger.warning(f"Missing price data for {token.get('symbol', 'unknown')}")
        return None

def filter_tokens(tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Filter tokens using default criteria
    
    Parameters:
    - tokens: List of token data dictionaries
    
    Returns:
    - List of tokens that passed all filtering criteria
    """
    token_filter = TokenFilter()
    return token_filter.filter_tokens(tokens)

def get_filter_stats() -> Dict[str, Any]:
    """Get the latest filter statistics"""
    return filter_stats

def save_filtered_tokens(tokens: List[Dict[str, Any]], directory: str = "data"):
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
    # Test with sample data
    import argparse
    
    parser = argparse.ArgumentParser(description="Filter discovered tokens")
    parser.add_argument("input_file", help="JSON file with discovered tokens")
    parser.add_argument("--min_market_cap", type=float, default=MIN_MARKET_CAP, help="Minimum market cap")
    parser.add_argument("--max_market_cap", type=float, default=MAX_MARKET_CAP, help="Maximum market cap")
    parser.add_argument("--min_volume", type=float, default=MIN_VOLUME_24H, help="Minimum 24h volume")
    parser.add_argument("--min_liquidity", type=float, default=MIN_LIQUIDITY, help="Minimum liquidity")
    parser.add_argument("--max_liquidity", type=float, default=MAX_LIQUIDITY, help="Maximum liquidity")
    parser.add_argument("--max_age", type=int, default=MAX_AGE_HOURS, help="Maximum token age in hours")
    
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
    
    # Create custom filter with provided parameters
    custom_filter = TokenFilter(
        min_market_cap=args.min_market_cap,
        max_market_cap=args.max_market_cap,
        min_volume_24h=args.min_volume,
        min_liquidity=args.min_liquidity,
        max_liquidity=args.max_liquidity,
        max_age_hours=args.max_age
    )
    
    # Filter tokens
    filtered_tokens = custom_filter.filter_tokens(tokens)
    
    # Save results
    output_file = save_filtered_tokens(filtered_tokens)
    
    # Print summary
    print(f"\nFilter Summary:")
    print(f"Processed: {filter_stats['processed_tokens']} tokens")
    print(f"Passed: {filter_stats['passed_tokens']} tokens ({filter_stats['passed_tokens']/filter_stats['processed_tokens']*100:.1f}%)")
    print(f"Rejected: {filter_stats['rejected_tokens']} tokens")
    print(f"\nRejection Reasons:")
    for reason, count in filter_stats["rejection_reasons"].items():
        if count > 0:
            print(f"  {reason}: {count} tokens")
    
    print(f"\nFiltered tokens saved to: {output_file}")