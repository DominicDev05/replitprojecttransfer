#!/usr/bin/env python3
"""
Simulate pushing signals to various channels without requiring external API access
This handles the signal files and simulates the dispatch without actual Telegram/Discord connections
"""

import json
import os
import logging
import time
import random
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("simulate_signal_push")

def format_signal_message(signal):
    """Format a signal using our enhanced format with social data"""
    
    token_data = signal.get("token", {})
    token_name = token_data.get("name", "Unknown Token")
    token_symbol = token_data.get("symbol", "UNKNOWN")
    token_address = token_data.get("address", "Unknown Address")
    token_price = token_data.get("price", 0.0)
    market_cap = token_data.get("market_cap", 0)
    volume_5m = token_data.get("volume_5m", 0)
    volume_24h = token_data.get("volume_24h", 0)
    age_hours = token_data.get("age_hours", 48)
    confidence = signal.get("confidence", 0)
    
    # Determine if it's an early-stage token based on market cap and age
    is_early_stage = market_cap < 100000 or (market_cap < 1000000 and age_hours < 12)
    
    # Calculate risk level (1-5, where 1 is lowest risk)
    risk_level = min(5, max(1, 6 - int(confidence/20)))
    risk_dots = "🔴" * risk_level + "⚪" * (5-risk_level)
    
    # Format standard bullish factors
    bullish_factors = []
    
    # Age-based factors
    if age_hours <= 24:
        bullish_factors.append("• Fresh launch with momentum")
    
    # Volume-based factors
    if volume_5m > 5000 or volume_24h > 100000:
        bullish_factors.append("• High trading volume")
    else:
        bullish_factors.append("• Growing trading activity")
        
    # Market cap factors
    if market_cap < 500000:
        bullish_factors.append("• Low cap with high potential")
    
    # Limit to 3 standard factors
    bullish_factors = bullish_factors[:3]
    
    # Format for output
    market_cap_fmt = f"${market_cap:,.0f}" if market_cap > 0 else "Unknown"
    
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
    
    # Market cap targets
    message += f"🎯 Market Cap Target\n"
    message += f"Entry —> {market_cap_fmt}\n"
    message += f"Min. Target —> ${market_cap * min_multiplier:,.0f} ({min_multiplier}x)\n"
    message += f"Max. Target —> ${market_cap * max_multiplier:,.0f} ({max_multiplier}x)\n\n"
    
    # Add confidence as probability analysis
    message += f"🎲 Probability Analysis:\n"
    message += f"• Bot Confidence: {confidence}%\n\n"
    
    # Add bullish analysis with social sentiment and market trends
    message += f"🤖 Bullish Analysis:\n"
    
    # Include standard bullish factors
    for factor in bullish_factors:
        message += f"{factor}\n"
    
    # Add social sentiment analysis based on token data
    social_data = signal.get("data", {}).get("social_data", {})
    twitter_mentions = social_data.get("twitter_mentions", 0)
    engagement_rate = social_data.get("engagement_rate", 0)
    sentiment_score = social_data.get("sentiment_score", 0)
    
    # Add social sentiment if we have data
    if twitter_mentions > 10 or engagement_rate > 0.5:
        message += f"• Gaining traction in social media\n"
    
    # Add market sentiment/trend indicators if available
    market_data = signal.get("data", {}).get("market_data", {})
    price_trend = market_data.get("price_trend", "neutral")
    if price_trend == "bullish":
        message += f"• Positive price action forming\n"
    elif price_trend == "very_bullish":
        message += f"• Strong upward price momentum\n"
        
    # Add general market sentiment if above average
    if sentiment_score > 60:
        message += f"• Overall positive market sentiment\n"
    
    message += "\n"
    
    # Add security info if available (only for early stage tokens)
    security_info = signal.get("data", {}).get("security_info", {})
    if is_early_stage and security_info:
        message += f"🔒 Security Check:\n"
        message += f"• Honeypot: {'❌ Yes' if security_info.get('is_honeypot', False) else '✅ No'}\n"
        owner_percent = security_info.get("owner_percent", 0)
        message += f"• Owner Concentration: {owner_percent:.1f}%\n\n"
    
    # Add risk level
    message += f"⚠️ Risk Level: {risk_dots}\n\n"
    
    # Add chart link
    message += f"📊 Chart"
    
    return message

def process_signals(simulate_social_push=True):
    """Process any pending signals in the signals directory"""
    
    # Process all signals in the directory
    signals_dir = "data/signals"
    if not os.path.exists(signals_dir):
        logger.error(f"Signals directory {signals_dir} does not exist")
        return
    
    # List and process all signal files
    signal_files = [f for f in os.listdir(signals_dir) if f.endswith('.json')]
    logger.info(f"Found {len(signal_files)} signal files to process")
    
    if not signal_files:
        logger.warning("No signal files found to process")
        return
    
    # Create "processed" directory if it doesn't exist
    processed_dir = os.path.join(signals_dir, "processed")
    os.makedirs(processed_dir, exist_ok=True)
    
    # Create "failed" directory if it doesn't exist
    failed_dir = os.path.join(signals_dir, "failed")
    os.makedirs(failed_dir, exist_ok=True)
    
    # Track what we're sending to each channel
    telegram_messages = []
    discord_messages = []
    
    # Process each signal file
    for signal_file in signal_files:
        signal_path = os.path.join(signals_dir, signal_file)
        try:
            # Load signal data
            with open(signal_path, 'r') as f:
                signal_data = json.load(f)
            
            # Get token info
            token_symbol = signal_data.get("token", {}).get("symbol", "UNKNOWN")
            token_name = signal_data.get("token", {}).get("name", "Unknown Token")
            
            # Format signal message
            message = format_signal_message(signal_data)
            
            # Add to our channel messages
            telegram_messages.append({
                "token": token_symbol,
                "message": message
            })
            
            # Also send to Discord (simplified version)
            discord_messages.append({
                "token": token_symbol,
                "message": message
            })
            
            # Mark as processed
            processed_path = os.path.join(processed_dir, signal_file)
            os.rename(signal_path, processed_path)
            logger.info(f"Processed signal file for {token_symbol}")
            
        except Exception as e:
            logger.error(f"Error processing signal {signal_file}: {e}")
            # Move to failed directory
            failed_path = os.path.join(failed_dir, signal_file)
            os.rename(signal_path, failed_path)
    
    # Simulate pushing to channels
    if simulate_social_push:
        if telegram_messages:
            logger.info(f"Simulating sending {len(telegram_messages)} messages to Telegram channel @coincatcheraibot")
            
            # Show each message that would be sent
            for msg in telegram_messages:
                print(f"\n\n==== TELEGRAM SIGNAL FOR {msg['token']} ====\n")
                print(msg['message'])
                print("\n======================================\n")
                
                # Simulate small delay between messages
                time.sleep(0.5)
        
        if discord_messages:
            logger.info(f"Simulating sending {len(discord_messages)} messages to Discord channel #signals")
            
            # We'd show Discord messages here too if needed, but they'd be basically the same
    
    logger.info("Finished processing all signals")

if __name__ == "__main__":
    process_signals()