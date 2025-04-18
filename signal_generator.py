#!/usr/bin/env python3
"""
Signal Generator Module

This module generates buy, sell, and take profit signals based on token metrics
and analysis from previous verification stages.
"""

import logging
import time
import random
import datetime
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("signal_generator")

# Global stats for tracking signal generation
signal_stats = {
    "total_tokens": 0,
    "buy_signals": 0,
    "sell_signals": 0,
    "take_profit_signals": 0,
    "no_signals": 0,
    "signal_confidence": {
        "high": 0,   # 80-100%
        "medium": 0, # 60-79%
        "low": 0     # <60%
    }
}

def reset_signal_stats():
    """Reset the signal generation statistics"""
    global signal_stats
    signal_stats = {
        "total_tokens": 0,
        "buy_signals": 0,
        "sell_signals": 0,
        "take_profit_signals": 0,
        "no_signals": 0,
        "signal_confidence": {
            "high": 0,   # 80-100%
            "medium": 0, # 60-79%
            "low": 0     # <60%
        }
    }

def get_signal_stats():
    """Get the current signal generation statistics"""
    return signal_stats

def calculate_buy_confidence(token: Dict[str, Any]) -> int:
    """
    Calculate the buy signal confidence for a token
    
    Parameters:
    - token: Token data with security and social verification results
    
    Returns:
    - Confidence score (0-100)
    """
    # Base confidence from social score
    social_score = token.get("social_details", {}).get("social_score", 0)
    
    # Security factors
    security_score = token.get("security_score", 0)
    
    # Market factors
    market_cap = token.get("market_cap", 0)
    volume_24h = token.get("volume_24h", 0)
    liquidity = token.get("liquidity", 0)
    age_hours = token.get("age_hours", 999)
    
    # Twitter viral indicators
    twitter_data = token.get("social_details", {}).get("twitter", {})
    viral_coefficient = twitter_data.get("viral_coefficient", 0)
    tweet_count = twitter_data.get("tweet_count_24h", 0)
    
    # Calculate weighted confidence
    confidence = 0
    
    # Age component (newer tokens score higher, max 15 points)
    age_component = max(0, 15 - (age_hours / 4))
    confidence += age_component
    
    # Security component (max 25 points)
    confidence += security_score * 0.25
    
    # Social component (max 30 points)
    confidence += social_score * 0.3
    
    # Market cap component (favors smaller caps, max 10 points)
    if 50000 <= market_cap <= 100000:
        confidence += 10
    elif 100000 < market_cap <= 250000:
        confidence += 8
    elif 250000 < market_cap <= 500000:
        confidence += 5
    
    # Volume to market cap ratio (high volume relative to cap is good, max 10 points)
    if market_cap > 0:
        volume_ratio = volume_24h / market_cap
        if volume_ratio > 0.5:
            confidence += 10
        elif volume_ratio > 0.3:
            confidence += 7
        elif volume_ratio > 0.1:
            confidence += 5
        elif volume_ratio > 0.05:
            confidence += 2
    
    # Viral component (max 10 points)
    if viral_coefficient > 1.5 and tweet_count > 100:
        confidence += 10
    elif viral_coefficient > 1.0 and tweet_count > 50:
        confidence += 7
    elif viral_coefficient > 0.7 and tweet_count > 20:
        confidence += 5
    elif viral_coefficient > 0.4 and tweet_count > 10:
        confidence += 3
    
    return min(100, int(confidence))

def calculate_sell_signal(token: Dict[str, Any], price_change_1m: float, volume_change_15m: float) -> bool:
    """
    Determine if a sell signal should be generated based on price action
    
    Parameters:
    - token: Token data dictionary
    - price_change_1m: Price change percentage in the last minute
    - volume_change_15m: Volume change percentage in the last 15 minutes
    
    Returns:
    - True if a sell signal should be generated, False otherwise
    """
    # Sell triggers:
    # 1. Rapid price decline with increasing sell volume
    # 2. Price dropping below key support levels
    
    # Default thresholds (these would be optimized in a full implementation)
    PRICE_DROP_THRESHOLD = -0.5  # 0.5% price drop per minute
    VOLUME_CHANGE_THRESHOLD = -10.0  # 10% volume drop in 15 minutes
    
    return (price_change_1m <= PRICE_DROP_THRESHOLD and 
            volume_change_15m <= VOLUME_CHANGE_THRESHOLD)

