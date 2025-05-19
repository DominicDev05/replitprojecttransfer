#!/usr/bin/env python3
"""
Test the message format for TIME token notification
This will show how both early-stage and standard signal formats look without sending to Telegram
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
logger = logging.getLogger("test_message_format")

def format_early_stage_message(token_name, token_symbol, token_address, token_price, 
                           market_cap, liquidity, volume_24h, age_hours, confidence, reason):
    """Format message for early stage token like TIME"""
    market_cap_fmt = f"${market_cap:,.0f}" if market_cap > 0 else "Unknown"
    liquidity_fmt = f"${liquidity:,.0f}" if liquidity > 0 else "Unknown"
    volume_fmt = f"${volume_24h:,.0f}" if volume_24h > 0 else "Unknown"

    message = f"Coin Catcher\n"
    message += f"🚀 BUY SIGNAL: {token_symbol} 🚀\n\n"
    message += f"Token: {token_name} ({token_symbol})\n"
    message += f"Price: ${token_price:.10f}\n"
    message += f"Market Cap: {market_cap_fmt}\n"
    message += f"Liquidity: {liquidity_fmt}\n"
    message += f"24h Volume: {volume_fmt}\n"
    message += f"Age: {age_hours:.1f} hours\n"
    message += f"Confidence: {confidence}%\n\n"
    message += f"Reason: {reason}\n\n"
    
    # Add security info
    message += "Security Check:\n"
    message += f"- Honeypot: ✅ No\n"
    message += f"- Owner Concentration: 15.0%\n\n"
    
    # Add contract address with Solscan link
    message += f"Contract:\n{token_address}\n"
    message += f"View on Solscan"
    
    return message

def format_standard_message(token_name, token_symbol, token_address, token_price, 
                          market_cap, volume_5m, age_hours, confidence):
    """Format message for standard memecoin opportunity like UTILITY"""
    market_cap_fmt = f"${market_cap:,.0f}" if market_cap > 0 else "Unknown"

    message = f"Coin Catcher\nCoin Catcher\n"
    message += f"🔔 NEW MEMECOIN OPPORTUNITY DETECTED! 🔔\n\n"
    message += f"💎 {token_name} (${token_symbol})\n"
    message += f"{token_address}\n\n"
    message += f"💎 Market Cap: {market_cap_fmt}\n"
    message += f"🕒 Created: {age_hours:.1f} hours ago\n"
    message += f"📊 5min Vol: ${round(volume_5m):,}\n\n"
    
    # Add market cap targets
    message += f"🎯 Market Cap Target\n"
    message += f"Entry —> {market_cap_fmt}\n"
    message += f"Min. Target —> ${market_cap * 5.6:,.0f} (5.6x)\n"
    message += f"Max. Target —> ${market_cap * 19.9:,.0f} (19.9x)\n\n"
    
    # Add confidence as probability analysis
    message += f"🎲 Probability Analysis:\n"
    message += f"• Bot Confidence: {confidence}%\n\n"
    
    # Add bullish analysis
    message += f"🤖 Bullish Analysis:\n"
    message += f"• Fresh launch with momentum\n"
    message += f"• Strong social media presence\n"
    message += f"• Low cap with good volume\n\n"
    
    # Add risk level (1-5 red circles based on market cap and age)
    risk_level = min(5, max(1, 6 - int(confidence/20)))
    risk_dots = "🔴" * risk_level + "⚪" * (5-risk_level) 
    message += f"⚠️ Risk Level: {risk_dots}\n\n"
    message += f"📊 Chart"
    
    return message

def main():
    """Display both message formats for comparison"""
    
    # TIME token (early-stage format)
    time_message = format_early_stage_message(
        token_name="What if you could buy Time?",
        token_symbol="TIME",
        token_address="5bRJ6mHSTmb6XHy9m7J9DAYyAYdzjDS4Fuo22ScEpump",
        token_price=0.0000007540,
        market_cap=80291,
        liquidity=124500,
        volume_24h=140000,
        age_hours=1.3,
        confidence=80,
        reason="Early-stage token with strong momentum and positive social signals"
    )
    
    # UTILITY token (standard format)
    utility_message = format_standard_message(
        token_name="UTILITY COIN",
        token_symbol="UTILITY",
        token_address="LEgvH6btkEA0jyVSzcdtya82HABMtfbBVfCxhw7dsPePZ",
        token_price=0.0000002345,
        market_cap=415731,
        volume_5m=7011,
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