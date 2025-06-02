#!/usr/bin/env python3
"""
Send a test buy signal to Telegram channel
"""

import logging
import sys
import os
sys.path.append('.')

from updated_signal_sender import send_buy_signal

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def send_test_signal():
    """Send a test buy signal to verify Telegram delivery"""
    
    # Create realistic token data based on successful pipeline patterns
    token_data = {
        "name": "AI Trump",
        "symbol": "AITRUMP", 
        "address": "2RBP6T5vs42bNraMhZZJRrfCy8kjUJ3aYF7aGJGXpump",
        "market_cap": 45000,
        "volume_24h": 18000,
        "volume_5min": 2500,  # Add 5min volume for message formatting
        "liquidity": 35000,
        "age_hours": 8,
        "risk_score": 2.0,
        "risk_level": 2,  # Add risk_level for compatibility
        "conviction_score": 87,
        "confidence_score": 87,  # Add confidence_score for compatibility
        
        "social": {
            "social_score": 85,
            "tweet_count": 25,
            "unique_users": 18,
            "details": {
                "mention_count_24h": 25,
                "engagement_24h": 20000,
                "sentiment_score": 80
            }
        },
        
        "liquidity_lock": {
            "locked_percentage": 85,
            "burned_percentage": 50
        }
    }
    
    logger.info("🚀 Sending test buy signal to Telegram...")
    
    try:
        # Send the signal using the updated sender
        success = send_buy_signal(token_data)
        
        if success:
            logger.info("✅ Test signal sent successfully!")
            logger.info("Check your Telegram channel for the buy signal")
        else:
            logger.error("❌ Failed to send test signal")
            
        return success
        
    except Exception as e:
        logger.error(f"❌ Error sending test signal: {e}")
        return False

if __name__ == "__main__":
    send_test_signal()