#!/usr/bin/env python3
"""
Generate and test token signals with the updated message format
This will create signal files that will be picked up by the dispatcher
"""

import json
import time
import os
import logging
import uuid
import random
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_token_signals")

def generate_signal_file(token_name, token_symbol, token_address, token_price, 
                         market_cap, volume_5m, volume_24h, age_hours, confidence,
                         signal_type="buy"):
    """
    Generate a signal file for a token to test the dispatch
    
    Args:
        token_name: Name of the token
        token_symbol: Symbol of the token
        token_address: Token address
        token_price: Current token price
        market_cap: Market cap in USD
        volume_5m: 5-minute volume
        volume_24h: 24-hour volume
        age_hours: Age of token in hours
        confidence: Confidence score (0-100)
        signal_type: Type of signal (buy, sell, take_profit)
    """
    # Create signals directory if it doesn't exist
    os.makedirs("data/signals", exist_ok=True)
    
    # Generate random social data
    twitter_mentions = random.randint(5, 50)
    engagement_rate = random.uniform(0.2, 0.9)
    sentiment_score = random.randint(40, 90)
    
    # Generate random security data
    is_honeypot = False  # We don't want to use honeypot tokens for testing
    owner_percent = random.uniform(10.0, 25.0)
    
    # Determine price trend based on confidence
    if confidence > 85:
        price_trend = "very_bullish"
    elif confidence > 70:
        price_trend = "bullish"
    else:
        price_trend = "neutral"
    
    # Create signal data
    signal_data = {
        "type": signal_type,
        "token": {
            "name": token_name,
            "symbol": token_symbol,
            "address": token_address,
            "price": token_price,
            "market_cap": market_cap,
            "liquidity": int(market_cap * 0.4),  # Estimate liquidity as 40% of market cap
            "volume_5m": volume_5m,
            "volume_24h": volume_24h,
            "age_hours": age_hours
        },
        "confidence": confidence,
        "reason": f"Automatically discovered {token_symbol} with strong metrics",
        "timestamp": datetime.now().isoformat(),
        "data": {
            "social_data": {
                "twitter_mentions": twitter_mentions,
                "engagement_rate": engagement_rate,
                "sentiment_score": sentiment_score
            },
            "security_info": {
                "is_honeypot": is_honeypot,
                "owner_percent": owner_percent
            },
            "market_data": {
                "price_trend": price_trend,
                "price_change_24h": random.uniform(5.0, 30.0)
            }
        }
    }
    
    # Generate filename with token symbol and timestamp
    filename = f"data/signals/{token_symbol}_{int(time.time())}.json"
    
    # Save signal to file
    with open(filename, "w") as f:
        json.dump(signal_data, f, indent=2)
    
    logger.info(f"Created {signal_type} signal for {token_symbol} at {filename}")
    return filename

def main():
    """Create test signals for discovered tokens"""
    
    # TIME token (early-stage)
    generate_signal_file(
        token_name="What if you could buy Time?",
        token_symbol="TIME",
        token_address="5bRJ6mHSTmb6XHy9m7J9DAYyAYdzjDS4Fuo22ScEpump",
        token_price=0.0000007540,
        market_cap=80291,
        volume_5m=4668,
        volume_24h=140000,
        age_hours=1.9,
        confidence=80,
        signal_type="buy"
    )
    
    # Fair token (early-stage with higher volume)
    generate_signal_file(
        token_name="Solana World's Fair",
        token_symbol="FAIR",
        token_address="5nHqoAxRVMey7zVdy96S3nfusk54H5f1HCPgfdSfqNmA",
        token_price=0.0000009520,
        market_cap=219201,
        volume_5m=7647,
        volume_24h=180000,
        age_hours=0.2,
        confidence=88,
        signal_type="buy"
    )
    
    # Dopamine (Gen-Z Currency) - Small cap with high volume
    generate_signal_file(
        token_name="Gen-Z Currency",
        token_symbol="DOPAMINE",
        token_address="47ALSR8TTgb3QxFmRnHwbHmsfB6zDGELitrsF2Hxpump",
        token_price=0.0000004230,
        market_cap=97854,
        volume_5m=1247,
        volume_24h=3897191,
        age_hours=21.9,
        confidence=93,
        signal_type="buy"
    )
    
    print("Created 3 test signals. Run the dispatcher to process them.")

if __name__ == "__main__":
    main()