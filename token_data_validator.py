#!/usr/bin/env python3
"""
Token Data Validator

A critical validation system that verifies token authenticity using real market data
before processing. Prevents fake tokens from entering the pipeline.
"""

import requests
import logging
import time
from typing import Dict, Any, Optional, Tuple
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("token_validator")

class TokenDataValidator:
    """
    Validates token authenticity using real market data from DexScreener.
    Rejects fake tokens before they enter the processing pipeline.
    """
    
    def __init__(self):
        """Initialize the token validator"""
        self.dexscreener_base = "https://api.dexscreener.com/latest/dex"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'TokenValidator/1.0'
        })
        
        # Spam patterns to automatically reject
        self.spam_patterns = [
            "joined The Pack",
            "joined The Swarm", 
            "joined The",
            "TestToken",
            "test token"
        ]
        
        logger.info("Token Data Validator initialized")
    
    def is_spam_token(self, token_name: str, token_symbol: str) -> bool:
        """
        Check if token matches known spam patterns.
        
        Args:
            token_name: Token name
            token_symbol: Token symbol
            
        Returns:
            True if token is spam, False otherwise
        """
        name_lower = token_name.lower()
        symbol_lower = token_symbol.lower()
        
        for pattern in self.spam_patterns:
            if pattern.lower() in name_lower or pattern.lower() in symbol_lower:
                logger.warning(f"🚫 Spam pattern detected: {token_name} contains '{pattern}'")
                return True
        
        return False
    
    def validate_with_dexscreener(self, token_address: str) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Validate token using DexScreener API to ensure real trading data exists.
        
        Args:
            token_address: Solana token address
            
        Returns:
            Tuple of (is_valid, market_data)
        """
        try:
            # Get token data from DexScreener
            url = f"{self.dexscreener_base}/tokens/{token_address}"
            response = self.session.get(url, timeout=10)
            
            if response.status_code != 200:
                logger.warning(f"❌ DexScreener API error {response.status_code} for {token_address}")
                return False, None
            
            data = response.json()
            pairs = data.get('pairs', [])
            
            if not pairs:
                logger.warning(f"❌ No trading pairs found for {token_address}")
                return False, None
            
            # Find the best pair (highest liquidity)
            best_pair = None
            highest_liquidity = 0
            
            for pair in pairs:
                if pair.get('chainId') == 'solana':
                    liquidity = float(pair.get('liquidity', {}).get('usd', 0))
                    if liquidity > highest_liquidity:
                        highest_liquidity = liquidity
                        best_pair = pair
            
            if not best_pair:
                logger.warning(f"❌ No Solana pairs found for {token_address}")
                return False, None
            
            # Extract real market data
            market_data = {
                'price_usd': float(best_pair.get('priceUsd', 0)),
                'market_cap': float(best_pair.get('marketCap', 0)),
                'liquidity_usd': float(best_pair.get('liquidity', {}).get('usd', 0)),
                'volume_24h': float(best_pair.get('volume', {}).get('h24', 0)),
                'price_change_24h': float(best_pair.get('priceChange', {}).get('h24', 0)),
                'pair_created_at': best_pair.get('pairCreatedAt', 0),
                'dex': best_pair.get('dexId', 'unknown')
            }
            
            # Validate minimum criteria for real tokens
            min_liquidity = 1000  # $1,000 minimum liquidity
            min_market_cap = 10000  # $10,000 minimum market cap
            
            if market_data['liquidity_usd'] < min_liquidity:
                logger.warning(f"❌ Insufficient liquidity: ${market_data['liquidity_usd']:,.2f} < ${min_liquidity:,.2f}")
                return False, None
            
            if market_data['market_cap'] < min_market_cap:
                logger.warning(f"❌ Insufficient market cap: ${market_data['market_cap']:,.2f} < ${min_market_cap:,.2f}")
                return False, None
            
            logger.info(f"✅ Validated token {token_address}")
            logger.info(f"   💰 Market Cap: ${market_data['market_cap']:,.2f}")
            logger.info(f"   💧 Liquidity: ${market_data['liquidity_usd']:,.2f}")
            logger.info(f"   📊 24h Volume: ${market_data['volume_24h']:,.2f}")
            
            return True, market_data
            
        except Exception as e:
            logger.error(f"❌ Validation error for {token_address}: {e}")
            return False, None
    
    def check_token_age(self, token_created_timestamp: int, min_age_minutes: int = 45) -> Tuple[bool, str]:
        """
        Check if token meets minimum age requirement.
        
        Args:
            token_created_timestamp: Token creation timestamp
            min_age_minutes: Minimum age in minutes (default: 45)
            
        Returns:
            Tuple of (meets_age_requirement, age_info)
        """
        if not token_created_timestamp:
            return True, "No creation time available - allowing"
        
        current_time = int(time.time())
        token_age_seconds = current_time - token_created_timestamp
        token_age_minutes = token_age_seconds / 60
        
        if token_age_minutes < min_age_minutes:
            return False, f"Token too young: {token_age_minutes:.1f} minutes (minimum: {min_age_minutes})"
        
        return True, f"Token age: {token_age_minutes:.1f} minutes ✅"

    def validate_token(self, token_name: str, token_symbol: str, token_address: str, 
                      reported_market_cap: float = None, token_created_at: int = None) -> Tuple[bool, Optional[Dict[str, Any]], str]:
        """
        Complete token validation including spam detection, age requirement, and real market data verification.
        
        Args:
            token_name: Token name
            token_symbol: Token symbol  
            token_address: Token contract address
            reported_market_cap: Market cap reported by discovery API
            token_created_at: Token creation timestamp
            
        Returns:
            Tuple of (is_valid, validated_data, rejection_reason)
        """
        # Step 1: Check for spam patterns
        if self.is_spam_token(token_name, token_symbol):
            return False, None, "Spam pattern detected"
        
        # Step 2: EARLY DETECTION - Allow 0+ minute tokens (user requested change)
        meets_age, age_info = self.check_token_age(token_created_at, min_age_minutes=0)
        if not meets_age:
            logger.warning(f"❌ {age_info}")
            return False, None, age_info
        
        logger.info(f"✅ {age_info}")
        
        # Step 3: Validate with real market data
        is_valid, market_data = self.validate_with_dexscreener(token_address)
        
        if not is_valid:
            return False, None, "No real trading activity found"
        
        # Step 3: Compare reported vs real market cap (if provided)
        if reported_market_cap and market_data:
            real_market_cap = market_data['market_cap']
            difference_pct = abs(reported_market_cap - real_market_cap) / real_market_cap * 100
            
            if difference_pct > 50:  # More than 50% difference
                logger.warning(f"⚠️ Market cap discrepancy: Reported ${reported_market_cap:,.2f} vs Real ${real_market_cap:,.2f} ({difference_pct:.1f}% diff)")
                return False, None, f"Market cap discrepancy: {difference_pct:.1f}% difference"
        
        # Step 4: All validations passed
        return True, market_data, "Validated successfully"

# Global validator instance
validator = TokenDataValidator()

def validate_token_before_processing(token_name: str, token_symbol: str, 
                                   token_address: str, reported_market_cap: float = None, token_created_at: int = None) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """
    Convenience function to validate a token before processing.
    
    Args:
        token_name: Token name
        token_symbol: Token symbol
        token_address: Token contract address
        reported_market_cap: Market cap reported by discovery API
        token_created_at: Token creation timestamp
        
    Returns:
        Tuple of (is_valid, validated_data, rejection_reason)
    """
    return validator.validate_token(token_name, token_symbol, token_address, reported_market_cap, token_created_at)

if __name__ == "__main__":
    # Test with the problematic baker_r3 token
    test_address = "GrnxxYM1gsRBCEDRRXfAMo78bJ3FofFXutQypUFXynCo"
    is_valid, data, reason = validate_token_before_processing(
        "baker_r3 joined The Pack", 
        "baker_r3", 
        test_address, 
        72819
    )
    
    print(f"Validation result: {is_valid}")
    print(f"Reason: {reason}")
    if data:
        print(f"Market data: {data}")