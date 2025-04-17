"""
Token Verification Module

This module provides advanced verification for tokens that have passed initial filtering.
It performs security checks, social signal analysis, and other verifications to identify
the most promising memecoin opportunities.
"""

import os
import json
import logging
import asyncio
import aiohttp
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Security check thresholds
MIN_TOKEN_HOLDERS = 10           # Minimum number of token holders
MAX_TOP_HOLDER_PERCENT = 35.0    # Maximum percent held by top holder (35%)
MAX_TOP_10_HOLDERS_PERCENT = 75.0  # Maximum percent held by top 10 holders (75%)
MIN_LIQUIDITY_LOCKED_PERCENT = 80.0  # Minimum percent of liquidity that should be locked
MIN_LP_TOKEN_BURNED_PERCENT = 98.0  # Minimum percent of LP tokens that should be burned

# Social signal thresholds
MIN_SOCIAL_MENTIONS = 3           # Minimum number of mentions on social media
MIN_SOCIAL_SENTIMENT_SCORE = 50.0  # Minimum sentiment score (0-100)

# Verification statistics
verification_stats = {
    "processed_tokens": 0,
    "passed_tokens": 0,
    "rejected_tokens": 0,
    "rejection_reasons": {
        "security_check_failed": 0,
        "social_check_failed": 0,
        "missing_data": 0,
        "other": 0
    },
    "last_run": None
}