def calculate_take_profit_signal(token: Dict[str, Any], price_change_pc: float) -> bool:
    """
    Determine if a take profit signal should be generated
    
    Parameters:
    - token: Token data dictionary
    - price_change_pc: Price change percentage since signal
    
    Returns:
    - True if a take profit signal should be generated, False otherwise
    """
    # Take profit triggers:
    # 1. Price reached target (e.g., 2x, 3x initial)
    # 2. Hitting overbought indicators
    
    # Default thresholds (these would be optimized in a full implementation)
    TAKE_PROFIT_THRESHOLD = 100.0  # 100% gain (2x)
    
    return price_change_pc >= TAKE_PROFIT_THRESHOLD

def generate_signal(token: Dict[str, Any], 
                   price_data: Optional[Dict[str, Any]] = None, 
                   min_confidence: int = 70) -> Dict[str, Any]:
    """
    Generate trading signals for a token
    
    Parameters:
    - token: Token data with security and social verification results
    - price_data: Optional price action data for existing signals
    - min_confidence: Minimum confidence threshold for buy signals
    
    Returns:
    - Signal data dictionary
    """
    # Start timing for performance tracking
    start_time = time.time()
    
    # Initialize result
    signal_result = {
        "token_address": token.get("address"),
        "token_symbol": token.get("symbol"),
        "token_name": token.get("name"),
        "market_cap": token.get("market_cap"),
        "volume_24h": token.get("volume_24h"),
        "liquidity": token.get("liquidity"),
        "age_hours": token.get("age_hours"),
        "current_price": token.get("price"),
        "timestamp": datetime.datetime.now().isoformat(),
        "signal_type": "NONE",
        "confidence": 0,
        "reason": "No signal generated"
    }
    
    # Track in stats
    signal_stats["total_tokens"] += 1
    
    # For tokens without existing signals, evaluate for potential buy signal
    if not price_data:
        # Calculate buy confidence
        confidence = calculate_buy_confidence(token)
        signal_result["confidence"] = confidence
        
        # If confidence exceeds threshold, generate buy signal
        if confidence >= min_confidence:
            signal_result["signal_type"] = "BUY"
            signal_result["reason"] = "High confidence based on metrics"
            signal_stats["buy_signals"] += 1
            
            # Track confidence level
            if confidence >= 80:
                signal_stats["signal_confidence"]["high"] += 1
            elif confidence >= 60:
                signal_stats["signal_confidence"]["medium"] += 1
            else:
                signal_stats["signal_confidence"]["low"] += 1
        else:
            signal_stats["no_signals"] += 1
    
    # For tokens with existing signals, evaluate for take profit or sell
    else:
        price_change_pc = price_data.get("price_change_pc", 0)
        price_change_1m = price_data.get("price_change_1m", 0)
        volume_change_15m = price_data.get("volume_change_15m", 0)
        
        # Check for take profit condition
        if calculate_take_profit_signal(token, price_change_pc):
            signal_result["signal_type"] = "TAKE_PROFIT"
            signal_result["reason"] = f"Price target reached ({price_change_pc:.1f}% gain)"
            signal_result["price_change_pc"] = price_change_pc
            signal_stats["take_profit_signals"] += 1
        
        # Check for sell condition
        elif calculate_sell_signal(token, price_change_1m, volume_change_15m):
            signal_result["signal_type"] = "SELL"
            signal_result["reason"] = f"Negative price action: {price_change_1m:.1f}% (1m), volume: {volume_change_15m:.1f}% (15m)"
            signal_result["price_change_1m"] = price_change_1m
            signal_result["volume_change_15m"] = volume_change_15m
            signal_stats["sell_signals"] += 1
        
        # No signal
        else:
            signal_stats["no_signals"] += 1
    
    # Track performance for this token
    elapsed = time.time() - start_time
    if "processing_time" not in token:
        token["processing_time"] = {}
    token["processing_time"]["signal_generation"] = elapsed
    
    return signal_result

