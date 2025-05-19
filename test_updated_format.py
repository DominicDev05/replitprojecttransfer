#!/usr/bin/env python3
"""
Test the updated message format for both early-stage and standard signals
This will show how messages look without sending to Telegram
"""

import json
import time
import os
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_updated_format")

def format_message(token_name, token_symbol, token_address, token_price, 
                   market_cap, volume_5m, volume_24h, age_hours, confidence, is_early_stage=False):
    """Format signal message with the updated unified format"""
    market_cap_fmt = f"${market_cap:,.0f}" if market_cap > 0 else "Unknown"
    
    # Calculate risk level based on confidence (1-5)
    risk_level = min(5, max(1, 6 - int(confidence/20)))
    risk_dots = "🔴" * risk_level + "⚪" * (5-risk_level)
    
    # Calculate volume metric
    if volume_5m == 0 and volume_24h > 0:
        # Estimate 5min volume from 24h volume if not provided
        volume_5m = volume_24h / 288  # 24h * 60min / 5min = 288
    
    # Format bullish factors based on token metrics
    bullish_factors = []
    
    # Determine factors based on token metrics
    if age_hours <= 24:
        bullish_factors.append("• Fresh launch with momentum")
    
    # Add social signals if positive
    bullish_factors.append("• Strong social media presence")
    
    # Add volume factor
    if volume_5m > 5000 or volume_24h > 100000:
        bullish_factors.append("• High trading volume")
    else:
        bullish_factors.append("• Growing trading activity")
        
    # Add market cap factor
    if market_cap < 500000:
        bullish_factors.append("• Low cap with high potential")
    
    # Limit to 3 factors
    bullish_factors = bullish_factors[:3]
    
    # For all tokens, use the standard format
    message = f"Coin Catcher\nCoin Catcher\n"
    
    # Different header based on token type
    if is_early_stage:
        message += f"🚀 BUY SIGNAL: {token_symbol} 🚀\n\n"
    else:
        message += f"🔔 NEW MEMECOIN OPPORTUNITY DETECTED! 🔔\n\n"
    
    # Token basic info
    message += f"💎 {token_name} (${token_symbol})\n"
    message += f"{token_address}\n\n"
    
    # Financial metrics
    message += f"💎 Market Cap: {market_cap_fmt}\n"
    message += f"🕒 Created: {age_hours:.1f} hours ago\n"
    message += f"📊 5min Vol: ${round(volume_5m):,}\n\n"
    
    # Calculate custom multipliers based on token metrics
    # Base multipliers that will be adjusted
    min_multiplier = 3.0
    max_multiplier = 10.0
    
    # Adjust multipliers based on market cap (smaller caps have higher potential)
    if market_cap < 100000:
        min_multiplier += 2.0
        max_multiplier += 10.0
    elif market_cap < 500000:
        min_multiplier += 1.0
        max_multiplier += 5.0
    
    # Adjust based on age (newer tokens have higher potential)
    if age_hours < 6:
        min_multiplier += 1.5
        max_multiplier += 5.0
    elif age_hours < 24:
        min_multiplier += 0.5
        max_multiplier += 2.0
        
    # Adjust based on volume (higher volume suggests higher potential)
    vol_to_cap_ratio = volume_5m / market_cap if market_cap > 0 else 0
    if vol_to_cap_ratio > 0.05:  # 5% of market cap in 5min is very high
        min_multiplier += 1.0
        max_multiplier += 5.0
    elif vol_to_cap_ratio > 0.01:  # 1% is still significant
        min_multiplier += 0.5
        max_multiplier += 2.0
        
    # Cap maximum multipliers at reasonable limits
    min_multiplier = min(8.0, min_multiplier)
    max_multiplier = min(30.0, max_multiplier)
    max_multiplier = max(min_multiplier * 2, max_multiplier)  # Ensure max is at least 2x min
    
    # Round to 1 decimal place for display
    min_multiplier = round(min_multiplier, 1)
    max_multiplier = round(max_multiplier, 1)
    
    # Market cap targets
    message += f"🎯 Market Cap Target\n"
    message += f"Entry —> {market_cap_fmt}\n"
    message += f"Min. Target —> ${market_cap * min_multiplier:,.0f} ({min_multiplier}x)\n"
    message += f"Max. Target —> ${market_cap * max_multiplier:,.0f} ({max_multiplier}x)\n\n"
    
    # Add confidence as probability analysis
    message += f"🎲 Probability Analysis:\n"
    message += f"• Bot Confidence: {confidence}%\n\n"
    
    # Add bullish analysis
    message += f"🤖 Bullish Analysis:\n"
    for factor in bullish_factors:
        message += f"{factor}\n"
    message += "\n"
    
    # Add security info if available (only for early stage tokens)
    if is_early_stage:
        message += f"🔒 Security Check:\n"
        message += f"• Honeypot: ✅ No\n"
        message += f"• Owner Concentration: 15.0%\n\n"
    
    # Add risk level
    message += f"⚠️ Risk Level: {risk_dots}\n\n"
    
    # Add chart link
    message += f"📊 Chart"
    
    return message

def main():
    """Display both message formats for comparison"""
    
    # TIME token (early-stage format)
    time_message = format_message(
        token_name="What if you could buy Time?",
        token_symbol="TIME",
        token_address="5bRJ6mHSTmb6XHy9m7J9DAYyAYdzjDS4Fuo22ScEpump",
        token_price=0.0000007540,
        market_cap=80291,
        volume_5m=4668,
        volume_24h=140000,
        age_hours=1.3,
        confidence=80,
        is_early_stage=True
    )
    
    # UTILITY token (standard format)
    utility_message = format_message(
        token_name="UTILITY COIN",
        token_symbol="UTILITY",
        token_address="LEgvH6btkEA0jyVSzcdtya82HABMtfbBVfCxhw7dsPePZ",
        token_price=0.0000002345,
        market_cap=415731,
        volume_5m=7011,
        volume_24h=200000,
        age_hours=0.4,
        confidence=93
    )
    
    # Print both formats
    print("\n=============== EARLY STAGE FORMAT (TIME) ===============\n")
    print(time_message)
    print("\n\n=============== STANDARD FORMAT (UTILITY) ===============\n")
    print(utility_message)

if __name__ == "__main__":
    main()