class TokenVerifier:
    """
    Verifies tokens based on security and social signals
    """
    
    def __init__(self):
        """Initialize the token verifier"""
        self.reset_stats()
    
    def reset_stats(self):
        """Reset verification statistics for a new run"""
        global verification_stats
        verification_stats = {
            "processed_tokens": 0,
            "passed_tokens": 0,
            "rejected_tokens": 0,
            "rejection_reasons": {
                "security_check_failed": 0,
                "social_check_failed": 0,
                "missing_data": 0,
                "other": 0
            },
            "last_run": datetime.utcnow().isoformat()
        }
    
    async def verify_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Verify tokens based on security and social signals
        
        Parameters:
        - tokens: List of filtered token data
        
        Returns:
        - List of verified tokens
        """
        if not tokens:
            logger.warning("No tokens provided for verification")
            return []
        
        self.reset_stats()
        verified_tokens = []
        
        logger.info(f"Verifying {len(tokens)} tokens")
        verification_stats["processed_tokens"] = len(tokens)
        
        for token in tokens:
            # Perform security checks
            security_result = await self._perform_security_checks(token)
            if not security_result[0]:
                verification_stats["rejection_reasons"]["security_check_failed"] += 1
                verification_stats["rejected_tokens"] += 1
                logger.info(f"Token {token.get('symbol', 'Unknown')} failed security check: {security_result[1]}")
                continue
            
            # Perform social signal checks
            social_result = await self._analyze_social_signals(token)
            if not social_result[0]:
                verification_stats["rejection_reasons"]["social_check_failed"] += 1
                verification_stats["rejected_tokens"] += 1
                logger.info(f"Token {token.get('symbol', 'Unknown')} failed social check: {social_result[1]}")
                continue
            
            # Add verification data to token
            token["security_score"] = security_result[2]
            token["social_score"] = social_result[2]
            token["verification_status"] = "verified"
            token["verification_timestamp"] = datetime.utcnow().isoformat()
            token["risk_level"] = self._calculate_risk_level(token)
            
            # Add to verified tokens
            verified_tokens.append(token)
            verification_stats["passed_tokens"] += 1
            logger.info(f"Token {token.get('symbol', 'Unknown')} passed verification")
        
        # Log verification results
        logger.info(f"Verification results: {verification_stats['passed_tokens']} passed, {verification_stats['rejected_tokens']} rejected")
        logger.info(f"Rejection reasons: {verification_stats['rejection_reasons']}")
        
        return verified_tokens
    
    async def _perform_security_checks(self, token: Dict[str, Any]) -> Tuple[bool, str, float]:
        """
        Perform security checks on a token
        
        Parameters:
        - token: Token data
        
        Returns:
        - Tuple of (passed, reason, security_score)
        """
        # Check if token has all required data
        required_fields = ['address', 'name', 'symbol', 'market_cap', 'price_usd', 'liquidity_usd']
        for field in required_fields:
            if field not in token or not token[field]:
                return False, f"Missing required field: {field}", 0.0
        
        # Get token holder data (simulation for now until we have real API data)
        holders_data = await self._get_token_holder_data(token['address'])
        
        # Check token holders count
        holders_count = holders_data.get('holders_count', 0)
        if holders_count < MIN_TOKEN_HOLDERS:
            return False, f"Insufficient token holders: {holders_count} < {MIN_TOKEN_HOLDERS}", 30.0
        
        # Check top holder concentration
        top_holder_percent = holders_data.get('top_holder_percent', 100.0)
        if top_holder_percent > MAX_TOP_HOLDER_PERCENT:
            return False, f"Top holder owns too much: {top_holder_percent:.2f}% > {MAX_TOP_HOLDER_PERCENT}%", 20.0
        
        # Check top 10 holders concentration
        top_10_holders_percent = holders_data.get('top_10_holders_percent', 100.0)
        if top_10_holders_percent > MAX_TOP_10_HOLDERS_PERCENT:
            return False, f"Top 10 holders own too much: {top_10_holders_percent:.2f}% > {MAX_TOP_10_HOLDERS_PERCENT}%", 40.0
        
        # Check liquidity locked/burned
        liquidity_data = await self._get_liquidity_data(token['address'])
        
        # Check liquidity locked percentage
        liquidity_locked_percent = liquidity_data.get('locked_percent', 0.0)
        if liquidity_locked_percent < MIN_LIQUIDITY_LOCKED_PERCENT:
            return False, f"Insufficient liquidity locked: {liquidity_locked_percent:.2f}% < {MIN_LIQUIDITY_LOCKED_PERCENT}%", 50.0
        
        # Check LP tokens burned percentage
        lp_tokens_burned_percent = liquidity_data.get('lp_burned_percent', 0.0)
        if lp_tokens_burned_percent < MIN_LP_TOKEN_BURNED_PERCENT:
            return False, f"Insufficient LP tokens burned: {lp_tokens_burned_percent:.2f}% < {MIN_LP_TOKEN_BURNED_PERCENT}%", 60.0
        
        # Calculate security score (0-100)
        security_score = self._calculate_security_score(
            holders_count=holders_count,
            top_holder_percent=top_holder_percent,
            top_10_holders_percent=top_10_holders_percent,
            liquidity_locked_percent=liquidity_locked_percent,
            lp_tokens_burned_percent=lp_tokens_burned_percent
        )
        
        return True, "Passed security checks", security_score
    
    async def _analyze_social_signals(self, token: Dict[str, Any]) -> Tuple[bool, str, float]:
        """
        Analyze social signals for a token
        
        Parameters:
        - token: Token data
        
        Returns:
        - Tuple of (passed, reason, social_score)
        """
        # Get social data (simulation for now until we have real API data)
        social_data = await self._get_social_data(token['symbol'], token['name'])
        
        # Check social mentions
        mentions = social_data.get('mentions', 0)
        if mentions < MIN_SOCIAL_MENTIONS:
            return False, f"Insufficient social mentions: {mentions} < {MIN_SOCIAL_MENTIONS}", 30.0
        
        # Check sentiment score
        sentiment_score = social_data.get('sentiment_score', 0.0)
        if sentiment_score < MIN_SOCIAL_SENTIMENT_SCORE:
            return False, f"Low sentiment score: {sentiment_score:.2f} < {MIN_SOCIAL_SENTIMENT_SCORE}", 40.0
        
        # Check community growth
        community_growth = social_data.get('community_growth', 0.0)
        
        # Calculate social score (0-100)
        social_score = self._calculate_social_score(
            mentions=mentions,
            sentiment_score=sentiment_score,
            community_growth=community_growth
        )
        
        return True, "Passed social checks", social_score
    
    def _calculate_security_score(self, holders_count: int, top_holder_percent: float,
                                 top_10_holders_percent: float, liquidity_locked_percent: float,
                                 lp_tokens_burned_percent: float) -> float:
        """
        Calculate security score based on various metrics
        
        Parameters:
        - holders_count: Number of token holders
        - top_holder_percent: Percentage held by top holder
        - top_10_holders_percent: Percentage held by top 10 holders
        - liquidity_locked_percent: Percentage of liquidity locked
        - lp_tokens_burned_percent: Percentage of LP tokens burned
        
        Returns:
        - Security score (0-100)
        """
        # Normalize holders count (10-1000+)
        holders_score = min(100, max(0, (holders_count - 10) / 990 * 100))
        
        # Normalize top holder percentage (lower is better)
        top_holder_score = min(100, max(0, (MAX_TOP_HOLDER_PERCENT - top_holder_percent) / MAX_TOP_HOLDER_PERCENT * 100))
        
        # Normalize top 10 holders percentage (lower is better)
        top_10_score = min(100, max(0, (MAX_TOP_10_HOLDERS_PERCENT - top_10_holders_percent) / MAX_TOP_10_HOLDERS_PERCENT * 100))
        
        # Normalize liquidity locked percentage (higher is better)
        liquidity_score = min(100, max(0, liquidity_locked_percent))
        
        # Normalize LP tokens burned percentage (higher is better)
        lp_burned_score = min(100, max(0, lp_tokens_burned_percent))
        
        # Calculate weighted average
        security_score = (
            holders_score * 0.15 +
            top_holder_score * 0.25 +
            top_10_score * 0.20 +
            liquidity_score * 0.20 +
            lp_burned_score * 0.20
        )
        
        return round(security_score, 2)
    
    def _calculate_social_score(self, mentions: int, sentiment_score: float,
                               community_growth: float) -> float:
        """
        Calculate social score based on various metrics
        
        Parameters:
        - mentions: Number of mentions on social media
        - sentiment_score: Sentiment score (0-100)
        - community_growth: Community growth rate
        
        Returns:
        - Social score (0-100)
        """
        # Normalize mentions (3-1000+)
        mentions_score = min(100, max(0, (mentions - 3) / 997 * 100))
        
        # Sentiment score is already normalized (0-100)
        
        # Normalize community growth (-100% to +1000%)
        growth_score = min(100, max(0, (community_growth + 100) / 1100 * 100))
        
        # Calculate weighted average
        social_score = (
            mentions_score * 0.35 +
            sentiment_score * 0.45 +
            growth_score * 0.20
        )
        
        return round(social_score, 2)
    
    def _calculate_risk_level(self, token: Dict[str, Any]) -> int:
        """
        Calculate risk level for a token (1-5, where 1 is lowest risk)
        
        Parameters:
        - token: Token data with security and social scores
        
        Returns:
        - Risk level (1-5)
        """
        # Get scores
        security_score = token.get('security_score', 0.0)
        social_score = token.get('social_score', 0.0)
        
        # Adjust for token age
        age_hours = 0
        if 'created_at' in token:
            created_time = datetime.fromisoformat(token['created_at'].replace('Z', '+00:00'))
            age_hours = (datetime.utcnow() - created_time).total_seconds() / 3600
        
        # Newer tokens are higher risk
        age_factor = max(0, min(1, age_hours / 48))  # 0-1 scale, higher is lower risk
        
        # Calculate combined score (0-100)
        combined_score = security_score * 0.4 + social_score * 0.4 + (age_factor * 100) * 0.2
        
        # Map to risk level
        if combined_score >= 80:
            return 1    # Very low risk
        elif combined_score >= 70:
            return 2    # Low risk
        elif combined_score >= 60:
            return 3    # Medium risk
        elif combined_score >= 50:
            return 4    # High risk
        else:
            return 5    # Very high risk
    
    async def _get_token_holder_data(self, token_address: str) -> Dict[str, Any]:
        """
        Get token holder data (simulated for now)
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - Token holder data
        """
        # This is a simulation until we integrate with an actual API
        # In a real implementation, this would call the API
        
        # Pseudo-random but deterministic data based on token address
        address_hash = sum(ord(c) for c in token_address) % 1000
        
        # Generate realistic holder data
        if address_hash < 200:
            # High concentration (bad)
            return {
                "holders_count": 5 + (address_hash % 20),
                "top_holder_percent": 40.0 + (address_hash % 40),
                "top_10_holders_percent": 85.0 + (address_hash % 15)
            }
        elif address_hash < 800:
            # Medium concentration (average)
            return {
                "holders_count": 20 + (address_hash % 100),
                "top_holder_percent": 15.0 + (address_hash % 20),
                "top_10_holders_percent": 50.0 + (address_hash % 25)
            }
        else:
            # Low concentration (good)
            return {
                "holders_count": 100 + (address_hash % 900),
                "top_holder_percent": 5.0 + (address_hash % 10),
                "top_10_holders_percent": 30.0 + (address_hash % 20)
            }
    
    async def _get_liquidity_data(self, token_address: str) -> Dict[str, Any]:
        """
        Get liquidity data (simulated for now)
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - Liquidity data
        """
        # This is a simulation until we integrate with an actual API
        # In a real implementation, this would call the API
        
        # Pseudo-random but deterministic data based on token address
        address_hash = sum(ord(c) for c in token_address) % 1000
        
        # Generate realistic liquidity data
        if address_hash < 200:
            # Low locked liquidity (bad)
            return {
                "locked_percent": 30.0 + (address_hash % 50),
                "lp_burned_percent": 40.0 + (address_hash % 50),
                "lock_duration_days": 7 + (address_hash % 30)
            }
        elif address_hash < 800:
            # Medium locked liquidity (average)
            return {
                "locked_percent": 80.0 + (address_hash % 15),
                "lp_burned_percent": 90.0 + (address_hash % 8),
                "lock_duration_days": 60 + (address_hash % 180)
            }
        else:
            # High locked liquidity (good)
            return {
                "locked_percent": 95.0 + (address_hash % 5),
                "lp_burned_percent": 98.0 + (address_hash % 2),
                "lock_duration_days": 365 + (address_hash % 365)
            }
    
    async def _get_social_data(self, symbol: str, name: str) -> Dict[str, Any]:
        """
        Get social data (simulated for now)
        
        Parameters:
        - symbol: Token symbol
        - name: Token name
        
        Returns:
        - Social data
        """
        # This is a simulation until we integrate with an actual API
        # In a real implementation, this would call the API
        
        # Pseudo-random but deterministic data based on token name and symbol
        name_hash = sum(ord(c) for c in name) % 1000
        symbol_hash = sum(ord(c) for c in symbol) % 1000
        combined_hash = (name_hash + symbol_hash) // 2
        
        # Generate realistic social data
        if combined_hash < 200:
            # Low social activity (bad)
            return {
                "mentions": 0 + (combined_hash % 5),
                "sentiment_score": 30.0 + (combined_hash % 20),
                "community_growth": -50.0 + (combined_hash % 100)
            }
        elif combined_hash < 800:
            # Medium social activity (average)
            return {
                "mentions": 5 + (combined_hash % 20),
                "sentiment_score": 50.0 + (combined_hash % 30),
                "community_growth": 50.0 + (combined_hash % 100)
            }
        else:
            # High social activity (good)
            return {
                "mentions": 25 + (combined_hash % 100),
                "sentiment_score": 80.0 + (combined_hash % 20),
                "community_growth": 150.0 + (combined_hash % 500)
            }

def get_verification_stats() -> Dict[str, Any]:
    """Get the latest verification statistics"""
    return verification_stats

async def verify_tokens(tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Verify tokens using default verifier
    
    Parameters:
    - tokens: List of token data
    
    Returns:
    - List of verified tokens
    """
    verifier = TokenVerifier()
    return await verifier.verify_tokens(tokens)

def save_verified_tokens(tokens: List[Dict[str, Any]], directory: str = "data"):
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
    
    parser = argparse.ArgumentParser(description="Verify filtered tokens")
    parser.add_argument("input_file", help="JSON file with filtered tokens")
    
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
    async def run_verification():
        verified_tokens = await verify_tokens(tokens)
        output_file = save_verified_tokens(verified_tokens)
        
        # Print summary
        print(f"\nVerification Summary:")
        print(f"Processed: {verification_stats['processed_tokens']} tokens")
        print(f"Passed: {verification_stats['passed_tokens']} tokens ({verification_stats['passed_tokens']/verification_stats['processed_tokens']*100:.1f}%)")
        print(f"Rejected: {verification_stats['rejected_tokens']} tokens")
        print(f"\nRejection Reasons:")
        for reason, count in verification_stats["rejection_reasons"].items():
            if count > 0:
                print(f"  {reason}: {count} tokens")
        
        print(f"\nVerified tokens saved to: {output_file}")
        
        return verified_tokens
    
    # Run verification
    loop = asyncio.get_event_loop()
    verified_tokens = loop.run_until_complete(run_verification())