def generate_signals(tokens: List[Dict[str, Any]], min_confidence: int = 70) -> List[Dict[str, Any]]:
    """
    Generate signals for multiple tokens
    
    Parameters:
    - tokens: List of token data dictionaries
    - min_confidence: Minimum confidence threshold for buy signals
    
    Returns:
    - List of signal data dictionaries
    """
    logger.info(f"Generating signals for {len(tokens)} tokens")
    start_time = time.time()
    
    # Reset signal stats
    reset_signal_stats()
    signal_stats["total_tokens"] = len(tokens)
    
    # Generate signals for each token
    signals = []
    for token in tokens:
        # For testing, simulate some price data for a few tokens
        # In a real implementation, this would come from price tracking
        price_data = None
        
        # For every 5th token, simulate existing signal with price data
        if random.random() < 0.2:
            price_change_scenarios = [
                {"price_change_pc": 120.0, "price_change_1m": 0.2, "volume_change_15m": 5.0},  # Take profit
                {"price_change_pc": 50.0, "price_change_1m": -0.8, "volume_change_15m": -15.0},  # Sell
                {"price_change_pc": 30.0, "price_change_1m": 0.1, "volume_change_15m": 2.0}  # No signal
            ]
            price_data = random.choice(price_change_scenarios)
        
        signal = generate_signal(token, price_data, min_confidence)
        
        # Only keep non-NONE signals
        if signal["signal_type"] != "NONE":
            signals.append(signal)
    
    # Log signal generation results
    elapsed = time.time() - start_time
    logger.info(f"Signal generation completed in {elapsed:.2f}s: {len(signals)} signals generated")
    logger.info(f"Signal stats: {signal_stats}")
    
    return signals

def get_signal_count():
    """Get the total count of signals generated"""
    return signal_stats["buy_signals"] + signal_stats["sell_signals"] + signal_stats["take_profit_signals"]

def calculate_signal_rate():
    """Calculate the percentage of tokens that generated signals"""
    if signal_stats["total_tokens"] == 0:
        return 0
    return get_signal_count() / signal_stats["total_tokens"] * 100

if __name__ == "__main__":
    # Test the signal generator with sample data
    sample_tokens = [
        {
            "address": "token1",
            "symbol": "TKN1",
            "name": "Token One",
            "price": 0.00005,
            "liquidity": 30000,
            "volume_24h": 12000,
            "market_cap": 75000,
            "age_hours": 24,
            "security_score": 85,
            "social_details": {
                "social_score": 75,
                "twitter": {
                    "tweet_count_24h": 150,
                    "viral_coefficient": 1.2,
                }
            }
        },
        {
            "address": "token2",
            "symbol": "TKN2",
            "name": "Token Two",
            "price": 0.0001,
            "liquidity": 50000,
            "volume_24h": 8000,
            "market_cap": 60000,
            "age_hours": 12,
            "security_score": 70,
            "social_details": {
                "social_score": 55,
                "twitter": {
                    "tweet_count_24h": 30,
                    "viral_coefficient": 0.5,
                }
            }
        },
        {
            "address": "token3",
            "symbol": "TKN3",
            "name": "Token Three",
            "price": 0.0002,
            "liquidity": 70000,
            "volume_24h": 15000,
            "market_cap": 120000,
            "age_hours": 36,
            "security_score": 90,
            "social_details": {
                "social_score": 85,
                "twitter": {
                    "tweet_count_24h": 200,
                    "viral_coefficient": 1.6,
                }
            }
        }
    ]
    
    signals = generate_signals(sample_tokens)
    
    for signal in signals:
        print(f"Signal: {signal['signal_type']} - {signal['token_symbol']} ({signal['confidence']}% confidence)")
    
    print(f"Signal stats: {get_signal_stats()}")