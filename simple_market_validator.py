#!/usr/bin/env python3
"""
Simple Market Validator

A streamlined validation system that checks token authenticity using real market data
from DexScreener. Only validates market cap to ensure tokens have genuine trading activity.
"""

import requests
import logging
import time
from typing import Dict, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("market_validator")

class SimpleMarketValidator:
    """
    Simple validator that checks token market cap authenticity using DexScreener.
    """
    
    def __init__(self):
        """Initialize the simple market validator"""
        self.dexscreener_base = "https://api.dexscreener.com/latest/dex"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'CoinCatcher/1.0'
        })
        
        logger.info("Simple Market Validator initialized")
    
    def validate_market_cap(self, token_address: str) -> Tuple[bool, Optional[Dict[str, Any]], str]:
        """
        Validate token using DexScreener API to ensure real market cap exists.
        
        Args:
            token_address: Solana token address
            
        Returns:
            Tuple of (is_valid, market_data, reason)
        """
        try:
            # Get token data from DexScreener
            url = f"{self.dexscreener_base}/tokens/{token_address}"
            response = self.session.get(url, timeout=10)
            
            if response.status_code != 200:
                logger.warning(f"❌ DexScreener API error {response.status_code} for {token_address}")
                return False, None, f"DexScreener API error: {response.status_code}"
            
            data = response.json()
            pairs = data.get('pairs', [])
            
            if not pairs:
                logger.warning(f"❌ No trading pairs found for {token_address}")
                return False, None, "No real trading activity found"
            
            # Find the best Solana pair (highest liquidity)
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
                return False, None, "No Solana trading pairs found"
            
            # Extract real market data including 5-minute volume
            volume_data = best_pair.get('volume', {})
            market_data = {
                'price_usd': float(best_pair.get('priceUsd', 0)),
                'market_cap': float(best_pair.get('marketCap', 0)),
                'liquidity_usd': float(best_pair.get('liquidity', {}).get('usd', 0)),
                'volume_24h': float(volume_data.get('h24', 0)),
                'volume_5min': float(volume_data.get('m5', 0)),  # Real 5-minute volume from DexScreener
                'dex': best_pair.get('dexId', 'unknown')
            }
            
            # STRATEGIC LIQUIDITY VALIDATION (June 2, 2025 - Aligned with Sniper Logic)
            min_liquidity = 5000   # Base $5K minimum liquidity
            min_market_cap = 1000  # Low market cap for growth potential
            max_market_cap = 75000  # Keep upper limit
            
            # Extract 5-minute volume for early breakout detection
            volume_5m = market_data.get('volume_5m', 0)
            if volume_5m == 0:
                # Estimate 5-min volume from 24h volume
                volume_5m = market_data['volume_24h'] / 288  # 24h divided by 5-minute intervals
            
            # EARLY BREAKOUT EXCEPTION: Allow lower liquidity for high volume spikes
            if volume_5m >= 30000:  # Early spike exception aligned with sniper logic
                logger.info(f"🚀 EARLY BREAKOUT DETECTED: 5min volume ${volume_5m:,.0f} allows reduced liquidity requirement")
                min_liquidity = 2000  # Reduced requirement for high-volume spikes
            
            if market_data['liquidity_usd'] < min_liquidity:
                logger.warning(f"❌ Insufficient liquidity: ${market_data['liquidity_usd']:,.2f}")
                return False, None, f"Insufficient liquidity: ${market_data['liquidity_usd']:,.2f}"
            
            if market_data['market_cap'] < min_market_cap:
                logger.warning(f"❌ Insufficient market cap: ${market_data['market_cap']:,.2f}")
                return False, None, f"Insufficient market cap: ${market_data['market_cap']:,.2f}"
            
            logger.info(f"✅ Market validation PASSED for {token_address}")
            logger.info(f"   💰 Market Cap: ${market_data['market_cap']:,.2f}")
            logger.info(f"   💧 Liquidity: ${market_data['liquidity_usd']:,.2f}")
            
            return True, market_data, "Market validation passed"
            
        except Exception as e:
            logger.error(f"❌ Market validation error for {token_address}: {e}")
            return False, None, f"Validation error: {str(e)}"

# Global validator instance
market_validator = SimpleMarketValidator()

def validate_token_market_cap(token_address: str) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """
    Convenience function to validate a token's market cap before processing.
    
    Args:
        token_address: Token contract address
        
    Returns:
        Tuple of (is_valid, market_data, reason)
    """
    return market_validator.validate_market_cap(token_address)

if __name__ == "__main__":
    # Test with a known token
    test_address = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"  # USDC
    is_valid, data, reason = validate_token_market_cap(test_address)
    
    print(f"Validation result: {is_valid}")
    print(f"Reason: {reason}")
    if data:
        print(f"Market data: {data}")