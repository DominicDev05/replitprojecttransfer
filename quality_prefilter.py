"""
Token Quality Pre-filter

This module provides intelligent pre-filtering of tokens before they
enter the main verification pipeline. It helps ensure only tokens
that are likely to pass the full verification process are processed,
significantly improving efficiency.
"""

import os
import time
import json
import logging
from typing import List, Dict, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Constants
MIN_DECIMALS = 6
MAX_DECIMALS = 9
MAX_TOKEN_AGE_HOURS = 48
MIN_QUALITY_SCORE = 75
REQUIRED_FIELDS = ["address", "name", "symbol"]
MAX_NAME_LENGTH = 30
MAX_SYMBOL_LENGTH = 10
FILTERED_TOKENS_FILE = "data/prefiltered_tokens.json"

# Ensure data directory exists
os.makedirs("data", exist_ok=True)


class TokenQualityFilter:
    """
    Intelligently filters token candidates before they enter the verification pipeline
    """
    
    def __init__(self):
        """Initialize the token quality filter"""
        self.exclusion_words = [
            "test", "faucet", "wrapped", "stake", "staked", "lp", "pair",
            "pool", "vault", "swap", "index", "treasury", "gov", "governance",
            "alpha", "beta", "demo", "sample", "example", "protocol"
        ]
        
    def filter_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Apply intelligent filtering to token candidates
        
        Args:
            tokens: List of token data dictionaries
            
        Returns:
            List of high-quality tokens that passed pre-filtering
        """
        start_time = time.time()
        filtered_tokens = []
        rejection_reasons = {}
        
        for token in tokens:
            reason = self._check_token_quality(token)
            if reason is None:
                filtered_tokens.append(token)
            else:
                # Track rejection reasons for analysis
                rejection_reasons[reason] = rejection_reasons.get(reason, 0) + 1
                
        # Log performance and statistics
        duration = time.time() - start_time
        passed_pct = (len(filtered_tokens) / len(tokens) * 100) if tokens else 0
        
        logger.info(f"Pre-filtered {len(tokens)} tokens in {duration:.2f}s: "
                   f"{len(filtered_tokens)} passed ({passed_pct:.1f}%)")
        
        # Log rejection reasons
        for reason, count in rejection_reasons.items():
            logger.info(f"  Rejected {count} tokens: {reason}")
            
        # Save filtered tokens to file
        try:
            with open(FILTERED_TOKENS_FILE, "w") as f:
                json.dump(filtered_tokens, f, indent=2)
            logger.info(f"Saved {len(filtered_tokens)} pre-filtered tokens to {FILTERED_TOKENS_FILE}")
        except Exception as e:
            logger.error(f"Error saving pre-filtered tokens: {e}")
            
        return filtered_tokens
    
    def _check_token_quality(self, token: Dict[str, Any]) -> Optional[str]:
        """
        Check if a token meets quality criteria
        
        Args:
            token: Token data dictionary
            
        Returns:
            None if token passes, otherwise rejection reason
        """
        # Check for required fields
        for field in REQUIRED_FIELDS:
            if field not in token:
                return f"missing_{field}"
                
        # Check decimals - memecoin tokens usually have 9 decimals
        decimals = token.get("decimals")
        if decimals is not None:
            if decimals != MAX_DECIMALS and decimals != MIN_DECIMALS:
                return "invalid_decimals"
                
        # Check name and symbol length
        name = token.get("name", "")
        symbol = token.get("symbol", "")
        
        if len(name) > MAX_NAME_LENGTH:
            return "name_too_long"
            
        if len(symbol) > MAX_SYMBOL_LENGTH:
            return "symbol_too_long"
            
        # Check for exclusion words
        for word in self.exclusion_words:
            if word in name.lower() or word in symbol.lower():
                return f"excluded_word_{word}"
                
        # Check quality score if available
        quality_score = token.get("quality_score", 0)
        if quality_score < MIN_QUALITY_SCORE:
            return "low_quality_score"
            
        # Check age if available
        age_hours = token.get("estimated_age_hours")
        if age_hours is not None and age_hours > MAX_TOKEN_AGE_HOURS:
            return "too_old"
            
        # Check for suspicious patterns
        if len(name) < 2 or len(symbol) < 2:
            return "suspicious_name_length"
            
        if name == symbol:
            return "name_equals_symbol"
            
        # Preliminary check for potential scam tokens
        if "scam" in name.lower() or "scam" in symbol.lower():
            return "potential_scam"
            
        # All checks passed
        return None


def prefilter_tokens(tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Standalone function to apply quality pre-filtering
    
    Args:
        tokens: List of token data dictionaries
        
    Returns:
        List of high-quality tokens that passed pre-filtering
    """
    try:
        filter_service = TokenQualityFilter()
        return filter_service.filter_tokens(tokens)
    except Exception as e:
        logger.error(f"Error in token pre-filtering: {e}")
        return []


def main():
    """Test the token quality pre-filter"""
    # Load sample tokens
    try:
        if os.path.exists("data/jupiter_integrated_tokens.json"):
            with open("data/jupiter_integrated_tokens.json", "r") as f:
                tokens = json.load(f)
                logger.info(f"Loaded {len(tokens)} tokens for testing")
                
                # Apply pre-filter
                filtered_tokens = prefilter_tokens(tokens)
                logger.info(f"Pre-filtering complete: {len(filtered_tokens)} tokens passed")
                
                # Print sample of passing tokens
                for i, token in enumerate(filtered_tokens[:5]):
                    logger.info(f"Passing token {i+1}: {token.get('name')} ({token.get('symbol')})")
        else:
            logger.error("No test tokens found. Run jupiter_discovery.py first.")
    except Exception as e:
        logger.error(f"Error in test: {e}")


if __name__ == "__main__":
    main()