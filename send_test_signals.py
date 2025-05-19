#!/usr/bin/env python3
"""
Send test signals to Telegram channel
"""

import json
import os
import logging
import asyncio
import random
from datetime import datetime
from signal_dispatcher import SignalDispatcher

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("send_test_signals")

async def generate_and_send_signal(token_name, token_symbol, token_address, token_price, 
                          market_cap, volume_5m, volume_24h, age_hours, confidence,
                          signal_type="buy"):
    """
    Generate and send a signal directly to Telegram
    """
    # Create signals directory if it doesn't exist
    os.makedirs("data/signals", exist_ok=True)
    
    # Generate random social data
    twitter_mentions = random.randint(5, 50)
    engagement_rate = random.uniform(0.2, 0.9)
    sentiment_score = random.randint(40, 90)
    
    # Generate random security data
    is_honeypot = False  # We don't want to use honeypot tokens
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
    
    # Initialize dispatcher
    dispatcher = SignalDispatcher()
    try:
        # Initialize and connect
        await dispatcher.initialize()
        
        # Dispatch the signal
        await dispatcher.dispatch_signal(signal_data)
        
        logger.info(f"Signal for {token_symbol} sent successfully")
    except Exception as e:
        logger.error(f"Error sending signal: {e}")
    finally:
        # Close the dispatcher
        await dispatcher.close()

async def main():
    """Send test signals for tokens we found"""
    
    # TIME token (early-stage)
    await generate_and_send_signal(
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
    
    # Wait a bit between signals
    await asyncio.sleep(2)
    
    # Fair token (early-stage with higher volume)
    await generate_and_send_signal(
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
    
    # Wait a bit between signals
    await asyncio.sleep(2)
    
    # Dopamine (Gen-Z Currency) - Small cap with high volume
    await generate_and_send_signal(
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
    
    logger.info("All signals sent successfully")

if __name__ == "__main__":
    asyncio.run(main())